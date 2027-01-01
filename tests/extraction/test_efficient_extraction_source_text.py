"""Ruling-first targets and source-aligned factual selection."""

import pytest

from saos_dataset.extraction.source import passages
from saos_dataset.extraction.source.text import MONEY, amount_in_pln


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("65.600,00 (sześćdziesiąt pięć tysięcy sześćset) zł", "65600.00"),
        ("323,29 (trzysta dwadzieścia trzy 29/100) złotych", "323.29"),
    ],
)
def test_parenthesized_written_amount_keeps_numeric_value(text, amount):
    """
    Read numeric values separated from the currency by their written equivalent.

    args:
        text: Monetary source mention.
        amount: Expected decimal PLN value.

    returns:
        None.
    """
    assert amount_in_pln(MONEY.fullmatch(text)) == amount


@pytest.mark.parametrize(
    "heading",
    ["Sąd Okręgowy ustalił, co następuje:", "Sąd ustalił i zważył co następuje:"],
)
def test_factual_heading_preserves_offsets_and_excludes_party_requests(heading):
    """
    Select court findings with exact offsets rather than the preceding request.

    args:
        heading: Supported factual heading.

    returns:
        None.
    """
    text = f"WYROK\nUZASADNIENIE\nPowód żąda 500 zł.\n{heading}\nPowód złamał nogę.\nSąd zważył:\nKwota jest odpowiednia."
    selected = passages.feature_input(text, {})
    assert selected["text"].strip() == "Powód złamał nogę."
    assert text[selected["start"] : selected["end"]] == selected["text"]


@pytest.mark.parametrize(
    "heading",
    [
        "Sąd Okręgowy zważył, co następuje:",
        "S ąd zważył, co następuje:",
        "Sad zważył, co następuje:",
        "Są d zwa żył, co następuje:",
        "Sąd Apelacyjny, zważył co następuje:",
        "Sąd Apelacyjny w L. zważył, co następuje:",
        "Sąd Okręgowy – Sąd Ochrony Konkurencji i Konsumentów zważył, co następuje:",
        "Na podstawie tak ustalonego stanu faktycznego Sąd zważył, co następuje.",
        "Mając to na uwadze Sąd Okręgowy zważył, że powództwo jest zasadne.",
        "Sąd Rejonowy zważył, iż powództwo jest zasadne w części.",
        "Rozważania prawne",
        "3. Ocena dowodów.",
        "Powództwo zasługiwało na uwzględnienie w części.",
    ],
)
@pytest.mark.parametrize(
    "findings",
    [
        "Sąd ustalił, co następuje:",
        "S ąd ustalił następujący stan faktyczny:",
        "Sąd Rejonowy ustalił, następujący stan faktyczny.",
        "Na podstawie dowodów Sąd Okręgowy ustalił następujący stan faktyczny sprawy:",
        "Sąd ustalił i zważył, co następuje:",
        "2. Ustalenia faktyczne",
    ],
)
def test_window_keeps_findings_and_stops_before_considerations(findings, heading):
    """
    Recognize published heading variants on both sides of the findings.

    args:
        findings: Heading that opens the court's findings.
        heading: First line of the legal considerations.

    returns:
        None.
    """
    text = (
        f"WYROK\nZasądza 500 zł.\nUZASADNIENIE\nPowód żąda 900 zł.\n{findings}\n"
        f"Powód złamał nogę.\nSąd nie rozważył tego wcześniej.\n{heading}\nKwota jest odpowiednia."
    )
    selected = passages.feature_input(text, {})
    assert selected["status"] == "court factual findings"
    assert selected["text"].strip() == "Powód złamał nogę.\nSąd nie rozważył tego wcześniej."
    assert text[selected["start"] : selected["end"]] == selected["text"]


def test_criminal_form_exposes_only_proven_facts():
    """
    Keep the proven facts of a criminal-case form without its later sections.

    args:
        None.

    returns:
        None.
    """
    text = (
        "WYROK\nUZASADNIENIE\nFormularz UK 1\n1. USTALENIE FAKTÓW\n1.1. Fakty uznane za udowodnione\n"
        "Pokrzywdzony złamał nogę.\n1.2. Fakty uznane za nieudowodnione\nInny fakt.\n"
        "2. OCENA DOWODÓW\nZeznania są wiarygodne.\n3. PODSTAWA PRAWNA WYROKU\nArt. 157 k.k."
    )
    assert passages.feature_input(text, {})["text"].strip() == "Pokrzywdzony złamał nogę."


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("WYROK\nZasądza 500 zł za złamanie nogi.", "withheld; no reasoning section"),
        ("WYROK\nUZASADNIENIE\nSąd ustalił i zważył, co następuje:\nPowód złamał nogę, więc kwota jest odpowiednia.",
         "withheld; no boundary before legal considerations"),
    ],
)
def test_inseparable_text_is_withheld_with_a_reason(text, status):
    """
    Return no source text when findings cannot be told apart from the decision.

    args:
        text: Judgment without a usable boundary.
        status: Expected recorded reason.

    returns:
        None.
    """
    selected = passages.feature_input(text, {})
    assert (selected["text"], selected["status"]) == ("", status)
