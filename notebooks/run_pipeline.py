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
    from saos_workflows.local_execution import run_local_stage
    from saos_workflows.progress import log_progress
    from saos_workflows.catalogue import list_stage_datasets

    return Path, ThreadPoolExecutor, UUID, collect_cases, extract_features, find_targets, list_stage_datasets, log_progress, mo, run_local_stage


@app.cell
def _(Path, ThreadPoolExecutor, UUID, log_progress, mo, run_local_stage):
    """Define shared submission validation, execution and result display.

    args:
        Path: Explicit local path handling.
        ThreadPoolExecutor: Isolated thread for synchronous ZenML execution.
        UUID: Exact artifact-version ID validation.
        log_progress: Immediately flushed terminal progress.
        mo: marimo display functions.
        run_local_stage: Scoped local artifact-store execution.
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
        if not values["artifact_id"]:
            raise ValueError("Select an input dataset before running this stage.")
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

    def execute_stage(pipeline, stage, parameters, output_directory):
        """Run one submitted stage outside marimo's event loop and resolve its output.

        args:
            pipeline: Existing decorated pipeline callable.
            stage: Pipeline name used to locate its published step output.
            parameters: Submitted and validated arguments.
            output_directory: Shared local artifact-store root.
        returns:
            Completed run identity and created Parquet location, without table loading.
        """
        # Extraction steps use asyncio.run; isolate them from the notebook's event loop.
        log_progress(stage, f"Starting; output root: {Path(output_directory).expanduser().resolve()}")
        with ThreadPoolExecutor(max_workers=1) as executor:
            run = executor.submit(run_local_stage, pipeline, parameters, output_directory).result()
        version = run.steps[f"{stage}_step"].outputs["output"][0]
        uri = version.load().uri
        log_progress(stage, f"Completed run {run.id}; artifact {version.id}; saved {uri}")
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
            log_progress("runner", error)
            return mo.callout(mo.plain_text(error), kind="danger")
        if result is None:
            return mo.md("Not run. Submit this stage's form to start it.")
        return mo.vstack([
            mo.callout("Completed. Created artifact details are shown below.", kind="success"),
            mo.md("**Created Parquet file** — use Browse / refresh in the exploration notebook to select this dataset:"),
            mo.plain_text(result["parquet_path"]),
            mo.json(result),
        ])

    return execute_stage, extraction_parameters, show_result


@app.cell
def _(mo):
    """Choose the shared output root before preparing stage submissions.

    args:
        mo: marimo UI and display functions.
    returns:
        Shared local output-directory selector.
    """
    output_directory = mo.ui.text(value="saos_datasets", label="Output directory for all three stages",
                                  full_width=True)
    mo.vstack([
        mo.md("""
        # Run the judgment pipelines

        Choose a local output root (absolute or relative to the working directory).
        All three stages publish here through ZenML, which creates unique run
        subdirectories containing dated, storage- and stage-named Parquet files. Editing this path resets stage
        forms; submit each stage explicitly to run it.
        """),
        output_directory,
    ])
    return (output_directory,)


@app.cell
def _(mo):
    """Offer an explicit refresh of saved input choices without running pipelines.

    args:
        mo: marimo UI functions.
    returns:
        Dataset catalogue refresh button.
    """
    catalogue_refresh = mo.ui.run_button(label="Refresh saved datasets")
    mo.vstack([mo.md("Saved inputs are listed from this ZenML project's registered artifacts."), catalogue_refresh])
    return (catalogue_refresh,)


@app.cell
def _(list_stage_datasets, mo):
    """Build readable stage-specific input selectors with explicit discovery errors.

    args:
        list_stage_datasets: Registered artifact catalogue reader.
        mo: marimo UI and warning display.
    returns:
        Dataset dropdown builder and catalogue notice renderer.
    """
    def dataset_selector(stage, completed):
        """Select an exact registered artifact using a human-readable label.

        args:
            stage: Required upstream pipeline.
            completed: Latest successful upstream result in this notebook, if any.
        returns:
            Dropdown and accompanying catalogue status display.
        """
        try:
            options, errors = list_stage_datasets(stage)
        except Exception as error:
            options, errors = {}, [f"Could not list saved datasets: {error}"]
        selected = None
        if completed:
            selected = next((label for label, identifier in options.items()
                             if identifier == completed["artifact_id"]), None)
            if selected is None:
                selected = f"Just completed | {stage} | {completed['filename']}"
                options = {selected: completed["artifact_id"], **options}
        notices = [mo.callout(mo.plain_text(error), kind="warn") for error in errors]
        if not options:
            notices.append(mo.md(f"No available **{stage}** datasets. Run that stage, then refresh."))
        return mo.ui.dropdown(options, value=selected, label="Input dataset — newest first", full_width=True), mo.vstack(notices)

    return (dataset_selector,)


@app.cell
def _(mo, output_directory):
    """Present collection controls without executing requests on control changes.

    args:
        mo: marimo UI and display functions.
        output_directory: Shared local output-directory selector.
    returns:
        Submitted collection form.
    """
    collection_directory = output_directory.value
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
        Submit each stage separately. Collection accesses SAOS, targets use MiniLM,
        and features use Basal where needed. Editing a control does not run a stage.

        Completed paths and artifact-version IDs appear below.
        Select existing inputs from the saved-dataset dropdowns below.

        ## 1. Collect cases
        The cap counts fetched judgments before optional rejection filtering.
        """),
        collection_form,
    ])
    return collection_directory, collection_form


