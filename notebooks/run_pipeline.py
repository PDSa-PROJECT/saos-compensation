import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    """Import execution tools without starting a pipeline or resolving artifacts.

    args:
        None.
    returns:
        UI, execution helpers and the three existing pipelines.
    """
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from uuid import UUID

    import marimo as mo

    from saos_workflows.pipelines.collect_cases import collect_cases
    from saos_workflows.pipelines.find_targets import find_targets
    from saos_workflows.pipelines.extract_features import extract_features

    return Path, ThreadPoolExecutor, UUID, collect_cases, extract_features, find_targets, mo


@app.cell
def _(Path, ThreadPoolExecutor, UUID, mo):
    """Define shared submission validation, execution and result display.

    args:
        Path: Explicit local path handling.
        ThreadPoolExecutor: Isolated thread for synchronous ZenML execution.
        UUID: Exact artifact-version ID validation.
        mo: marimo display functions.
    returns:
        Extraction parameter builder, stage executor and result renderer.
    """
    def extraction_parameters(values):
        """Validate submitted input identity and resolve its configuration directory.

        args:
            values: Submitted extraction form snapshot.
        returns:
            Explicit arguments for an existing extraction pipeline.
        """
        artifact_id = str(UUID(values["artifact_id"].strip()))
        location = values["config_dir"].strip()
        if not location:
            raise ValueError("Choose a processing configuration directory.")
        directory = Path(location).expanduser().resolve()
        for name in ("process.yaml", "basal.yaml", "features.yaml", "targets.yaml"):
            if not (directory / name).is_file():
                raise ValueError(f"Missing processing configuration: {directory / name}")
        limit = values["max_rows"].strip()
        if limit and (not limit.isascii() or not limit.isdecimal() or int(limit) <= 0):
            raise ValueError("Max rows must be a positive integer, or blank for all rows.")
        return {
            "artifact_id": artifact_id,
            "config_dir": str(directory),
            "max_rows": int(limit) if limit else None,
            "drop_rejected": values["drop_rejected"],
        }

    def execute_stage(pipeline, stage, parameters):
        """Run one submitted stage outside marimo's event loop and resolve its output.

        args:
            pipeline: Existing decorated pipeline callable.
            stage: Pipeline name used to locate its published step output.
            parameters: Submitted and validated arguments.
        returns:
            Completed run identity and created Parquet location, without table loading.
        """
        # Extraction steps use asyncio.run; isolate them from the notebook's event loop.
        with ThreadPoolExecutor(max_workers=1) as executor:
            run = executor.submit(pipeline, **parameters).result()
        version = run.steps[f"{stage}_step"].outputs["output"][0]
        uri = version.load().uri
        return {
            "stage": stage,
            "run_id": str(run.id),
            "run_name": run.name,
            "artifact_id": str(version.id),
            "filename": uri.rsplit("/", 1)[-1],
            "output_directory": uri.rsplit("/", 1)[0],
            "parquet_path": uri,
            "parameters": parameters,
        }

    def show_result(result, error):
        """Display successful publication separately from execution failures.

        args:
            result: Completed stage summary, or None.
            error: Failure message, or None.
        returns:
            marimo output with a copyable file path and artifact ID.
        """
        if error is not None:
            return mo.callout(mo.plain_text(error), kind="danger")
        if result is None:
            return mo.md("Not run. Submit this stage's form to start it.")
        return mo.vstack([
            mo.callout("Completed. Created artifact details are shown below.", kind="success"),
            mo.md("**Created Parquet file** — copy this path into `explore_dataset.py`:"),
            mo.plain_text(result["parquet_path"]),
            mo.json(result),
        ])

    return execute_stage, extraction_parameters, show_result


@app.cell
def _(mo):
    """Present collection controls without executing requests on control changes.

    args:
        mo: marimo UI and display functions.
    returns:
        Submitted collection form.
    """
    collection_form = mo.ui.dictionary({
        "start_date": mo.ui.date(value="2020-01-01", label="First judgment date"),
        "end_date": mo.ui.date(value="2020-12-31", label="Last judgment date"),
        "phrases": mo.ui.text_area(value="zadośćuczynienie", label="Search phrases — one per line"),
        "max_records": mo.ui.number(start=0, step=1, value=4, label="Maximum fetched records (0 = all)"),
        "timeout": mo.ui.number(start=0.1, step=0.1, value=30.0, label="HTTP timeout (seconds)"),
        "drop_rejected": mo.ui.checkbox(value=False, label="Drop filtered/rejected rows"),
    }).form(submit_button_label="Collect cases")
    mo.vstack([
        mo.md("""
        # Run the judgment pipelines

        Submit each stage separately. Collection accesses SAOS, targets use MiniLM,
        and features use Basal where needed. Editing a control does not run a stage.

        Outputs use the active **ZenML artifact store**: each run creates its own
        directory containing `data.parquet`. Completed paths and artifact-version
        IDs appear below. Existing inputs are selected by exact artifact UUID.

        ## 1. Collect cases
        The cap counts fetched judgments before optional rejection filtering.
        """),
        collection_form,
    ])
    return (collection_form,)


