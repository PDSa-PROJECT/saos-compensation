"""Verify which ruling supplies the nominal case award."""

from decimal import Decimal

import pytest

from saos_dataset.case_awards import CaseAward, Ruling, RulingOutcome, resolve_case_award


FIRST = Ruling(10, RulingOutcome.AWARDED, Decimal("10000.25"))
DISMISSED_APPEAL = Ruling(30, RulingOutcome.APPEAL_DISMISSED)
VACATED = Ruling(21, RulingOutcome.VACATED)
LATER_AWARD = Ruling(40, RulingOutcome.AWARDED, Decimal("15000.50"))


@pytest.mark.parametrize(("rulings", "expected"), [
    pytest.param([FIRST], CaseAward(10, Decimal("10000.25")), id="first-instance"),
    pytest.param([FIRST, DISMISSED_APPEAL], CaseAward(10, Decimal("10000.25")), id="dismissed-appeal"),
    pytest.param([DISMISSED_APPEAL], None, id="missing-lower-ruling"),
    pytest.param(
        [FIRST, Ruling(20, RulingOutcome.AMENDED, Decimal("25000.75")), DISMISSED_APPEAL],
        CaseAward(20, Decimal("25000.75")), id="amended-award-followed-by-dismissal",
    ),
    pytest.param([FIRST, Ruling(20, RulingOutcome.AMENDED)], None, id="amendment-without-amount"),
    pytest.param(
        [FIRST, Ruling(20, RulingOutcome.CLAIM_DISMISSED), DISMISSED_APPEAL],
        CaseAward(20, Decimal(0)), id="final-claim-dismissal",
    ),
    pytest.param([FIRST, VACATED, DISMISSED_APPEAL], None, id="no-award-after-vacatur"),
    pytest.param([FIRST, VACATED, LATER_AWARD], CaseAward(40, Decimal("15000.50")), id="award-after-vacatur"),
    pytest.param([FIRST, Ruling(20, RulingOutcome.UNRESOLVED)], None, id="unresolved-appeal"),
    pytest.param([], None, id="no-rulings"),
])
def test_resolve_case_award(rulings, expected):
    """Verify the final amount and its source rather than selecting by date alone.

    args:
        rulings: Classified rulings ordered from earliest to latest.
        expected: Resolved award or None.

    returns:
        None.
    """
    assert resolve_case_award(rulings) == expected
