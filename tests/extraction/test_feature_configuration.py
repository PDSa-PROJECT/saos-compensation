"""Acquisition configuration boundaries and checkpoint compatibility."""

import asyncio

import yaml

from saos_dataset.extraction import features
from saos_dataset.extraction.model import configuration, decisions


def test_configured_question_is_used_for_extraction_and_relevance(
    config_directory,
    monkeypatch,
):
    """Use one YAML question for extraction and the subsequent relevance review.

    args:
        config_directory: Isolated acquisition YAML directory.
        monkeypatch: Scoped model replacement.

    returns:
        None.
    """
    question = "Co zostało uszkodzone?"
    path = config_directory / "features.yaml"
    settings = configuration.read_config(path)
    settings["text_fields"] = {"damage": question}
    path.write_text(yaml.safe_dump(settings, allow_unicode=True))
    config = configuration.load_config(config_directory)
    source = "Złamana noga."
    text = f"Sąd ustalił:\n{source}\nSąd zważył:\nKwota jest odpowiednia."
    seen = []

    async def ask(server, state, questions, config):
        """Check the configured wording and return source-backed feature evidence.

        args:
            server: Unused inference server.
            state: Source text or review context.
            questions: Extraction or review questions.
            config: Effective acquisition configuration.

        returns:
            Controlled extraction or safe relevance review.
        """
        if "opis" in questions:
            assert (
                questions["opis"]["schema"]["properties"]["damage"]["description"]
                == question
            )
            seen.append("extract")
            return {
                "opis": {
                    "data": {"damage": source},
                    "fields": {
                        "damage": {"start": state.index(source), "end": state.index(source) + len(source), "confidence": 0.9}
                    },
                }
            }
        assert questions["fit_damage"]["instructions"].endswith(question)
        seen.append("review")
        return {
            "fit_damage": {"noul": 0.9},
        }

    monkeypatch.setattr(decisions, "ask", ask)
    result = asyncio.run(features.extract_features(None, text, config, 42))
    assert result["features"] == {"damage": source}
    assert seen == ["extract", "review"]
