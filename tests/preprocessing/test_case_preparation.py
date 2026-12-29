"""Verify fixed-price training targets and group-aware split assignments."""

import math
from decimal import Decimal

import pytest

from saos_dataset.preprocessing.case_splits import split_cases
from saos_dataset.preprocessing.case_targets import prepare_case_targets


def test_prepare_targets_respects_actual_and_forecast_indices():
    """Apply CPI before the natural logarithm, with actual rates overriding forecasts.

    args:
        None.
    returns:
        None.
    """
    cases = [{'case_id': year, 'judgment_year': year, 'target_total_pln': Decimal('1000')}
             for year in (2024, 2025, 2026)]
    results = prepare_case_targets(cases, {2024: 100, 2025: 110}, {2025: 999, 2026: 105})
    amounts = [1100, 1000, 1000 / 1.05]
    assert [row['award_2025_pln'] for row in results] == pytest.approx(amounts)
    assert [row['y'] for row in results] == pytest.approx([math.log1p(value) for value in amounts])
    assert [row['forecast_used'] for row in results] == [False, False, True]
    with pytest.raises(ValueError, match='does not cover 2026'):
        prepare_case_targets(cases, {2024: 100, 2025: 110}, {})


def test_grouped_split_is_reproducible_and_never_separates_incident_cases():
    """Assign entire incidents to the holdout or one specific validation fold.

    args:
        None.
    returns:
        None.
    """
    rows = [{'case_id': key, 'group_id': key // 2, 'award_2025_pln': 3000 + key * 10,
             'court_type': 'DISTRICT', 'judgment_year': 2020} for key in range(140)]
    manifest = split_cases(rows)
    assert manifest == split_cases(reversed(rows))
    assert {row['cv_fold'] for row in manifest} == {None, 0, 1, 2, 3, 4}
    assert all(manifest[index]['cv_fold'] == manifest[index + 1]['cv_fold'] for index in range(0, len(rows), 2))
    assert sum(row['cv_fold'] is None for row in manifest) / len(manifest) == pytest.approx(0.15, abs=0.03)
