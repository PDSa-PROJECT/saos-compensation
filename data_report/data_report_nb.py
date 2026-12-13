import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full")


@app.cell
def _():
    """Import the notebook's exploration dependencies.

    args:
        None.
    returns:
        Libraries and the existing judgment schema.
    """
    import json
    import os
    from html import escape
    from datetime import datetime, timezone
    from pathlib import Path

    import marimo as mo
    import polars as pl
    import pyarrow.parquet as pq

    from saos_dataset.storage.parquet import HISTORICAL_SCHEMAS, SCHEMA, normalize_legacy_row

    return HISTORICAL_SCHEMAS, Path, SCHEMA, datetime, escape, json, mo, normalize_legacy_row, os, pl, pq, timezone


@app.cell
def _(mo):
    """Present the study design and research question.

    args:
        mo: marimo Markdown renderer.
    returns:
        Rendered report section.
    """
    mo.md(r"""
# Raport o danych i projekcie badania

## Projekt badania

Celem projektu jest oszacowanie kwot zadośćuczynień na podstawie informacji o sprawie.
Na obecnym etapie raport opisuje dane dostępne w SAOS oraz sposób odczytu kwoty i okoliczności zdarzenia będącego przedmiotem sprawy.

### 1. Pytanie badawcze

**Czy dane zawarte w bazie SAOS pozwalają na oszacowanie kwot zadośćuczynień na podstawie informacji o sprawie?**

Pytanie dotyczy jakości i przydatności danych. Ocenie podlegają zrównoważenie surowych danych oraz poprawność odczytu kwoty zadośćuczynienia i cech sprawy, które później posłużą jako dane wejściowe modelu. Jakość przetworzonych danych wpływa bezpośrednio na dokładność modelu i odpowiednie odwzorowanie poszczególnych cech. Od niej zależy też, czy zebrane dane wymagają dalszych poprawek.

Poniżej określono zakres oceny jakości danych, jej miary oraz grupy wyroków do porównania.

- **Jednostka** — pojedynczy wyrok.
- **Populacja** — wyroki polskich sądów powszechnych w sprawach o zadośćuczynienie. Analiza obejmie wybrany okres i podzbiór wyroków opublikowanych w Systemie Analizy Orzeczeń Sądowych (SAOS), opisany w części o danych.
- **Wielkości** — odsetek wyroków z ustaloną kwotą i dostępnymi informacjami o sprawie oraz zgodność odczytu automatycznego z ręcznym na próbie.
- **Porównanie** — kompletność i zgodność odczytu między typami sądów, okresami i grupami spraw.

### 2. Wstępny plan analiz

Plan obejmuje dwa zakresy.

- Dane surowe
    - odsetek odfiltrowanych i nieprzetworzonych rekordów zawierających potrzebne informacje.
- Dane przetworzone
    - ubytek rekordów,
    - kompletność informacji o sprawie,
    - poprawność odczytu kwoty zadośćuczynienia i cech opisujących okoliczności zdarzenia.

Wysoka kompletność i zgodność z ręcznym odczytem w badanych grupach przemawiałyby za wykorzystaniem zbioru w dalszej analizie.
Częste braki, rozbieżności lub koncentracja błędów w określonych grupach ograniczałyby zakres jego zastosowania i wymagałyby dodatkowej korekty przetworzonych danych.
Przy odsetkach zostaną podane liczebności, a ocena zgodności uwzględni niepewność wynikającą z wielkości próby.

## Dane
""")
    return


