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
    import math
    import os
    from html import escape
    from datetime import datetime, timezone
    from pathlib import Path

    import marimo as mo
    import polars as pl
    import pyarrow.parquet as pq

    from saos_dataset.storage.parquet import HISTORICAL_SCHEMAS, SCHEMA, normalize_legacy_row

    return HISTORICAL_SCHEMAS, Path, SCHEMA, datetime, escape, json, math, mo, normalize_legacy_row, os, pl, pq, timezone


@app.cell
def _(mo):
    """Set a clear heading scale: parts, numbered chapters, subsections and minor headings.

    args:
        mo: marimo HTML renderer.
    returns:
        Page-wide heading styles.
    """
    # marimo's theme renders h4 and h5 at body size, which hides the report hierarchy.
    mo.Html("""
    <style>
    .markdown h1 { font-size: 2.1rem !important; }
    .markdown h2 { font-size: 1.65rem !important; font-weight: 500 !important; margin-top: 2.6rem !important;
                   padding-bottom: 0.35rem; border-bottom: 1px solid rgba(127, 127, 127, 0.35); }
    .markdown h3 { font-size: 1.35rem !important; font-weight: 500 !important; margin-top: 2rem !important; }
    .markdown h4 { font-size: 1.1rem !important; font-weight: 600 !important; margin-top: 1.4rem !important; }
    .markdown h5 { font-size: 1rem !important; font-weight: 600 !important; font-style: italic; }
    </style>
    """)
    return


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

## Część I. Projekt badania

Celem projektu jest oszacowanie kwoty zadośćuczynienia na podstawie informacji o sprawie. Raport opisuje dane z SAOS oraz sposób odczytywania z wyroków kwoty i okoliczności zdarzenia.

### 1. Pytanie badawcze

**Czy dane zawarte w bazie SAOS pozwalają oszacować kwoty zadośćuczynień na podstawie informacji o sprawie?**

Przepisy nie podają sposobu wyliczenia zadośćuczynienia. Sąd przyznaje „odpowiednią sumę” (art. 445 § 1, art. 446 § 4 i art. 448 k.c., a w procesie karnym art. 46 § 1 k.k.), a jej wysokość ustala na podstawie okoliczności konkretnej sprawy. Poszkodowani, pełnomocnicy i ubezpieczyciele mogą więc oszacować roszczenie przede wszystkim przez porównanie z wcześniejszymi wyrokami. Model uczony na opublikowanych orzeczeniach mógłby takie porównanie usystematyzować, pod warunkiem że z wyroków da się wiarygodnie odczytać kwotę i opis krzywdy. Co więcej, odpowiednio przygotowany potok predykcji pozwoliłby samodzielnie opisać okoliczności nowej sprawy, które w tej pracy pełnią rolę cech, i na tej podstawie otrzymać szacunek kwoty. Takie podejście mogłoby uczynić wstępne szacowanie roszczenia wygodniejszym niż ręczne przeszukiwanie orzecznictwa.

Na tym etapie twierdzenie jest opisowe: dotyczy pokrycia i jakości danych. W pracy sprawdza się, jaką część orzecznictwa obejmują wyroki z SAOS i jak często automatyczny odczyt kwoty oraz cech sprawy jest zgodny z odczytem ręcznym.

Zakres pytania określają cztery składniki: jednostka analizy, populacja, mierzone wielkości i porównanie.

- **Jednostka** — pojedynczy wyrok.
- **Populacja docelowa** — wszystkie wyroki polskich sądów powszechnych (rejonowych, okręgowych i apelacyjnych), cywilne i karne, w których rozstrzygano o zadośćuczynieniu.
- **Populacja badana** — wyroki z tej populacji opublikowane w Systemie Analizy Orzeczeń Sądowych (SAOS) i wydane od kwietnia 1999 r. do listopada 2026 r., choć sprzed 2012 r. pochodzą tylko pojedyncze wyroki. W tym okresie zmieniały się ceny i praktyka zasądzania, więc kwoty, które są zmienną celu, nie są wprost porównywalne między latami. Model uczony na tych danych będzie musiał uwzględnić czas wydania wyroku (zob. pkt 2).
- **Wielkości** — odsetek wyroków z ustaloną kwotą i dostępnymi informacjami o sprawie oraz zgodność odczytu automatycznego z ręcznym na próbie.
- **Porównanie** — kompletność i zgodność odczytu między szczeblami sądów, okresami i grupami spraw.

### 2. Wstępny plan analiz

Analizy przebiegają w dwóch etapach. Najpierw ocenia się dane surowe: sprawdza się, jaka część pobranych wyroków jeszcze przed automatycznym odczytem zawiera kwotę zapisaną w PLN i opis okoliczności sprawy. Następnie ocenia się dane przetworzone: ile wyroków odpada na kolejnych etapach przetwarzania i z jakich powodów, jak kompletne są odczytane informacje o sprawie oraz jak często automatyczny odczyt kwoty zadośćuczynienia i cech opisujących okoliczności zdarzenia zgadza się z odczytem ręcznym na próbie wyroków.

Zbiór nada się do dalszej analizy, jeżeli informacje o sprawie będą w większości kompletne, odczyt automatyczny zgodny z ręcznym bądź możliwy do poprawienia w kolejnym, zautomatyzowanym kroku, a błędy nie skupią się w jednym szczeblu sądu ani okresie. Błędy skupione w jednej grupie zmieniałyby skład zbioru, a nie wyłącznie jego liczebność.

Odpowiedź podważałby duży odsetek wyroków bez opisu krzywdy, niska zgodność odczytu kwoty albo błędy skupione w jednej grupie wyroków, np. w orzeczeniach sądów drugiej instancji.

**Zagrożenia i sposoby ich sprawdzenia**

- **Wyciek informacji o rozstrzygnięciu.** Uzasadnienie powstaje po wydaniu wyroku, a sąd pisze je z myślą o podjętym już rozstrzygnięciu: dobiera i opisuje fakty tak, aby uzasadniały przyznaną kwotę. Opis krzywdy odczytany z uzasadnienia może więc pośrednio ujawniać wynik sprawy. Sprawdzenie: cechy pochodzą z ustaleń faktycznych, fragmenty z kwotami i oceną wyniku są odrzucane, a próba cytatów jest przeglądana ręcznie.
- **Błąd pomiaru kwoty.** Kwota odczytana z uzasadnienia, zwłaszcza w wyrokach sądów odwoławczych, może pochodzić z wcześniejszego etapu sprawy. Sprawdzenie: ręczna ocena losowej próby kwot, osobno dla sentencji i uzasadnienia.
- **Zmiany kwot w czasie.** Większość wyroków zapadła przed wysoką inflacją lat 2022–2023. Sprawdzenie: rozkład wyroków w czasie i porównanie kwot po przeliczeniu na ceny stałe (zob. 4.3 i 4.6).
- **Powiązane wyroki.** Ta sama sprawa może występować jako wyrok pierwszej i drugiej instancji. Losowy podział na zbiór uczący i testowy umieściłby te same fakty w obu. Sprawdzenie: łączenie wyroków po sygnaturach akt i podział grupowy.
- **Selekcja publikacyjna.** O publikacji w SAOS decydują sądy, więc struktura zbioru może odbiegać od ogółu spraw. Sprawdzenie: opis struktury zbioru według szczebli sądów i lat wydania wyroków (zob. 4.2 i 4.3).

Liczebności podano w tabelach pod wykresami, a przy ocenie poprawności kwoty także przedział ufności.

Jeżeli dane okażą się wystarczające, w artykule powstanie model regresji przewidujący kwotę zadośćuczynienia na podstawie opisu zdarzenia, krzywdy i jej skutków oraz cech sądu, bez fragmentów ujawniających kwotę. Wyroki z tej samej sprawy trafią do jednego podzbioru (podział grupowy), a przekształcenia cech zostaną dopasowane wyłącznie na zbiorze uczącym. Model zostanie porównany z prostymi regułami bazowymi, czyli medianą kwot w całym zbiorze uczącym oraz w grupach według szczebla sądu i roku wyroku. Miarami będą średni błąd bezwzględny (MAE) i pierwiastek błędu średniokwadratowego (RMSE) na zbiorze testowym.

## Część II. Dane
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

#### 3.1. Pobranie danych

Źródłem orzeczeń jest SAOS. Przez API wyszukiwane są wyroki sądów powszechnych z zadanego przedziału dat, zawierające słowo „zadośćuczynienie” w dowolnej formie. To szeroki filtr: wyniki obejmują też wyroki, w których zadośćuczynienie pojawia się tylko marginalnie. Dla każdego wyniku pobierana jest pełna treść wyroku, a metadane sądów i wydziałów pochodzą z osobnego zasobu SAOS.

Dane pobiera notatnik `notebooks/run_pipeline.py`. Datę pobrania i dokładne parametry zapytania każdego zbioru podaje panel metadanych poniżej.

Jednostką analizy jest pojedynczy wyrok o identyfikatorze `saos_id`. Jedna sprawa może występować w zbiorze kilka razy, np. jako wyrok sądu pierwszej i drugiej instancji. Pojedyncze wyroki nie są łączone w sprawy. Powiązania między nimi można odtworzyć z sygnatur akt i odwołań w treści, co trzeba uwzględnić przy podziale na zbiór uczący i testowy. Przebieg pobierania danych pokazuje schemat poniżej.
"""),
        mo.image(_assets / "saos-pobranie.png", alt="Pobieranie wyroków i metadanych z API SAOS do surowych plików JSON", width=403),
        mo.md(r"""
#### 3.2. Przetwarzanie danych

Z treści wyroków odczytuje się osobno kwotę i cechy sprawy. Rozdzielenie tych kroków pozwala przede wszystkim ocenić osobno dokładność rozwiązań zastosowanych na każdym etapie.