@app.cell
def _(collect_cases, collection_directory, collection_form, execute_stage, mo, show_result):
    """Execute collection only from its submitted form snapshot.

    args:
        collect_cases: Existing collection pipeline.
        collection_directory: Output root captured when preparing the form.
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
                collection_result = execute_stage(collect_cases, "collect_cases", _parameters, collection_directory)
        except Exception as _exception:
            _error = f"Collection failed: {_exception}"
    show_result(collection_result, _error)
    return (collection_result,)


@app.cell
def _(catalogue_refresh, collection_result, dataset_selector, mo, output_directory):
    """Prepare target controls using the completed collection or an explicit UUID.

    args:
        catalogue_refresh: Explicit catalogue refresh trigger.
        collection_result: Optional completed collection summary.
        dataset_selector: Readable stage-specific dataset dropdown builder.
        mo: marimo UI and display functions.
        output_directory: Shared local output-directory selector.
    returns:
        Submitted target-extraction form.
    """
    target_directory = output_directory.value
    _refresh = catalogue_refresh.value
    _selector, _notice = dataset_selector("collect_cases", collection_result)
    target_form = mo.ui.dictionary({
        "artifact_id": _selector,
        "config_dir": mo.ui.text(value="configs/dataset/processing", label="Processing configuration directory",
                                 full_width=True),
        "max_rows": mo.ui.text(value="10", label="First N input rows (blank = all)"),
        "drop_rejected": mo.ui.checkbox(value=False, label="Drop rows without confirmed targets"),
    }).form(submit_button_label="Find targets")
    mo.vstack([
        mo.md("""
        ## 2. Find targets
        Select a saved collection dataset. The latest completed collection is preselected.
        Choose the directory containing `process.yaml`, `basal.yaml`, `features.yaml`
        and `targets.yaml`. Runtime environment overrides still apply.
        Limits apply before extraction; confirmed zero awards survive filtering.
        """),
        _notice,
        target_form,
    ])
    return target_directory, target_form


@app.cell
def _(execute_stage, extraction_parameters, find_targets, mo, show_result, target_directory, target_form):
    """Run target extraction only after its own explicit submission.

    args:
        execute_stage: Blocking stage execution with event-loop isolation.
        extraction_parameters: Submitted configuration and ID validator.
        find_targets: Existing target pipeline.
        mo: marimo progress display.
        show_result: Publication result display.
        target_directory: Output root captured when preparing the form.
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
                target_result = execute_stage(find_targets, "find_targets", _parameters, target_directory)
        except Exception as _exception:
            _error = f"Target extraction failed: {_exception}"
    show_result(target_result, _error)
    return (target_result,)


@app.cell
def _(catalogue_refresh, dataset_selector, mo, output_directory, target_result):
    """Prepare feature controls without automatically launching the next stage.

    args:
        catalogue_refresh: Explicit catalogue refresh trigger.
        dataset_selector: Readable stage-specific dataset dropdown builder.
        mo: marimo UI and display functions.
        output_directory: Shared local output-directory selector.
        target_result: Optional completed target summary.
    returns:
        Submitted feature-extraction form.
    """
    feature_directory = output_directory.value
    _refresh = catalogue_refresh.value
    _selector, _notice = dataset_selector("find_targets", target_result)
    feature_form = mo.ui.dictionary({
        "artifact_id": _selector,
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
        Select a saved target-extraction dataset. The latest completed target output is preselected.
        This stage can load Basal and locality data. Dropping ineligible rows also
        omits invalid debug attempts. Inputs remain intact.
        """),
        _notice,
        feature_form,
    ])
    return feature_directory, feature_form


@app.cell
def _(execute_stage, extract_features, extraction_parameters, feature_directory, feature_form, mo, show_result):
    """Run feature extraction only after its own explicit submission.

    args:
        execute_stage: Blocking stage execution with event-loop isolation.
        extract_features: Existing feature pipeline.
        extraction_parameters: Submitted configuration and ID validator.
        feature_directory: Output root captured when preparing the form.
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
                feature_result = execute_stage(extract_features, "extract_features", _parameters, feature_directory)
        except Exception as _exception:
            _error = f"Feature extraction failed: {_exception}"
    show_result(feature_result, _error)
    return (feature_result,)


if __name__ == "__main__":
    app.run()
