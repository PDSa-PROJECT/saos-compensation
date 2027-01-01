"""Read non-pecuniary compensation from the current Polish judgment."""

import re
from decimal import Decimal

from saos_dataset.extraction.source.text import MONEY, amount_in_pln, sentence_fragments
from saos_dataset.extraction.targets.target_extraction import count_people, recipient_group
from saos_dataset.storage.parquet import split_judgment


DEFINITION = "non_pecuniary_compensation_per_judgment_v2"
TITLE = r"zadośćuczynieni\w*"
OTHER = r"odszkodowani\w*|nawiązk\w*|naprawieni\w*\s+(?:wyrządzonej\s+)?szkod\w*|rent[ęayą]\b|(?:zwrot\w*\s+)?koszt\w*|utracon\w*\s+(?:doch[oó]d\w*|zarobk\w*)|odset\w*"
ACTION = r"zasądza|zasadza|przyznaje|orzeka|nakazuje|zobowiązuje|nakłada|podwyższa|obniża"
POINT = r"(?:(?:\d{1,2}|[IVXL]+)[.)]|[IVXL]+(?=\s+(?:zasądza|oddala|nakazuje|zobowiązuje|orzeka|w pozostał)))"
START = rf"(?:{POINT}\s*)?(?:[a-z]\)\s*)?"
BLOCK = re.compile(rf"(?im)^[ \t]*(?:[„\"–-][ \t]*)?(?=(?:{POINT}(?=\s|[a-ząćęłńóśźż])|[a-z]\)\s+(?!\d)|w (?:pkt\.?|punkcie)\b|(?:{ACTION}|oddala|zmienia|uchyla|utrzymuje|umarza)\b))")
OPERATIVE = re.compile(rf"^{START}(?:(?:w (?:pkt\.?|punkcie)\b|(?:nadto )?dodatkowo\b|w miejsce\b|w zakresie\b|na (?:podstawie|mocy)\b|zmienia zaskarżony wyrok\b).{{0,380}}?)?(?P<action>{ACTION})\b", re.I)
EXCLUDE = re.compile(r"koszt\w*\s+(?:(?:nieuiszczon\w*|dalsz\w*)\s+)?(?:proces|postępowan|zastępstw|sądow)|(?:zwrotu|tytułem)\s+wydatk\w*.{0,70}pełnomocnik|nieopłacon\w*.{0,45}pomoc\w*\s+prawn|(?:tytułem|części|zwrotu)\s+(?:opłat\w*|wynagrodzeni\w*)|\b(?:ściągnąć|pobrać|pobranie)\b|zwrócić.{0,200}opłat\w*|(?:od|na rzecz) Skarbu Państwa.{0,40}(?:adw\.|r\.pr\.|kancelari\w*|Sądu)|\bgrzywn\w*|na\s+(?:wskazany\s+)?cel\s+społeczn", re.I)
DISMISSAL = re.compile(rf"^{START}(?:oddala\s+(?:(?:powództw|żądani|roszczeni)\w*)|powództwo\s+oddala)\b", re.I)
APPEAL = re.compile(r"\b(?:na skutek apelacji|od wyroku|oddala (?:obie\s+)?apelac\w*|zmienia zaskarżony wyrok|utrzymuje w mocy zaskarżony wyrok)\b", re.I)
CLAIM = re.compile(rf"\bo\s+(?:zapłatę\s+)?(?:(?:odszkodowani\w*)\s+i\s+)?{TITLE}\b|\bw przedmiocie\s+{TITLE}\b", re.I)
DENIED_CLAIM = re.compile(rf"\b(?:oddal\w*|nie\s+(?:było|ma)\s+podstaw).{{0,80}}(?:roszczeni\w*|żądani\w*|powództw\w*|przyznania).{{0,70}}{TITLE}\b|\b(?:roszczeni\w*|żądani\w*).{{0,70}}{TITLE}\b.{{0,60}}\b(?:podlegało oddaleniu|zostało oddalone)\b", re.I)
HISTORICAL = re.compile(r"\b(?:ugod\w*|ubezpieczyciel przyznał|sąd (?:I|pierwszej) instancji|sąd (?:rejonowy|okręgowy).{0,120}zaskarżon\w* wyrok|wyrokiem z dnia|w toku postępowania karnego|wniósł|wniosła|domagał\w*|żądał\w*|w orzecznictwie|zdaniem (?:powoda|powódki|pozwanego|pozwanej))\b", re.I)
COURT = re.compile(r"\b(?:sąd\b[^;]{0,120}\b(?:zasądził|przyznał|uznał|uwzględnił)|(?:zasądzon\w*|przyznan\w*)\s+przez\s+sąd|zasądzeniu (?:w niniejszym postępowaniu )?podlega\w*|należało zasądzić|(?:w|do)\s+(?:pkt\.?|punkcie)\s+\w+.{0,140}zasądz\w*|roszczeni\w*.{0,70}wykazan\w*|na zasądzon\w*.{0,65}złożyło się)\b", re.I)
COURT_ONLY = re.compile(r"\b(?:sąd\b[^;]{0,120}\b(?:zasądził|przyznał)|(?:zasądzon\w*|przyznan\w*)\s+przez\s+sąd|należało zasądzić|(?:w|do)\s+(?:pkt\.?|punkcie)\s+\w+.{0,140}zasądz\w*)\b", re.I)
OTHER_POINT = re.compile(r"\b(?:w|do)\s+(?:pkt\.?|punkcie)\s+([IVXL]+|\d+)\b", re.I)
INTEREST = re.compile(r"\b(?:wraz\s+)?(?:z\s+)?(?:ustawow\w+\s+)?odsetkami\b", re.I)
REQUESTED_CLAIM = re.compile(rf"\b(?:wniósł|wniosła|wnosząc|wnieśli|domagał\w*|żądał\w*)\b.{{0,900}}?\b{TITLE}\b", re.I)
POINT_AMOUNT = re.compile(r"\b(?:w|do)\s+(?:pkt\.?|punkcie)\s+\w+|\b(?:na zasądzon\w*|zasądzeniu podlega łączna)\b", re.I)