##### 3.2.1. Ustalenie kwoty zadośćuczynienia

Na listę kandydatów trafiają kwoty zapisane liczbowo w PLN, znalezione w zdaniach lub fragmentach zdań zawierających określone rdzenie słów, np. „zasądz”, „żąd” lub „wypłac”. Każdą z nich ocenia się osobno na podstawie krótkiego fragmentu tekstu wokół zapisu kwoty. Jedno zdanie może bowiem zawierać zarówno kwotę żądaną, jak i przyznaną.

Do oceny służą m.in. dwie grupy zdań wzorcowych:

- **Wzorce zasądzenia** obejmują sformułowania, w których sąd przyznaje świadczenie w bieżącym rozstrzygnięciu, np. „zasądza od pozwanego na rzecz powoda kwotę 100 zł”.
- **Wzorce dla kwot o innej roli** obejmują m.in. żądania stron, wcześniejsze wypłaty, koszty procesu i odsetki, np. „powód wnosi o zasądzenie kwoty 100 zł” lub „ubezpieczyciel wypłacił poszkodowanemu 100 zł”.

Otoczenie kwoty i zdania wzorcowe zamienia się na wektory modelem `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` i porównuje za pomocą podobieństwa cosinusowego.

1. **Sprawdzenie innych ról.** Jeżeli podobieństwo do któregokolwiek wzorca tej grupy przekracza 0,85, kwoty nie uznaje się za zasądzoną.
2. **Sprawdzenie zasądzenia.** Pozostałe fragmenty, które mogą dotyczyć bieżącego rozstrzygnięcia, porównywane są ze wzorcami zasądzenia. Do ustalenia kwoty wykorzystuje się dopasowania powyżej tego samego progu. Wartość odczytywana jest z oryginalnego tekstu wyroku. Konfiguracja wzorców i progu: `configs/dataset/processing/targets.yaml`.

##### 3.2.2. Wyznaczenie cech sprawy

Model językowy `Remek/basal-2.0-4.5B` wyszukuje w ustaleniach faktycznych sądu fragmenty o przyczynie szkody, samej szkodzie lub krzywdzie oraz czynnościach, które stały się utrudnione albo niemożliwe. Gdy nagłówka ustaleń faktycznych nie da się rozpoznać, przeszukuje się uzasadnienie. Każdej cesze odpowiada osobne pytanie, a wartością cechy jest cytat ze wskazanych zdań wyroku.

W drugim kroku Basal ocenia, czy cytat opisuje fakty, odpowiada na pytanie o daną cechę i dotyczy osoby dochodzącej roszczenia, a nie np. jej krewnych. Spełnienie każdego z tych warunków model określa liczbowo, a fragmenty z wynikiem poniżej ustalonego progu są odrzucane. Wyrok bez przyjętego opisu krzywdy nie trafia do zbioru analitycznego.

Rok wydania wyroku i szczebel sądu pochodzą z metadanych SAOS, a liczba uprawnionych z sentencji. Wielkość miejscowości sądu pochodzi z obecnych danych Głównego Urzędu Geodezji i Kartografii (GUGiK), a nie z roku wydania wyroku. Do zbioru analitycznego trafiają tylko wyroki z ustaloną kwotą i opisem szkody potwierdzonym w tekście.
"""),
        mo.image(_assets / "saos-przeplyw-rekordow.png", alt="Przetwarzanie surowych rekordów JSON i ścieżki odrzucenia", width=524),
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
    # Controls sit in neutral panels so they are not read as report sections.
    mo.callout(mo.vstack([
        mo.md("**Źródło zbiorów danych**\n\nWskaż lokalny katalog lub `s3://bucket/prefix` i kliknij **Przeglądaj / odśwież**."),
        directory_form,
    ]), kind="neutral")
    return directory_form, initial_directory, project_root


@app.cell
def _(dataset_footer, escape, json, mo, report_dataset):
    """Show the selected artifact's recorded provenance before judgment tables.

    args:
        escape: HTML escaping for literal metadata values.
        dataset_footer: Local or S3 Parquet metadata reader.
        json: Saved footer metadata decoder.
        mo: Notebook tables and expandable details.
        report_dataset: Chapter 4 dataset dropdown.
    returns:
        Saved metadata dictionary for the selected dataset.
    """
    mo.stop(not report_dataset.value)
    try:
        _path = report_dataset.value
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
    mo.callout(mo.vstack([
        mo.md("**Metadane zbioru do rozdziału 4**"),
        # A plain two-column table avoids the empty filler column of the interactive table widget.
        mo.Html('<table style="border-collapse:collapse;font-size:14px;line-height:1.5">' + "".join(
            f'<tr style="border-bottom:1px solid rgba(127,127,127,0.25)">'
            f'<td style="padding:4px 16px 4px 0;opacity:0.75;white-space:nowrap;vertical-align:top">{escape(_row["Pole"])}</td>'
            f'<td style="padding:4px 0;overflow-wrap:anywhere">{escape(str(_row["Wartość"]))}</td></tr>'
            for _row in _details) + "</table>"),
        mo.accordion({
            "Parametry uruchomienia": mo.json(dataset_metadata.get("parameters") or {}),
            "Wersje zbiorów wejściowych": mo.json(dataset_metadata.get("upstream_artifact_ids") or {}),
            "Konfiguracja ekstrakcji": mo.json(_settings),
            "Wszystkie zapisane metadane": mo.json(dataset_metadata),
        }),
    ]), kind="neutral")
    return (dataset_metadata,)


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
def _(SCHEMA, dataset_files, dataset_footer, json, mo):
    """Build dataset dropdowns with a preselected default and footer-only summaries.

    args:
        SCHEMA: Current judgment schema required by the report queries.
        dataset_files: Readable labels and paths found under the chosen directory.
        dataset_footer: Local or S3 Parquet metadata reader.
        json: Provenance decoder.
        mo: marimo UI and display functions.
    returns:
        Default dataset file names, dropdown builder and dataset summary renderer.
    """
    # Report texts and default selections refer to these dataset versions.
    default_files = {
        "chapter_4": "2026-12-12_17-36-44Z_s3_find_targets_1999-04-08_to_2026-11-19.parquet",
        "basal": "2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01.parquet",
        "reviewed": "2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01.parquet",
    }

    def dataset_dropdown(default_file, label):
        """Offer every listed dataset, preselecting the one with the given file name when it is listed.

        args:
            default_file: File name of the dataset chosen by default.
            label: Dropdown label.
        returns:
            Dropdown mapping readable labels to exact paths.
        """
        default = next((name for name, path in dataset_files.items() if path.endswith("/" + default_file)), None)
        return mo.ui.dropdown(dataset_files, value=default, label=label, full_width=True)

    def dataset_summary(location):
        """Describe a chosen dataset from its footer without reading judgment rows.

        args:
            location: Exact path or S3 URI, or None when nothing is chosen.
        returns:
            Markdown line, or a callout for a missing or incompatible dataset.
        """
        if not location:
            return mo.md("*Wybierz zbiór.*")
        try:
            footer = dataset_footer(location)
            if not footer.schema.to_arrow_schema().equals(SCHEMA, check_metadata=False):
                raise ValueError("Analiza wymaga zbioru w bieżącym schemacie Parquet.")
            stage = json.loads((footer.metadata or {}).get(b"saos.provenance", b"{}")).get("stage", "nieznany")
        except Exception as error:
            return mo.callout(mo.plain_text(str(error)), kind="warn")
        rows = f"{footer.num_rows:,}".replace(",", "\u00a0")
        return mo.md(f"Wybrany zbiór: `{location.rsplit('/', 1)[-1]}` — etap **{stage}**, {rows} wierszy.")

    return dataset_dropdown, dataset_summary, default_files


@app.cell
def _(dataset_dropdown, default_files, mo):
    """Choose the dataset described by chapter 4: Marcin's find_targets output of 2026-12-12 by default.

    args:
        dataset_dropdown: Dropdown builder with a preselected default.
        default_files: Default dataset file names.
        mo: marimo UI and display functions.
    returns:
        Chapter 4 dataset dropdown.
    """
    report_dataset = dataset_dropdown(default_files["chapter_4"],
                                      "Zbiór (od najnowszego)")
    mo.callout(mo.vstack([
        mo.md("**Zbiór danych do rozdziału 4**\n\nNotatnik tylko odczytuje zapisane dane i nie uruchamia przetwarzania."),
        report_dataset,
    ]), kind="neutral")
    return (report_dataset,)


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
            f'<figure style="margin:0;min-width:0"><figcaption style="font-size:14px;font-weight:600;opacity:0.85;margin:12px 0 6px">{escape(title)}</figcaption>'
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
            f'<figure style="margin:0;min-width:0"><figcaption style="font-size:14px;font-weight:600;opacity:0.85;margin:12px 0 6px">{escape(title)}</figcaption>'
            f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" '
            f'style="display:block;width:100%;max-width:{width}px">{"".join(parts)}</svg></figure>'
        )

    def plain_table(frame):
        """Render a small table as plain HTML, sized to its columns rather than the page width.

        args:
            frame: Polars DataFrame with display-ready column names.
        returns:
            HTML table; numbers are right-aligned and formatted with Polish thousands spacing.
        """
        cell = "padding:4px 16px 4px 0;border-bottom:1px solid rgba(127,127,127,0.25)"

        def shown(value):
            """Format one cell value.

            args:
                value: Raw cell value.
            returns:
                Escaped text and its alignment.
            """
            if isinstance(value, int) and not isinstance(value, bool):
                # Polish typography groups thousands from five digits, which also keeps years like 2012 intact.
                return (format_count(value) if abs(value) >= 10_000 else str(value)), "right"
            return escape("" if value is None else str(value)), "left"

        header = "".join(f'<th style="{cell};text-align:left;opacity:0.75;font-weight:600">{escape(name)}</th>'
                         for name in frame.columns)
        rows = "".join("<tr>" + "".join(f'<td style="{cell};text-align:{align}">{text}</td>'
                                        for text, align in map(shown, row)) + "</tr>" for row in frame.iter_rows())
        return mo.Html(f'<table style="border-collapse:collapse;font-size:14px;line-height:1.5">'
                       f'<tr>{header}</tr>{rows}</table>')

    return bar_chart, column_chart, format_count, plain_table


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
""")
    return


