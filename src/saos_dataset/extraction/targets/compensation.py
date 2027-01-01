"""Read non-pecuniary compensation from the current Polish judgment."""

import re
from collections import defaultdict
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
EXCLUDE = re.compile(r"koszt\w*\s+(?:(?:nieuiszczon\w*|dalsz\w*)\s+)?(?:proces|postępowan|zastępstw|sądow)|(?:zwrotu|tytułem)\s+wydatk\w*.{0,70}pełnomocnik|nieopłacon\w*.{0,45}pomoc\w*\s+prawn|(?:tytułem|części|zwrotu)\s+(?:opłat\w*|wynagrodzeni\w*)|\b(?:ściągnąć|pobrać|pobranie)\b|zwrócić.{0,200}opłat\w*|(?:od|na rzecz) Skarbu Państwa.{0,40}(?:adw\.|r\.pr\.|kancelari\w*|Sądu)|\b(?:grzywn\w*|stawk\w*\s+dzienn\w*)|na\s+(?:wskazany\s+)?cel\s+społeczn", re.I)
DISMISSAL = re.compile(rf"^{START}(?:oddala\s+(?:(?:powództw|żądani|roszczeni)\w*)|powództwo\s+oddala)\b", re.I)
APPEAL = re.compile(r"\b(?:na skutek apelacji|od wyroku|oddala (?:obie\s+)?apelac\w*|zmienia zaskarżony wyrok|utrzymuje w mocy zaskarżony wyrok)\b", re.I)
CLAIM = re.compile(rf"\bo\s+(?:zapłatę\s+)?(?:(?:odszkodowani\w*)\s+i\s+)?{TITLE}\b|\bw przedmiocie\s+{TITLE}\b", re.I)
DENIED_CLAIM = re.compile(rf"\b(?:oddal\w*|nie\s+(?:było|ma)(?:\s+też)?\s+podstaw).{{0,80}}(?:roszczeni\w*|żądani\w*|powództw\w*|przyznania|do zasądzenia).{{0,70}}{TITLE}\b|\b(?:roszczeni\w*|żądani\w*).{{0,70}}{TITLE}\b.{{0,60}}\b(?:podlegało oddaleniu|zostało oddalone)\b", re.I)
HISTORICAL = re.compile(r"\b(?:ugod\w*|ubezpieczyciel przyznał|sąd (?:I|pierwszej) instancji|sąd (?:rejonowy|okręgowy).{0,120}zaskarżon\w* wyrok|wyrokiem z dnia|w toku postępowania karnego|wniósł|wniosła|domagał\w*|żądał\w*|w orzecznictwie|zdaniem (?:powoda|powódki|pozwanego|pozwanej))\b", re.I)
COURT = re.compile(r"\b(?:sąd\b[^;]{0,120}\b(?:zasądził|przyznał|uznał|uwzględnił)|(?:zasądzon\w*|przyznan\w*)\s+przez\s+sąd|zasądzeniu (?:w niniejszym postępowaniu )?podlega\w*|należało zasądzić|(?:w|do)\s+(?:pkt\.?|punkcie)\s+\w+.{0,140}zasądz\w*|roszczeni\w*.{0,70}wykazan\w*|na zasądzon\w*.{0,65}złożyło się)\b", re.I)
COURT_ONLY = re.compile(r"\b(?:sąd\b[^;]{0,120}\b(?:zasądził|przyznał)|(?:zasądzon\w*|przyznan\w*)\s+przez\s+sąd|należało zasądzić|(?:w|do)\s+(?:pkt\.?|punkcie)\s+\w+.{0,140}zasądz\w*)\b", re.I)
OTHER_POINT = re.compile(r"\b(?:w|do)\s+(?:pkt\.?|punkcie)\s+([IVXL]+|\d+)\b", re.I)
INTEREST = re.compile(r"\b(?:wraz\s+)?(?:z\s+)?(?:ustawow\w+\s+)?odsetkami\b", re.I)
REQUESTED_CLAIM = re.compile(rf"\b(?:wniósł|wniosła|wnosząc|wnieśli|domagał\w*|żądał\w*)\b.{{0,900}}?\b{TITLE}\b", re.I)
POINT_AMOUNT = re.compile(r"\b(?:w|do)\s+(?:pkt\.?|punkcie)\s+\w+|\b(?:na zasądzon\w*|zasądzeniu podlega łączna)\b", re.I)
HEADING_SPACE = r"[\u200b\u00a0\ufeff \t]*"
REASON_HEADING = re.compile(r"^" + HEADING_SPACE + HEADING_SPACE.join("UZASADNIENIE") + r"\b", re.I | re.M)
CURRENT_AWARD = re.compile(r"\b(?:sąd(?:\s+apelacyjny)?\s+zasądził|zasądzono|należało zasądzić|uzasadni\w*\s+zasądzenie|u?zasadn\w*\s+(?:jest|było|będzie)\s+(?:zatem\s+)?zasądzenie|winn\w*\s+być\s+zasądzon\w*|adekwatn\w*\s+zadośćuczynieni\w*\s+będzie|będzie.{0,65}rekompensat\w* za naruszenie.{0,30}dóbr osobistych)\b", re.I)
AWARD_CONTEXT = re.compile(rf"\b{TITLE}\b|\b(?:kwot\w*.{{0,70}}odpowiada\w*.{{0,40}}rozmiarowi doznan\w* krzywd\w*|rekompensat\w* za naruszenie.{{0,30}}dóbr osobistych)\b", re.I)
INITIALS = re.compile(r"\b([A-ZĄĆĘŁŃÓŚŹŻ])\.\s*([A-ZĄĆĘŁŃÓŚŹŻ])\.(?:\s*\((\d+)\))?(?!\w)")
RECIPIENT_ROLE = re.compile(r"\b(?:(?P<male>powód|powoda|powodowi)|(?P<female>powódka|powódki|powódkę|powódce))\b", re.I)
ATTRIBUTION = re.compile(r"\b(?:przytocz\w*|wcześniejsz\w*\s+wyrok\w*|powódka?\s+wnosiła?|powodowie\s+(?:wnosili|domagali)|w\s+ocenie\s+(?:powoda|powódki|pozwanego|pozwanej)|żądano\s+zasądzenia)\b", re.I)
PAST_PAYMENT = re.compile(r"\b(?:dobrowoln\w*\s+wypłat\w*|wypłac\w*|otrzyma\w*|przed procesem|ubezpieczyciel przyznał)\b", re.I)
REQUEST_OPEN = re.compile(r"\b(?:wniósł|wniosła|wnieśli|domagał\w*|żądał\w*)\b", re.I)
ALL_COMPENSATION = re.compile(rf"\bzmiana zaskarżonego wyroku\b.{{0,90}}\b(?:każdemu z powodów|każdej z powódek)\b.{{0,45}}\b{TITLE}\b", re.I)
GROUP_AWARD = re.compile(r"\bna rzecz każdego z (?:powodów|rodzeństwa|wnioskodawców)\b|\bkwot\w* po\b", re.I)
FULL_ALLOWANCE = re.compile(r"\buwzględniając (?:jego|jej|ich) roszczenie w całości\b", re.I)
TITLED_ITEM = re.compile(rf"^\s*{POINT}\s+kwot\w*\s+", re.I)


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


