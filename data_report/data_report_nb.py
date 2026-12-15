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

Celem projektu jest oszacowanie kwoty zadośćuczynienia na podstawie informacji o sprawie. Raport opisuje dane z SAOS oraz sposób odczytywania z wyroków kwoty i okoliczności zdarzenia.

### 1. Pytanie badawcze

**Czy dane zawarte w bazie SAOS pozwalają oszacować kwoty zadośćuczynień na podstawie informacji o sprawie?**

Przepisy nie podają sposobu wyliczenia zadośćuczynienia. Sąd przyznaje „odpowiednią sumę” (art. 445 § 1, art. 446 § 4 i art. 448 k.c., a w procesie karnym art. 46 § 1 k.k.), a jej wysokość ustala na podstawie okoliczności konkretnej sprawy. Poszkodowani, pełnomocnicy i ubezpieczyciele mogą więc oszacować roszczenie przede wszystkim przez porównanie z wcześniejszymi wyrokami. Model uczony na opublikowanych orzeczeniach mógłby takie porównanie usystematyzować, pod warunkiem że z wyroków da się wiarygodnie odczytać kwotę i opis krzywdy.

Na tym etapie twierdzenie jest opisowe: dotyczy pokrycia i jakości danych, a nie trafności prognoz. Interesuje nas, jaką część orzecznictwa obejmują wyroki z SAOS i jak często automatyczny odczyt kwoty oraz cech sprawy jest zgodny z odczytem ręcznym.

- **Jednostka** — pojedynczy wyrok.
- **Populacja** — wyroki polskich sądów powszechnych, cywilne i karne, w których rozstrzygano o zadośćuczynieniu. Analiza obejmuje wyroki wydane od kwietnia 1999 r. do listopada 2026 r. i opublikowane w Systemie Analizy Orzeczeń Sądowych (SAOS), choć sprzed 2012 r. pochodzą tylko pojedyncze wyroki. SAOS nie jest próbą losową: o publikacji decydują sądy (zob. pkt 4).
- **Wielkości** — odsetek wyroków z ustaloną kwotą i dostępnymi informacjami o sprawie oraz zgodność odczytu automatycznego z ręcznym na próbie.
- **Porównanie** — kompletność i zgodność odczytu między szczeblami sądów, okresami i grupami spraw.

### 2. Wstępny plan analiz

- Dane surowe
    - odsetek pobranych wyroków, które przed automatycznym odczytem zawierają kwotę w PLN i opis okoliczności sprawy.
- Dane przetworzone
    - ubytek rekordów,
    - kompletność informacji o sprawie,
    - poprawność odczytu kwoty zadośćuczynienia i cech opisujących okoliczności zdarzenia.

Zbiór nada się do dalszej analizy, jeżeli informacje o sprawie będą w większości kompletne, odczyt automatyczny zgodny z ręcznym, a błędy nie skupią się w jednym szczeblu sądu ani okresie. Błędy skupione w jednej grupie zmieniałyby skład zbioru, a nie wyłącznie jego liczebność.
Liczebności podano w tabelach pod wykresami, a przy ocenie poprawności kwoty także przedział ufności.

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

Źródłem orzeczeń jest SAOS. Przez API wyszukiwane są wyroki sądów powszechnych z zadanego przedziału dat, zawierające słowo „zadośćuczynienie” w dowolnej formie. To szeroki filtr: wyniki obejmują też wyroki, w których zadośćuczynienie pojawia się tylko marginalnie. Dla każdego wyniku pobierana jest pełna treść wyroku, a metadane sądów i wydziałów pochodzą z osobnego zasobu SAOS.

Każdy wyrok jest osobnym rekordem, więc jedna sprawa może występować w zbiorze kilka razy, np. jako wyrok sądu pierwszej i drugiej instancji. Rozkład wyroków według szczebla sądu, roku i miejscowości przedstawiono niżej.
"""),
        mo.image(_assets / "saos-pobranie.png", alt="Pobieranie wyroków i metadanych z API SAOS do surowych plików JSON", width=310),
        mo.md(r"""
#### Przetwarzanie danych

Z treści wyroków odczytuje się osobno kwotę i cechy sprawy. Rozdzielenie tych kroków ułatwia sprawdzenie, czy opis sprawy przekazywany modelowi regresji nie ujawnia zasądzonej kwoty.

##### Ustalenie kwoty zadośćuczynienia

Na listę kandydatów trafiają kwoty zapisane liczbowo w PLN, znalezione w zdaniach lub fragmentach zdań zawierających określone rdzenie słów, np. „zasądz”, „żąd” lub „wypłac”. Każdą z nich ocenia się osobno na podstawie krótkiego fragmentu tekstu wokół zapisu kwoty. Jedno zdanie może bowiem zawierać zarówno kwotę żądaną, jak i przyznaną.

Do oceny służą m.in. dwie grupy zdań wzorcowych:

- **Wzorce zasądzenia** obejmują sformułowania, w których sąd przyznaje świadczenie w bieżącym rozstrzygnięciu, np. „zasądza od pozwanego na rzecz powoda kwotę 100 zł”.
- **Wzorce dla kwot o innej roli** obejmują m.in. żądania stron, wcześniejsze wypłaty, koszty procesu i odsetki, np. „powód wnosi o zasądzenie kwoty 100 zł” lub „ubezpieczyciel wypłacił poszkodowanemu 100 zł”.

Otoczenie kwoty i zdania wzorcowe zamienia się na wektory modelem `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` i porównuje za pomocą podobieństwa cosinusowego.

1. **Sprawdzenie innych ról.** Jeżeli podobieństwo do któregokolwiek wzorca tej grupy przekracza 0,85, kwoty nie uznaje się za zasądzoną.
2. **Sprawdzenie zasądzenia.** Pozostałe fragmenty, które mogą dotyczyć bieżącego rozstrzygnięcia, porównywane są ze wzorcami zasądzenia. Do ustalenia kwoty wykorzystuje się dopasowania powyżej tego samego progu. Wartość odczytywana jest z oryginalnego tekstu wyroku. Konfiguracja wzorców i progu: `configs/dataset/processing/targets.yaml`.

##### Wyznaczenie cech sprawy

Model językowy `Remek/basal-2.0-4.5B` (dalej: Basal) wyszukuje w ustaleniach faktycznych sądu fragmenty o przyczynie szkody, samej szkodzie lub krzywdzie oraz czynnościach, które stały się utrudnione albo niemożliwe. Gdy nagłówka ustaleń faktycznych nie da się rozpoznać, przeszukuje się uzasadnienie. Każdej cesze odpowiada osobne pytanie, a wartością cechy jest cytat ze wskazanych zdań wyroku.

W drugim kroku Basal ocenia, czy cytat opisuje fakty, odpowiada na pytanie o daną cechę i dotyczy osoby dochodzącej roszczenia, a nie np. jej krewnych. Odrzucane są fragmenty zawierające oznaczenia waluty, same odwołania do dowodów lub treści, które mogą ujawniać wynik sprawy.