@app.cell
def _(default_files, mo, report_dataset):
    """Read report descriptions written for the default dataset versions from data_report/txt/.

    args:
        default_files: Default dataset file names.
        mo: marimo Markdown renderer and notebook directory.
        report_dataset: Chapter 4 dataset dropdown.
    returns:
        Generic description loader and the chapter 4 description loader.
    """
    text_directory = mo.notebook_dir() / "txt"

    def described_text(location, default_file, topic, prompt):
        """Show a topic description written for the default dataset, or a prompt naming the file to write.

        args:
            location: Selected dataset path or S3 URI, or None.
            default_file: File name of the dataset the description refers to.
            topic: Description file name without extension, e.g. 5_record_flow.
            prompt: What the description should cover when it is not written yet.
        returns:
            Rendered Markdown, empty for any dataset other than the default one.
        """
        # Descriptions refer to the numbers of one dataset version, so other datasets show charts without text.
        if not location or location.rstrip("/").rsplit("/", 1)[-1] != default_file:
            return mo.md("")
        dataset = default_file.removesuffix(".parquet")
        path = text_directory / dataset / f"{topic}.md"
        if path.is_file():
            return mo.md(path.read_text(encoding="utf-8"))
        return mo.md(f"> ✏️ **Do opisania** w pliku `data_report/txt/{dataset}/{topic}.md`: {prompt}")

    def report_text(topic, prompt):
        """Show a chapter 4 description for the default find_targets dataset.

        args:
            topic: Description file name without extension, e.g. court_level.
            prompt: What the description should cover when it is not written yet.
        returns:
            Rendered Markdown.
        """
        return described_text(report_dataset.value, default_files["chapter_4"], topic, prompt)

    return described_text, report_text


@app.cell
def _(SCHEMA, dataset_footer, default_files, load_report_rows, mo, report_dataset):
    """Load the narrow report columns of the submitted dataset.

    args:
        SCHEMA: Current judgment schema required by the report queries.
        dataset_footer: Local or S3 Parquet metadata reader.
        default_files: Default dataset file names.
        load_report_rows: Cached narrow report reader.
        mo: marimo UI and display functions.
        report_dataset: Chapter 4 dataset dropdown.
    returns:
        Report rows and whether the dataset already contains target search results.
    """
    mo.stop(not report_dataset.value,
            mo.md("*Wybierz zbiór, aby zobaczyć analizę.*"))
    _path = report_dataset.value
    # Chapter 4 text, charts, tables and the target review describe only this find_targets dataset.
    _chapter_file = default_files["chapter_4"]
    mo.stop(_path.rsplit("/", 1)[-1] != _chapter_file, mo.callout(mo.md(
        f"Rozdział 4 opisuje wyłącznie zbiór `{_chapter_file}` (find_targets z 12 grudnia 2026 r.). "
        "Wybierz go powyżej, aby zobaczyć wykresy, tabele i opisy tego rozdziału."
    ), kind="info"))
    if not dataset_footer(_path).schema.to_arrow_schema().equals(SCHEMA, check_metadata=False):
        mo.stop(True, mo.callout(mo.md("Analiza wymaga zbioru w bieżącym schemacie Parquet."), kind="warn"))
    with mo.status.spinner(title="Wczytywanie metadanych wyroków…"):
        report_rows = load_report_rows(_path)
    # collect_cases outputs have no target search results; every target field is empty there.
    has_targets = report_rows["target_status"].is_not_null().any()
    return has_targets, report_rows


@app.cell
def _(mo, report_rows, report_text):
    """Describe the selection chain from a court case to a record of the chapter 4 dataset.

    args:
        mo: marimo UI and display functions.
        report_rows: Chapter 4 rows; the section follows the same dataset gate as the charts.
        report_text: Description loader for the chapter 4 dataset.
    returns:
        None.
    """
    mo.stop(report_rows is None)
    mo.vstack([
        mo.md("#### 4.1. Łańcuch selekcji"),
        report_text("selection_chain", "kolejne etapy od wpływu sprawy do sądu do rekordu w zbiorze, z podziałem na selekcję "
                    "wprowadzoną przez sądy i SAOS oraz przez filtry zastosowane w pracy."),
    ])
    return


@app.cell
def _(bar_chart, mo, pl, plain_table, report_rows, report_text):
    """Show the distribution of judgments across court levels with its description.

    args:
        plain_table: Plain HTML table renderer.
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
        mo.md("#### 4.2. Szczebel sądu\nWykres przedstawia liczbę wyroków w zbiorze według szczebla sądu, który je wydał. "
              "Szczebel sądu nie jest tożsamy z instancją: sąd okręgowy orzeka w I lub II instancji."),
        bar_chart("Szczebel sądu", _counts["szczebel"].to_list(), _counts["wyroki"].to_list()),
        mo.accordion({"Tabela": plain_table(_counts)}),
        report_text("court_level", "udział sądów rejonowych, okręgowych i apelacyjnych oraz co z niego wynika dla populacji wyroków."),
    ])
    return


@app.cell
def _(column_chart, mo, pl, plain_table, report_rows, report_text):
    """Show the distribution of judgments over judgment years with its description.

    args:
        plain_table: Plain HTML table renderer.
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
        mo.md("#### 4.3. Rok wydania wyroku"),
        column_chart("Rok wydania wyroku", _years["year"].to_list(), _years["wyroki"].to_list()),
        mo.accordion({"Tabela": plain_table(_years.rename({"year": "rok"}))}),
        report_text("judgment_year", "w jakich latach skupiają się wyroki i czy rozkład w czasie może wpływać na wnioski."),
    ])
    return


@app.cell
def _(mo, os, project_root):
    """Define a cached conversion of locative court seats to nominative city names from the GUGiK register.

    args:
        mo: marimo cache decorator.
        os: Environment lookup for the locality snapshot directory.
        project_root: Repository root for the default snapshot directory.
    returns:
        Locative-to-nominative name converter.
    """
    @mo.cache
    def nominative_cities(locatives):
        """Find the nominative name of each court seat, preferring the most populous town among namesakes.

        args:
            locatives: Tuple of seat names in the locative case, e.g. ("Warszawie", "Pile").
        returns:
            Mapping from each locative name to its nominative name; unmatched names stay unchanged.
        """
        import re

        import morfeusz2

        from saos_dataset.storage.localities import load_localities

        # The processing pipeline keeps the GUGiK snapshot here; a missing snapshot is downloaded once.
        rows, _ = load_localities(os.getenv("LOCALITIES_PATH") or project_root / "tmp" / "gugik")
        morphology = morfeusz2.Morfeusz()
        lemma_cache = {}

        def lemmas(token):
            """Return a token with all its Morfeusz base forms, case-folded.

            args:
                token: One word of a place name.
            returns:
                Set of the token and its base forms.
            """
            if token not in lemma_cache:
                lemma_cache[token] = {token.casefold()} | {
                    analysis[2][1].split(":")[0].casefold() for analysis in morphology.analyse(token)}
            return lemma_cache[token]

        tokens = lambda name: re.split(r"[\s-]+", name.strip())
        names = {}
        for locative in locatives:
            words = [lemmas(word) for word in tokens(locative)]
            # Compare base forms on both sides, so adjectives (Suchej → Sucha) and hyphenated names match too.
            candidates = [row for row in rows if len(tokens(row["NAZWA"])) == len(words)
                          and all(lemmas(part) & options for part, options in zip(tokens(row["NAZWA"]), words))]
            if not candidates:
                # Renamed seats such as Stargard Szczeciński → Stargard keep only their first word.
                candidates = [row for row in rows if len(tokens(row["NAZWA"])) == 1 and row["RODZAJ"] == "miasto"
                              and lemmas(row["NAZWA"]) & words[0]]
            # Court seats are towns, so a town wins over villages of the same name and the largest town wins over others.
            best = max(candidates, key=lambda row: (row["RODZAJ"] == "miasto", row["LICZBAMIESZKANCOW"] or 0), default=None)
            names[locative] = best["NAZWA"] if best else locative
        return names

    return (nominative_cities,)


