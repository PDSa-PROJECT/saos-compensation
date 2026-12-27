"""Case linking across processing stages without guessing uncertain relations."""

import json

import pyarrow.parquet as pq
import pytest

from saos_dataset.linking import case_key, keep_latest_judgments, link_cases
from saos_dataset.storage.parquet import SCHEMA, read_rows, split_judgment, write_rows


def judgment(identifier, court, number, text="WYROK\nZasądza 10 000 zł."):
    """Build a selected record as produced by acquisition.

    args:
        identifier: SAOS ID.
        court: Court name in SAOS metadata.
        number: Case number.
        text: Normalized judgment text.

    returns:
        Selected record.
    """
    return {"id": identifier, "courtCases": [{"caseNumber": number}],
            "division": {"court": {"name": court}}, "text": text}


def appeal(identifier, cited, number="I ACa 5/21"):
    """Build an appellate judgment naming a lower-instance ruling.

    args:
        identifier: SAOS ID.
        cited: Text following "od wyroku".
        number: Appellate case number.

    returns:
        Selected record.
    """
    return judgment(identifier, "Sąd Apelacyjny w Krakowie", number,
                    f"WYROK\nna skutek apelacji\nod wyroku {cited}\noddala apelację\nUZASADNIENIE\nTekst")


FIRST = judgment(10, "Sąd Okręgowy w Krakowie", "I C 1/20")
SECOND = appeal(20, "Sądu Okręgowego w Krakowie z dnia 5 maja 2020 r. sygn. akt I C 1/20")


def as_row(record, **values):
    """Represent a selected record as a Parquet row of any stage.

    args:
        record: Selected record.
        values: Stage results, such as target_json or features_json.

    returns:
        Parquet row fields used by linking.
    """
    return {"saos_id": record["id"], "selected_record_json": json.dumps(record), **values}


def as_raw(record):
    """Represent a selected record as an original SAOS item.

    args:
        record: Selected record.

    returns:
        Item with HTML instead of normalized text.
    """
    html = "".join(f"<p>{line}</p>" for line in record["text"].splitlines())
    return {**{key: value for key, value in record.items() if key != "text"}, "textContent": html}


@pytest.mark.parametrize("shape", [
    lambda record: record,
    as_raw,
    lambda record: {"data": as_raw(record)},
    as_row,
    lambda record: as_row(record, target_json="{}"),
    lambda record: as_row(record, target_json="{}", features_json="{}", eligible=True),
], ids=["selected", "raw", "api", "collected", "targets", "features"])
def test_instances_are_linked_at_every_stage(shape):
    """Give the same result for each stored representation, in input order.

    args:
        shape: Conversion to one processing stage.

    returns:
        None.
    """
    other = judgment(30, "Sąd Okręgowy w Kielcach", "I C 1/20")
    assert link_cases([shape(SECOND), shape(other), shape(FIRST)]) == [
        {"saos_id": 20, "case_id": 10, "appeal": "linked"},
        {"saos_id": 30, "case_id": 30, "appeal": None},
        {"saos_id": 10, "case_id": 10, "appeal": None},
    ]


def test_all_instances_and_absent_rulings_are_joined():
    """Follow repeated numbers and appeals against the same missing ruling.

    args:
        None.

    returns:
        None.
    """
    repeated = {**FIRST, "id": 11}
    cited = "Sądu Rejonowego w Turku z dnia 1 marca 2019 r. sygn. akt II K 7/18"
    result = link_cases([SECOND, FIRST, repeated, appeal(40, cited, "II Ka 1/19"), appeal(41, cited, "II Ka 9/20")])
    assert [row["case_id"] for row in result] == [10, 10, 10, 40, 40]
    assert [row["appeal"] for row in result] == ["linked", None, None, "not_in_data", "not_in_data"]


@pytest.mark.parametrize("cited", [
    "Sądu Okręgowego w Krakowie z dnia 5 maja 2020 r., sygn. akt (...) I. zmienia wyrok I C 1/20",
    "Sądu Okręgowego w K. z dnia 5 maja 2020 r. sygn. akt I C 1/20",
    "Sądu Okręgowego w (...) z dnia 5 maja 2020 r. sygn. akt I C 1/20",
])
def test_anonymized_references_are_not_guessed(cited):
    """Report references whose court or number was removed from the published text.

    args:
        cited: Partly anonymized reference.

    returns:
        None.
    """
    result = link_cases([FIRST, appeal(20, cited)])
    assert [row["case_id"] for row in result] == [10, 20] and result[1]["appeal"] == "unreadable"


