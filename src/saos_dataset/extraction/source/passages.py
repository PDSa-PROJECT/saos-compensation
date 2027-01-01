"""Source selection, sentence batching and offset mappings."""

import re

from . import text as api
from .text import sentence_fragments


def fragments(text, limit):
    # Split at paragraphs and spaces while preserving source offsets; the model determines meaning.
    """
    Yield bounded paragraph fragments with original source offsets.

    args:
        text: Normalized Polish source text.
        limit: Maximum batch or fragment size.

    returns:
        Iterator of source fragments.
    """
    for line in re.finditer(r"[^\n]+", text):
        start = line.start()
        while start < line.end():
            end = min(start + limit, line.end())
            if end < line.end():
                boundary = text.rfind(" ", start, end)
                if boundary > start:
                    end = boundary
            yield {"start": start, "end": end, "text": text[start:end]}
            start = end
            while start < line.end() and text[start].isspace():
                start += 1



# Published texts sometimes split or misspell the word: "S ąd", "Są d", "Sad".
COURT = r"\bs ?[ąa] ?d\b"
NUMBERING = r"^(?:[\dIVX]+[.)] ?)*"
FINDINGS = re.compile(
    rf"^{COURT}(?:(?!zważył)[^\n.]){{0,80}}?\bustalił(?: i zważył)?(?:,? co następuje|,? (?:następujący )?stan faktyczny)? ?[:;.]?$"
    rf"|^[^\n]{{0,90}}{COURT}(?:(?!zważył)[^\n.]){{0,80}}?\bustalił(?: i zważył)?,? "
    r"(?:co następuje|następując\w+ (?:stan|fakt)[^\n]{0,60}|że ?:) ?[:;.]?$"
    rf"|{NUMBERING}(?:ustalenia faktyczne|stan faktyczny|fakty uznane za udowodnione) ?[:.]?$",
    re.IGNORECASE | re.MULTILINE,
)
CONSIDERATIONS = re.compile(
    # The whole paragraph is cut, because its opening words already belong to the considerations.
    rf"^[^\n]*{COURT}(?:(?!ustalił)[^\n.]){{0,80}}?\b(?:zwa ?żył\b|rozważył,? co następuj)"
    rf"|^{COURT}[^\n]{{0,80}}?\bzwa ?żył,? co następuj"
    # Judgments and criminal-case forms without "zważył".
    rf"|{NUMBERING}(?:rozważania(?: prawne)?|ocena (?:prawna|dowodów|faktów)|stan prawny|kwalifikacja prawna"
    r"|(?:wyjaśnienie )?podstaw[ay] prawn(?:a|ej) wyroku|dowody będące podstawą ustalenia faktów"
    r"|fakty uznane za nieudowodnione|sąd przeprowadził następujące rozważania prawne) ?[:.]?$"
    r"|^(?:powództwo|apelacja|roszczenie|żądanie) [^\n.]{0,60}?\b(?:zasług(?:uje|iwał)|(?:bez|nie|u)?zasadn|podlega)",
    re.IGNORECASE | re.MULTILINE,
)


def feature_input(text, config):
    """
    Select the court's findings, stopping before its legal considerations.

    args:
        text: Normalized Polish source text.
        config: Effective pipeline or acquisition settings.

    returns:
        Selected source text, offsets and selection status; the text is empty when
        the findings cannot be separated from the ruling or the considerations.
    """
    reasons = api.REASONS.search(text)
    body_start = reasons.end() if reasons else 0
    facts = FINDINGS.search(text, body_start)
    start = facts.end() if facts else body_start
    end = CONSIDERATIONS.search(text, start)
    if not reasons and not facts:
        status = "withheld; no reasoning section"
    elif not end:
        status = "withheld; no boundary before legal considerations"
    elif facts:
        status = "court factual findings"
    else:
        status = "reasoning body; factual heading unavailable"
    stop = start if status.startswith("withheld") else end.start()
    return {
        "text": text[start:stop],
        "start": start,
        "end": stop,
        "status": status,
        "body_start": body_start,
    }



def source_blocks(text, limit):
    """
    Pack adjacent source sentences into bounded blocks with exact offsets.

    args:
        text: Normalized judgment text with paragraph boundaries.
        limit: Positive maximum block length in characters.

    returns:
        Iterator of source blocks; overlong sentences are split at spaces.
    """
    if limit <= 0:
        raise ValueError("Block character limit must be positive")
    start, end = None, None
    for paragraph in fragments(text, max(1, len(text))):
        for sentence in sentence_fragments(paragraph):
            for part in fragments(sentence["text"], limit):
                part_start = sentence["start"] + part["start"]
                part_end = sentence["start"] + part["end"]
                if start is not None and part_end - start > limit:
                    yield {"text": text[start:end], "start": start, "end": end}
                    start = None
                if start is None:
                    start = part_start
                end = part_end
    if start is not None:
        yield {"text": text[start:end], "start": start, "end": end}



def extraction_source(text, passages):
    # Each extraction input line maps to a complete source sentence, preserving negation and subject.
    """
    Assemble extraction input and map its sentences to source locations.

    args:
        text: Normalized Polish source text.
        passages: Accepted factual source fragments.

    returns:
        Assembled text and its source mapping.
    """
    sentences = {}
    for passage in passages:
        for paragraph in fragments(passage["text"], max(1, len(passage["text"]))):
            paragraph["start"] += passage["start"]
            paragraph["end"] += passage["start"]
            for sentence in sentence_fragments(paragraph):
                if text[sentence["start"] : sentence["end"]] != sentence["text"]:
                    raise ValueError("Feature passage does not match its source")
                sentences[(sentence["start"], sentence["end"])] = sentence
    parts, mapping, position = [], [], 0
    for sentence in sorted(sentences.values(), key=lambda row: row["start"]):
        parts.append(sentence["text"])
        mapping.append(
            {
                **sentence,
                "input_start": position,
                "input_end": position + len(sentence["text"]),
            }
        )
        position += len(sentence["text"]) + 1
    return "\n".join(parts), mapping



def extraction_batches(text, passages, limit):
    """
    Yield bounded factual batches with source mappings.

    args:
        text: Normalized Polish source text.
        passages: Accepted factual source fragments.
        limit: Maximum batch or fragment size.

    returns:
        Iterator of extraction text and source mappings.
    """
    _, sentences = extraction_source(text, passages)
    batch, size = [], 0
    for sentence in sentences:
        if batch and size + len(sentence["text"]) + 1 > limit:
            yield extraction_source(text, batch)
            batch, size = [], 0
        batch.append(sentence)
        size += len(sentence["text"]) + 1
    if batch:
        yield extraction_source(text, batch)