@app.cell
def _(mo):
    """Describe the data source and processing, embedding diagrams from the report assets.

    args:
        mo: marimo Markdown renderer and image display.
    returns:
        Rendered report section.
    """
    _assets = mo.notebook_dir() / "assets"
    mo.vstack([
        mo.md(r"""
### 3. Źródło i pobranie

#### Pobranie danych

Źródłem orzeczeń jest System Analizy Orzeczeń Sądowych (SAOS). Za pośrednictwem API wyszukiwane są wyroki sądów powszechnych według daty wydania i zadanych fraz, np. „zadośćuczynienie”. Z wyników wyszukiwania odczytywane są identyfikatory SAOS, na podstawie których pobierana jest pełna treść wyroków. Metadane sądów i wydziałów pobierane są z osobnego zasobu SAOS.

Po wyborze zbioru zostaną podane data pobrania, parametry zapytania, liczba pobranych wyroków oraz rozkład wyroków według lat, sądów i wydziałów.
"""),
        mo.image(_assets / "saos-pobranie.png", alt="Pobieranie wyroków i metadanych z API SAOS do surowych plików JSON", width=310),
        mo.md(r"""
#### Przetwarzanie danych

Po ujednoliceniu tekstu i dołączeniu metadanych sądu oraz wydziału wydobywa się potrzebne informacje z treści wyroków.

##### Ustalenie kwoty zadośćuczynienia

Na listę kandydatów trafiają kwoty zapisane liczbowo w PLN, znalezione w zdaniach lub fragmentach zdań zawierających określone rdzenie słów, np. „zasądz”, „żąd” lub „wypłac”. Każdą z nich ocenia się osobno na podstawie krótkiego fragmentu tekstu wokół zapisu kwoty. Dzięki temu w tym samym zdaniu można odróżnić np. kwotę żądaną od przyznanej.

Do oceny wykorzystuje się **dwie grupy zdań wzorcowych**:

- **Wzorce zasądzenia** obejmują sformułowania, w których sąd przyznaje świadczenie w bieżącym rozstrzygnięciu, np. „zasądza od pozwanego na rzecz powoda kwotę 100 zł”.
- **Wzorce dla kwot o innej roli** obejmują m.in. żądania stron, wcześniejsze wypłaty i koszty procesu, np. „powód wnosi o zasądzenie kwoty 100 zł” lub „ubezpieczyciel wypłacił poszkodowanemu 100 zł”. Samo wystąpienie słowa „zasądzenie” może więc wskazywać także na treść żądania.

Model `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` przekształca otoczenie każdej kwoty i zdania wzorcowe w wektory, które następnie sprawdza się pod kątem podobieństwa cosinusowego.

1. **Sprawdzenie innych ról.** Jeżeli podobieństwo do jednego z dopuszczonych wzorców tej grupy jest większe niż 0,85, kwota nie jest dalej sprawdzana pod kątem zasądzenia.
2. **Sprawdzenie zasądzenia.** Pozostałe fragmenty, które mogą dotyczyć bieżącego rozstrzygnięcia, porównywane są ze wzorcami zasądzenia. Do ustalenia kwoty wykorzystuje się dopasowania powyżej tego samego progu. Wartość odczytywana jest z oryginalnego tekstu wyroku. Konfiguracja wzorców i progu: `configs/dataset/processing/targets.yaml`.

##### Wyznaczenie cech sprawy

Model językowy **`Remek/basal-2.0-4.5B`** wyszukuje fragmenty dotyczące przyczyny szkody, doznanej szkody lub krzywdy oraz czynności utrudnionych albo niemożliwych w jej następstwie. Analiza koncentruje się na ustaleniach faktycznych sądu. Jeżeli nie rozpoznano nagłówka ustaleń faktycznych, wykorzystywana jest odpowiednia część uzasadnienia. Każdej cesze odpowiada osobne pytanie, a wskazany fragment wiąże się z konkretnymi zdaniami wyroku. Wartość cechy stanowi cytat z tekstu źródłowego.

W drugim kroku Basal ocenia, czy cytat opisuje fakty, odpowiada na pytanie o daną cechę i dotyczy właściwej osoby. Odrzucane są fragmenty zawierające oznaczenia waluty, same odwołania do dowodów lub treści, które mogą ujawniać wynik sprawy.

Rok wydania wyroku i typ sądu pochodzą z metadanych SAOS. Liczba uprawnionych wynika z treści zaakceptowanych fragmentów rozstrzygnięcia, a kategoria wielkości miejscowości sądu jest ustalana na podstawie danych GUGiK. Do zbioru analitycznego dopuszczane są rekordy z ustaloną kwotą i opisem szkody popartym treścią wyroku.
"""),
        mo.image(_assets / "saos-przeplyw-rekordow.png", alt="Przetwarzanie surowych rekordów JSON i ścieżki odrzucenia", width=310),
    ])
    return


@app.cell
def _(mo):
    """Choose a directory supplied at launch or entered in the browser.

    args:
        mo: marimo UI and command-line arguments.
    returns:
        Submitted directory selector, initial launch directory and repository root.
    """
    # Relative dataset paths resolve against the repository root, so the notebook runs from any working directory.
    project_root = mo.notebook_dir().parent
    initial_directory = str(mo.cli_args().get("directory") or "saos_datasets")
    directory_form = mo.ui.text(value=initial_directory, label="Dataset directory or S3 prefix", full_width=True).form(
        submit_button_label="Browse / refresh"
    )
    mo.vstack([
        mo.md("## Wybór zbioru danych\nWskaż lokalny katalog lub `s3://bucket/prefix`, kliknij **Browse / refresh** i wybierz zbiór."),
        directory_form,
    ])
    return directory_form, initial_directory, project_root