@app.cell
def _(bar_chart, format_count, mo, nominative_cities, pl, plain_table, report_rows, report_text):
    """Show the cities of the courts that issued the judgments with their description.

    args:
        bar_chart: Horizontal category chart.
        format_count: Polish integer formatter.
        mo: marimo UI and display functions.
        nominative_cities: Locative-to-nominative seat name converter.
        pl: Polars expressions.
        plain_table: Plain HTML table renderer.
        report_rows: Report rows of the selected dataset.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    _top = 15
    _seats = report_rows["court_city"].str.replace(r"^we? ", "")
    _names = nominative_cities(tuple(sorted(_seats.drop_nulls().unique().to_list())))
    _cities = (pl.DataFrame({"miasto": _seats.replace(_names)}).group_by("miasto").len("wyroki")
               .sort("wyroki", "miasto", descending=[True, False]))
    # The remainder is reported as text so that one aggregate bar does not compress the city scale.
    _other = (f"Pozostałe {_cities.height - _top} miejscowości: "
              f"{format_count(int(_cities['wyroki'].slice(_top).sum()))} wyroków (pełna lista w tabeli)."
              if _cities.height > _top else "")
    mo.vstack([
        mo.md("#### 4.4. Miejscowość sądu"),
        bar_chart(f"Miejscowość sądu (top {_top})", _cities["miasto"].head(_top).to_list(),
                  _cities["wyroki"].head(_top).to_list(), total=report_rows.height),
        mo.md(_other),
        mo.accordion({"Tabela": plain_table(_cities.rename({"miasto": "miejscowość sądu"}))}),
        report_text("court_city", "czy wyroki pochodzą równomiernie z całego kraju, czy dominują wybrane ośrodki."),
    ])
    return


@app.cell
def _(format_count, has_targets, mo, percentage_chart, pl, plain_table, report_rows, report_text):
    """Show how many judgments keep a target amount and why the others lost it.

    args:
        format_count: Polish integer formatter.
        has_targets: Whether the dataset contains target search results.
        mo: marimo UI and display functions.
        percentage_chart: Presence/absence donut chart.
        pl: Polars query API.
        plain_table: Plain HTML table renderer.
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
            mo.md(f"#### 4.5. Ustalenie kwoty\nZbiór zawiera **{format_count(_total)}** wyroków. Kwotę "
                  f"ustalono dla **{format_count(_with_target)}** z nich."),
            mo.hstack([
                percentage_chart("Znaleziony fragment z kwotą", int(report_rows["target_matched"].sum()), _total),
                percentage_chart("Ustalona kwota łączna", _with_target, _total),
                percentage_chart("Kwota dodatnia wśród ustalonych", int((report_rows["target"] > 0).sum()),
                                 _with_target, present_label="Powyżej 0 zł", absent_label="0 zł"),
            ], widths="equal", wrap=False),
            mo.md("Fragment z kwotą to zdanie dopasowane do wzorców zasądzenia albo oddalenia powództwa w całości."),
            mo.md("**Dlaczego kwoty nie ustalono**"),
            plain_table(_statuses),
            report_text("target_retention", "jaka część wyroków zachowuje kwotę po jej wyszukaniu i jakie są główne przyczyny ubytku."),
        ])
    _output
    return


@app.cell
def _(colors, format_count, has_targets, line_chart, mo, pl, plain_table, report_rows, report_text):
    """Compare median awarded amounts over judgment years in nominal terms and in constant prices.

    args:
        plain_table: Plain HTML table renderer.
        colors: Categorical series colours.
        format_count: Polish integer formatter.
        has_targets: Whether the dataset contains target search results.
        line_chart: Line chart renderer.
        mo: marimo UI, display functions and notebook directory.
        pl: Polars query API.
        report_rows: Report rows of the selected dataset.
        report_text: Description loader for the chapter 4 dataset.
    returns:
        None.
    """
    mo.stop(not has_targets)
    # GUS annual CPI, previous year = 100, from stat.gov.pl ("Roczne wskaźniki cen towarów i usług konsumpcyjnych od 1950 r.").
    _cpi = dict(pl.read_csv(mo.notebook_dir() / "assets" / "cpi_gus_annual.csv").iter_rows())
    _base = max(_cpi)

    def _to_base_prices(year):
        """Return the factor converting amounts of a year to prices of the latest published CPI year.

        args:
            year: Judgment year.
        returns:
            Multiplier, or None when the year is outside the published index range.
        """
        if year not in _cpi or year > _base:
            return None
        factor = 1.0
        for _later in range(year + 1, _base + 1):
            factor *= _cpi[_later] / 100
        return factor

    # shortcut: years with fewer than 30 positive amounts are skipped as unstable medians; lower it if more years matter.
    _years = (report_rows.filter(pl.col("target") > 0).group_by("year")
              .agg(pl.len().alias("kwoty"), pl.col("target").median().alias("mediana"))
              .filter(pl.col("kwoty") >= 30).sort("year"))
    _nominal = _years["mediana"].to_list()
    _real = [None if _to_base_prices(_year) is None else _median * _to_base_prices(_year)
             for _year, _median in zip(_years["year"], _nominal)]
    _money = lambda value: f"{format_count(round(value))} zł"
    _table = pl.DataFrame({
        "rok": _years["year"], "kwoty dodatnie": _years["kwoty"],
        "mediana nominalna (zł)": [round(_value) for _value in _nominal],
        f"mediana w cenach z {_base} r. (zł)": [None if _value is None else round(_value) for _value in _real],
    })
    mo.vstack([
        mo.md("#### 4.6. Kwoty w czasie"),
        line_chart("Mediana ustalonej kwoty dodatniej według roku wyroku", _years["year"].to_list(), [
            ("nominalnie", colors["blue"], _nominal),
            (f"w cenach z {_base} r. (wskaźnik CPI, GUS)", colors["orange"], _real),
        ], _money),
        mo.accordion({"Tabela": plain_table(_table)}),
        report_text("amounts_over_time", "jak zmieniają się kwoty w czasie nominalnie i po przeliczeniu na ceny stałe "
                    "oraz co z tego wynika dla modelu."),
    ])
    return


@app.cell
def _(accuracy_chart, has_targets, mo, pl, plain_table, report_text):
    """Summarise the saved target-quality review from the report assets once a dataset is applied.

    args:
        plain_table: Plain HTML table renderer.
        accuracy_chart: Share-with-interval renderer.
        has_targets: Whether the applied dataset contains target search results; absent until a dataset is applied.
        mo: marimo UI, display functions and notebook directory.
        pl: Polars query API.
        report_text: Description loader for the applied dataset.
    returns:
        None.
    """
    mo.stop(not has_targets, mo.vstack([
        mo.md("#### 4.7. Jakość ustalonej kwoty"),
        mo.callout(mo.md("Ocena jakości dotyczy zbioru **find_targets**; wybrany zbiór nie ma jeszcze wyszukanych kwot."),
                   kind="info"),
    ]))
    # The review was prepared once for the 2026-12-12 find_targets dataset and is only read here.
    _review = pl.read_csv(mo.notebook_dir() / "assets" / "target_quality_review.csv", infer_schema=False)
    _sampled = _review.filter(pl.col("sample") == "random")
    _random = _sampled.filter(pl.col("verdict") != "uncertain")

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
        mo.md("#### 4.7. Jakość ustalonej kwoty"),
        report_text("target_quality_intro", "skąd pochodzi ocena (plik `assets/target_quality_review.csv`), "
                    "jak ją przeprowadzono i jaki jest ogólny wynik."),
        accuracy_chart("Odsetek poprawnych kwot w losowej próbie (słupki błędu: 95-procentowy przedział ufności Wilsona)",
                       [*[(part, correct, total) for part, total, correct in _parts.iter_rows()],
                        ("razem", _correct, _random.height)]),
        mo.accordion({"Ocenione kwoty": plain_table(_table)}),
    ])
    return


