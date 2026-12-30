"""Exercise conservative operative-ruling classification."""

from decimal import Decimal

import pytest

from saos_dataset.case_awards import RulingOutcome
from saos_dataset.extraction.targets.ruling_outcomes import classify_ruling


@pytest.mark.parametrize(('text', 'amount', 'appeal', 'expected'), [
    ('WYROK\n1. zasądza 5000 zł', 5000, False, RulingOutcome.AWARDED),
    ('WYROK\nI. oddala apelację;', None, True, RulingOutcome.APPEAL_DISMISSED),
    ('WYROK\nI. oddala apelację w pozostałej części;', None, True, RulingOutcome.UNRESOLVED),
    ('WYROK\nI. zmienia zaskarżony wyrok;\nII. oddala apelację w pozostałej części', 6000, True, RulingOutcome.AMENDED),
    ('WYROK\nI. zmienia zaskarżony wyrok;', None, True, RulingOutcome.AMENDED),
    ('WYROK\nI. zmienia wyrok w ten sposób, że oddala powództwo', None, True, RulingOutcome.CLAIM_DISMISSED),
    ('WYROK\nI. oddala powództwo', 0, False, RulingOutcome.CLAIM_DISMISSED),
    ('WYROK\nI. uchyla wyrok i przekazuje sprawę do ponownego rozpoznania', None, True, RulingOutcome.VACATED),
    ('WYROK\npo rozpoznaniu apelacji od wyroku', None, True, RulingOutcome.UNRESOLVED),
])
def test_classify_operative_outcome(text, amount, appeal, expected):
    """Check that distinct operative dispositions do not collapse into one status.

    args:
        text: Operative judgment text.
        amount: Confirmed nominal award, if available.
        appeal: Appellate indicator.
        expected: Expected effect on the modeled claim.
    returns:
        None.
    """
    assert classify_ruling(10, text, None if amount is None else Decimal(amount), is_appeal=appeal).outcome == expected