@app.cell
def _(Path, datetime, os, pl, pq, project_root, timezone):
    """Open local files or S3 objects without downloading complete files.

    args:
        Path: Local filesystem path type.
        datetime: Local file timestamp conversion.
        os: Standard AWS SDK environment options.
        pl: Polars query API.
        pq: Parquet footer reader.
        project_root: Repository root for relative local directories.
        timezone: UTC for local file timestamps.
    returns:
        File listing, footer reader and lazy scan functions.
    """
    def s3_filesystem():
        """Use the process's AWS credential chain for discovery and footer reads.

        args:
            None.
        returns:
            S3 filesystem with fresh directory listings.
        """
        try:
            from s3fs import S3FileSystem
        except ImportError as error:
            raise ValueError("Install S3 support with uv sync --locked --group exploration --group s3.") from error
        return S3FileSystem(use_listings_cache=False)

    def dataset_locations(root):
        """List Parquet objects recursively within the supplied directory or prefix.

        args:
            root: Local directory or explicit s3://bucket/prefix.
        returns:
            Pairs of locations and saved modification timestamps.
        """
        if root.startswith("s3://"):
            if not root[5:].split("/", 1)[0]:
                raise ValueError("Enter an S3 bucket and optional prefix.")
            files = s3_filesystem().find(root.rstrip("/"), detail=True)
            return [(f"s3://{key}", info["LastModified"])
                    for key, info in sorted(files.items()) if key.endswith(".parquet")]
        if "://" in root:
            raise ValueError("Use a local directory or an s3://bucket/prefix URI.")
        directory = (project_root / Path(root).expanduser()).resolve()
        if not directory.is_dir():
            raise ValueError(f"Dataset directory does not exist: {directory}")
        return [(str(file), datetime.fromtimestamp(file.stat().st_mtime, timezone.utc))
                for file in sorted(directory.rglob("*.parquet")) if file.is_file()]

    def dataset_footer(location):
        """Read only the footer of a local file or seekable S3 object.

        args:
            location: Exact file path or S3 URI.
        returns:
            Parquet metadata including Arrow schema and producer provenance.
        """
        if location.startswith("s3://"):
            with s3_filesystem().open(location, "rb", cache_type="none") as source:
                return pq.read_metadata(source)
        path = Path(location).expanduser().absolute()
        if not path.is_file():
            raise ValueError("Enter the path to one existing local Parquet file.")
        return pq.read_metadata(path)

    def scan_dataset(location):
        """Build a lazy scan against the exact file rather than copying it locally.

        args:
            location: Exact file path or S3 URI.
        returns:
            Lazy Polars scan.
        """
        if not location.startswith("s3://"):
            return pl.scan_parquet(Path(location).expanduser().absolute(), glob=False)
        from boto3 import Session

        region = os.getenv("AWS_REGION") or Session().region_name
        options = {"aws_region": region} if region else {}
        # Keep the emulator / explicit SDK endpoint consistent with filesystem access.
        endpoint = os.getenv("AWS_ENDPOINT_URL_S3") or os.getenv("AWS_ENDPOINT_URL")
        if endpoint:
            options.update(aws_endpoint_url=endpoint, aws_allow_http=str(endpoint.startswith("http://")).lower())
        return pl.scan_parquet(location, glob=False, storage_options=options, credential_provider=pl.CredentialProviderAWS(
            region_name=region,
        ))

    return dataset_footer, dataset_locations, scan_dataset


@app.cell
def _(dataset_footer, datetime, json, timezone):
    """Describe saved datasets using footer metadata rather than judgment rows.

    args:
        datetime: Timestamp parsing and formatting.
        json: Provenance decoder.
        dataset_footer: Local or S3 Parquet footer reader.
        timezone: Explicit UTC display timezone.
    returns:
        Dataset label builder with a chronological sort key.
    """
    def describe_dataset(path, modified):
        """Build a readable label for current and legacy managed artifacts.

        args:
            path: Parquet path or S3 URI.
            modified: Saved file or object modification time.
        returns:
            Timestamp sort key and human-readable label.
        """
        storage = "s3" if path.startswith("s3://") else "local"
        stage = next((name.removesuffix("_step") for name in path.split("/")
                      if name in {"collect_cases_step", "find_targets_step", "extract_features_step"}), "dataset")
        try:
            footer = dataset_footer(path)
            provenance = json.loads((footer.metadata or {}).get(b"saos.provenance", b"{}"))
            created = datetime.fromisoformat(provenance["created_at"]) if provenance.get("created_at") else modified
            stage = provenance.get("stage", stage)
            storage = provenance.get("storage_type", storage)
            time_note = "" if provenance.get("created_at") else " (file time)"
            parameters = provenance.get("judgment_date_range") or provenance.get("parameters", {})
            bounds = ""
            if parameters.get("start_date") and parameters.get("end_date"):
                bounds = f" | judgments {parameters['start_date']} to {parameters['end_date']}"
            label = (f"{created.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC{time_note}"
                     f" | {storage} | {stage} | {footer.num_rows:,} rows{bounds}")
            return created.timestamp(), label
        except Exception as error:
            return modified.timestamp(), f"{modified:%Y-%m-%d %H:%M:%S} UTC | {storage} | {stage} | unreadable: {error}"

    return (describe_dataset,)