def reasoning_sentences(reasoning):
    """Split reasoning without losing the source coordinates of adjacent sentences.

    args:
        reasoning: Explanation of the ruling.
    returns:
        Source-backed sentence windows in document order.
    """
    sentences = []
    for line in re.finditer(r"[^\n]+", reasoning):
        sentences.extend(sentence_fragments({"text": line[0], "start": line.start(), "end": line.end()}))
    return sentences


def reasoning_links(reasoning, *, sole_claim):
    """Identify the role of current court amounts and keep the linking context.

    args:
        reasoning: Explanation of the ruling.
        sole_claim: Whether the prayer identifies compensation as the only principal claim.
    returns:
        For each amount, court evidence with a role, excerpt, and linking sentence.
    """
    links = defaultdict(list)
    titled_items = defaultdict(dict)
    sentences = reasoning_sentences(reasoning)
    for i, current in enumerate(sentences):
        text = current["text"]
        if TITLED_ITEM.match(text):
            people = set(INITIALS.findall(text))
            mentions = list(MONEY.finditer(text))
            if len(people) == len(mentions) == 1:
                try:
                    key = (Decimal(amount_in_pln(mentions[0])), next(iter(people)))
                except ValueError:
                    continue
                role = amount_role("", text[mentions[0].end():])
                if role:
                    titled_items[key][role] = text
        if HISTORICAL.search(text) or ATTRIBUTION.search(text):
            continue
        if FULL_ALLOWANCE.search(text) and OTHER_POINT.search(text):
            # A recapitulated operative point confirms the court accepted this particular claim.
            lead = next((p for p in reversed(sentences[max(i - 8, 0):i])
                         if re.match(r"Stąd zasądzono\b", p["text"], re.I)), None)
            mentions = list(MONEY.finditer(text))
            people = set(INITIALS.findall(text))
            if lead and len(mentions) == len(people) == 1:
                try:
                    amount = Decimal(amount_in_pln(mentions[0]))
                except ValueError:
                    continue
                titles = titled_items.get((amount, next(iter(people))), {})
                if set(titles) == {"compensation"}:
                    links[amount].append(("compensation", reasoning[lead["start"]:current["end"]], text))
        for action in CURRENT_AWARD.finditer(text):
            prefix = text[:action.start()]
            if re.search(r"\b(?:nie|nigdy)\s+(?:było podstaw, by\s+)?$", prefix, re.I):
                continue
            tail = text[action.end():]
            mention = next(MONEY.finditer(tail), None)
            if not mention:
                # The amount may precede the court's characterization of the payment.
                prior = list(MONEY.finditer(prefix))
                if len(prior) != 1 or not AWARD_CONTEXT.search(action[0]):
                    continue
                mention, tail = prior[0], prefix
            before, after = tail[:mention.start()], tail[mention.end():]
            if PAST_PAYMENT.search(before) or INTEREST.search(before) or re.search(r"\bod kwot\w*\s*$", before, re.I):
                continue
            role = amount_role(before, after)
            title_in_prefix = bool(AWARD_CONTEXT.search(prefix + action[0]))
            evidence = text
            if role is None and title_in_prefix and not PAST_PAYMENT.search(prefix):
                role = "compensation"
            if role is None and AWARD_CONTEXT.search(action[0]):
                role = "compensation"
            if role is None:
                for neighbor in (i - 1, i + 1):
                    if not 0 <= neighbor < len(sentences):
                        continue
                    adjacent = sentences[neighbor]
                    context = adjacent["text"]
                    if (len(context) > 1600 or HISTORICAL.search(context) or ATTRIBUTION.search(context)
                        or not AWARD_CONTEXT.search(context) or re.search(OTHER, context, re.I)):
                        continue
                    evidence = reasoning[min(current["start"], adjacent["start"]):max(current["end"], adjacent["end"])]
                    if len(evidence) <= 2300:
                        role = "compensation"
                        break
                    evidence = text
            if role is None and sole_claim:
                role = "compensation"
            if role not in {"compensation", "other"}:
                continue
            try:
                amount = Decimal(amount_in_pln(mention))
            except ValueError:
                continue
            links[amount].append((role, evidence, text))
    return links