Rok wydania wyroku i szczebel sądu pochodzą z metadanych SAOS, a liczba uprawnionych z sentencji. Wielkość miejscowości sądu pochodzi z obecnych danych Głównego Urzędu Geodezji i Kartografii (GUGiK), a nie z roku wydania wyroku. Do zbioru analitycznego trafiają tylko wyroki z ustaloną kwotą i opisem szkody potwierdzonym w tekście.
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
    directory_form = mo.ui.text(value=initial_directory, label="Katalog ze zbiorami lub prefiks S3", full_width=True).form(
        submit_button_label="Przeglądaj / odśwież"
    )
    mo.vstack([
        mo.md("## Wybór zbioru danych\nWskaż lokalny katalog lub `s3://bucket/prefix`, kliknij **Przeglądaj / odśwież** i wybierz zbiór."),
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
            time_note = "" if provenance.get("created_at") else " (czas pliku)"
            parameters = provenance.get("judgment_date_range") or provenance.get("parameters", {})
            bounds = ""
            if parameters.get("start_date") and parameters.get("end_date"):
                bounds = f" | wyroki od {parameters['start_date']} do {parameters['end_date']}"
            label = (f"{created.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC{time_note}"
                     f" | {storage} | {stage} | {footer.num_rows:,} wierszy{bounds}".replace(",", "\u00a0"))
            return created.timestamp(), label
        except Exception as error:
            return modified.timestamp(), f"{modified:%Y-%m-%d %H:%M:%S} UTC | {storage} | {stage} | nie można odczytać: {error}"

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
            mo.md("Kliknij **Przeglądaj / odśwież**, aby wyświetlić zbiory pod prefiksem S3."))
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
        "path": mo.ui.dropdown(dataset_files, label="Zbiór danych (od najnowszego)", full_width=True),
        "selection": mo.ui.dropdown(
            {"Dowolny": "Any", "wybrany": "selected", "odfiltrowany": "filtered", "odrzucony": "rejected"},
            value="Dowolny", label="Status selekcji"
        ),
        "eligibility": mo.ui.dropdown(
            {"Dowolna": "Any", "Dopuszczony": "Eligible", "Niedopuszczony": "Ineligible", "Nieoceniony": "Not evaluated"},
            value="Dowolna", label="Dopuszczenie do zbioru analitycznego"
        ),
        "amount": mo.ui.dropdown(
            {"Dowolna": "Any", "Ustalona": "Found", "Nieustalona": "Not found", "Zero": "Zero", "Dodatnia": "Positive"},
            value="Dowolna", label="Kwota (zł)"
        ),
        "target_match": mo.ui.dropdown(
            {"Dowolny": "Any", "Znaleziony": "Found", "Nieznaleziony": "Not found"},
            value="Dowolny", label="Fragment z kwotą (target_json)"
        ),
        "reason": mo.ui.text(label="Powód odrzucenia zawiera (wielkość liter ma znaczenie)"),
        "page": mo.ui.number(start=1, step=1, value=1, label="Strona (przefiltrowane wiersze)"),
        "page_size": mo.ui.number(start=1, step=1, value=50, label="Wierszy na stronę"),
    }).form(submit_button_label="Zastosuj")
    mo.vstack([
        mo.md("""
        Wybierz zapisany zbiór Parquet, ustaw filtry i kliknij **Zastosuj**.
        Notatnik tylko odczytuje zapisane dane i nie uruchamia przetwarzania.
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
            _details.append({"Pole": "Obraz Docker", "Wartość": _implementation["docker_image_tag"]})
        _details.extend({"Pole": _name, "Wartość": str(_value) if _value is not None else ""}
                        for _name, _value in [
                            ("Commit Git (SHA)", _implementation.get("git_commit_sha", "")),
                            ("Gałąź", _branch),
                             ("Plik zbioru", _path.rsplit("/", 1)[-1]),
                            ("Utworzono", dataset_metadata.get("created_at", "")),
                            ("Etap przetwarzania", dataset_metadata.get("stage", "")),
                            ("Magazyn", dataset_metadata.get("storage_type", "")),
                            ("Najwcześniejsza data wyroku", _dates.get("start_date", "")),
                            ("Najpóźniejsza data wyroku", _dates.get("end_date", "")),
                            ("Wiersze (cały zbiór)", _footer.num_rows),
                            ("Kolumny", len(_footer.schema.names)),
                            ("Wersja metadanych", dataset_metadata.get("metadata_version", "")),
                            ("Wersja ekstraktora", _settings.get("version", "")),
                            ("Model embeddingów", _settings.get("embedding", {}).get("model", "")),
                            ("Model Basal", _settings.get("system_one", {}).get("model", "")),
                        ])
    except Exception as _error:
        mo.stop(True, mo.callout(mo.plain_text(str(_error)), kind="danger"))
    mo.vstack([
        mo.md("## Metadane zbioru\nZapisane podczas tworzenia zbioru. Puste pola nie zostały zapisane; "
              "nie są uzupełniane na podstawie bieżącej wersji kodu."),
        mo.ui.table(_details, selection=None, pagination=False, show_data_types=False,
                    wrapped_columns=["Wartość"]),
        mo.accordion({
            "Parametry uruchomienia": mo.json(dataset_metadata.get("parameters") or {}),
            "Wersje zbiorów wejściowych": mo.json(dataset_metadata.get("upstream_artifact_ids") or {}),
            "Konfiguracja ekstrakcji": mo.json(_settings),
            "Wszystkie zapisane metadane": mo.json(dataset_metadata),
        }),
    ])
    return (dataset_metadata,)


@app.cell
def _(mo, pl, scan_dataset):
    """Define a cached narrow read of the columns used by the report charts.

    args:
        mo: marimo cache decorator.
        pl: Polars query API.
        scan_dataset: Lazy scan for the selected path or S3 URI.
    returns:
        Report row loader cached per dataset location.
    """
    @mo.cache
    def load_report_rows(location):
        """Read only small target fields and court metadata, without judgment texts.

        args:
            location: Exact file path or S3 URI of a current-schema dataset.
        returns:
            One report row per judgment.
        """
        record = pl.col("selected_record_json")
        target = pl.col("target_json")
        court_name = record.str.json_path_match("$.division.court.name")
        return scan_dataset(location).select(
            pl.col("saos_id"),
            pl.col("judgment_date").str.slice(0, 4).cast(pl.Int32, strict=False).alias("year"),
            pl.col("target_total_pln").cast(pl.Float64).alias("target"),
            target.str.json_path_match("$.status").alias("target_status"),
            (target.str.json_path_match("$.target_matches.judgment").is_not_null()
             | target.str.json_path_match("$.target_matches.judgment-denial").is_not_null()).fill_null(False)
            .alias("target_matched"),
            target.str.json_path_match("$.target_matches.judgment.operative").eq("true").alias("operative"),
            target.str.json_path_match("$.target_matches.judgment.sentence.text").alias("target_sentence"),
            court_name.alias("court_name"),
            # Court names end with the locative city, e.g. "Sąd Okręgowy w Warszawie" or "we Wrocławiu".
            pl.coalesce(court_name.str.extract(r".* (we? .+)$"), court_name).alias("court_city"),
            record.str.json_path_match("$.division.court.type").alias("court_type"),
        ).collect(engine="streaming")

    return (load_report_rows,)


@app.cell
def _(escape, mo):
    """Render single-series bar and column charts as inline SVG without a plotting dependency.

    args:
        escape: Escape labels for literal HTML display.
        mo: Notebook HTML renderer.
    returns:
        Horizontal bar chart, vertical column chart and Polish number formatter.
    """
    series_color = "#338ced"

    def format_count(value):
        """Format an integer with Polish thousands spacing.

        args:
            value: Integer count.
        returns:
            Formatted text such as 42 816.
        """
        return f"{value:,}".replace(",", " ")

    def bar_chart(title, labels, values, total=None):
        """Compare categories with horizontal bars, a value label and a hover tooltip per bar.

        args:
            title: Chart heading.
            labels: Category names in display order.
            values: Judgment counts matching labels.
            total: Denominator for tooltip shares when only some categories are shown.
        returns:
            Accessible SVG chart.
        """
        total, peak = total or sum(values) or 1, max(values, default=0) or 1
        row, label_width, bar_space = 28, 250, 420
        bars = []
        for index, (label, value) in enumerate(zip(labels, values)):
            top = index * row
            width = max(2, bar_space * value / peak)
            tip = f"{label}: {format_count(value)} wyroków ({100 * value / total:.1f}%)".replace(".", ",")
            bars.append(
                f'<g><title>{escape(tip)}</title>'
                f'<rect x="0" y="{top}" width="{label_width + bar_space + 90}" height="{row}" fill="transparent"/>'
                f'<text x="{label_width - 8}" y="{top + 19}" text-anchor="end" fill="currentColor" font-size="14">{escape(label)}</text>'
                f'<rect x="{label_width}" y="{top + 5}" width="{width:.1f}" height="{row - 10}" rx="4" fill="{series_color}"/>'
                f'<text x="{label_width + width + 6:.1f}" y="{top + 19}" fill="currentColor" opacity="0.7" font-size="13">'
                f'{format_count(value)}</text></g>'
            )
        width, height = label_width + bar_space + 90, row * len(values)
        return mo.Html(
            f'<figure style="margin:0;min-width:0"><h4 style="font-size:16px">{escape(title)}</h4>'
            f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" '
            f'style="display:block;width:100%;max-width:{width}px">{"".join(bars)}</svg></figure>'
        )

    def column_chart(title, labels, values):
        """Show counts over ordered periods with vertical columns and a hover tooltip per column.

        args:
            title: Chart heading.
            labels: Period labels in chronological order.
            values: Judgment counts matching labels.
        returns:
            Accessible SVG chart.
        """
        peak = max(values, default=0) or 1
        column, plot_height, left, top = 24, 200, 56, 12
        width, height = left + column * len(values) + 8, top + plot_height + 28
        parts = [
            f'<line x1="{left}" x2="{width}" y1="{top + plot_height}" y2="{top + plot_height}" stroke="currentColor" opacity="0.3"/>',
            f'<line x1="{left}" x2="{width}" y1="{top}" y2="{top}" stroke="currentColor" opacity="0.12"/>',
            f'<text x="{left - 6}" y="{top + 5}" text-anchor="end" fill="currentColor" opacity="0.7" font-size="12">{format_count(peak)}</text>',
            f'<text x="{left - 6}" y="{top + plot_height + 4}" text-anchor="end" fill="currentColor" opacity="0.7" font-size="12">0</text>',
        ]
        for index, (label, value) in enumerate(zip(labels, values)):
            x = left + index * column
            bar_height = plot_height * value / peak
            parts.append(
                f'<g><title>{escape(f"{label}: {format_count(value)} wyroków")}</title>'
                f'<rect x="{x}" y="{top}" width="{column}" height="{plot_height}" fill="transparent"/>'
                f'<rect x="{x + 2}" y="{top + plot_height - bar_height:.1f}" width="{column - 4}" height="{bar_height:.1f}" '
                f'rx="3" fill="{series_color}"/></g>'
            )
            # Label every fifth period, plus the ends when they do not crowd a neighbouring label.
            if str(label).endswith(("0", "5")) or (
                index in (0, len(values) - 1)
                and not any(str(near).endswith(("0", "5")) for near in labels[max(0, index - 2):index + 3])
            ):
                parts.append(f'<text x="{x + column / 2}" y="{top + plot_height + 20}" text-anchor="middle" '
                             f'fill="currentColor" opacity="0.7" font-size="12">{escape(str(label))}</text>')
        return mo.Html(
            f'<figure style="margin:0;min-width:0"><h4 style="font-size:16px">{escape(title)}</h4>'
            f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" '
            f'style="display:block;width:100%;max-width:{width}px">{"".join(parts)}</svg></figure>'
        )

    return bar_chart, column_chart, format_count


@app.cell(hide_code=True)
def _(mo):
    """Open the selection and population chapter that contains the dataset charts.

    args:
        mo: marimo Markdown renderer.
    returns:
        None.
    """
    mo.md(r"""
### 4. Selekcja i populacja

- W wyniku przetwarzania część wyroków nie trafia do zbioru analitycznego.
- Zakres zbioru i populacja, której mogą dotyczyć wnioski.
- Pokrycie względem dostępnych statystyk, jeśli porównanie jest możliwe.
""")
    return


@app.cell
def _(mo, overview):
    """Read report descriptions written for the applied dataset version from data_report/txt/.

    args:
        mo: marimo Markdown renderer and notebook directory.
        overview: Submitted dataset selection.
    returns:
        Description loader for one report topic and the description directory.
    """
    text_directory = mo.notebook_dir() / "txt"

    def report_text(topic, prompt):
        """Show the saved description of a topic, or a prompt naming the file to write.

        args:
            topic: File name without extension, e.g. court_level.
            prompt: What the description should cover when it is not written yet.
        returns:
            Rendered Markdown.
        """
        # Descriptions refer to the numbers of one dataset version, so they are stored per dataset file.
        dataset = overview.value["path"].rstrip("/").rsplit("/", 1)[-1].removesuffix(".parquet")
        path = text_directory / dataset / f"{topic}.md"
        if path.is_file():
            return mo.md(path.read_text(encoding="utf-8"))
        return mo.md(f"> ✏️ **Do opisania** w pliku `txt/{dataset}/{topic}.md`: {prompt}")

    return report_text, text_directory


@app.cell
def _(SCHEMA, dataset_footer, load_report_rows, mo, overview):
    """Load the narrow report columns of the submitted dataset.

    args:
        SCHEMA: Current judgment schema required by the report queries.
        dataset_footer: Local or S3 Parquet metadata reader.
        load_report_rows: Cached narrow report reader.
        mo: marimo UI and display functions.
        overview: Submitted dataset selection.
    returns:
        Report rows and whether the dataset already contains target search results.
    """
    mo.stop(overview.value is None or not overview.value["path"],
            mo.md("*Wybierz zbiór i kliknij **Zastosuj**, aby zobaczyć analizę.*"))
    _path = overview.value["path"]
    if not dataset_footer(_path).schema.to_arrow_schema().equals(SCHEMA, check_metadata=False):
        mo.stop(True, mo.callout(mo.md("Analiza wymaga zbioru w bieżącym schemacie Parquet."), kind="warn"))
    with mo.status.spinner(title="Wczytywanie metadanych wyroków…"):
        report_rows = load_report_rows(_path)
    # collect_cases outputs have no target search results; every target field is empty there.
    has_targets = report_rows["target_status"].is_not_null().any()
    return has_targets, report_rows


@app.cell
def _(bar_chart, mo, pl, report_rows, report_text):
    """Show the distribution of judgments across court levels with its description.

    args:
        bar_chart: Horizontal category chart.
        mo: marimo UI and display functions.
        pl: Polars query API.
        report_rows: Report rows of the selected dataset.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    _levels = {"DISTRICT": "Sąd rejonowy", "REGIONAL": "Sąd okręgowy", "APPEAL": "Sąd apelacyjny"}
    _counts = (report_rows.group_by("court_type").len("wyroki")
               .with_columns(pl.col("court_type").replace_strict(_levels, default=pl.col("court_type")).alias("szczebel"))
               .sort("wyroki", descending=True).select("szczebel", "wyroki"))
    mo.vstack([
        mo.md("#### Szczebel sądu\nNajedź na słupek, aby zobaczyć liczbę i udział wyroków. "
              "Szczebel sądu nie jest tożsamy z instancją: sąd okręgowy orzeka w I lub II instancji."),
        bar_chart("Szczebel sądu", _counts["szczebel"].to_list(), _counts["wyroki"].to_list()),
        mo.accordion({"Tabela": mo.ui.table(_counts, selection=None)}),
        report_text("court_level", "udział sądów rejonowych, okręgowych i apelacyjnych oraz co z niego wynika dla populacji wyroków."),
    ])
    return


@app.cell
def _(column_chart, mo, pl, report_rows, report_text):
    """Show the distribution of judgments over judgment years with its description.

    args:
        column_chart: Chronological column chart.
        mo: marimo UI and display functions.
        pl: Polars query API.
        report_rows: Report rows of the selected dataset.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    _years = report_rows.group_by("year").len("wyroki").sort("year")
    _years = (pl.DataFrame({"year": range(_years["year"].min(), _years["year"].max() + 1)}, schema={"year": pl.Int32})
              .join(_years, on="year", how="left").fill_null(0))
    mo.vstack([
        mo.md("#### Rok wydania wyroku"),
        column_chart("Rok wydania wyroku", _years["year"].to_list(), _years["wyroki"].to_list()),
        mo.accordion({"Tabela": mo.ui.table(_years.rename({"year": "rok"}), selection=None)}),
        report_text("judgment_year", "w jakich latach skupiają się wyroki i czy rozkład w czasie może wpływać na wnioski."),
    ])
    return


@app.cell
def _(bar_chart, format_count, mo, report_rows, report_text):
    """Show the cities of the courts that issued the judgments with their description.

    args:
        bar_chart: Horizontal category chart.
        format_count: Polish integer formatter.
        mo: marimo UI and display functions.
        report_rows: Report rows of the selected dataset.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    _top = 15
    _cities = report_rows.group_by("court_city").len("wyroki").sort("wyroki", "court_city", descending=[True, False])
    # The remainder is reported as text so that one aggregate bar does not compress the city scale.
    _other = (f"Pozostałe {_cities.height - _top} miejscowości: "
              f"{format_count(int(_cities['wyroki'].slice(_top).sum()))} wyroków (pełna lista w tabeli)."
              if _cities.height > _top else "")
    mo.vstack([
        mo.md("#### Miejscowość sądu\nNazwy miejscowości podano w miejscowniku, tak jak w nazwie sądu (np. „w Warszawie”)."),
        bar_chart(f"Miejscowość sądu (top {_top})", _cities["court_city"].head(_top).to_list(),
                  _cities["wyroki"].head(_top).to_list(), total=report_rows.height),
        mo.md(_other),
        mo.accordion({"Tabela": mo.ui.table(_cities.rename({"court_city": "miejscowość (z nazwy sądu)"}),
                                            selection=None)}),
        report_text("court_city", "czy wyroki pochodzą równomiernie z całego kraju, czy dominują wybrane ośrodki."),
    ])
    return


@app.cell
def _(format_count, has_targets, mo, percentage_chart, pl, report_rows, report_text):
    """Show how many judgments keep a target amount and why the others lost it.

    args:
        format_count: Polish integer formatter.
        has_targets: Whether the dataset contains target search results.
        mo: marimo UI and display functions.
        percentage_chart: Presence/absence donut chart.
        pl: Polars query API.
        report_rows: Report rows of the selected dataset.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    _total = report_rows.height
    if not has_targets:
        _output = mo.callout(mo.md(
            f"Wybrany zbiór ma **{format_count(_total)}** wyroków, ale pochodzi z etapu **collect_cases**: "
            "kwot jeszcze nie wyszukano. Aby zobaczyć ten wykres i ocenę jakości kwoty, wybierz zbiór **find_targets**."
        ), kind="info")
    else:
        _with_target = report_rows["target"].is_not_null().sum()
        # Pipeline status values stay English in the data; only their display is translated.
        _reasons = {
            "no matching judgment sentence": "brak zdania z zasądzeniem",
            "appeal contains no new principal award": "apelacja bez nowego zasądzenia",
            "per-person award has an unresolved beneficiary group": "kwota na osobę bez ustalonej grupy uprawnionych",
            "Target amount does not fit the two-decimal Parquet column exactly": "kwota nie mieści się w formacie z dwoma miejscami po przecinku",
        }
        _statuses = (report_rows.filter(pl.col("target").is_null()).group_by("target_status").len("wyroki")
                     .sort("wyroki", descending=True)
                     .select(pl.col("target_status").replace(_reasons).alias("powód braku kwoty"), "wyroki"))
        _output = mo.vstack([
            mo.md(f"#### Ustalenie kwoty\nZbiór zawiera **{format_count(_total)}** wyroków. Kwotę "
                  f"ustalono dla **{format_count(_with_target)}** z nich."),
            mo.md("##### Pokrycie kwot\nDwa pierwsze wykresy liczone są ze wszystkich wyroków zbioru, "
                  "trzeci z wyroków z ustaloną kwotą."),
            mo.hstack([
                percentage_chart("Znaleziony fragment z kwotą", int(report_rows["target_matched"].sum()), _total),
                percentage_chart("Ustalona kwota łączna", _with_target, _total),
                percentage_chart("Kwota dodatnia wśród ustalonych", int((report_rows["target"] > 0).sum()),
                                 _with_target, present_label="Powyżej 0 zł", absent_label="0 zł"),
            ], widths="equal", wrap=False),
            mo.md("Fragment z kwotą to zdanie dopasowane do wzorców zasądzenia albo oddalenia powództwa w całości. "
                  "Fragment nie zawsze daje kwotę łączną, np. gdy kwota przypada na osobę, a liczby uprawnionych nie podano."),
            mo.md("**Dlaczego kwoty nie ustalono**"),
            mo.ui.table(_statuses, selection=None),
            report_text("target_retention", "jaka część wyroków zachowuje kwotę po jej wyszukaniu i jakie są główne przyczyny ubytku."),
        ])
    _output
    return


@app.cell
def _(escape, has_targets, mo, pl, report_text):
    """Summarise the saved target-quality review from the report assets once a dataset is applied.

    args:
        escape: Escape chart labels for literal HTML display.
        has_targets: Whether the applied dataset contains target search results; absent until a dataset is applied.
        mo: marimo UI, display functions and notebook directory.
        pl: Polars query API.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    mo.stop(not has_targets, mo.vstack([
        mo.md("#### Jakość ustalonej kwoty"),
        mo.callout(mo.md("Ocena jakości dotyczy zbioru **find_targets**; wybrany zbiór nie ma jeszcze wyszukanych kwot."),
                   kind="info"),
    ]))
    # The review was prepared once for the 2026-12-12 find_targets dataset and is only read here.
    _review = pl.read_csv(mo.notebook_dir() / "assets" / "target_quality_review.csv", infer_schema=False)
    _sampled = _review.filter(pl.col("sample") == "random")
    _random = _sampled.filter(pl.col("verdict") != "uncertain")

    def wilson_interval(correct, total):
        """Compute a share and its 95% Wilson interval, which stays within 0–1 for small samples.

        args:
            correct: Number of correct amounts.
            total: Number of decided amounts.
        returns:
            Share, lower bound and upper bound as fractions.
        """
        z, share = 1.96, correct / total
        centre = (share + z * z / (2 * total)) / (1 + z * z / total)
        margin = z * ((share * (1 - share) + z * z / (4 * total)) / total) ** 0.5 / (1 + z * z / total)
        return share, centre - margin, centre + margin

    def accuracy_chart(groups):
        """Draw the share of correct amounts per group as bars with 95% interval whiskers.

        args:
            groups: (label, correct, total) tuples in display order.
        returns:
            Accessible SVG chart with a hover tooltip per bar.
        """
        row, label_width, plot_width, top = 40, 150, 440, 8
        x = lambda share: label_width + plot_width * share
        height = top + row * len(groups) + 26
        parts = []
        for tick in (0, 0.25, 0.5, 0.75, 1):
            parts.append(
                f'<line x1="{x(tick)}" x2="{x(tick)}" y1="{top}" y2="{height - 22}" stroke="currentColor" '
                f'opacity="{0.3 if tick in (0, 1) else 0.12}"/>'
                f'<text x="{x(tick)}" y="{height - 6}" text-anchor="middle" fill="currentColor" opacity="0.7" '
                f'font-size="12">{100 * tick:.0f}%</text>'
            )
        for index, (label, correct, total) in enumerate(groups):
            share, low, high = wilson_interval(correct, total)
            middle = top + index * row + row / 2
            tip = f"{label}: {correct}/{total} poprawnych, {100 * share:.0f}% (95% CI: {100 * low:.0f}–{100 * high:.0f}%)"
            parts.append(
                f'<g><title>{escape(tip)}</title>'
                f'<rect x="0" y="{middle - row / 2}" width="{label_width + plot_width + 120}" height="{row}" fill="transparent"/>'
                f'<text x="{label_width - 10}" y="{middle + 5}" text-anchor="end" fill="currentColor" font-size="14">{escape(label)}</text>'
                f'<rect x="{label_width}" y="{middle - 10}" width="{max(2, plot_width * share):.1f}" height="20" rx="4" fill="#338ced"/>'
                f'<line x1="{x(low):.1f}" x2="{x(high):.1f}" y1="{middle}" y2="{middle}" stroke="currentColor" stroke-width="2"/>'
                f'<line x1="{x(low):.1f}" x2="{x(low):.1f}" y1="{middle - 6}" y2="{middle + 6}" stroke="currentColor" stroke-width="2"/>'
                f'<line x1="{x(high):.1f}" x2="{x(high):.1f}" y1="{middle - 6}" y2="{middle + 6}" stroke="currentColor" stroke-width="2"/>'
                f'<text x="{x(high) + 8:.1f}" y="{middle + 5}" fill="currentColor" font-size="13">'
                f'{100 * share:.0f}% ({correct}/{total})</text></g>'
            )
        width = label_width + plot_width + 120
        title = "Odsetek poprawnych kwot w losowej próbie (wąsy: 95% przedział ufności)"
        return mo.Html(
            f'<figure style="margin:0;min-width:0"><h4 style="font-size:16px">{escape(title)}</h4>'
            f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" '
            f'style="display:block;width:100%;max-width:{width}px">{"".join(parts)}</svg></figure>'
        )

    _parts = (_random.group_by("part").agg(
        pl.len().alias("ocenione"), (pl.col("verdict") == "correct").sum().alias("poprawne"))
        .sort("part"))
    _verdicts = {"correct": "poprawna", "wrong": "błędna", "uncertain": "niepewna"}
    _table = _sampled.select(
        pl.col("verdict").replace(_verdicts).alias("ocena"),
        pl.col("saos_id").alias("SAOS ID"),
        pl.col("part").alias("część wyroku"),
        pl.col("excerpt").alias("fragment wskazujący kwotę"),
        pl.col("extracted_total_pln").alias("odczytana kwota (zł)"),
        pl.col("expected_total_pln").alias("prawidłowa kwota (zł)"),
        pl.col("comment").alias("uwagi"),
    )
    _correct = int((_random["verdict"] == "correct").sum())
    mo.vstack([
        mo.md("#### Jakość ustalonej kwoty"),
        report_text("target_quality_intro", "skąd pochodzi ocena (plik `assets/target_quality_review.csv`), "
                    "jak ją przeprowadzono i jaki jest ogólny wynik."),
        accuracy_chart([*[(part, correct, total) for part, total, correct in _parts.iter_rows()],
                        ("razem", _correct, _random.height)]),
        mo.ui.table(_table, selection=None, page_size=20,
                    wrapped_columns=["fragment wskazujący kwotę", "uwagi"]),
    ])
    return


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
            Lazy counts, preview page and all matching IDs.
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
        return counts, sample, rows.select(pl.col("saos_id").cast(pl.String))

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
    def percentage_chart(title, present, total, present_label="Jest", absent_label="Brak"):
        """Show presence and absence against an explicit filtered-row denominator.

        args:
            title: Human-readable metric name.
            present: Number of rows satisfying the metric.
            total: Number of filtered dataset rows, independent of paging.
            present_label: Caption for the blue part.
            absent_label: Caption for the grey part.
        returns:
            Accessible donut chart with percentages and counts, or an empty-state label.
        """
        percentage = 100 * present / total if total else 0
        label = f"{percentage:.1f}%".replace(".", ",") if total else "—"
        present_share = f"{percentage:.1f}".replace(".", ",")
        absent_share = f"{100 - percentage:.1f}".replace(".", ",")
        lines = ([f"{present_label}: {present:,} / {total:,}".replace(",", "\u00a0") + f" ({present_share}%)",
                  f"{absent_label}: {total - present:,}".replace(",", "\u00a0") + f" ({absent_share}%)"]
                 if total else ["Brak pasujących wierszy — odsetek niedostępny."])
        summary = ". ".join(lines) + "."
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
            f'</svg><p style="font-size:16px;overflow-wrap:anywhere">{"<br>".join(escape(line) for line in lines)}</p></section>'
        )

    return (percentage_chart,)


@app.cell
def _(mo):
    """Outline the analysis sections to be completed with the selected dataset.

    args:
        mo: marimo Markdown renderer.
    returns:
        Rendered report section.
    """
    mo.md(r"""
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


@app.cell
def _(mo, open_dataset, overview, overview_queries, pl):
    """Run the overview only on submitted filter values.

    args:
        mo: marimo UI and display functions.
        open_dataset: Local or S3 file validator and lazy scanner.
        overview: Apply form.
        overview_queries: Lazy overview query builder.
        pl: Polars query API.
    returns:
        Lazy scan and selectable compact table for follow-up judgment inspection.
    """
    mo.stop(overview.value is None)
    try:
        path, dataset = open_dataset(overview.value["path"])
        counts, sample, matching_ids = pl.collect_all(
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
        mo.md("## Przegląd przefiltrowanych wyroków"),
        mo.Html("<div class='dataset-path' style='min-width:0;max-width:100%'>"
                + mo.plain_text(str(path)).text + "</div>"),
        mo.ui.table(counts.rename({
            "judgments": "wyroki", "missing_targets": "bez kwoty", "zero_targets": "kwota 0 zł",
            "matched_targets": "znaleziony fragment", "amounts_present": "kwota ustalona",
        }), selection=None),
        mo.md(f"### Pasujące wyroki — strona {overview.value.get('page', 1)} "
              f"z {max(1, (counts['judgments'][0] + int(overview.value.get('page_size', 50)) - 1) // int(overview.value.get('page_size', 50)))}"),
        mo.md("Zmień **Stronę** lub **Wierszy na stronę** powyżej i kliknij **Zastosuj**. Wiersze są w kolejności z pliku."),
        mo.md("Widoczne są wszystkie zapisane kolumny; komórki z tekstem i JSON pokazują pierwsze 100 znaków. "
              "Zaznacz wiersz i kliknij **Pokaż wyrok** poniżej, aby zobaczyć całą treść."),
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
    judgment = mo.ui.text(value=_identifier, label="ID wyroku — zaznaczony powyżej lub wpisz inny").form(
        submit_button_label="Pokaż wyrok", on_change=set_judgment_id,
    )
    previous_judgment = mo.ui.button(
        label="Poprzedni wyrok", disabled=_previous_id is None,
        on_click=lambda _: set_judgment_id(_previous_id),
    )
    next_judgment = mo.ui.button(
        label="Następny wyrok", disabled=_next_id is None,
        on_click=lambda _: set_judgment_id(_next_id),
    )
    mo.vstack([
        mo.md("## Podgląd wyroku\nZaznacz wiersz powyżej lub wpisz ID. "
              "**Poprzedni wyrok** i **Następny wyrok** od razu otwierają sąsiednie przefiltrowane wyroki, także z innych stron tabeli."),
        mo.hstack([
            judgment,
            mo.vstack([previous_judgment, next_judgment], align="end"),
        ], align="end", justify="space-between", wrap=False),
        mo.md(f"Wyrok {_position + 1} z {len(navigation_ids)} pasujących."
              if _position is not None else "Ten wyrok nie pasuje do bieżących filtrów albo żaden wyrok nie pasuje."),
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
        mo.stop(result.is_empty(), mo.callout(f"Wyroku {identifier} nie ma w wybranym zbiorze."))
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
        mo.md(f"### Wyrok {identifier}"),
        mo.json(row),
        mo.ui.tabs({
            label: mo.Html(
                '<div class="judgment-full-text" style="white-space:pre-wrap;overflow-wrap:anywhere;'
                'word-break:normal;width:100%;max-width:100%;min-width:0;box-sizing:border-box;'
                'font-family:system-ui,sans-serif;font-size:18px;line-height:1.65;text-align:left;">'
                + escape(content) + '</div>'
            ) if content is not None else mo.md("Brak znormalizowanego tekstu." if label == "Treść wyroku"
                                               else f"Brak części: {label.lower()}.")
            for label, content in (("Treść wyroku", text), ("Sentencja", ruling), ("Uzasadnienie", reasoning))
        } | {
            "Wybrany rekord": mo.json(selected_record) if selected_record is not None else mo.md("Brak wybranego rekordu."),
            "Kwota": mo.json(target) if target is not None else mo.md("Brak zapisanych szczegółów kwoty."),
            "Cechy i źródła": mo.vstack([
                mo.md("Zapisane fragmenty i oceny wskazują ten sam tekst wyroku przez pozycje `start`/`end`. "
                      "Odpowiedzi i wyniki ocen są pokazane tak, jak je zapisano."),
                mo.json(features),
            ]) if features is not None else mo.md("Brak zapisanych szczegółów cech."),
        }).style({"width": "100%", "max-width": "100%", "min-width": "0"}),
    ]).style({"width": "100%", "max-width": "100%", "min-width": "0"})


if __name__ == "__main__":
    app.run()