@app.cell
def _(collect_cases, collection_form, execute_stage, mo, show_result):
    """Execute collection only from its submitted form snapshot.

    args:
        collect_cases: Existing collection pipeline.
        collection_form: Explicit collection submission.
        execute_stage: Blocking stage execution with event-loop isolation.
        mo: marimo progress display.
        show_result: Publication result display.
    returns:
        Completed collection summary, or None on no submission or failure.
    """
    collection_result = None
    _error = None
    if collection_form.value is not None:
        try:
            _values = collection_form.value
            _parameters = {
                "start_date": _values["start_date"].isoformat(),
                "end_date": _values["end_date"].isoformat(),
                "phrases": [line.strip() for line in _values["phrases"].splitlines() if line.strip()],
                "max_records": _values["max_records"],
                "timeout": _values["timeout"],
                "drop_rejected": _values["drop_rejected"],
            }
            with mo.status.spinner(title="Collecting cases…"):
                collection_result = execute_stage(collect_cases, "collect_cases", _parameters)
        except Exception as _exception:
            _error = f"Collection failed: {_exception}"
    show_result(collection_result, _error)
    return (collection_result,)


@app.cell
def _(collection_result, mo):
    """Prepare target controls using the completed collection or an explicit UUID.

    args:
        collection_result: Optional completed collection summary.
        mo: marimo UI and display functions.
    returns:
        Submitted target-extraction form.
    """
    target_form = mo.ui.dictionary({
        "artifact_id": mo.ui.text(
            value=collection_result["artifact_id"] if collection_result else "",
            label="Collection artifact-version UUID", full_width=True,
        ),
        "config_dir": mo.ui.text(value="configs/dataset/processing", label="Processing configuration directory",
                                 full_width=True),
        "max_rows": mo.ui.text(value="10", label="First N input rows (blank = all)"),
        "drop_rejected": mo.ui.checkbox(value=False, label="Drop rows without confirmed targets"),
    }).form(submit_button_label="Find targets")
    mo.vstack([
        mo.md("""
        ## 2. Find targets
        Use the completed collection ID or paste an existing exact artifact-version UUID.
        Choose the directory containing `process.yaml`, `basal.yaml`, `features.yaml`
        and `targets.yaml`. Runtime environment overrides still apply.
        Limits apply before extraction; confirmed zero awards survive filtering.
        """),
        target_form,
    ])
    return (target_form,)


@app.cell
def _(execute_stage, extraction_parameters, find_targets, mo, show_result, target_form):
    """Run target extraction only after its own explicit submission.

    args:
        execute_stage: Blocking stage execution with event-loop isolation.
        extraction_parameters: Submitted configuration and ID validator.
        find_targets: Existing target pipeline.
        mo: marimo progress display.
        show_result: Publication result display.
        target_form: Explicit target submission.
    returns:
        Completed target summary, or None on no submission or failure.
    """
    target_result = None
    _error = None
    if target_form.value is not None:
        try:
            _parameters = extraction_parameters(target_form.value)
            with mo.status.spinner(title="Finding targets…"):
                target_result = execute_stage(find_targets, "find_targets", _parameters)
        except Exception as _exception:
            _error = f"Target extraction failed: {_exception}"
    show_result(target_result, _error)
    return (target_result,)


@app.cell
def _(mo, target_result):
    """Prepare feature controls without automatically launching the next stage.

    args:
        mo: marimo UI and display functions.
        target_result: Optional completed target summary.
    returns:
        Submitted feature-extraction form.
    """
    feature_form = mo.ui.dictionary({
        "artifact_id": mo.ui.text(
            value=target_result["artifact_id"] if target_result else "",
            label="Target artifact-version UUID", full_width=True,
        ),
        "config_dir": mo.ui.text(
            value=target_result["parameters"]["config_dir"] if target_result else "configs/dataset/processing",
            label="Processing configuration directory", full_width=True,
        ),
        "max_rows": mo.ui.text(value="10", label="First N input rows (blank = all)"),
        "drop_rejected": mo.ui.checkbox(value=False, label="Keep only eligible feature rows"),
    }).form(submit_button_label="Extract features")
    mo.vstack([
        mo.md("""
        ## 3. Extract features
        Use the completed target ID or paste an existing exact artifact-version UUID.
        This stage can load Basal and locality data. Dropping ineligible rows also
        omits invalid debug attempts. Inputs remain intact.
        """),
        feature_form,
    ])
    return (feature_form,)


@app.cell
def _(execute_stage, extract_features, extraction_parameters, feature_form, mo, show_result):
    """Run feature extraction only after its own explicit submission.

    args:
        execute_stage: Blocking stage execution with event-loop isolation.
        extract_features: Existing feature pipeline.
        extraction_parameters: Submitted configuration and ID validator.
        feature_form: Explicit feature submission.
        mo: marimo progress display.
        show_result: Publication result display.
    returns:
        Completed feature summary, or None on no submission or failure.
    """
    feature_result = None
    _error = None
    if feature_form.value is not None:
        try:
            _parameters = extraction_parameters(feature_form.value)
            with mo.status.spinner(title="Extracting features…"):
                feature_result = execute_stage(extract_features, "extract_features", _parameters)
        except Exception as _exception:
            _error = f"Feature extraction failed: {_exception}"
    show_result(feature_result, _error)
    return (feature_result,)


if __name__ == "__main__":
    app.run()