def linked_roles(quote, amounts, links, *, single_award, known_recipients, unique_roles):
    """Return only reasoning evidence compatible with the operative point or recipient.

    args:
        quote: Operative award block.
        amounts: Current operative amounts and their roles.
        links: Court-attributed evidence keyed by amount.
        single_award: Whether the judgment has only one operative award block.
        known_recipients: Recipient identifiers across all operative award blocks.
        unique_roles: Singular recipient roles used by only one operative block.
    returns:
        Maps of corroborated compensation and other amounts to original excerpts.
    """
    reference = operative_point(quote)
    recipients = set(INITIALS.findall(recipient_group(" ".join(quote.split())) or ""))
    role_match = RECIPIENT_ROLE.search(quote)
    recipient_role = role_match.lastgroup if role_match else None
    compensation, other = {}, {}
    for amount, current_role in amounts:
        if current_role not in (None, "basis"):
            continue
        for role, evidence, statement in links.get(amount, ()):
            if not compatible_reasoning(quote, statement, known_recipients):
                continue
            stated_points = {point.upper() for point in OTHER_POINT.findall(statement)}
            mentioned = set(INITIALS.findall(statement)) & known_recipients
            cited = stated_points | {point.upper() for point in OTHER_POINT.findall(evidence)}
            adjacent_recipients = set(INITIALS.findall(evidence)) & known_recipients
            stated_role = RECIPIENT_ROLE.search(statement)
            same_unique_role = (recipient_role in unique_roles and stated_role is not None
                                and stated_role.lastgroup == recipient_role and not mentioned and not cited)
            if (reference and reference in cited or recipients & (mentioned or adjacent_recipients)
                or same_unique_role or single_award and not cited and not (mentioned - recipients)):
                (compensation if role == "compensation" else other)[amount] = evidence
    return compensation, other


def operative_point(quote):
    """Find the point that states the current award, including amendments.

    args:
        quote: Operative award block.
    returns:
        Normalized point identifier, or an empty string.
    """
    amendment = OTHER_POINT.search(quote[:100])
    if amendment:
        return amendment[1].upper()
    return re.match(START, quote.lstrip('„"–- \t'), re.I)[0].strip().rstrip('.)').upper()


