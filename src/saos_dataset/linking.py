"""Grouping of judgments that belong to the same court case, at any processing stage."""

import json
import re

import pyarrow as pa
import pyarrow.parquet as pq

from saos_dataset.extraction.source.text import extract_text

REASONING = re.compile(r"^[ \t]*U\s?Z\s?A\s?S\s?A\s?D\s?N\s?I\s?E\s?N\s?I\s?E\b", re.I | re.M)
CASE_NUMBER = r"(?:[IVXL]+|\d{1,2})\s*[A-Z][A-Za-z]{0,4}\s*\d+\s*/\s*\d{2,4}"
APPEAL = re.compile(r"\bod\s+wyroku\b", re.I)
APPEALED_RULING = re.compile(
    r"\bod\s+wyroku\s+(?:\w+\s+)?"
    r"(?P<court>S[ąa]du\s+(?:Rejonowego|Okr[ęe]gowego)\b.{0,140}?)[\s,]*\bz\s+(?:dnia\s+)?\d"
    # An anonymized number, "(...)", must not be replaced by the next number in the text.
    r"(?:(?!\(\.\.\.\)|\b(?:zmienia|oddala|uchyla)\b).){0,160}?\b(?P<number>" + CASE_NUMBER + r")",
    re.I,
)
COURT_ABBREVIATIONS = {"wlkp": "wielkopolskim", "tryb": "trybunalskim", "maz": "mazowieckim"}
ROMAN = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))


def link_cases(records):
    """Assign one case ID to every judgment of the same case.

    Judgments are linked by court and case number, and by the lower-instance ruling
    that an appellate judgment names in its header. No link is guessed.

    args:
        records: Judgments from any stage: raw SAOS items or API responses, selected
            records, or Parquet rows. Shapes may be mixed, but IDs must be unique.

    returns:
        One mapping per record, in input order: saos_id, case_id (the lowest saos_id of
        the case) and appeal, which is None without an appealed ruling, "linked" when
        that ruling is in the data, "not_in_data" when it is not, or "unreadable" when
        its court or number cannot be read. Records without metadata form own cases.
    """
    judgments = [judgment_identity(record) for record in records]
    ids = [judgment["saos_id"] for judgment in judgments]
    if len(set(ids)) != len(ids):
        raise ValueError("Case linking requires unique SAOS IDs")
    parents = {}

    def root(node):
        """Find the representative of a linked group.

        args:
            node: SAOS ID or a court and case number pair.

        returns:
            Representative node.
        """
        while parents.setdefault(node, node) != node:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    known = {key for judgment in judgments for key in judgment["keys"]}
    for judgment in judgments:
        # Linking through the pair also joins two appeals against a ruling absent from the data.
        for key in judgment["keys"] + judgment["appealed"]:
            parents[root(key)] = root(judgment["saos_id"])
    lowest = {}
    for identifier in sorted(ids):
        lowest.setdefault(root(identifier), identifier)
    return [{
        "saos_id": judgment["saos_id"],
        "case_id": lowest[root(judgment["saos_id"])],
        "appeal": appeal_status(judgment, known),
    } for judgment in judgments]


def keep_latest_judgments(input_path, output_path):
    """Write a Parquet dataset with only the newest binding judgment of each case.

    A dismissed appeal awards nothing new, so the earlier judgment stays in force. A
    zero target is different: the claim itself was dismissed, so that judgment is kept.

    args:
        input_path: Judgment dataset from target search or any later stage.
        output_path: New Parquet file; an existing file is never replaced.

    returns:
        Number of rows written. Columns, row order and saved metadata are unchanged.
    """
    table = pq.read_table(input_path)
    rows = table.select(["saos_id", "selected_record_json", "target_json"]).to_pylist()
    if rows and not any(row["target_json"] for row in rows):
        raise ValueError("Selecting binding judgments requires a dataset with targets")
    latest = {}
    for index, (row, link) in enumerate(zip(rows, link_cases(rows))):
        date = json.loads(row["selected_record_json"] or "{}").get("judgmentDate") or ""
        # Target search marks appeals without a new principal award as excluded.
        binding = not json.loads(row["target_json"] or "{}").get("excluded", False)
        # ISO dates sort chronologically; the higher SAOS ID decides between equal dates.
        candidate = (binding, date, row["saos_id"], index)
        latest[link["case_id"]] = max(latest.get(link["case_id"], candidate), candidate)
    kept = sorted(candidate[-1] for candidate in latest.values())
    with open(output_path, "xb") as output:
        pq.write_table(table.take(pa.array(kept, pa.int64())), output)
    return len(kept)


