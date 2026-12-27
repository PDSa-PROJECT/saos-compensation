"""Collect full judgment text and selected metadata into the local row layout."""

import json
from datetime import date
from tempfile import TemporaryFile
from typing import Annotated

from pydantic import ConfigDict, Field, StrictBool, validate_call
from requests import RequestException
from zenml import get_step_context, pipeline, step

from saos_dataset.acquisition.settings import search_query
from saos_dataset.clients import api
from saos_dataset.processing.source import read_divisions, select_judgment
from saos_dataset.settings import FiniteNumber, NonblankString
from saos_dataset.storage.parquet import split_judgment

from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer, write_artifact
from saos_workflows.cancellation import check_stop
from saos_workflows.pipelines.collection_journal import CollectionJournal
from saos_workflows.settings import RowSelectionSettings
from saos_workflows.progress import log_progress


@validate_call(config=ConfigDict(strict=True, arbitrary_types_allowed=True))
def collect_case_rows(
    start_date: NonblankString,
    end_date: NonblankString,
    phrases: Annotated[list[NonblankString], Field(min_length=1)],
    selected_phrases: Annotated[list[NonblankString], Field(min_length=1)] | None = None,
    max_records: Annotated[int, Field(ge=0)] = 0,
    timeout: Annotated[FiniteNumber, Field(gt=0)] = 30.0,
    session: object | None = None,
    *,
    journal: CollectionJournal,
):
    """Validate collection inputs and return source-backed judgment rows.

    args:
        start_date: Inclusive judgment date in ISO format.
        end_date: Inclusive judgment date in ISO format.
        phrases: Configured SAOS search phrases in retrieval order.
        selected_phrases: Subset to search, or None to search all phrases.
        max_records: Maximum unique details to fetch; zero means unlimited.
        timeout: Positive per-request HTTP timeout in seconds.
        session: Optional caller-owned session for offline verification.
        journal: Durable collection checkpoints in the selected store.

    returns:
        Iterator of judgment rows already saved to the selected store.
    """
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    if start > end:
        raise ValueError("start_date must not be after end_date")
    if selected_phrases is None:
        selected_phrases = phrases
    if (
        len(set(phrases)) != len(phrases)
        or len(set(selected_phrases)) != len(selected_phrases)
        or not set(selected_phrases) <= set(phrases)
    ):
        raise ValueError("selected_phrases must be a nonempty subset of phrases")
    if session is None:
        with api.open_session() as shared_session:
            yield from collect_rows(start, end, selected_phrases, max_records, timeout, shared_session, journal)
    else:
        yield from collect_rows(start, end, selected_phrases, max_records, timeout, session, journal)


def collect_rows(start, end, phrases, max_records, timeout, session, journal):
    """Replay saved pages, committing each newly processed judgment before advancing.

    args:
        start: First included judgment date.
        end: Last included judgment date.
        phrases: Search phrases in retrieval order.
        max_records: Maximum unique details, or zero for unlimited.
        timeout: Per-request HTTP timeout.
        session: Shared HTTP session.
        journal: Durable collection checkpoints.

    returns:
        Iterator of saved rows in original search order, excluding failed fetches.
    """
    court_pages = []
    page = 0
    while True:
        check_stop()
        key = f"courts/{page}"
        payload = journal.read(key) if journal.resuming else None
        if payload is None:
            log_progress("collect_cases", f"Fetching court metadata page {page + 1}")
            payload = api.search_courts(page, session=session, timeout=timeout)
            # Validate before checkpointing so a malformed page can be retried.
            read_divisions([*court_pages, payload])
            journal.write(key, payload)
        court_pages.append(payload)
        if not api.has_next_page(payload):
            break
        page += 1
    divisions = read_divisions(court_pages)

    seen = set()
    for phrase_index, phrase in enumerate(phrases):
        page = 0
        while True:
            check_stop()
            key = f"search/{phrase_index}/{page}"
            result = journal.read(key) if journal.resuming else None
            if result is None:
                log_progress("collect_cases", f"Searching {phrase!r}: page {page + 1}")
                params = search_query(phrase, start, end, page)
                fetched = api.search_judgments_page(params, session=session, timeout=timeout)
                result = {"ids": [item["id"] for item in fetched["items"]], "next": api.has_next_page(fetched)}
                journal.write(key, result)
            for identifier in result["ids"]:
                check_stop()
                if identifier in seen:
                    continue
                seen.add(identifier)
                row = journal.read(f"rows/{identifier}") if journal.resuming else None
                if row is None:
                    log_progress("collect_cases", f"Fetching judgment {identifier} ({len(seen)}/{max_records or 'all'})")
                    try:
                        detail = api.fetch_judgment(identifier, session=session, timeout=timeout, allow_empty_text=True)
                    except (RequestException, ValueError) as error:
                        journal.record_failure(identifier, error)
                    else:
                        row = collection_row(detail["data"], divisions, start, end)
                        journal.write(f"rows/{identifier}", row)
                        log_progress("collect_cases", f"Saved judgment {identifier}: {row['selection_status']}"
                                     + (f" — {row['rejection_reason']}" if row["rejection_reason"] else ""))
                if row is not None:
                    if row["saos_id"] != identifier:
                        raise ValueError(f"Saved row does not match judgment {identifier}")
                    yield row
                if max_records and len(seen) >= max_records:
                    return
            if not result["next"]:
                break
            page += 1


