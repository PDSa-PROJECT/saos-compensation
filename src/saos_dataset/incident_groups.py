"""Conservative grouping of separate lawsuits from the same incident."""

import re
from collections import defaultdict
from datetime import date
from itertools import combinations


MONTHS = 'stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia'.split()
EVENT_DATE = re.compile(
    rf'\b(?:wypad\w*|zdarzeni\w*|kolizj\w*)\s+(?:(?:z|w)\s+)?(?:dnia?\s+|dniu\s+)?'
    rf'(\d{{1,2}})(?:\s+({"|".join(MONTHS)})\s+|[.\-/](\d{{1,2}})[.\-/])([12]\d{{3}})\b', re.I,
)


def incident_signatures(text):
    """Find explicit incident dates and local word shingles in factual source text.

    args:
        text: Judgment reasoning, without the operative ruling.
    returns:
        Dates mapped to distinctive three-word sequences around the incident.
    """
    signatures = defaultdict(set)
    for match in EVENT_DATE.finditer(text):
        day, name, month, year = match.groups()
        try:
            incident = date(int(year), MONTHS.index(name.lower()) + 1 if name else int(month), int(day))
        except ValueError:
            continue
        passage = text[max(0, match.start() - 180):match.end() + 180].lower()
        if re.search(r'\b(?:zł\w*|pln|kwot\w*|zasądz\w*|zadośćuczynieni\w*)\b', passage):
            continue
        words = re.findall(r'[^\W\d_]{3,}', passage)
        signatures[incident].update(zip(words, words[1:], words[2:]))
    return signatures


def group_incidents(case_texts):
    """Join cases only with the same explicit date and strongly overlapping facts.

    args:
        case_texts: Case IDs mapped to the source reasoning selected for grouping.
    returns:
        Case IDs mapped to incident group IDs, including unlinked singletons.
    """
    by_date = defaultdict(list)
    for case_id, text in case_texts.items():
        for incident, shingles in incident_signatures(text).items():
            by_date[incident].append((case_id, shingles))

    parents = {case_id: case_id for case_id in case_texts}

    def root(case_id):
        """Find the lowest linked case ID.

        args:
            case_id: Case to resolve.
        returns:
            The group's representative ID.
        """
        while parents[case_id] != case_id:
            parents[case_id] = case_id = parents[parents[case_id]]
        return case_id

    for signatures in by_date.values():
        for (left, first), (right, second) in combinations(signatures, 2):
            common = len(first & second)
            if common >= 6 and common / len(first | second) >= 0.45:
                a, b = sorted((root(left), root(right)))
                parents[b] = a
    return {case_id: root(case_id) for case_id in parents}