@app.cell
def _(mo, report_rows, report_text):
    """Close chapter 4 with coverage against court statistics and the population statement.

    args:
        mo: marimo UI and display functions.
        report_rows: Chapter 4 rows; the section follows the same dataset gate as the charts.
        report_text: Description loader for the chapter 4 dataset.
    returns:
        None.
    """
    mo.stop(report_rows is None)
    mo.vstack([
        mo.md("#### 4.8. Pokrycie względem statystyk sądowych"),
        report_text("coverage", "jaką część populacji docelowej obejmuje zbiór, a jeśli nie da się tego policzyć, czego nie można ustalić i dlaczego."),
        mo.md("#### 4.9. Populacja, której dotyczą wnioski"),
        report_text("population_statement", "jedno zdanie o tym, jakiej populacji dotyczą wnioski."),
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
    # shortcut: the table previews only the first rows; navigation and ID lookup still cover the whole dataset.
    preview_rows = 50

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

    def overview_queries(dataset):
        """Build summaries and a sample with compact indicators for large fields.

        args:
            dataset: Validated lazy scan.
        returns:
            Lazy counts, preview of the first rows and all judgment IDs.
        """
        rows = dataset
        amount = pl.col("target_total_pln")
        target_match = (
            pl.col("target_json").str.json_path_match("$.target_matches.judgment").is_not_null()
            | pl.col("target_json").str.json_path_match("$.target_matches.judgment-denial").is_not_null()
        )

        counts = rows.select(
            pl.len().alias("judgments"),
            amount.is_null().sum().alias("missing_targets"),
            amount.eq(0).sum().alias("zero_targets"),
            target_match.sum().alias("matched_targets"),
            amount.is_not_null().sum().alias("amounts_present"),
        )
        # Preserve exact decimals and 64-bit IDs when displaying the sample in the browser.
        sample = rows.head(preview_rows).with_columns(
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
            f'<p style="font-size:14px;font-weight:600;opacity:0.85;margin:12px 0 6px">{escape(title)}</p>'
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
def _(json, mo, pl, scan_dataset):
    """Define a cached reader of extracted features with their review outcomes and quote checks.

    args:
        json: Feature JSON decoder.
        mo: marimo cache decorator.
        pl: Polars query API.
        scan_dataset: Lazy scan for the selected path or S3 URI.
    returns:
        Feature row loader and the Polish labels of the text features.
    """
    import re as _re

    text_fields = {"cause": "przyczyna szkody", "damage": "szkoda", "limitations": "ograniczenia"}
    # Saved statuses are English pipeline values; the first matching prefix sets the displayed outcome and reason.
    _status_reasons = [
        ("source-backed", "przyjęty", "przyjęty, poparty cytatem"),
        ("low-confidence", "przyjęty", "przyjęty z niską pewnością"),
        ("no description", "nie znaleziono", "nie znaleziono fragmentu"),
        ("extracted description rejected: source sentence contains currency", "odrzucony", "zdanie zawiera kwotę pieniężną"),
        ("extracted description rejected: evidence marker", "odrzucony", "samo odwołanie do dowodu"),
        ("best candidate rejected: not factual", "odrzucony", "fragment nie jest ustaleniem faktycznym"),
        ("best candidate rejected: factual confidence", "odrzucony", "niska pewność, że to fakty"),
        ("best candidate rejected: leakage", "odrzucony", "ryzyko ujawnienia wyniku sprawy"),
        ("best candidate rejected: field relevance", "odrzucony", "fragment nie odpowiada na pytanie"),
    ]
    _missing_values = {"", "brak informacji", "not_available", "nieustalona"}
    _money = _re.compile(r"\d\s*(zł|złotych|PLN)", _re.IGNORECASE)

    def status_reason(status):
        """Map a saved field status to its outcome category and readable reason.

        args:
            status: Saved field status, or None when features were not extracted.
        returns:
            Outcome category and reason in Polish.
        """
        if not status:
            return "nie znaleziono", "brak wyniku ekstrakcji"
        return next(((category, reason) for prefix, category, reason in _status_reasons if status.startswith(prefix)),
                    ("odrzucony", "inny powód"))

    def present(value):
        """Return a saved feature value, or None when it is a missing-value placeholder.

        args:
            value: Saved feature value of any type.
        returns:
            The value or None.
        """
        if isinstance(value, dict):
            value = value.get("value")
        return None if value is None or (isinstance(value, str) and value.strip() in _missing_values) else value

    @mo.cache
    def load_feature_rows(location):
        """Read one row per judgment with decoded feature values, outcomes and quote checks.

        args:
            location: Exact path or S3 URI of an extract_features dataset.
        returns:
            Judgment dictionaries in stored order.
        """
        frame = scan_dataset(location).select(
            pl.col("saos_id"), pl.col("eligible"), pl.col("features_json"), pl.col("judgment_text"),
            pl.col("target_total_pln").cast(pl.Float64).alias("target"),
            pl.col("ruling_text").is_not_null().alias("has_ruling"),
            pl.col("reasoning_text").is_not_null().alias("has_reasoning"),
            pl.col("selected_record_json").str.json_path_match("$.division.court.type").alias("court_type"),
        ).collect(engine="streaming")
        rows = []
        for row in frame.iter_rows(named=True):
            saved = json.loads(row.pop("features_json") or "{}")
            text = row.pop("judgment_text") or ""
            values, statuses = saved.get("features") or {}, saved.get("field_status") or {}
            row["values"] = {field: present(values.get(field)) for field in text_fields}
            row["outcomes"] = {field: status_reason(statuses.get(field)) for field in text_fields}
            row["instance"] = present(values.get("instance", saved.get("instance")))
            # Evidence offsets refer to the full judgment text, so an exact slice confirms the quote.
            row["quotes"] = [
                {"matches": text[quote["start"]:quote["end"]] == quote["text"], "money": bool(_money.search(quote["text"]))}
                for field in text_fields for quote in (saved.get("evidence") or {}).get(field) or []
            ]
            rows.append(row)
        return rows

    return load_feature_rows, text_fields


@app.cell
def _(escape, format_count, math, mo):
    """Render stacked, grouped, interval and scatter charts as inline SVG in the report style.

    args:
        escape: Escape labels for literal HTML display.
        format_count: Polish integer formatter.
        math: Logarithms for the amount axes.
        mo: Notebook HTML renderer.
    returns:
        Chart builders and the categorical series colours.
    """
    # Categorical slots in fixed order for the dark theme; gray marks absence rather than a category.
    colors = {"blue": "#338ced", "orange": "#e76624", "aqua": "#00a888", "yellow": "#d28e05", "gray": "#64748b"}

    def figure(title, width, height, body, legend=()):
        """Wrap SVG marks in a titled figure with an optional legend.

        args:
            title: Chart heading.
            width: SVG viewBox width.
            height: SVG viewBox height.
            body: SVG markup of the marks.
            legend: (name, colour) pairs, empty for a single series.
        returns:
            Accessible HTML figure.
        """
        keys = "".join(
            f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:18px">'
            f'<span style="width:12px;height:12px;border-radius:3px;background:{color}"></span>{escape(name)}</span>'
            for name, color in legend
        )
        return mo.Html(
            f'<figure style="margin:0;min-width:0"><figcaption style="font-size:14px;font-weight:600;opacity:0.85;margin:12px 0 6px">{escape(title)}</figcaption>'
            + (f'<div style="font-size:13px;opacity:0.85;margin:4px 0 10px">{keys}</div>' if legend else "")
            + f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" '
            f'style="display:block;width:100%;max-width:{width}px">{body}</svg></figure>'
        )

    def stacked_bar_chart(title, rows, categories):
        """Compare category shares per row with 100% stacked horizontal bars.

        args:
            title: Chart heading.
            rows: (label, counts) pairs with counts aligned to categories.
            categories: (name, colour) pairs in display order.
        returns:
            SVG figure with a legend, counts inside wide segments and a hover tooltip per segment.
        """
        row_height, label_width, bar_space = 40, 170, 460
        parts = []
        for index, (label, counts) in enumerate(rows):
            top, total, left = index * row_height, sum(counts) or 1, label_width
            parts.append(f'<text x="{label_width - 10}" y="{top + 25}" text-anchor="end" fill="currentColor" '
                         f'font-size="14">{escape(label)}</text>')
            for (name, color), count in zip(categories, counts):
                if not count:
                    continue
                width = bar_space * count / total
                tip = f"{label} – {name}: {format_count(count)} z {format_count(total)} ({100 * count / total:.0f}%)"
                value = (f'<text x="{left + width / 2:.1f}" y="{top + 25}" text-anchor="middle" fill="#fff" '
                         f'font-size="12">{count}</text>' if width >= 26 else "")
                parts.append(f'<g><title>{escape(tip)}</title><rect x="{left:.1f}" y="{top + 8}" '
                             f'width="{max(width - 2, 1):.1f}" height="{row_height - 16}" rx="4" fill="{color}"/>{value}</g>')
                left += width
        return figure(title, label_width + bar_space + 10, row_height * len(rows), "".join(parts), categories)

    def grouped_bar_chart(title, labels, series):
        """Compare shares between series for each category with adjacent horizontal bars.

        args:
            title: Chart heading.
            labels: Category names in display order.
            series: (name, colour, [(count, total), ...]) triples aligned to labels.
        returns:
            SVG figure with a legend, percentage labels and a hover tooltip per bar.
        """
        bar, gap, label_width, bar_space = 18, 16, 190, 400
        group = bar * len(series) + gap
        parts = []
        for index, label in enumerate(labels):
            top = index * group
            parts.append(f'<text x="{label_width - 10}" y="{top + bar * len(series) / 2 + 5}" text-anchor="end" '
                         f'fill="currentColor" font-size="14">{escape(label)}</text>')
            for offset, (name, color, values) in enumerate(series):
                count, total = values[index]
                share, y = (count / total if total else 0), top + offset * bar
                width = max(2, bar_space * share)
                tip = f"{label} – {name}: {format_count(count)} z {format_count(total)} ({100 * share:.0f}%)"
                parts.append(
                    f'<g><title>{escape(tip)}</title>'
                    f'<rect x="0" y="{y}" width="{label_width + bar_space + 60}" height="{bar}" fill="transparent"/>'
                    f'<rect x="{label_width}" y="{y + 1}" width="{width:.1f}" height="{bar - 2}" rx="4" fill="{color}"/>'
                    f'<text x="{label_width + width + 6:.1f}" y="{y + bar - 5}" fill="currentColor" opacity="0.8" '
                    f'font-size="12">{100 * share:.0f}% ({count}/{total})</text></g>'
                )
        return figure(title, label_width + bar_space + 90, group * len(labels), "".join(parts),
                      [(name, color) for name, color, _ in series])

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

    def accuracy_chart(title, groups):
        """Draw the share of correct amounts per group as bars with 95% interval whiskers.

        args:
            title: Chart heading.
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
                f'<rect x="{label_width}" y="{middle - 10}" width="{max(2, plot_width * share):.1f}" height="20" rx="4" fill="{colors["blue"]}"/>'
                f'<line x1="{x(low):.1f}" x2="{x(high):.1f}" y1="{middle}" y2="{middle}" stroke="currentColor" stroke-width="2"/>'
                f'<line x1="{x(low):.1f}" x2="{x(low):.1f}" y1="{middle - 6}" y2="{middle + 6}" stroke="currentColor" stroke-width="2"/>'
                f'<line x1="{x(high):.1f}" x2="{x(high):.1f}" y1="{middle - 6}" y2="{middle + 6}" stroke="currentColor" stroke-width="2"/>'
                f'<text x="{x(high) + 8:.1f}" y="{middle + 5}" fill="currentColor" font-size="13">'
                f'{100 * share:.0f}% ({correct}/{total})</text></g>'
            )
        return figure(title, label_width + plot_width + 120, height, "".join(parts))

    def amount_label(value):
        """Format a power of ten as a compact Polish amount.

        args:
            value: Positive amount in PLN.
        returns:
            Label such as 10 tys. or 1 mln.
        """
        if value >= 1_000_000:
            return f"{value / 1_000_000:g} mln"
        return f"{value / 1000:g} tys." if value >= 1000 else f"{value:g}"

    def amount_scatter(title, series):
        """Plot extracted against correct amounts on logarithmic axes with the line of agreement.

        args:
            title: Chart heading.
            series: (name, colour, [(extracted, correct, tooltip), ...]) triples with positive amounts.
        returns:
            SVG figure with a legend and a hover tooltip per point.
        """
        values = [value for _, _, points in series for x, y, _ in points for value in (x, y)]
        low, high = math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))
        size, left, top = 400, 70, 10
        scale = lambda value: size * (math.log10(value) - low) / max(high - low, 1)
        parts = [f'<line x1="{left}" y1="{top + size}" x2="{left + size}" y2="{top}" stroke="currentColor" '
                 f'opacity="0.35" stroke-dasharray="4 4"/>']
        for power in range(low, high + 1):
            offset = scale(10 ** power)
            parts.append(
                f'<line x1="{left + offset:.1f}" x2="{left + offset:.1f}" y1="{top}" y2="{top + size}" stroke="currentColor" opacity="0.12"/>'
                f'<line x1="{left}" x2="{left + size}" y1="{top + size - offset:.1f}" y2="{top + size - offset:.1f}" stroke="currentColor" opacity="0.12"/>'
                f'<text x="{left + offset:.1f}" y="{top + size + 18}" text-anchor="middle" fill="currentColor" opacity="0.7" font-size="12">{amount_label(10 ** power)}</text>'
                f'<text x="{left - 8}" y="{top + size - offset + 4:.1f}" text-anchor="end" fill="currentColor" opacity="0.7" font-size="12">{amount_label(10 ** power)}</text>'
            )
        parts.append(f'<text x="{left + size / 2}" y="{top + size + 38}" text-anchor="middle" fill="currentColor" '
                     f'font-size="13">odczytana kwota (zł)</text>'
                     f'<text x="16" y="{top + size / 2}" text-anchor="middle" fill="currentColor" font-size="13" '
                     f'transform="rotate(-90 16 {top + size / 2})">prawidłowa kwota (zł)</text>')
        for _, color, points in series:
            for extracted, correct, tip in points:
                parts.append(f'<g><title>{escape(tip)}</title><circle cx="{left + scale(extracted):.1f}" '
                             f'cy="{top + size - scale(correct):.1f}" r="5" fill="{color}" fill-opacity="0.85"/></g>')
        return figure(title, left + size + 20, top + size + 48, "".join(parts), [(name, color) for name, color, _ in series])

    def line_chart(title, labels, series, value_label):
        """Compare series over ordered periods with 2px lines, point markers and a hover tooltip per point.

        args:
            title: Chart heading.
            labels: Period labels in chronological order.
            series: (name, colour, values) triples aligned to labels; a None value leaves a gap.
            value_label: Formatter for axis and tooltip values.
        returns:
            SVG figure with a legend and a horizontal value grid.
        """
        values = [value for _, _, points in series for value in points if value is not None]
        peak = max(values, default=0) or 1
        # Round the axis maximum up to a half-step of its order of magnitude so grid labels stay round.
        half_step = 10 ** math.floor(math.log10(peak)) / 2
        peak = math.ceil(peak / half_step) * half_step
        left, top, plot_width, plot_height = 90, 10, 560, 220
        step = plot_width / max(len(labels) - 1, 1)
        x = lambda index: left + index * step
        y = lambda value: top + plot_height * (1 - value / peak)
        parts = []
        for fraction in (0, 0.25, 0.5, 0.75, 1):
            parts.append(f'<line x1="{left}" x2="{left + plot_width}" y1="{y(peak * fraction):.1f}" y2="{y(peak * fraction):.1f}" '
                         f'stroke="currentColor" opacity="{0.3 if fraction == 0 else 0.12}"/>'
                         f'<text x="{left - 8}" y="{y(peak * fraction) + 4:.1f}" text-anchor="end" fill="currentColor" '
                         f'opacity="0.7" font-size="12">{escape(value_label(peak * fraction))}</text>')
        for index, label in enumerate(labels):
            parts.append(f'<text x="{x(index):.1f}" y="{top + plot_height + 20}" text-anchor="middle" fill="currentColor" '
                         f'opacity="0.7" font-size="12">{escape(str(label))}</text>')
        for name, color, points in series:
            segments, current = [], []
            for index, value in enumerate(points):
                if value is None:
                    segments, current = segments + [current] if current else segments, []
                else:
                    current.append(f"{x(index):.1f},{y(value):.1f}")
            for segment in segments + ([current] if current else []):
                parts.append(f'<polyline points="{" ".join(segment)}" fill="none" stroke="{color}" stroke-width="2"/>')
            for index, value in enumerate(points):
                if value is not None:
                    parts.append(f'<g><title>{escape(f"{labels[index]} – {name}: {value_label(value)}")}</title>'
                                 f'<circle cx="{x(index):.1f}" cy="{y(value):.1f}" r="4" fill="{color}"/></g>')
        return figure(title, left + plot_width + 20, top + plot_height + 30, "".join(parts),
                      [(name, color) for name, color, _ in series])

    return accuracy_chart, amount_scatter, colors, grouped_bar_chart, line_chart, stacked_bar_chart


@app.cell
def _(basal_path, load_feature_rows, mo):
    """Load the Basal feature dataset for chapter 5 and the first part of chapter 6.

    args:
        basal_path: Exact path of the Basal feature dataset, or None.
        load_feature_rows: Cached feature row reader.
        mo: marimo display and execution control.
    returns:
        Basal judgment rows.
    """
    mo.stop(not basal_path, mo.md("*Wybierz zbiór z cechami z modelu Basal, aby zobaczyć wykresy.*"))
    try:
        with mo.status.spinner(title="Wczytywanie cech…"):
            basal_rows = load_feature_rows(basal_path)
    except Exception as _error:
        mo.stop(True, mo.callout(mo.plain_text(str(_error)), kind="warn"))
    mo.stop(all(_row["eligible"] is None for _row in basal_rows), mo.callout(mo.md(
        "Wybrany zbiór nie zawiera wyników ekstrakcji cech; wybierz zbiór z etapu **extract_features**."), kind="warn"))
    return (basal_rows,)


@app.cell
def _(load_feature_rows, mo, reviewed_path):
    """Load the reviewed feature dataset for the rest of chapter 6 onwards.

    args:
        load_feature_rows: Cached feature row reader.
        mo: marimo display and execution control.
        reviewed_path: Exact path of the reviewed feature dataset, or None.
    returns:
        Reviewed judgment rows.
    """
    mo.stop(not reviewed_path, mo.md("*Wybierz zbiór z cechami po recenzji, aby zobaczyć wykresy.*"))
    try:
        with mo.status.spinner(title="Wczytywanie cech…"):
            reviewed_rows = load_feature_rows(reviewed_path)
    except Exception as _error:
        mo.stop(True, mo.callout(mo.plain_text(str(_error)), kind="warn"))
    mo.stop(all(_row["eligible"] is None for _row in reviewed_rows), mo.callout(mo.md(
        "Wybrany zbiór nie zawiera wyników ekstrakcji cech; wybierz zbiór z etapu **extract_features**."), kind="warn"))
    return (reviewed_rows,)


@app.cell
def _(dataset_dropdown, default_files, mo):
    """Choose the dataset for chapter 5 and the first part of chapter 6: Basal features before LLM review.

    args:
        dataset_dropdown: Dropdown builder with a preselected default.
        default_files: Default dataset file names.
        mo: marimo UI and display functions.
    returns:
        Basal feature dataset dropdown.
    """
    basal_dataset = dataset_dropdown(default_files["basal"],
                                     "Zbiór (od najnowszego)")
    mo.callout(mo.vstack([
        mo.md("**Zbiór danych do rozdziału 5 i podrozdziałów 6.1–6.2**\n\n"
              "Wyroki po ekstrakcji cech modelem Basal, przed recenzją modelem językowym."),
        basal_dataset,
    ]), kind="neutral")
    return (basal_dataset,)


@app.cell
def _(basal_dataset, dataset_summary, default_files, described_text):
    """Confirm the Basal feature dataset from its footer and bind its description loader.

    args:
        basal_dataset: Basal feature dataset dropdown.
        dataset_summary: Footer-only dataset summary renderer.
        default_files: Default dataset file names.
        described_text: Generic description loader.
    returns:
        Exact path of the Basal feature dataset, or None, and its description loader.
    """
    basal_path = basal_dataset.value

    def basal_text(topic, prompt):
        """Show a description written for the default Basal dataset.

        args:
            topic: Description file name without extension.
            prompt: What the description should cover when it is not written yet.
        returns:
            Rendered Markdown.
        """
        return described_text(basal_path, default_files["basal"], topic, prompt)

    dataset_summary(basal_path)
    return basal_path, basal_text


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
""")
    return


@app.cell
def _(basal_rows, basal_text, colors, mo, pl, plain_table, stacked_bar_chart, text_fields):
    """Show the record flow of the Basal dataset and why each text feature is missing.

    args:
        plain_table: Plain HTML table renderer.
        basal_rows: Basal judgment rows.
        basal_text: Description loader for the default Basal dataset.
        colors: Categorical series colours.
        mo: marimo UI and display functions.
        pl: Polars table construction.
        stacked_bar_chart: 100% stacked bar renderer.
        text_fields: Polish labels of the text features.
    returns:
        None.
    """
    _total = len(basal_rows)
    _candidates = sum(_row["outcomes"]["damage"][0] != "nie znaleziono" for _row in basal_rows)
    _accepted = sum(_row["outcomes"]["damage"][0] == "przyjęty" for _row in basal_rows)
    _eligible = sum(bool(_row["eligible"]) for _row in basal_rows)
    _flow = pl.DataFrame({
        "krok": ["Wyroki w wybranym zbiorze", "Basal wskazał fragment o szkodzie",
                 "Opis szkody przyjęty po kontroli", "Dopuszczone do zbioru analitycznego"],
        "liczba wyroków": [_total, _candidates, _accepted, _eligible],
        "odpadło": [None, _total - _candidates, _candidates - _accepted, _accepted - _eligible],
        "powód": ["", "w ustaleniach faktycznych nie znaleziono fragmentu o szkodzie",
                  "fragment odrzucony przez kontrolę faktów, trafności, kwot lub wycieku",
                  "brak ustalonej kwoty lub inny warunek dopuszczenia"],
    })
    _categories = [("przyjęty", colors["blue"]), ("odrzucony przez kontrolę", colors["orange"]),
                   ("nie znaleziono", colors["gray"])]
    _order = ["przyjęty", "odrzucony", "nie znaleziono"]
    _outcomes = [(_label, [sum(_row["outcomes"][_field][0] == _name for _row in basal_rows) for _name in _order])
                 for _field, _label in text_fields.items()]
    _reasons = {}
    for _row in basal_rows:
        for _field, _label in text_fields.items():
            _reason = _row["outcomes"][_field][1]
            _reasons.setdefault(_reason, dict.fromkeys(text_fields.values(), 0))[_label] += 1
    _reason_table = pl.DataFrame([{"wynik ekstrakcji": _reason, **_counts} for _reason, _counts in
                                  sorted(_reasons.items(), key=lambda item: -sum(item[1].values()))])
    mo.vstack([
        basal_text("5_intro", "skąd pochodzi zbiór z cechami z modelu Basal i jak przebiegało jego przetwarzanie."),
        mo.md("#### 5.1. Przepływ rekordów\nOpis szkody jest warunkiem dopuszczenia wyroku do zbioru analitycznego."),
        plain_table(_flow),
        basal_text("5_record_flow", "ile wyroków odpada na każdym kroku i dlaczego."),
        mo.md("#### 5.2. Ekstrakcja cech tekstowych"),
        stacked_bar_chart("Wynik ekstrakcji cech tekstowych modelem Basal", _outcomes, _categories),
        mo.accordion({"Szczegółowe przyczyny": plain_table(_reason_table)}),
        basal_text("5_feature_outcomes", "jak często Basal przyjmuje, odrzuca i nie znajduje każdej cechy oraz z jakich powodów."),
    ])
    return


@app.cell
def _(mo):
    """Open chapter 6 with its first part based on the Basal dataset.

    args:
        mo: marimo Markdown renderer.
    returns:
        Rendered report section.
    """
    mo.md(r"""
### 6. Eksploracja i jakość
""")
    return


@app.cell
def _(bar_chart, basal_rows, basal_text, mo, text_fields):
    """Show the distribution of target amounts and how many text features each Basal judgment keeps.

    args:
        bar_chart: Horizontal category chart.
        basal_rows: Basal judgment rows.
        basal_text: Description loader for the default Basal dataset.
        mo: marimo UI and display functions.
        text_fields: Polish labels of the text features.
    returns:
        None.
    """
    _bins = [(0, 0, "0 zł"), (0.01, 5_000, "do 5 tys. zł"), (5_000, 10_000, "5–10 tys. zł"),
             (10_000, 20_000, "10–20 tys. zł"), (20_000, 50_000, "20–50 tys. zł"), (50_000, 100_000, "50–100 tys. zł"),
             (100_000, 200_000, "100–200 tys. zł"), (200_000, 500_000, "200–500 tys. zł"),
             (500_000, float("inf"), "500 tys. zł i więcej")]
    _amounts = [_row["target"] for _row in basal_rows if _row["target"] is not None]
    _amount_counts = [(_label, sum(_low <= _amount <= _high if _high == 0 else _low <= _amount < _high
                                   for _amount in _amounts)) for _low, _high, _label in _bins]
    _amount_counts = [_item for _item in _amount_counts if _item[1] or _item[0] != "0 zł"]
    _forms = {0: "brak cech", 1: "1 cecha", 2: "2 cechy", 3: "3 cechy"}
    _feature_counts = [sum(_value is not None for _value in _row["values"].values()) for _row in basal_rows]
    mo.vstack([
        basal_text("6_intro", "co pokazuje eksploracja zbioru po ekstrakcji cech modelem Basal."),
        mo.md("#### 6.1. Ustalone kwoty"),
        bar_chart("Ustalona kwota zadośćuczynienia", [_label for _label, _ in _amount_counts],
                  [_count for _, _count in _amount_counts], total=len(basal_rows)),
        basal_text("6_target_amounts", "jak rozkładają się ustalone kwoty i co z tego wynika dla modelu."),
        mo.md("#### 6.2. Cechy tekstowe w zbiorze Basal"),
        bar_chart(f"Liczba cech tekstowych na wyrok ({', '.join(text_fields.values())})",
                  list(_forms.values()), [_feature_counts.count(_number) for _number in _forms]),
        basal_text("6_features_per_judgment", "ile cech tekstowych Basal zachowuje dla jednego wyroku."),
    ])
    return


@app.cell
def _(dataset_dropdown, default_files, mo):
    """Choose the dataset for the rest of chapter 6 onwards: features after LLM review.

    args:
        dataset_dropdown: Dropdown builder with a preselected default.
        default_files: Default dataset file names.
        mo: marimo UI and display functions.
    returns:
        Reviewed feature dataset dropdown.
    """
    reviewed_dataset = dataset_dropdown(
        default_files["reviewed"],
        "Zbiór (od najnowszego)",
    )
    mo.callout(mo.vstack([
        mo.md("**Zbiór danych od podrozdziału 6.3 do rozdziału 8**\n\n"
              "Te same wyroki po recenzji cech modelem językowym (Claude Sonnet)."),
        reviewed_dataset,
    ]), kind="neutral")
    return (reviewed_dataset,)


@app.cell
def _(dataset_summary, default_files, described_text, reviewed_dataset):
    """Confirm the reviewed feature dataset from its footer and bind its description loader.

    args:
        dataset_summary: Footer-only dataset summary renderer.
        default_files: Default dataset file names.
        described_text: Generic description loader.
        reviewed_dataset: Reviewed feature dataset dropdown.
    returns:
        Exact path of the reviewed feature dataset, or None, and its description loader.
    """
    reviewed_path = reviewed_dataset.value

    def reviewed_text(topic, prompt):
        """Show a description written for the default reviewed dataset.

        args:
            topic: Description file name without extension.
            prompt: What the description should cover when it is not written yet.
        returns:
            Rendered Markdown.
        """
        return described_text(reviewed_path, default_files["reviewed"], topic, prompt)

    dataset_summary(reviewed_path)
    return reviewed_path, reviewed_text


@app.cell
def _(basal_rows, colors, grouped_bar_chart, mo, reviewed_rows, reviewed_text, text_fields):
    """Compare feature completeness and admission between the Basal and reviewed datasets.

    args:
        basal_rows: Basal judgment rows.
        colors: Categorical series colours.
        grouped_bar_chart: Grouped bar renderer.
        mo: marimo UI and display functions.
        reviewed_rows: Reviewed judgment rows.
        reviewed_text: Description loader for the default reviewed dataset.
        text_fields: Polish labels of the text features.
    returns:
        None.
    """
    def _completeness(rows):
        """Count present text features and admitted judgments.

        args:
            rows: Judgment rows of one dataset.
        returns:
            (count, total) pairs for each text feature followed by admission.
        """
        return ([(sum(_row["values"][_field] is not None for _row in rows), len(rows)) for _field in text_fields]
                + [(sum(bool(_row["eligible"]) for _row in rows), len(rows))])

    def _by_court(rows):
        """Count admitted judgments per court level.

        args:
            rows: Judgment rows of one dataset.
        returns:
            (admitted, total) pairs in court-level order.
        """
        return [(sum(bool(_row["eligible"]) for _row in rows if _row["court_type"] == _type),
                 sum(_row["court_type"] == _type for _row in rows)) for _type in _levels]

    _levels = {"DISTRICT": "Sąd rejonowy", "REGIONAL": "Sąd okręgowy", "APPEAL": "Sąd apelacyjny"}
    _series = [("Basal", colors["blue"]), ("po recenzji", colors["orange"])]
    mo.vstack([
        reviewed_text("6_review_intro", "jak przeprowadzono recenzję cech modelem językowym i co zmieniła."),
        mo.md("#### 6.3. Kompletność cech po recenzji"),
        grouped_bar_chart("Kompletność cech i dopuszczenie do zbioru analitycznego",
                          [*text_fields.values(), "dopuszczony wyrok"],
                          [(_name, _color, _completeness(_rows)) for (_name, _color), _rows in
                           zip(_series, (basal_rows, reviewed_rows))]),
        reviewed_text("6_review_completeness", "jak zmienia się kompletność cech i liczba dopuszczonych wyroków po recenzji."),
        mo.md("#### 6.4. Dopuszczenie według szczebla sądu"),
        grouped_bar_chart("Wyroki dopuszczone do zbioru analitycznego według szczebla sądu", list(_levels.values()),
                          [(_name, _color, _by_court(_rows)) for (_name, _color), _rows in
                           zip(_series, (basal_rows, reviewed_rows))]),
        reviewed_text("6_review_by_court", "czy poprawa po recenzji jest podobna dla wszystkich szczebli sądów."),
    ])
    return


@app.cell
def _(mo):
    """Outline chapter 7 on measurement.

    args:
        mo: marimo Markdown renderer.
    returns:
        Rendered report section.
    """
    mo.md(r"""
### 7. Pomiar
""")
    return


@app.cell
def _(accuracy_chart, basal_rows, colors, mo, pl, plain_table, reviewed_rows, reviewed_text, stacked_bar_chart, text_fields):
    """Compare Basal and reviewed quotes, amount correctness across groups and the checks of saved evidence.

    args:
        plain_table: Plain HTML table renderer.
        accuracy_chart: Share-with-interval renderer.
        basal_rows: Basal judgment rows.
        colors: Categorical series colours.
        mo: marimo UI, display functions and notebook directory.
        pl: Polars query API.
        reviewed_rows: Reviewed judgment rows.
        reviewed_text: Description loader for the default reviewed dataset.
        stacked_bar_chart: 100% stacked bar renderer.
        text_fields: Polish labels of the text features.
    returns:
        None.
    """
    _basal = {_row["saos_id"]: _row for _row in basal_rows}
    _pairs = [(_basal[_row["saos_id"]], _row) for _row in reviewed_rows if _row["saos_id"] in _basal]
    mo.stop(not _pairs, mo.callout(mo.md("Zbiory Basal i po recenzji nie mają wspólnych wyroków."), kind="warn"))
    _agreement = [("ten sam cytat", colors["blue"]), ("zmieniony cytat", colors["orange"]),
                  ("dodany przez LLM", colors["aqua"]), ("usunięty przez LLM", colors["yellow"]),
                  ("brak w obu", colors["gray"])]

    def _compare(before, after):
        """Classify how the review changed one feature value.

        args:
            before: Basal value or None.
            after: Reviewed value or None.
        returns:
            Index of the agreement category.
        """
        if before is None:
            return 2 if after is not None else 4
        return 3 if after is None else (0 if before == after else 1)

    _rows = []
    for _field, _label in text_fields.items():
        _counts = [0] * len(_agreement)
        for _before, _after in _pairs:
            _counts[_compare(_before["values"][_field], _after["values"][_field])] += 1
        _rows.append((_label, _counts))

    # The manual review covers the 2026-12-12 find_targets sample; only judgments present here are used.
    _review = pl.read_csv(mo.notebook_dir() / "assets" / "target_quality_review.csv", infer_schema=False)
    _verdicts = {int(_id): _verdict for _id, _verdict in _review.select("saos_id", "verdict").iter_rows()
                 if _verdict != "uncertain"}
    _groups = [("Sąd rejonowy", lambda row: row["court_type"] == "DISTRICT"),
               ("Sąd okręgowy", lambda row: row["court_type"] == "REGIONAL"),
               ("Sąd apelacyjny", lambda row: row["court_type"] == "APPEAL"),
               ("I instancja", lambda row: row["instance"] == "pierwsza"),
               ("II instancja", lambda row: row["instance"] == "druga")]
    _accuracy = []
    for _label, _member in _groups:
        _decided = [_verdicts[_row["saos_id"]] for _row in reviewed_rows if _row["saos_id"] in _verdicts and _member(_row)]
        if _decided:
            _accuracy.append((_label, _decided.count("correct"), len(_decided)))

    def _checks(rows):
        """Summarise quote and section availability checks for one dataset.

        args:
            rows: Judgment rows of one dataset.
        returns:
            Display values in check order.
        """
        _quotes = [_quote for _row in rows for _quote in _row["quotes"]]
        _share = lambda count, total: f"{count} z {total} ({100 * count / total:.0f}%)" if total else "—"
        return [len(_quotes), _share(sum(_q["matches"] for _q in _quotes), len(_quotes)),
                _share(sum(_q["money"] for _q in _quotes), len(_quotes)),
                _share(sum(_row["has_ruling"] for _row in rows), len(rows)),
                _share(sum(_row["has_reasoning"] for _row in rows), len(rows))]

    _check_table = pl.DataFrame({
        "kontrola": ["cytaty zapisane jako cechy", "cytat zgodny z tekstem wyroku (pozycje start/end)",
                     "cytat zawiera kwotę pieniężną", "wyrok z wyodrębnioną sentencją",
                     "wyrok z wyodrębnionym uzasadnieniem"],
        "Basal": [str(_value) for _value in _checks([_before for _before, _ in _pairs])],
        "po recenzji": [str(_value) for _value in _checks([_after for _, _after in _pairs])],
    })
    # Amount measurement comes first, followed only by the text features.
    mo.vstack([
        reviewed_text("7_intro", "definicje zmiennych, sposób ich odczytu i części wyroku, z których pochodzą."),
        mo.md("#### 7.1. Poprawność kwot"),
        accuracy_chart("Odsetek poprawnych kwot według grupy wyroków (słupki błędu: 95-procentowy przedział ufności Wilsona)", _accuracy)
        if _accuracy else mo.md("*Ocena ręczna kwot nie obejmuje wyroków z wybranego zbioru.*"),
        reviewed_text("7_amount_accuracy", "w których grupach wyroków odczyt kwoty jest najmniej trafny."),
        mo.md("#### 7.2. Cechy tekstowe: Basal a recenzja"),
        stacked_bar_chart("Cechy tekstowe: Basal a recenzja modelem językowym", _rows, _agreement),
        reviewed_text("7_review_agreement", "na ile recenzja potwierdza, zmienia lub uzupełnia cytaty wskazane przez Basal."),
        mo.md("#### 7.3. Kontrole cytatów i części wyroku"),
        plain_table(_check_table),
        reviewed_text("7_quote_checks", "co potwierdzają kontrole cytatów i czego jeszcze nie sprawdzono."),
    ])
    return


@app.cell
def _(mo):
    """Outline chapter 8 on limitations.

    args:
        mo: marimo Markdown renderer.
    returns:
        Rendered report section.
    """
    mo.md(r"""
### 8. Ograniczenia i zakres wniosków
""")
    return


@app.cell
def _(amount_scatter, colors, mo, pl, reviewed_rows, reviewed_text):
    """Show the direction of amount errors in the manually reviewed sample.

    args:
        amount_scatter: Logarithmic amount scatter renderer.
        colors: Categorical series colours.
        mo: marimo UI, display functions and notebook directory.
        pl: Polars query API.
        reviewed_rows: Reviewed judgment rows.
        reviewed_text: Description loader for the default reviewed dataset.
    returns:
        None.
    """
    _ids = {_row["saos_id"] for _row in reviewed_rows}
    _review = (pl.read_csv(mo.notebook_dir() / "assets" / "target_quality_review.csv", infer_schema=False)
               .filter(pl.col("saos_id").cast(pl.Int64).is_in(list(_ids)) & (pl.col("verdict") != "uncertain")))
    mo.stop(_review.is_empty(), mo.md("*Ocena ręczna kwot nie obejmuje wyroków z wybranego zbioru.*"))
    _points = {"correct": [], "wrong": []}
    _outside = {"none": 0, "0": 0}
    for _id, _verdict, _extracted, _expected, _part in _review.select(
            "saos_id", "verdict", "extracted_total_pln", "expected_total_pln", "part").iter_rows():
        if _expected in _outside:
            _outside[_expected] += 1
            continue
        _tip = f"SAOS {_id} ({_part}): odczytano {float(_extracted):,.0f} zł, prawidłowo {float(_expected):,.0f} zł".replace(",", " ")
        _points[_verdict].append((float(_extracted), float(_expected), _tip))
    mo.vstack([
        reviewed_text("8_intro", "mechanizmy selekcji i błędu pomiaru oraz kierunek, w którym mogą przesunąć wyniki."),
        mo.md("#### 8.1. Kierunek błędów kwoty"),
        amount_scatter("Kwota odczytana a prawidłowa (skala logarytmiczna; linia przerywana: zgodność)", [
            ("poprawna", colors["blue"], _points["correct"]),
            ("błędna", colors["orange"], _points["wrong"]),
        ]),
        mo.md(f"Poza wykresem: {_outside['none']} kwot w wyrokach bez nowego zasądzenia "
              f"i {_outside['0']} kwot, które powinny wynosić 0 zł."),
        reviewed_text("8_amount_errors", "w którą stronę błędy odczytu przesuwają kwoty i jak duże są."),
        reviewed_text("8_inappropriate_uses", "do jakich pytań te dane się nie nadają i dlaczego."),
    ])
    return


@app.cell
def _(mo, open_dataset, overview_queries, pl, plain_table, report_dataset):
    """Run the overview of the chapter 4 dataset.

    args:
        plain_table: Plain HTML table renderer.
        mo: marimo UI and display functions.
        open_dataset: Local or S3 file validator and lazy scanner.
        overview_queries: Lazy overview query builder.
        pl: Polars query API.
        report_dataset: Chapter 4 dataset dropdown.
    returns:
        Lazy scan and selectable compact table for follow-up judgment inspection.
    """
    mo.stop(not report_dataset.value)
    try:
        path, dataset = open_dataset(report_dataset.value)
        counts, sample, matching_ids = pl.collect_all(
            overview_queries(dataset), engine="streaming"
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
        mo.md("## Aneks. Przeglądarka wyroków\n### Przegląd wyroków zbioru do rozdziału 4"),
        mo.Html("<div class='dataset-path' style='min-width:0;max-width:100%'>"
                + mo.plain_text(str(path)).text + "</div>"),
        plain_table(counts.rename({
            "judgments": "wyroki", "missing_targets": "bez kwoty", "zero_targets": "kwota 0 zł",
            "matched_targets": "znaleziony fragment", "amounts_present": "kwota ustalona",
        })),
        mo.md(f"**Pierwsze {sample.height} wyroków w kolejności z pliku.**"),
        mo.md("Pozostałe wyroki otworzysz przyciskami **Poprzedni wyrok** i **Następny wyrok** albo przez ID poniżej."),
        mo.md("Widoczne są wszystkie zapisane kolumny; komórki z tekstem i JSON pokazują pierwsze 100 znaków. "
              "Zaznacz wiersz i kliknij **Pokaż wyrok** poniżej, aby zobaczyć całą treść."),
        judgment_table.style({"width": "100%", "max-width": "100%", "min-width": "0", "overflow-x": "auto"}),
    ]).style({"width": "100%", "max-width": "100%", "min-width": "0"})
    return dataset, judgment_table, navigation_ids


@app.cell
def _(dataset, judgment_table, mo, navigation_ids):
    """Reset inspection state when the dataset or the selected table row changes.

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
        mo.md("### Podgląd wyroku\nZaznacz wiersz powyżej lub wpisz ID. "
              "**Poprzedni wyrok** i **Następny wyrok** od razu otwierają sąsiednie wyroki w kolejności z pliku, także spoza tabeli."),
        mo.hstack([
            judgment,
            mo.vstack([previous_judgment, next_judgment], align="end"),
        ], align="end", justify="space-between", wrap=False),
        mo.md(f"Wyrok {_position + 1} z {len(navigation_ids)}."
              if _position is not None else "Tego wyroku nie ma w wybranym zbiorze."),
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
        mo.md(f"#### Wyrok {identifier}"),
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