@app.cell
def _(dataset_locations, describe_dataset, directory_form, initial_directory, mo):
    """List nested Parquet files newest first using readable footer summaries.

    args:
        dataset_locations: Local directory or S3 prefix listing.
        describe_dataset: Footer-based label and timestamp builder.
        directory_form: Explicit directory or refresh submission.
        initial_directory: Directory supplied at launch.
        mo: marimo error display and execution control.
    returns:
        Human-readable labels mapped to absolute dataset paths.
    """
    dataset_files = {}
    mo.stop(directory_form.value is None and initial_directory.startswith("s3://"),
            mo.md("Click **Browse / refresh** to list the S3 prefix."))
    try:
        _location = (directory_form.value if directory_form.value is not None else initial_directory).strip()
        if not _location.strip():
            raise ValueError("Choose a dataset directory.")
        _entries = [(describe_dataset(_file, _modified), _file)
                    for _file, _modified in dataset_locations(_location)]
        for (_timestamp, _label), _path in sorted(_entries, key=lambda item: item[0][0], reverse=True):
            _unique_label = _label
            _number = 2
            while _unique_label in dataset_files:
                _unique_label = f"{_label} (#{_number})"
                _number += 1
            dataset_files[_unique_label] = _path
        if not dataset_files:
            raise ValueError(f"No Parquet files found under {_location}. Run collection, then click Browse / refresh.")
    except Exception as _error:
        mo.stop(True, mo.callout(mo.plain_text(str(_error)), kind="warn"))
    return (dataset_files,)


@app.cell
def _(dataset_files, mo):
    """Present the local file and overview controls as one submitted form.

    args:
        dataset_files: Readable labels and paths found under the chosen directory.
        mo: marimo UI and display functions.
    returns:
        Apply form for the overview.
    """
    overview = mo.ui.dictionary({
        "path": mo.ui.dropdown(dataset_files, label="Dataset — newest first", full_width=True),
        "selection": mo.ui.dropdown(
            ["Any", "selected", "filtered", "rejected"], value="Any", label="Selection"
        ),
        "eligibility": mo.ui.dropdown(
            ["Any", "Eligible", "Ineligible", "Not evaluated"], value="Any", label="Eligibility"
        ),
        "amount": mo.ui.dropdown(
            ["Any", "Found", "Not found", "Zero", "Positive"], value="Any", label="Target amount (PLN)"
        ),
        "target_match": mo.ui.dropdown(
            ["Any", "Found", "Not found"], value="Any", label="Target fragment (target_json)"
        ),
        "reason": mo.ui.text(label="Rejection reason contains (case-sensitive)"),
        "page": mo.ui.number(start=1, step=1, value=1, label="Page (filtered rows)"),
        "page_size": mo.ui.number(start=1, step=1, value=50, label="Rows per page"),
    }).form(submit_button_label="Apply")
    mo.vstack([
        mo.md("""
        Select a saved Parquet dataset, set filters, and click
        **Apply**. This notebook only reads saved data; it cannot run a pipeline.
        """),
        overview,
    ])
    return (overview,)


@app.cell
def _(dataset_footer, json, mo, overview):
    """Show the selected artifact's recorded provenance before judgment tables.

    args:
        dataset_footer: Local or S3 Parquet metadata reader.
        json: Saved footer metadata decoder.
        mo: Notebook tables and expandable details.
        overview: Explicit dataset and filter submission.
    returns:
        Saved metadata dictionary for the selected dataset.
    """
    mo.stop(overview.value is None or not overview.value["path"])
    try:
        _path = overview.value["path"]
        _footer = dataset_footer(_path)
        dataset_metadata = json.loads((_footer.metadata or {}).get(b"saos.provenance", b"{}"))
        if not isinstance(dataset_metadata, dict):
            raise ValueError("Saved dataset metadata must be an object.")
        _implementation = dataset_metadata.get("implementation") or {}
        _settings = dataset_metadata.get("extraction_settings") or {}
        _dates = dataset_metadata.get("judgment_date_range") or {}
        _branch = _implementation.get("git_branch", "")
        if "git_branch" in _implementation and _branch is None:
            _branch = "Detached HEAD"
        _details = []
        if _implementation.get("docker_image_tag"):
            _details.append({"Field": "Docker image", "Value": _implementation["docker_image_tag"]})
        _details.extend({"Field": _name, "Value": str(_value) if _value is not None else ""}
                        for _name, _value in [
                            ("Git commit SHA", _implementation.get("git_commit_sha", "")),
                            ("Branch", _branch),
                             ("Dataset file", _path.rsplit("/", 1)[-1]),
                            ("Created at", dataset_metadata.get("created_at", "")),
                            ("Pipeline stage", dataset_metadata.get("stage", "")),
                            ("Storage", dataset_metadata.get("storage_type", "")),
                            ("Earliest judgment date", _dates.get("start_date", "")),
                            ("Latest judgment date", _dates.get("end_date", "")),
                            ("Rows (whole dataset)", _footer.num_rows),
                            ("Columns", len(_footer.schema.names)),
                            ("Metadata version", dataset_metadata.get("metadata_version", "")),
                            ("Extractor version", _settings.get("version", "")),
                            ("Embedding model", _settings.get("embedding", {}).get("model", "")),
                            ("Basal model", _settings.get("system_one", {}).get("model", "")),
                        ])
    except Exception as _error:
        mo.stop(True, mo.callout(mo.plain_text(str(_error)), kind="danger"))
    mo.vstack([
        mo.md("## Dataset metadata\nRecorded when this dataset was produced. Blank fields were not saved; "
              "they are not inferred from the current checkout."),
        mo.ui.table(_details, selection=None, pagination=False, show_data_types=False,
                    wrapped_columns=["Value"]),
        mo.accordion({
            "Run parameters": mo.json(dataset_metadata.get("parameters") or {}),
            "Upstream artifact versions": mo.json(dataset_metadata.get("upstream_artifact_ids") or {}),
            "Extraction configuration": mo.json(_settings),
            "All saved metadata": mo.json(dataset_metadata),
        }),
    ])
    return (dataset_metadata,)


