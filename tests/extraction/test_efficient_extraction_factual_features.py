"""Ruling-first targets and source-aligned factual selection."""

import asyncio

import pytest

from saos_dataset.extraction import features as features_module
from saos_dataset.extraction.model import configuration as config_module
from saos_dataset.extraction.model import decisions


@pytest.mark.parametrize("treatment_in_findings", [False, True])
def test_missing_fields_do_not_trigger_fallback(monkeypatch, treatment_in_findings):
    """
    Extract once from findings and leave missing fields unavailable without another pass.

    args:
        monkeypatch: Scoped model replacement.
        treatment_in_findings: Whether all requested fields occur in the primary section.

    returns:
        None.
    """
    text = "UZASADNIENIE\nŻądano zapłaty.\nSąd ustalił:\nPowód złamał nogę.\nSąd zważył:\nWymagał rehabilitacji."
    if treatment_in_findings:
        text = text.replace(
            "Powód złamał nogę.", "Powód złamał nogę. Wymagał rehabilitacji."
        )
    config = config_module.load_config()
    config["fields"] = {"harm_type": "Obrażenia", "treatment_assistance": "Leczenie"}
    schemas = []

    async def ask(server, state, questions, config):
        """
        Supply only findings and fail if extraction reaches the reasoning section.

        args:
            server: Unused server.
            state: Extraction text or selected sentence.
            questions: Requested model decisions.
            config: Effective configuration.

        returns:
            Source spans or factual, safe and field-relevant review answers.
        """
        if "opis" in questions:
            assert "Sąd zważył" not in state
            fields = questions["opis"]["schema"]["properties"]
            schemas.append(set(fields))
            data, details = {}, {}
            for field in fields:
                value = (
                    "Powód złamał nogę."
                    if field == "harm_type"
                    else "Wymagał rehabilitacji."
                )
                present = value in state
                data[field] = value if present else None
                details[field] = {
                    "start": state.index(value) if present else None,
                    "end": state.index(value) + len(value) if present else None,
                    "confidence": 0.9,
                    "line_probability": 0.9,
                }
            return {"opis": {"data": data, "fields": details}}
        # The review must not see the considerations or repeat the extraction's own judgement.
        assert "zważył" not in "".join(map(str, state.values()))
        assert all(key.startswith("fit_") for key in questions)
        return {key: {"noul": 0.99} for key in questions}

    monkeypatch.setattr(decisions, "ask", ask)
    result = asyncio.run(features_module.extract_features(None, text, config, 1))
    assert schemas == [{"harm_type", "treatment_assistance"}]
    assert result["features"] == {
        "harm_type": "Powód złamał nogę.",
        "treatment_assistance": "Wymagał rehabilitacji."
        if treatment_in_findings
        else "brak informacji",
    }
    for quotes in result["evidence"].values():
        assert all(text[q["start"] : q["end"]] == q["text"] for q in quotes)


@pytest.mark.parametrize(
    ("text", "fit", "reason", "calls"),
    [
        ("Powód złamał nogę.", 0.99, "accepted", 2),
        ("Powód złamał nogę.", 0.3, "field relevance=0.300", 2),
        ("Powód zapłacił 100 zł.", 0.99, "contains currency", 1),
        (None, 0.99, "no description extracted", 1),
    ],
)
def test_feature_logs_report_existing_decision_failures_without_extra_calls(
    monkeypatch,
    capsys,
    text,
    fit,
    reason,
    calls,
):
    """
    Explain missing features using existing extraction and review decisions only.

    args:
        monkeypatch: Scoped model replacement.
        capsys: Captured progress and rejection details.
        text: Extracted sentence or missing value.
        fit: Field relevance probability.
        reason: Expected explanation in console output.
        calls: Expected number of unchanged model decisions.

    returns:
        None.
    """
    findings = text or "Powód złamał nogę."
    source = f"Sąd ustalił:\n{findings}\nSąd zważył:\nKwota jest odpowiednia."
    config = config_module.load_config()
    config["fields"] = {"harm_type": "Injury"}
    events = []

    async def ask(server, state, questions, config):
        """
        Supply controlled extraction and quality decisions.

        args:
            server: Unused inference server.
            state: Source text or review context.
            questions: Existing extraction or quality questions.
            config: Effective extraction configuration.

        returns:
            Controlled source span or review answer.
        """
        events.append(set(questions))
        if "opis" in questions:
            return {
                "opis": {
                    "data": {"harm_type": text},
                    "fields": {
                        "harm_type": {
                            "start": state.index(text) if text else None,
                            "end": state.index(text) + len(text) if text else None,
                            "confidence": 0.9,
                            "line_probability": 0.9,
                        }
                    },
                }
            }
        return {
            "fit_harm_type": {"noul": fit},
        }

    monkeypatch.setattr(decisions, "ask", ask)
    result = asyncio.run(features_module.extract_features(None, source, config, 42))
    assert reason in capsys.readouterr().out
    assert len(events) == calls
    if reason != "accepted":
        assert reason in result["field_status"]["harm_type"]
        assert result["features"]["harm_type"] == "brak informacji"


def test_withheld_judgment_reports_the_reason_without_model_calls(monkeypatch):
    """
    Leave features empty and record why when no findings can be separated.

    args:
        monkeypatch: Scoped model replacement.

    returns:
        None.
    """
    async def ask(*args):
        """
        Fail on any model request.

        args:
            args: Unused request arguments.

        returns:
            None; always raises.
        """
        raise AssertionError("A withheld judgment must not reach the model")

    monkeypatch.setattr(decisions, "ask", ask)
    config = config_module.load_config()
    result = asyncio.run(features_module.extract_features(None, "WYROK\nZasądza świadczenie.", config, 1))
    assert set(result["field_status"].values()) == {"withheld; no reasoning section"}
    assert not any(result["evidence"].values())
