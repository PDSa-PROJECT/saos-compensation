"""Resolve nominal case awards from classified rulings."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class RulingOutcome(StrEnum):
    """Effect of a ruling on the modeled claim."""

    AWARDED = "awarded"
    APPEAL_DISMISSED = "appeal_dismissed"
    AMENDED = "amended"
    CLAIM_DISMISSED = "claim_dismissed"
    VACATED = "vacated"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class Ruling:
    """Classified ruling with its confirmed total, if available."""

    saos_id: int
    outcome: RulingOutcome
    amount: Decimal | None = None


@dataclass(frozen=True)
class CaseAward:
    """Nominal PLN amount and the judgment that supplied it."""

    saos_id: int
    amount: Decimal


def resolve_case_award(rulings: Sequence[Ruling]) -> CaseAward | None:
    """Resolve the award without falling back past an uncertain or vacated ruling.

    args:
        rulings: Classified rulings for one claim in chronological order, oldest first.

    returns:
        The final award and its source judgment, or None if unresolved.
    """
    for ruling in reversed(rulings):
        if ruling.outcome == RulingOutcome.APPEAL_DISMISSED:
            continue
        if ruling.outcome == RulingOutcome.CLAIM_DISMISSED:
            return CaseAward(ruling.saos_id, Decimal(0))
        if ruling.outcome not in (RulingOutcome.AWARDED, RulingOutcome.AMENDED):
            return None
        amount = ruling.amount
        if amount is None or not amount.is_finite() or amount < 0:
            return None
        return CaseAward(ruling.saos_id, amount)
    return None