@app.cell
def _(HISTORICAL_SCHEMAS, SCHEMA, dataset_footer, normalize_legacy_row, pl, scan_dataset):
    """Define narrow, lazy queries over the shared judgment schema.

    args:
        HISTORICAL_SCHEMAS: Compatible source-response and split-text layouts.
        SCHEMA: Shared PyArrow judgment schema.
        normalize_legacy_row: In-memory adapter for historical source-response rows.
        pl: Polars query API.
        dataset_footer: Local or S3 Parquet metadata reader.
        scan_dataset: Lazy scan for the selected path or S3 URI.
    returns:
        File validation and overview query builders.
    """
    def open_dataset(location):
        """Validate one file's footer and return a lazy scan.

        args:
            location: Explicit local path or S3 URI.
        returns:
            Validated path and lazy Parquet scan.
        """
        if not location:
            raise ValueError("Select a dataset from the dropdown.")
        schema = dataset_footer(location).schema.to_arrow_schema()
        legacy = any(schema.equals(candidate, check_metadata=False) for candidate in HISTORICAL_SCHEMAS)
        if not legacy and not schema.equals(SCHEMA, check_metadata=False):
            raise ValueError("Incompatible Parquet schema: expected the SAOS judgment layout.")
        dataset = scan_dataset(location)
        dataset = dataset.map_batches(
            normalize_batch, schema=pl.from_arrow(SCHEMA.empty_table()).schema,
            predicate_pushdown=False, projection_pushdown=False, slice_pushdown=False, streamable=True,
        )
        return location, dataset

    def normalize_batch(batch):
        """Refresh derived sections and adapt rows without rewriting the selected file.

        args:
            batch: Polars batch using a supported current or historical schema.
        returns:
            Current-schema batch preserving full text and saved extraction results.
        """
        return pl.DataFrame([normalize_legacy_row(row) for row in batch.to_dicts()],
                            schema=pl.from_arrow(SCHEMA.empty_table()).schema)

    def overview_queries(dataset, filters):
        """Build summaries and a sample with compact indicators for large fields.

        args:
            dataset: Validated lazy scan.
            filters: Values from the submitted overview form.
        returns:
            Lazy counts, breakdown, reasons, preview page and all matching IDs.
        """
        rows = dataset
        eligible = pl.col("eligible")
        amount = pl.col("target_total_pln")
        target_match = (
            pl.col("target_json").str.json_path_match("$.target_matches.judgment").is_not_null()
            | pl.col("target_json").str.json_path_match("$.target_matches.judgment-denial").is_not_null()
        )
        if filters.get("target_match", "Any") != "Any":
            rows = rows.filter(target_match if filters["target_match"] == "Found" else ~target_match)
        if filters["selection"] != "Any":
            rows = rows.filter(pl.col("selection_status") == filters["selection"])
        if filters["eligibility"] != "Any":
            rows = rows.filter({
                "Eligible": eligible.eq(True),
                "Ineligible": eligible.eq(False),
                "Not evaluated": eligible.is_null(),
            }[filters["eligibility"]])
        if filters["amount"] != "Any":
            rows = rows.filter({
                "Found": amount.is_not_null(), "Not found": amount.is_null(),
                "Zero": amount.eq(0), "Positive": amount.gt(0),
            }[filters["amount"]])
        if reason := filters["reason"].strip():
            rows = rows.filter(pl.col("rejection_reason").str.contains(reason, literal=True))

        counts = rows.select(
            pl.len().alias("judgments"),
            amount.is_null().sum().alias("missing_targets"),
            amount.eq(0).sum().alias("zero_targets"),
            target_match.sum().alias("matched_targets"),
            amount.is_not_null().sum().alias("amounts_present"),
        )
        outcomes = (
            rows.group_by("selection_status", "eligible").len(name="judgments")
            .sort(["selection_status", "eligible"]).limit(20)
        )
        reasons = (
            rows.filter(pl.col("rejection_reason").is_not_null())
            .group_by("rejection_reason").len(name="judgments")
            .sort(["judgments", "rejection_reason"], descending=[True, False]).limit(10)
        )
        # Preserve exact decimals and 64-bit IDs when displaying the sample in the browser.
        page = int(filters.get("page", 1))
        page_size = int(filters.get("page_size", 50))
        if page < 1 or page_size < 1:
            raise ValueError("Page and rows per page must be positive integers.")
        sample = rows.slice((page - 1) * page_size, page_size).with_columns(
            amount.cast(pl.String), pl.col("saos_id").cast(pl.String),
            *[pl.when(pl.col(name).str.len_chars() > 100)
              .then(pl.col(name).str.slice(0, 100) + pl.lit("…"))
              .otherwise(pl.col(name).fill_null("")).alias(name)
               for name in ("selected_record_json", "judgment_text", "ruling_text", "reasoning_text", "target_json", "features_json")],
        )
        return counts, outcomes, reasons, sample, rows.select(pl.col("saos_id").cast(pl.String))

    return open_dataset, overview_queries


