"""Build case predictors from the award judgment and reviewed descriptions."""

import json
import re

from saos_dataset.extraction.features import extract_features
from saos_dataset.extraction.source.text import CURRENCY
from saos_dataset.processing.metadata import add_metadata_features
from saos_dataset.storage.parquet import selected_record


TEXT_FIELDS = ('cause', 'damage', 'limitations')
COURT_FIELDS = ('court_type', 'instance', 'court_locality_size')
CIVIL = re.compile(r'^\s*[IVXL\d]+\s+(?:C|ACa|Ca|C\s*upr)\s+\d+/', re.I)
CRIMINAL = re.compile(r'^\s*[IVXL\d]+\s+(?:K|Ka|AKa|Kp|K\s*w)\s+\d+/', re.I)


def award_metadata(case, row, localities):
    """Read court and recipient features only from the source of the award.

    args:
        case: Resolved case row.
        row: Target-enriched judgment that supplied the nominal award.
        localities: Loaded locality matching context.
    returns:
        Case-level tabular predictors.
    """
    record = selected_record(row)
    award = json.loads(row['target_json'])
    result = {'features': {}, 'evidence': {}, 'confidence': {}, 'field_status': {},
              'instance': {'value': case['award_instance'], 'decision': {'confidence': None}}}
    add_metadata_features(result, record, COURT_FIELDS, localities)
    numbers = [item.get('caseNumber') or '' for item in record.get('courtCases') or []]
    categories = {kind for kind, pattern in [('civil', CIVIL), ('criminal', CRIMINAL)]
                  if any(pattern.search(number) for number in numbers)}
    count = award.get('injured_party_count')
    return {**result['features'], 'proceeding': next(iter(categories)) if len(categories) == 1 else None,
            'injured_party_count': count if type(count) is int and count > 0 else None}


async def reviewed_descriptions(case, judgments, config, server, review, *, extractor=extract_features):
    """Prefer first-instance evidence and fall back only for fields still missing.

    args:
        case: Resolved case with ordered source judgment IDs.
        judgments: Target-enriched rows indexed by judgment ID.
        config: Text extraction configuration.
        server: Existing Basal worker.
        review: Independent reviewer accepting a mapping of candidate fields.
        extractor: Source-level description extractor.
    returns:
        Accepted description values and their evidence indexed by field.
    """
    values, accepted = {}, {}
    for identifier in case['description_judgment_ids']:
        fields = {key: config['fields'][key] for key in TEXT_FIELDS if key not in values}
        if not fields:
            break
        row = judgments[identifier]
        text = selected_record(row)['text']
        award = json.loads(row['target_json'])
        source_config = {**config, 'fields': fields, 'beneficiaries': award.get('beneficiaries', [])}
        result = await extractor(server, text, source_config, identifier)
        candidates = {}
        for field, question in fields.items():
            value = result['features'].get(field)
            quotes = result['evidence'].get(field, [])
            if not isinstance(value, str) or not value.strip() or CURRENCY.search(value) or not quotes:
                continue
            if not all(text[quote['start']:quote['end']] == quote['text'] for quote in quotes):
                raise ValueError(f'Feature evidence does not match source judgment {identifier}')
            if any(CURRENCY.search(quote['text']) for quote in quotes):
                continue
            candidates[field] = {'question': question, 'description': value, 'evidence': [quote['text'] for quote in quotes]}
        for field in review(candidates) if candidates else ():
            values[field] = candidates[field]['description']
            accepted[field] = {'saos_id': identifier, 'quotes': result['evidence'][field]}
    return values, accepted