def compatible_reasoning(quote, evidence, known_recipients):
    """Reject evidence that expressly names a different operative point or recipient.

    args:
        quote: Operative award block.
        evidence: Reasoning fragment considered as corroboration.
        known_recipients: Recipient identifiers across all operative award blocks.
    returns:
        True when the fragment does not contradict the operative anchor.
    """
    stated_points = {point.upper() for point in OTHER_POINT.findall(evidence)}
    if stated_points and operative_point(quote) not in stated_points:
        return False
    name = recipient_group(" ".join(quote.split())) or ""
    recipients = set(INITIALS.findall(name))
    mentioned = set(INITIALS.findall(evidence)) & known_recipients
    # Explicit initials after a payment direction can identify even an unlisted recipient.
    for group in re.findall(r"\bna rzecz ([^;:]{1,85})", evidence, re.I):
        trimmed = re.split(r"\b(?:kwot\w*|tytułem)\b", group, maxsplit=1, flags=re.I)[0]
        mentioned.update(INITIALS.findall(trimmed))
    return not recipients or not mentioned or bool(recipients & mentioned)


def grouped_appeal_award(ruling, reasoning, awards, links):
    """Check a restated appellate disposition against its express all-recipient summary.

    args:
        ruling: Current operative text.
        reasoning: Explanation of the ruling.
        awards: Parsed current operative award blocks after excluding other payments.
        links: Court-attributed evidence keyed by amount.
    returns:
        A total with original evidence, or None without complete corroboration.
    """
    if not re.search(r"\b(?:nadaje\s+mu\s+treść|poprzez\s+nadanie\s+im\s+treści)\b", ruling, re.I):
        return None
    summary = ALL_COMPENSATION.search(reasoning)
    if not summary or len(awards) < 2:
        return None
    amounts, evidence = [], [summary[0]]
    for quote, mentions, unresolved in awards:
        if unresolved or len(mentions) != 1 or mentions[0][0] is None or mentions[0][1] is not None:
            return None
        amount = mentions[0][0]
        support = [(role, fragment) for role, fragment, statement in links.get(amount, ())
                   if GROUP_AWARD.search(statement) and not OTHER_POINT.search(statement)]
        if {role for role, _ in support} != {"compensation"}:
            return None
        amounts.append(amount)
        evidence.extend((quote, support[0][1]))
    return sum(amounts), list(dict.fromkeys(evidence))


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
        heading = REASON_HEADING.search(judgment_text)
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
    opening = reasoning.splitlines()[:5]
    sole_claim = not appeal and any(
        REQUEST_OPEN.search(line) and re.search(TITLE, line, re.I)
        and not re.search(r"\b(?:odszkodowani\w*|nawiązk\w*|rent[ęayą])\b", line, re.I)
        for line in opening if not re.match(r"\s*pozwany\b", line, re.I)
    )
    known_recipients = set().union(*(set(INITIALS.findall(recipient_group(" ".join(quote.split())) or ""))
                                     for quote, _, _ in awards))
    role_matches = [m.lastgroup for quote, _, _ in awards if (m := RECIPIENT_ROLE.search(quote))]
    unique_roles = {role for role in role_matches if role_matches.count(role) == 1}
    reason_links = None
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
            inclusive, other = (
                {amount: source for amount, source in candidates.items()
                 if compatible_reasoning(quote, source, known_recipients)}
                for candidates in corroboration
            )
            if reason_links is None:
                reason_links = reasoning_links(reasoning, sole_claim=sole_claim and len(awards) == 1)
            supported, excluded = linked_roles(quote, amounts, reason_links, single_award=len(awards) == 1,
                                               known_recipients=known_recipients, unique_roles=unique_roles)
            inclusive = {**inclusive, **supported}
            other = {**{a: source for a, source in other.items() if a not in supported}, **excluded}
            linked = [a for a, role in amounts if role in (None, "basis") and a in inclusive and a not in other]
            if len(untyped) == 1 and not direct and len(set(linked)) == 1:
                amount = linked[0]
                awarded.append(amount)
                fragments.extend((quote, inclusive[amount]))
            elif len(untyped) == 1 and untyped[0] in other and untyped[0] not in inclusive:
                continue
            elif len(untyped) == 1 and len(awards) == 1 and untyped[0] is not None:
                reference = operative_point(quote)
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
    if ambiguous and appeal and reason_links and (group := grouped_appeal_award(ruling, reasoning, awards, reason_links)):
        return "awarded", group[0], group[1]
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