@app.cell
def _(escape, mo):
    """Render percentage charts without adding a plotting dependency.

    args:
        escape: Escape chart labels for literal HTML display.
        mo: Notebook HTML renderer.
    returns:
        Two-part percentage chart renderer.
    """
    def percentage_chart(title, present, total):
        """Show presence and absence against an explicit filtered-row denominator.

        args:
            title: Human-readable metric name.
            present: Number of rows satisfying the metric.
            total: Number of filtered dataset rows, independent of paging.
        returns:
            Accessible donut chart with percentages and counts, or an empty-state label.
        """
        percentage = 100 * present / total if total else 0
        label = f"{percentage:.1f}%" if total else "—"
        summary = (f"Present: {present:,} / {total:,} ({percentage:.1f}%). "
                   f"Absent: {total - present:,} ({100 - percentage:.1f}%)."
                   if total else "No matching rows — percentage unavailable.")
        return mo.Html(
            '<section class="target-coverage-chart" style="width:100%;min-width:0;text-align:center;">'
            f'<h3 style="font-size:18px">{escape(title)}</h3>'
            f'<svg viewBox="0 0 240 150" role="img" aria-label="{escape(title + ": " + summary)}" '
            'style="display:block;width:100%;max-width:320px;margin:auto;">'
            '<circle cx="120" cy="72" r="48" fill="none" stroke="#64748b" stroke-width="16"/>'
            '<circle cx="120" cy="72" r="48" fill="none" stroke="#38bdf8" stroke-width="16" '
            f'pathLength="100" stroke-dasharray="{percentage} {100 - percentage}" '
            'transform="rotate(-90 120 72)"/>'
            f'<text x="120" y="80" text-anchor="middle" fill="currentColor" font-size="24">{label}</text>'
            f'</svg><p style="font-size:16px;overflow-wrap:anywhere">{escape(summary)}</p></section>'
        )

    return (percentage_chart,)