def collection_row(data, divisions, start, end):
    """Convert one validated API envelope's judgment to the existing Parquet layout.

    args:
        data: Full API judgment object.
        divisions: Validated court metadata.
        start: First included date.
        end: Last included date.
    returns:
        Selected, filtered or rejected judgment row, without the API envelope.
    """
    selection = select_judgment(data, divisions, start, end)
    record = selection["record"]
    if record is not None:
        record = {key: value for key, value in record.items() if key != "source_payload"}
    text = record["text"] if record is not None else None
    ruling, reasoning = split_judgment(text)
    try:
        judgment_date = date.fromisoformat(data.get("judgmentDate")).isoformat()
    except (TypeError, ValueError):
        judgment_date = None
    return {
        "saos_id": data["id"],
        "judgment_date": judgment_date,
        "selected_record_json": json.dumps(record, ensure_ascii=False) if record is not None else None,
        "judgment_text": text,
        "ruling_text": ruling,
        "reasoning_text": reasoning,
        "selection_status": selection["status"],
        "rejection_reason": selection["reason"],
        "target_json": None,
        "features_json": None,
        "target_total_pln": None,
        "eligible": None,
    }


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def collect_cases_step(start_date: str, end_date: str, phrases: list[str],
                       selected_phrases: list[str] | None = None, max_records: int = 0,
                       timeout: float = 30.0, drop_rejected: StrictBool = False,
                       resume_id: str | None = None) -> ParquetArtifact:
    """Collect cases and publish a managed plain Parquet artifact.

    args:
        start_date: Inclusive first judgment date.
        end_date: Inclusive last judgment date.
        phrases: Configured search phrases.
        selected_phrases: Subset to search, or None for all phrases.
        max_records: Unique judgment cap, with zero meaning unlimited.
        timeout: Per-request HTTP timeout in seconds.
        drop_rejected: Omit filtered/rejected rows after the acquisition cap is applied.
        resume_id: Collection UUID from the runner or terminal, or None for a new collection.

    returns:
        Parquet reference published through the configured artifact store.
    """
    options = RowSelectionSettings(drop_rejected=drop_rejected)
    parameters = {
        "start_date": start_date, "end_date": end_date, "phrases": phrases,
        "selected_phrases": selected_phrases, "max_records": max_records,
        "drop_rejected": options.drop_rejected,
    }
    context = get_step_context()
    check_stop()
    journal = CollectionJournal(context.get_output_materializer().artifact_store, parameters, resume_id)
    saved = published = 0
    first = last = None
    # S3 checkpoints are the durable copy. Spool locally once for the final Parquet footer and batches.
    with TemporaryFile(mode="w+t", encoding="utf-8") as spool:
        for row in collect_case_rows(start_date, end_date, phrases, selected_phrases, max_records, timeout,
                                     journal=journal):
            saved += 1
            if options.drop_rejected and row["selection_status"] != "selected":
                continue
            judgment_date = row["judgment_date"]
            if judgment_date is not None:
                first = min(first or judgment_date, judgment_date)
                last = max(last or judgment_date, judgment_date)
            spool.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            published += 1
        summary = {"collection_id": journal.id, "failed_judgments": journal.failures}
        context.add_output_metadata(summary)
        log_progress("collect_cases", f"Collection {journal.id}: {saved} saved, {journal.failures} failed; publishing {published} rows")
        spool.seek(0)
        return write_artifact((json.loads(line) for line in spool), stage="collect_cases",
                              parameters={**parameters, **summary}, date_bounds={"start_date": first, "end_date": last})


@pipeline
def collect_cases(start_date: str, end_date: str, phrases: list[str],
                  selected_phrases: list[str] | None = None, max_records: int = 0,
                  timeout: float = 30.0, drop_rejected: StrictBool = False,
                  resume_id: str | None = None) -> ParquetArtifact:
    """Track collection and publish its Parquet through the active stack.

    args:
        start_date: Inclusive first judgment date.
        end_date: Inclusive last judgment date.
        phrases: Configured search phrases.
        selected_phrases: Subset to search, or None for all phrases.
        max_records: Unique judgment cap, with zero meaning unlimited.
        timeout: Per-request HTTP timeout in seconds.
        drop_rejected: Omit filtered/rejected rows without fetching replacements.
        resume_id: Collection UUID from the runner or terminal, or None for a new collection.

    returns:
        Published collection artifact output.
    """
    return collect_cases_step(start_date=start_date, end_date=end_date, phrases=phrases,
                               selected_phrases=selected_phrases,
                               max_records=max_records, timeout=timeout, drop_rejected=drop_rejected,
                               resume_id=resume_id)
