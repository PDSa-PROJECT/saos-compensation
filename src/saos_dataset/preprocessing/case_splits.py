"""Freeze a grouped holdout and cross-validation folds for case experiments."""

from collections import defaultdict

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold


HOLDOUT_FOLDS = 7
CV_FOLDS = 5


def strata(rows, count):
    """Coarsen sparse strata in a fixed order so they have enough groups.

    args:
        rows: Cases with 2025 awards, court levels, award years and incident group IDs.
        count: Minimum distinct groups per stratum.
    returns:
        Comparable labels for StratifiedGroupKFold.
    """
    awards = np.array([row['award_2025_pln'] for row in rows])
    for bins, period in ((4, 5), (2, 10), (2, None), (1, None)):
        cutoffs = np.unique(np.quantile(awards, np.arange(1, bins) / bins))
        labels = [f"{band}:{row['court_type']}:{row['judgment_year'] // period if period else ''}"
                  for band, row in zip(np.searchsorted(cutoffs, awards), rows, strict=True)]
        groups = defaultdict(set)
        for label, row in zip(labels, rows, strict=True):
            groups[label].add(row['group_id'])
        if min(map(len, groups.values())) >= count:
            return labels
    return ['all'] * len(rows)


def split_cases(rows, *, seed=42):
    """Assign a disjoint test set and one validation-fold number per training case.

    args:
        rows: Complete unsplit case table joined with inflation-adjusted awards.
        seed: Reproducible shuffle state.
    returns:
        Manifest with null CV folds for test cases and zero-based folds otherwise.
    """
    rows = sorted(rows, key=lambda row: row['case_id'])
    groups = [row['group_id'] for row in rows]
    if len(set(groups)) < HOLDOUT_FOLDS or len({row['case_id'] for row in rows}) != len(rows):
        raise ValueError('Splitting requires unique case IDs and at least seven incident groups')
    holdout = StratifiedGroupKFold(HOLDOUT_FOLDS, shuffle=True, random_state=seed)
    folds = [(train, test) for train, test in holdout.split(rows, strata(rows, HOLDOUT_FOLDS), groups)
             if len({groups[index] for index in train}) >= CV_FOLDS and len(test)]
    if not folds:
        raise ValueError('No grouped holdout leaves enough cases for five CV folds')
    train, test = min(folds, key=lambda pair: abs(len(pair[1]) / len(rows) - 0.15))
    training = [rows[index] for index in train]
    training_groups = [row['group_id'] for row in training]
    cv = StratifiedGroupKFold(CV_FOLDS, shuffle=True, random_state=seed)
    assignment = {rows[index]['case_id']: None for index in test}
    for fold, (_, validation) in enumerate(cv.split(training, strata(training, CV_FOLDS), training_groups)):
        for index in validation:
            assignment[training[index]['case_id']] = fold
    manifest = [{'case_id': row['case_id'], 'group_id': row['group_id'], 'cv_fold': assignment[row['case_id']]}
                for row in rows]
    validate_manifest(rows, manifest)
    return manifest


def validate_manifest(rows, manifest):
    """Reject a stale manifest, missing folds or overlapping incident groups.

    args:
        rows: Complete case rows for the current experiment snapshot.
        manifest: Candidate saved assignments, before text eligibility filtering.
    returns:
        None; raises ValueError for inconsistent assignments.
    """
    expected = {(row['case_id'], row['group_id']) for row in rows}
    actual = {(row['case_id'], row['group_id']) for row in manifest}
    if expected != actual or len(actual) != len(manifest) or len(expected) != len(rows):
        raise ValueError('The split manifest does not match the case and incident IDs')
    groups = defaultdict(set)
    for row in manifest:
        groups[row['group_id']].add(row['cv_fold'])
    labels = {row['cv_fold'] for row in manifest}
    if labels != {None, *range(CV_FOLDS)} or any(len(values) != 1 for values in groups.values()):
        raise ValueError('The split manifest overlaps incident groups or lacks a test/CV partition')