@app.cell
def _(mo, open_dataset, overview, overview_queries, percentage_chart, pl):
    """Run the overview only on submitted filter values.

    args:
        mo: marimo UI and display functions.
        open_dataset: Local or S3 file validator and lazy scanner.
        overview: Apply form.
        overview_queries: Lazy overview query builder.
        percentage_chart: Presence/absence chart renderer.
        pl: Polars query API.
    returns:
        Lazy scan and selectable compact table for follow-up judgment inspection.
    """
    mo.stop(overview.value is None)
    try:
        path, dataset = open_dataset(overview.value["path"])
        counts, outcomes, reasons, sample, matching_ids = pl.collect_all(
            overview_queries(dataset, overview.value), engine="streaming"
        )
    except Exception as error:
        mo.stop(True, mo.callout(mo.plain_text(str(error)), kind="danger"))

    judgment_table = mo.ui.table(
        sample, selection="single",
        text_justify_columns={name: "center" for name in sample.columns},
        wrapped_columns=sample.columns,
    )
    navigation_ids = matching_ids["saos_id"].to_list()
    mo.vstack([
        mo.Html("""
        <style>
        .dataset-path pre {
            white-space: pre-wrap !important;
            overflow-wrap: anywhere !important;
            font-size: 16px !important;
        }
        marimo-table {
            display: block;
            width: 100%;
            max-width: 100%;
            min-width: 0;
            overflow-x: auto;
        }
        marimo-table table {
            table-layout: fixed !important;
            width: 100% !important;
            min-width: 0 !important;
        }
        marimo-table th, marimo-table td {
            width: auto !important;
            min-width: 0 !important;
            font-size: 16px !important;
            line-height: 1.5 !important;
            text-align: center !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
        }
        marimo-table th *, marimo-table td * {
            font-size: inherit !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
            max-width: 100%;
        }
        </style>
        """),
        mo.md("## Filtered overview"),
        mo.Html("<div class='dataset-path' style='min-width:0;max-width:100%'>"
                + mo.plain_text(str(path)).text + "</div>"),
        mo.ui.table(counts, selection=None),
        mo.md("### Target coverage\nPercentages use all rows matching the current filters, not just this page. "
              "Blue means present; grey means absent. Unprocessed rows count as absent."),
        mo.hstack([
            percentage_chart("Target fragment found", counts["matched_targets"][0], counts["judgments"][0]),
            percentage_chart("Total amount available", counts["amounts_present"][0], counts["judgments"][0]),
        ], widths="equal", wrap=False),
        mo.md("A target fragment is a saved judgment or full-denial match. "
              "An available total means `target_total_pln` is set, including **0 PLN**."),
        mo.md("### Selection and eligibility (unset means not evaluated)"),
        mo.ui.table(outcomes, selection=None),
        mo.md("### Top 10 rejection reasons"),
        mo.ui.table(reasons, selection=None),
        mo.md(f"### Matching judgments — page {overview.value.get('page', 1)} "
              f"of {max(1, (counts['judgments'][0] + int(overview.value.get('page_size', 50)) - 1) // int(overview.value.get('page_size', 50)))}"),
        mo.md("Change **Page** or **Rows per page** above, then click **Apply**. Rows follow file order."),
        mo.md("All stored columns are shown. Text/JSON cells preview the first 100 characters. "
              "Select a row, then click **Inspect judgment** below to read its full contents."),
        judgment_table.style({"width": "100%", "max-width": "100%", "min-width": "0", "overflow-x": "auto"}),
    ]).style({"width": "100%", "max-width": "100%", "min-width": "0"})
    return dataset, judgment_table, navigation_ids


@app.cell
def _(dataset, judgment_table, mo, navigation_ids):
    """Reset inspection state when filters or the selected table row change.

    args:
        dataset: Lazy scan of the applied file.
        judgment_table: Single-row selection from the compact overview.
        mo: marimo UI and display functions.
        navigation_ids: All filtered judgment IDs in stored order.
    returns:
        Inspection state and initial ID, without loading judgment contents.
    """
    mo.stop(dataset is None)
    _selected = judgment_table.value
    initial_judgment_id = str(_selected["saos_id"][0]) if len(_selected) else next(iter(navigation_ids), "")
    get_judgment_id, set_judgment_id = mo.state(None, allow_self_loops=True)
    return get_judgment_id, initial_judgment_id, set_judgment_id


@app.cell
def _(get_judgment_id, initial_judgment_id, mo, navigation_ids, set_judgment_id):
    """Navigate filtered judgments directly or submit an explicit ID.

    args:
        get_judgment_id: Current explicitly opened judgment ID.
        initial_judgment_id: Selected row or first matching judgment.
        mo: Notebook forms and navigation buttons.
        navigation_ids: All filtered IDs, independent of the preview page.
        set_judgment_id: Update the open judgment after an explicit action.
    returns:
        Manual lookup form and previous/next controls.
    """
    _identifier = get_judgment_id() or initial_judgment_id
    _position = navigation_ids.index(_identifier) if _identifier in navigation_ids else None
    _previous_id = navigation_ids[_position - 1] if _position is not None and _position > 0 else None
    _next_id = navigation_ids[_position + 1] if _position is not None and _position + 1 < len(navigation_ids) else None
    judgment = mo.ui.text(value=_identifier, label="Judgment ID — selected above, or enter another").form(
        submit_button_label="Inspect judgment", on_change=set_judgment_id,
    )
    previous_judgment = mo.ui.button(
        label="Previous judgment", disabled=_previous_id is None,
        on_click=lambda _: set_judgment_id(_previous_id),
    )
    next_judgment = mo.ui.button(
        label="Next judgment", disabled=_next_id is None,
        on_click=lambda _: set_judgment_id(_next_id),
    )
    mo.vstack([
        mo.md("## Inspect one judgment\nSelect a row above or enter an ID. "
              "**Previous judgment** and **Next judgment** open adjacent filtered records immediately, across table pages."),
        mo.hstack([
            judgment,
            mo.vstack([previous_judgment, next_judgment], align="end"),
        ], align="end", justify="space-between", wrap=False),
        mo.md(f"Judgment {_position + 1} of {len(navigation_ids)} matching records."
              if _position is not None else "This ID is outside the current filters, or no records match."),
    ])
    return judgment, next_judgment, previous_judgment


