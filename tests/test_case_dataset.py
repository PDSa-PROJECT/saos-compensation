"""Check case assembly and incident grouping without running models."""

import json
from decimal import Decimal

from saos_dataset.case_dataset import build_case_rows
from saos_dataset.incident_groups import group_incidents
from saos_dataset.storage.parquet import split_judgment


def test_positive_filter_runs_after_case_resolution():
    """A final denial must not revive the initial award.

    args:
        None.
    returns:
        None.
    """
    first = judgment(10, '2020-05-05', 'Sąd Okręgowy w Krakowie', 'I C 1/20', 'zasądza 10000 zł', 10000)
    later = judgment(20, '2021-05-05', 'Sąd Apelacyjny w Krakowie', 'I ACa 5/21', (
        'na skutek apelacji od wyroku Sądu Okręgowego w Krakowie z dnia 5 maja 2020 r. sygn. akt I C 1/20\n'
        'I. zmienia zaskarżony wyrok w ten sposób, że oddala powództwo'
    ), 0)
    rows, counts = build_case_rows([later, first])
    assert rows == []
    assert counts == {'positive': 0, 'zero': 1, 'unresolved': 0}


def test_incident_groups_keep_distinct_cases():
    """Group near-identical descriptions only when their explicit dates match.

    args:
        None.
    returns:
        None.
    """
    text = ('Wypadek z dnia 17 marca 2016 roku nastąpił na przejściu dla pieszych obok starej szkoły '
            'podczas porannego przejazdu autobusu miejskiego ulicą Sosnową w centrum miasta.')
    assert group_incidents({10: text, 20: text + ' Padał deszcz.', 30: text.replace('17', '18')}) == {10: 10, 20: 10, 30: 30}


def judgment(identifier, day, court, number, outcome, amount):
    """Build a target-enriched judgment fixture.

    args:
        identifier: SAOS judgment ID.
        day: Judgment date.
        court: SAOS court name.
        number: Case docket number.
        outcome: Operative judgment body.
        amount: Confirmed nominal award.
    returns:
        Judgment row for case assembly.
    """
    text = f'WYROK\n{outcome}\nUZASADNIENIE\nOpis zdarzenia.'
    ruling, reasoning = split_judgment(text)
    return {
        'saos_id': identifier, 'judgment_date': day, 'selection_status': 'selected',
        'judgment_text': text, 'ruling_text': ruling, 'reasoning_text': reasoning,
        'selected_record_json': json.dumps({
            'id': identifier, 'text': text, 'judgmentDate': day,
            'division': {'court': {'name': court}}, 'courtCases': [{'caseNumber': number}],
        }),
        'target_json': json.dumps({'confirmed': amount is not None}),
        'target_total_pln': Decimal(amount) if amount is not None else None,
    }