def appeal_status(judgment, known):
    """Describe whether an appealed ruling was found.

    args:
        judgment: Identity returned by judgment_identity.
        known: Court and case number pairs present in the data.

    returns:
        None, linked, not_in_data or unreadable.
    """
    if not judgment["appealed"]:
        return "unreadable" if judgment["is_appeal"] else None
    return "linked" if any(key in known for key in judgment["appealed"]) else "not_in_data"


def judgment_identity(record):
    """Read the fields needed for linking from any supported record shape.

    args:
        record: Raw SAOS item or API response, selected record or Parquet row.

    returns:
        Mapping with saos_id, own court and case number pairs, appealed pairs and is_appeal.
    """
    source = record.get("data", record)
    identifier = source.get("saos_id", source.get("id"))
    if type(identifier) is not int:
        raise ValueError("Case linking requires an integer SAOS ID")
    if "selected_record_json" in source:
        # Rows rejected during acquisition keep no metadata.
        source = json.loads(source["selected_record_json"] or "{}")
    court = ((source.get("division") or {}).get("court") or {}).get("name")
    numbers = [case["caseNumber"] for case in source.get("courtCases") or [] if case.get("caseNumber")]
    text = source.get("text") or extract_text(source.get("textContent") or "")
    # Reasoning is skipped, because it can cite rulings from unrelated cases.
    reasoning = REASONING.search(text)
    header = re.sub(r"\s+", " ", text[:reasoning.start()] if reasoning else text[:5000])
    appealed = [case_key(match["court"], match["number"]) for match in APPEALED_RULING.finditer(header)]
    return {
        "saos_id": identifier,
        "keys": [case_key(court, number) for number in numbers] if court else [],
        # An anonymized court, such as "Sąd Okręgowy w W.", could be any of several courts.
        "appealed": [key for key in appealed if len(key[0].split()) > 2 and len(key[0].split()[-1]) > 1],
        "is_appeal": APPEAL.search(header) is not None,
    }


def case_key(court, number):
    """Normalize a court and case number, because courts reuse the same numbers.

    args:
        court: Court name in the nominative or genitive case, optionally with its division.
        number: Case number with a Roman or Arabic division number.

    returns:
        Comparable court and case number pair.
    """
    court = re.split(r"[\s,–-]+(?:[IVXL]+\s+(?:\w+\s+)?)?Wydzia", court, maxsplit=1)[0].casefold()
    court = re.sub(r"\bs[ąa]du\b", "sąd", court)
    court = re.sub(r"\b(rejonow|okr[ęe]gow)ego\b", r"\1y", court).replace("okreg", "okręg")
    court = re.sub(r"[\s,–-]+sąd pracy(?: i ubezpieczeń społecznych)?", "", court)
    number = re.sub(r"\s+", "", number).upper()
    match = re.match(r"(\d*)(.*?)(\d+)/(\d{2,4})", number)
    if match:
        number = f"{roman(int(match[1])) if match[1] else ''}{match[2]}{int(match[3])}/{match[4][-2:]}"
    return " ".join(COURT_ABBREVIATIONS.get(word, word) for word in re.findall(r"\w+", court)), number


def roman(value):
    """Write a court division number in Roman numerals.

    args:
        value: Positive integer.

    returns:
        Roman numeral.
    """
    result = ""
    for size, symbol in ROMAN:
        result += symbol * (value // size)
        value %= size
    return result