@app.cell
def _(dataset, escape, get_judgment_id, json, mo, pl):
    """Read saved source, target and feature evidence on explicit submission.

    args:
        dataset: Lazy scan of the applied file.
        escape: HTML escaping for literal judgment text.
        json: JSON decoder.
        get_judgment_id: ID explicitly opened by lookup or navigation.
        mo: marimo UI and display functions.
        pl: Polars query API.
    returns:
        None.
    """
    mo.stop(get_judgment_id() is None)
    try:
        entered_id = get_judgment_id().strip()
        if not (entered_id.isascii() and entered_id.isdecimal() and 0 < int(entered_id) < 2**63):
            raise ValueError("Enter a positive SAOS judgment ID in the signed 64-bit range.")
        identifier = int(entered_id)
        result = (
            dataset.filter(pl.col("saos_id") == identifier)
            .limit(1).collect(engine="streaming")
        )
        mo.stop(result.is_empty(), mo.callout(f"Judgment {identifier} is not in the applied file."))
        row = result.row(0, named=True)
        text = row.pop("judgment_text")
        ruling = row.pop("ruling_text")
        reasoning = row.pop("reasoning_text")
        selected_json = row.pop("selected_record_json")
        selected_record = None if selected_json is None else json.loads(selected_json)
        target_json = row.pop("target_json")
        features_json = row.pop("features_json")
        target = None if target_json is None else json.loads(target_json)
        features = None if features_json is None else json.loads(features_json)
        total = row["target_total_pln"]
        row["target_total_pln"] = None if total is None else str(total)
        row["saos_id"] = str(identifier)
    except (OSError, ValueError, TypeError, pl.exceptions.PolarsError) as error:
        mo.stop(True, mo.callout(mo.plain_text(str(error)), kind="danger"))

    mo.vstack([
        mo.md(f"### Judgment {identifier}"),
        mo.json(row),
        mo.ui.tabs({
            label: mo.Html(
                '<div class="judgment-full-text" style="white-space:pre-wrap;overflow-wrap:anywhere;'
                'word-break:normal;width:100%;max-width:100%;min-width:0;box-sizing:border-box;'
                'font-family:system-ui,sans-serif;font-size:18px;line-height:1.65;text-align:left;">'
                + escape(content) + '</div>'
            ) if content is not None else mo.md("No normalized text." if label == "Judgment text"
                                               else f"No {label.lower()} section available.")
            for label, content in (("Judgment text", text), ("Ruling", ruling), ("Reasoning", reasoning))
        } | {
            "Selected record": mo.json(selected_record) if selected_record is not None else mo.md("No selected record."),
            "Target": mo.json(target) if target is not None else mo.md("No saved target details."),
            "Features and evidence": mo.vstack([
                mo.md("Saved spans and reviews refer to the same judgment text by `start`/`end` offsets. "
                      "Review answers and scores are shown as stored."),
                mo.json(features),
            ]) if features is not None else mo.md("No saved feature details."),
        }).style({"width": "100%", "max-width": "100%", "min-width": "0"}),
    ]).style({"width": "100%", "max-width": "100%", "min-width": "0"})


@app.cell
def _(mo):
    """Outline the analysis sections to be completed with the selected dataset.

    args:
        mo: marimo Markdown renderer.
    returns:
        Rendered report section.
    """
    mo.md(r"""
### 4. Selekcja i populacja

- W wyniku przetwarzania część wyroków nie trafia do zbioru analitycznego.
- Zakres zbioru i populacja, której mogą dotyczyć wnioski.
- Pokrycie względem dostępnych statystyk, jeśli porównanie jest możliwe.

### 5. Przetwarzanie

- Liczba rekordów i przyczyny ubytku na kolejnych etapach.
- Decyzje dotyczące czyszczenia i porządkowania danych.

### 6. Eksploracja i jakość

- Przykładowe zestawienia kwot, braków lub grup wyroków.
- Najważniejsze ustalenia dotyczące jakości danych.

### 7. Pomiar

- Definicje zmiennych i sposób ich odczytu.
- Dostępność potrzebnych części wyroku.
- Możliwe błędy odczytu i sposoby ich sprawdzenia.

### 8. Ograniczenia i zakres wniosków

- Wpływ selekcji, braków i błędów odczytu na wyniki.
- Zakres wniosków i przykłady nieodpowiednich zastosowań.
""")
    return


if __name__ == "__main__":
    app.run()
