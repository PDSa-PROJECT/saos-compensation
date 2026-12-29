"""Build one labeled training candidate per resolved court case."""

import json
import re
from collections import defaultdict
from datetime import date

from saos_dataset.case_awards import resolve_case_award
from saos_dataset.extraction.targets.ruling_outcomes import APPEAL, classify_ruling
from saos_dataset.incident_groups import group_incidents
from saos_dataset.linking import link_cases
from saos_dataset.storage.parquet import selected_record


APPEAL_NUMBER = re.compile(r'\b(?:a?ca|a?ka|a?ua|a?pa)\s+\d+/', re.I)


def build_case_rows(rows):
    """Resolve awards across linked judgments before dropping nonpositive cases.

    args:
        rows: Complete target-enriched judgment rows, including unresolved awards.
    returns:
        Case rows and a count of the outcomes considered during assembly.
    """
    selected = [row for row in rows if row['selection_status'] == 'selected']
    cases = defaultdict(list)
    for row, link in zip(selected, link_cases(selected), strict=True):
        if row['target_json'] is None:
            raise ValueError(f"Missing target extraction for SAOS ID {row['saos_id']}")
        record = selected_record(row)
        is_appeal = link['appeal'] is not None or bool(APPEAL.search(row['ruling_text'] or '')) or any(
            APPEAL_NUMBER.search(item.get('caseNumber') or '') for item in record.get('courtCases') or []
        )
        cases[link['case_id']].append((row, is_appeal))

    result, texts = [], {}
    counts = {'positive': 0, 'zero': 0, 'unresolved': 0}
    for case_id, judgments in sorted(cases.items()):
        case = resolve_training_case(case_id, judgments)
        if case is None:
            counts['unresolved'] += 1
        elif case['target_total_pln'] == 0:
            counts['zero'] += 1
        else:
            counts['positive'] += 1
            result.append(case)
            reasoning = {row['saos_id']: row['reasoning_text'] for row, _ in judgments}
            texts[case_id] = next((reasoning[item] for item in case['description_judgment_ids'] if reasoning[item]), '')
    groups = group_incidents(texts)
    return [{**case, 'group_id': groups[case['case_id']]} for case in result], counts


def resolve_training_case(case_id, judgments):
    """Find the authoritative award and preserve the preferred description sources.

    args:
        case_id: Linked case identifier.
        judgments: Judgment rows with their appellate indicators.
    returns:
        Case row before incident grouping, or None if the award is uncertain.
    """
    if any(not row['judgment_date'] for row, _ in judgments):
        return None
    dates = [row['judgment_date'] for row, _ in judgments]
    if len(set(dates)) != len(dates):
        return None
    ordered = sorted(judgments, key=lambda item: item[0]['judgment_date'])
    rulings = [
        classify_ruling(
            row['saos_id'], row['ruling_text'],
            row['target_total_pln'] if json.loads(row['target_json']).get('confirmed') else None,
            is_appeal=is_appeal,
        )
        for row, is_appeal in ordered
    ]
    award = resolve_case_award(rulings)
    if award is None:
        return None
    award_row, appellate = next(item for item in ordered if item[0]['saos_id'] == award.saos_id)
    description_ids = [row['saos_id'] for row, appeal in reversed(ordered) if not appeal]
    description_ids += [row['saos_id'] for row, appeal in reversed(ordered) if appeal]
    return {
        'case_id': case_id,
        'target_total_pln': award.amount,
        'award_judgment_id': award.saos_id,
        'judgment_date': award_row['judgment_date'],
        'judgment_year': date.fromisoformat(award_row['judgment_date']).year,
        'award_instance': 'druga' if appellate else 'pierwsza',
        'description_judgment_ids': description_ids,
    }