def amount_role(before, after):
    """Associate a local legal title with one amount, not the whole block.

    args:
        before: Text from the preceding amount boundary to this amount.
        after: Text from this amount to the next amount boundary.
    returns:
        The explicit role, mixed for an undivided title, or None.
    """
    after = re.sub(r"^\s*\([^()]{1,200}\)\s*", " ", after)
    after = re.split(rf"\bw tym\b|{INTEREST.pattern}|\b(?:oraz|i)\s+kwot\w*", after, maxsplit=1, flags=re.I)[0]
    before = re.split(r";\s*|\bw tym\b", before, flags=re.I)[-1]
    for window in (after[:145], before[-300:]):
        if re.search(TITLE, window, re.I):
            return "mixed" if re.search(OTHER, window, re.I) else "compensation"
        if re.search(OTHER, window, re.I):
            return "other"
    return None


def ruling_awards(ruling):
    """Read separate operative amounts and keep their original blocks as evidence.

    args:
        ruling: Current operative section, including the heading.
    returns:
        Compact preamble, award blocks, and complete-dismissal blocks.
    """
    starts = [match.start() for match in BLOCK.finditer(ruling)]
    header = " ".join(ruling[:starts[0]].split()) if starts else " ".join(ruling.split())
    awards, dismissals = [], []
    for start, end in zip(starts, starts[1:] + [len(ruling)]):
        quote = ruling[start:end].strip()
        text = " ".join(quote.lstrip('„"–- \t').split())
        if DISMISSAL.match(text) and not re.search(r"\b(?:w pozostał\w*|w części|co do)\b", text, re.I):
            dismissals.append(quote)
        command = OPERATIVE.match(text)
        if not command:
            continue
        text = text[command.start("action"):]
        if EXCLUDE.search(text):
            continue
        mentions = list(MONEY.finditer(text))
        if not mentions:
            if re.search(TITLE, text, re.I):
                awards.append((quote, [], True))
            continue
        boundary = re.search(r"\b(?:podwyższa|obniża)\b.*?\bdo\s+(?:kwoty\s+)?", text, re.I)
        amounts = []
        interest_bases = False
        for i, match in enumerate(mentions):
            left = text[mentions[i - 1].end() if i else 0:match.start()]
            right = text[match.end():mentions[i + 1].start() if i + 1 < len(mentions) else len(text)]
            if boundary and match.start() < boundary.end():
                continue
            if re.search(r"\b(?:oraz|i)\s+kwot\w*\s*$|\bw tym\b", left, re.I):
                interest_bases = False
            elif re.search(r"\b(?:od kwot\w*\s*[:\-]?|od)\s*$", left, re.I) or (
                i and INTEREST.search(left) and re.search(r"\bod dnia\b", right, re.I)
            ):
                interest_bases = True
            role = amount_role(left, right)
            if interest_bases:
                role = "basis"
            # A total preceding a breakdown must never be counted as a component.
            if re.search(r"\bw tym\b", right, re.I) and role != "basis":
                role = "total"
            try:
                amount = Decimal(amount_in_pln(match))
            except ValueError:
                amounts.append((None, "mixed"))
                continue
            if re.search(r"\bpo\s*$", left, re.I):
                count = count_people(recipient_group(text[:match.end()])) or count_people(recipient_group(text))
                amount = amount * count if count else None
            amounts.append((amount, role))
        awards.append((quote, amounts, any(role == "mixed" for _, role in amounts)))
    return header, awards, dismissals


def reasoning_amounts(reasoning):
    """Find explicitly court-attributed compensation amounts for corroboration only.

    args:
        reasoning: Reasoning of the current judgment, not its operative section.
    returns:
        Maps of candidate compensation and other amounts to source sentences.
    """
    candidates, other = {}, {}
    for line in reasoning.splitlines():
        for sentence in sentence_fragments({"text": line, "start": 0, "end": len(line)}):
            quote = sentence["text"]
            if not COURT.search(quote) or HISTORICAL.search(quote):
                continue
            matches = list(MONEY.finditer(quote))
            for i, match in enumerate(matches):
                before = quote[matches[i - 1].end() if i else 0:match.start()]
                after = quote[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(quote)]
                if re.search(r"\b(?:wcześniej wypłacono|wypłacon\w*|wypłacił\w*|nie zasądz\w*|nie przyzn\w*)\b", before[-75:], re.I):
                    continue
                try:
                    amount = Decimal(amount_in_pln(match))
                except ValueError:
                    continue
                role = amount_role(before, after)
                if role == "compensation":
                    candidates[amount] = quote
                elif role == "other" and COURT_ONLY.search(quote):
                    other[amount] = quote
    return candidates, other


