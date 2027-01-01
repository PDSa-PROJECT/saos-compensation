"""Exercise the v2 target on controlled operative and reasoning fragments."""

import asyncio
import json
from decimal import Decimal
from importlib import import_module

import pytest

from saos_dataset.extraction.targets.compensation import DEFINITION, extract_compensation
from saos_workflows.artifacts import ParquetArtifact


@pytest.mark.parametrize(("ruling", "reasoning", "status", "expected"), [
    ("I. zasądza 25 000 zł tytułem zadośćuczynienia;\nII. zasądza 27 050 zł tytułem odszkodowania;",
     "", "awarded", "25000"),
    ("I. zasądza 27 200 zł tytułem zadośćuczynienia;\nII. zasądza 38 426 zł, w tym 36 200 zł tytułem zadośćuczynienia i 2 226 zł zwrotu kosztów opieki;",
     "", "awarded", "63400"),
    ("I. zasądza od pozwanej tytułem zadośćuczynienia kwotę 400 zł wraz z odsetkami od 200 zł;",
     "", "awarded", "400"),
    ("I. zasądza na rzecz A. B. i C. D. po 100 zł tytułem zadośćuczynienia;", "", "awarded", "200"),
    ("I. zasądza na rzecz A. B. i C. D. 100 zł tytułem zadośćuczynienia;", "", "awarded", "100"),
    ("I. zasądza na rzecz powodów po 100 zł tytułem zadośćuczynienia;", "", "unresolved", None),
    ("I. zasądza 500 zł tytułem zadośćuczynienia i odszkodowania;", "", "unresolved", None),
    ("I. zasądza 500 zł tytułem nawiązki;", "", "no_current_award", None),
    ("I. oddala powództwo o zadośćuczynienie;", "", "dismissed", "0"),
    ("I. oddala powództwo o zapłatę rat kredytu;", "", "no_current_award", None),
    ("o zadośćuczynienie\nI. oddala powództwo w pozostałym zakresie;", "", "unresolved", None),
    ("I. oddala apelację;\nII. zasądza 900 zł tytułem zwrotu kosztów postępowania;",
     "Sąd pierwszej instancji zasądził 500 zł tytułem zadośćuczynienia.", "no_current_award", None),
    ("I. zasądza 500 zł;", "Sąd zasądził 500 zł tytułem zadośćuczynienia.", "awarded", "500"),
    ("I. zasądza 500 zł;", "Sąd pierwszej instancji zasądził 500 zł tytułem zadośćuczynienia.", "unresolved", None),
    ("I. zasądza 500 zł;", "Powód wniósł o zasądzenie 500 zł tytułem zadośćuczynienia.", "unresolved", None),
    ("I. zasądza 500 zł;", "W punkcie I sąd zasądził 125 zł tytułem zadośćuczynienia.", "awarded", "125"),
    ("I. zasądza 500 zł;", "W punkcie II sąd zasądził 125 zł tytułem zadośćuczynienia.", "unresolved", None),
])
def test_current_compensation(ruling, reasoning, status, expected):
    """Verify the target definition and source-backed results.

    args:
        ruling: Operative example.
        reasoning: Optional controlled explanation.
        status: Expected extraction outcome.
        expected: Expected PLN amount, or no established label.
    returns:
        None.
    """
    actual_status, amount, evidence = extract_compensation(ruling, reasoning)
    assert (actual_status, amount) == (status, None if expected is None else Decimal(expected))
    if expected is not None:
        assert evidence and all(fragment in ruling or fragment in reasoning for fragment in evidence)


def test_v2_step_shares_limits_and_writes_its_own_definition(monkeypatch):
    """Verify the separate stage without requiring models or a ZenML server.

    args:
        monkeypatch: Controlled artifact boundaries.
    returns:
        None.
    """
    module = import_module("saos_workflows.pipelines.find_targets")
    rulings = ["I. oddala powództwo o zadośćuczynienie;", "I. orzeka nawiązkę w kwocie 100 zł;",
               "I. zasądza 300 zł tytułem zadośćuczynienia;"]
    rows = [dict(saos_id=index, selection_status="selected", target_json=None, target_total_pln=None,
                 ruling_text=ruling) for index, ruling in enumerate(rulings, 1)]
    monkeypatch.setattr(module, "read_artifact", lambda _: rows)
    published = {}

    def publish(output, **kwargs):
        """Capture the shared artifact writer arguments.

        args:
            output: Extracted and filtered rows.
            kwargs: Stage and artifact parameters.
        returns:
            Controlled output reference.
        """
        published.update(rows=output, **kwargs)
        return ParquetArtifact("output")

    monkeypatch.setattr(module, "write_artifact", publish)
    result = module.find_targets_v2_step.entrypoint(ParquetArtifact("input"), max_rows=2, drop_rejected=True)
    assert result.uri == "output"
    assert [row["target_total_pln"] for row in published["rows"]] == [Decimal(0)]
    assert json.loads(published["rows"][0]["target_json"])["target_definition"] == DEFINITION
    assert published["stage"] == "find_targets_v2"
    assert published["parameters"] == dict(max_rows=2, drop_rejected=True, target_definition=DEFINITION)
    assert all(row["target_total_pln"] is None for row in rows)
    with pytest.raises(ValueError, match="Target already present"):
        asyncio.run(module.find_target_rows_v2(published["rows"]))
