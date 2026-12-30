"""Classify the effect of explicit operative wording on a compensation claim."""

import re

from saos_dataset.case_awards import Ruling, RulingOutcome


OPERATIVE_ACTION = re.compile(
    r"(?:^|\n|[;.]\s+|:\s*)(?:\s*(?:[IVXL]+|\d+)[.)])?\s*"
    r"(?P<action>uchyla|zmienia|oddala|zasądza)\b(?P<clause>[^;\n]*)", re.I,
)
APPEAL = re.compile(r"\b(?:od wyroku|na skutek apelacji|po rozpoznaniu apelacji)\b", re.I)
PARTIAL = re.compile(r"\b(?:w pozostał\w*|w części|co do)\b", re.I)


def classify_ruling(saos_id, text, amount, *, is_appeal=False):
    """Use explicit operative actions, not the generic excluded-target flag.

    args:
        saos_id: Source judgment ID.
        text: Heading-inclusive operative section, without reasoning.
        amount: Confirmed nominal amount or None.
        is_appeal: Whether the judgment identifies an appeal.
    returns:
        Classified ruling with the supported amount, where applicable.
    """
    actions = [(match['action'].lower(), match['clause'].lower())
               for match in OPERATIVE_ACTION.finditer(text or '')]
    appeal = is_appeal or bool(APPEAL.search(text or ''))
    outcomes = set()
    for action, clause in actions:
        if action == 'uchyla':
            outcomes.add(RulingOutcome.VACATED)
        elif action == 'zmienia':
            outcomes.add(RulingOutcome.AMENDED)
            if re.search(r'\boddala\s+powództwo\b', clause) and not PARTIAL.search(clause):
                outcomes.add(RulingOutcome.CLAIM_DISMISSED)
        elif action == 'oddala' and not PARTIAL.search(clause):
            if re.match(r'\s+apelacj[ęe]\b', clause):
                outcomes.add(RulingOutcome.APPEAL_DISMISSED)
            elif re.match(r'\s+powództwo\b', clause):
                outcomes.add(RulingOutcome.CLAIM_DISMISSED)
    if RulingOutcome.VACATED in outcomes:
        return Ruling(saos_id, RulingOutcome.VACATED)
    if RulingOutcome.CLAIM_DISMISSED in outcomes:
        status = RulingOutcome.CLAIM_DISMISSED if amount in (None, 0) else RulingOutcome.UNRESOLVED
        return Ruling(saos_id, status)
    if RulingOutcome.AMENDED in outcomes:
        return Ruling(saos_id, RulingOutcome.AMENDED, amount)
    if RulingOutcome.APPEAL_DISMISSED in outcomes and amount in (None, 0):
        return Ruling(saos_id, RulingOutcome.APPEAL_DISMISSED)
    if not appeal and amount is not None and (amount != 0 or bool(text)):
        return Ruling(saos_id, RulingOutcome.AWARDED, amount)
    return Ruling(saos_id, RulingOutcome.UNRESOLVED)