def extract_compensation(ruling, reasoning, *, judgment_text=None):
    """Get current compensation, never a request, cost, or unchanged earlier award.

    args:
        ruling: Heading-inclusive operative section.
        reasoning: Heading-inclusive explanation, if available.
        judgment_text: Normalized full text used only to recover missing sections.
    returns:
        A status, a Decimal amount or None, and supporting source fragments.
    """
    if judgment_text and (not ruling or not reasoning):
        heading = re.search(r"(?im)^[ \t]*U[ \t]*Z[ \t]*A[ \t]*S[ \t]*A[ \t]*D[ \t]*N[ \t]*I[ \t]*E[ \t]*N[ \t]*I[ \t]*E\b", judgment_text)
        found_ruling, found_reasoning = split_judgment(judgment_text)
        if found_ruling and not found_reasoning and heading and heading.start() > judgment_text.index(found_ruling):
            found_ruling, found_reasoning = found_ruling[:heading.start() - judgment_text.index(found_ruling)], judgment_text[heading.end():]
        # Older splitters can retain a spaced reasoning heading in the ruling.
        if found_reasoning:
            ruling, reasoning = found_ruling, reasoning or found_reasoning
        else:
            ruling = ruling or found_ruling
    if not ruling:
        return "unresolved", None, []
    reasoning = reasoning or ""
    header, awards, dismissals = ruling_awards(ruling)
    appeal = bool(APPEAL.search(ruling))
    claim = bool(CLAIM.search(header))
    pure_claim = claim and not re.search(OTHER, header, re.I)
    awarded, fragments, ambiguous = [], [], False
    corroboration = None
    for quote, amounts, unresolved in awards:
        direct = [amount for amount, role in amounts if role == "compensation"]
        untyped = [amount for amount, role in amounts if role is None]
        if unresolved or (direct and None in direct):
            ambiguous = True
        elif direct:
            awarded.extend(direct)
            fragments.append(quote)
        if untyped and not unresolved:
            if pure_claim and len(untyped) == 1 and not direct and untyped[0] is not None:
                awarded.extend(untyped)
                fragments.append(quote)
                continue
            if corroboration is None:
                corroboration = reasoning_amounts(reasoning)
            inclusive, other = corroboration
            linked = [a for a, role in amounts if role in (None, "basis") and a in inclusive and a not in other]
            if len(untyped) == 1 and not direct and len(set(linked)) == 1:
                amount = linked[0]
                awarded.append(amount)
                fragments.extend((quote, inclusive[amount]))
            elif len(untyped) == 1 and untyped[0] in other and untyped[0] not in inclusive:
                continue
            elif len(untyped) == 1 and len(awards) == 1 and untyped[0] is not None:
                reference = re.match(START, quote.lstrip('„"–- \t'), re.I)[0].strip().rstrip('.)').upper()
                parts = [(a, source) for a, source in inclusive.items() if a < untyped[0]
                         and POINT_AMOUNT.search(source) and (
                             re.search(r"na zasądzon\w*|zasądzeniu podlega łączna", source, re.I) or
                             any(point.upper() == reference for point in OTHER_POINT.findall(source)))]
                if len(parts) == 1:
                    awarded.append(parts[0][0])
                    fragments.extend((quote, parts[0][1]))
                else:
                    ambiguous = True
            else:
                ambiguous = True
    if awarded and not ambiguous:
        return "awarded", sum(awarded), fragments
    if not awarded and not appeal and not any(unresolved for _, _, unresolved in awards):
        requested = next((sentence["text"] for sentence in sentence_fragments(
            {"text": reasoning[:3500], "start": 0, "end": min(len(reasoning), 3500)},
        ) if REQUESTED_CLAIM.search(sentence["text"]) and not sentence["text"].lstrip().lower().startswith("pozwany")), None)
        explicit = next((p for p in dismissals if re.search(TITLE, p, re.I)), None)
        if explicit or (dismissals and (claim or requested)):
            return "dismissed", Decimal(0), [explicit or dismissals[0], *([requested] if requested else [])]
        if re.search(r"\b(?:oddala|oddalono)\b", ruling, re.I):
            for sentence in sentence_fragments({"text": reasoning, "start": 0, "end": len(reasoning)}):
                line = sentence["text"]
                if DENIED_CLAIM.search(line) and not HISTORICAL.search(line) and not re.search(r"w pozostał|w części|ponad kwot", line, re.I):
                    return "dismissed", Decimal(0), [line]
    return "unresolved" if ambiguous or claim else "no_current_award", None, []