def test_reasoning_citations_and_missing_metadata_do_not_link():
    """Ignore rulings cited in reasoning and keep rejected rows as separate cases.

    args:
        None.

    returns:
        None.
    """
    citing = judgment(50, "Sąd Rejonowy w Turku", "I C 3/21",
                      "WYROK\nZasądza 5 zł.\nUZASADNIENIE\nod wyroku Sądu Okręgowego w Krakowie z dnia 5 maja 2020 r. "
                      "sygn. akt I C 1/20")
    result = link_cases([FIRST, citing, {"saos_id": 60, "selected_record_json": None}])
    assert [row["case_id"] for row in result] == [10, 50, 60] and not any(row["appeal"] for row in result)
    with pytest.raises(ValueError, match="unique"):
        link_cases([FIRST, FIRST])
    with pytest.raises(ValueError, match="integer SAOS ID"):
        link_cases([{"cause": "Wypadek"}])


@pytest.mark.parametrize("cited, saved", [
    (("Sądu Okręgowego we Wrocławiu I Wydział Cywilny", "IC 07/2019"), ("Sąd Okręgowy we Wrocławiu", "1 C 7/19")),
    (("Sądu Rejonowego dla Łodzi - Widzewa w Łodzi", "viii c 5/20"), ("Sąd Rejonowy dla Łodzi-Widzewa w Łodzi", "VIII C 5/20 upr")),
    (("Sądu Rejonowego w Piotrkowie Tryb.", "II K 1/20"), ("Sąd Rejonowy w Piotrkowie Trybunalskim", "II K 1/20")),
    (("Sądu Okręgowego - Sądu Pracy i Ubezpieczeń Społecznych w Katowicach", "XI P 2/18"), ("Sąd Okręgowy w Katowicach", "XI P 2/18")),
])
def test_equivalent_spellings_share_a_key(cited, saved):
    """Compare names from running text with court metadata.

    args:
        cited: Court and number as written in a judgment.
        saved: Court and number in SAOS metadata.

    returns:
        None.
    """
    assert case_key(*cited) == case_key(*saved)


@pytest.mark.parametrize("stage", [
    {},
    {"target_json": "{}"},
    {"target_json": "{}", "features_json": "{}", "eligible": True},
], ids=["collected", "targets", "features"])
def test_parquet_output_keeps_only_the_newest_judgment(tmp_path, stage):
    """Reduce a dataset of any stage without changing its layout or source file.

    args:
        tmp_path: Temporary dataset directory.
        stage: Columns filled at one processing stage.

    returns:
        None.
    """
    records = [
        {**SECOND, "judgmentDate": "2021-03-01"},
        {**FIRST, "judgmentDate": "2020-05-05"},
        {**judgment(30, "Sąd Okręgowy w Kielcach", "I C 1/20"), "judgmentDate": "2019-01-01"},
        {**judgment(31, "Sąd Okręgowy w Kielcach", "I C 1/20"), "judgmentDate": "2019-01-01"},
    ]
    rows = [{**dict.fromkeys(SCHEMA.names), **stage, "saos_id": record["id"], "judgment_date": record["judgmentDate"],
             "selected_record_json": json.dumps(record), "judgment_text": record["text"],
             "ruling_text": split_judgment(record["text"])[0], "reasoning_text": split_judgment(record["text"])[1]}
            for record in records]
    rows.append({**dict.fromkeys(SCHEMA.names), "saos_id": 40})
    source, output = tmp_path / "source.parquet", tmp_path / "latest.parquet"
    write_rows(source, rows, metadata={"stage": "example"})
    before = source.read_bytes()
    assert keep_latest_judgments(source, output) == 3
    result = read_rows(output)
    assert [row["saos_id"] for row in result] == [20, 31, 40]
    assert result == [row for row in read_rows(source) if row["saos_id"] in (20, 31, 40)]
    assert pq.read_schema(output).equals(pq.read_schema(source), check_metadata=True)
    assert source.read_bytes() == before
    with pytest.raises(FileExistsError):
        keep_latest_judgments(source, output)
