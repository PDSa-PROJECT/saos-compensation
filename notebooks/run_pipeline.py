import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    """Import execution tools without starting a pipeline or resolving artifacts.

    args:
        None.
    returns:
        UI, execution helpers and the five pipelines.
    """
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from uuid import UUID

    import marimo as mo

    from saos_workflows.pipelines.collect_cases import collect_cases
    from saos_workflows.pipelines.find_targets import find_targets
    from saos_workflows.pipelines.extract_features import extract_features
    from saos_workflows.pipelines.build_case_dataset import build_case_dataset
    from saos_workflows.pipelines.prepare_training_data import prepare_training_data
    from saos_workflows.execution import run_local_stage, run_s3_stage
    from saos_workflows.progress import log_progress
    from saos_workflows.catalogue import list_stage_datasets

    return Path, ThreadPoolExecutor, UUID, build_case_dataset, collect_cases, extract_features, find_targets, list_stage_datasets, log_progress, mo, prepare_training_data, run_local_stage, run_s3_stage


@app.cell
def _(Path, ThreadPoolExecutor, UUID, log_progress, mo, run_local_stage, run_s3_stage):
    """Define shared submission validation, execution and result display.

    args:
        Path: Explicit local path handling.
        ThreadPoolExecutor: Isolated thread for synchronous ZenML execution.
        UUID: Exact artifact-version ID validation.
        log_progress: Immediately flushed terminal progress.
        mo: marimo display functions.
        run_local_stage: Scoped local artifact-store execution.
        run_s3_stage: Scoped registered S3 stack execution.
    returns:
        Extraction parameter builder, stage executor and result renderer.
    """
    def processing_directory(location):
        """Resolve the directory and validate the required processing files.

        args:
            location: Submitted processing configuration directory.
        returns:
            Absolute processing configuration directory.
        """
        if not location.strip():
            raise ValueError("Choose a processing configuration directory.")
        directory = Path(location.strip()).expanduser().resolve()
        for name in ("process.yaml", "basal.yaml", "features.yaml", "targets.yaml"):
            if not (directory / name).is_file():
                raise ValueError(f"Missing processing configuration: {directory / name}")
        return str(directory)

    def collection_parameters(values):
        """Prepare collection inputs for either submission mode.

        args:
            values: Submitted acquisition controls.
        returns:
            Collection arguments.
        """
        return {
            "start_date": values["start_date"].isoformat(),
            "end_date": values["end_date"].isoformat(),
            "phrases": [line.strip() for line in values["phrases"].splitlines() if line.strip()],
            "max_records": values["max_records"],
            "timeout": values["timeout"],
            "drop_rejected": values["drop_rejected"],
        }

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
        directory = processing_directory(values["config_dir"])
        limit = values["max_rows"].strip()
        if limit and (not limit.isascii() or not limit.isdecimal() or int(limit) <= 0):
            raise ValueError("Max rows must be a positive integer, or blank for all rows.")
        return {
            "artifact_id": artifact_id,
            "config_dir": directory,
            "max_rows": int(limit) if limit else None,
            "drop_rejected": values["drop_rejected"],
        }

    def execute_stage(pipeline, stage, parameters, destination):
        """Run one submitted stage outside marimo's event loop and resolve its output.

        args:
            pipeline: Existing decorated pipeline callable.
            stage: Pipeline name used to locate its published step output.
            parameters: Submitted and validated arguments.
            destination: Selected backend and its local root or ZenML stack name.
        returns:
            Completed run identity and created Parquet location, without table loading.
        """
        # Extraction steps use asyncio.run; isolate them from the notebook's event loop.
        backend, location = destination
        execute = run_local_stage if backend == "Local" else run_s3_stage
        log_progress(stage, f"Starting; output destination ({backend}): {location}")
        with ThreadPoolExecutor(max_workers=1) as executor:
            run = executor.submit(execute, pipeline, parameters, location).result()
        version = run.steps[f"{stage}_step"].outputs["output"][0]
        uri = version.load().uri
        log_progress(stage, f"Completed run {run.id}; artifact {version.id}; saved {uri}")
        result = {
            "stage": stage,
            "run_id": str(run.id),
            "run_name": run.name,
            "artifact_id": str(version.id),
            "filename": uri.rsplit("/", 1)[-1],
            "output_directory": uri.rsplit("/", 1)[0],
            "parquet_path": uri,
            "parameters": parameters,
        }
        if stage == "prepare_training_data":
            result["split_artifact_id"] = str(run.steps["create_splits_step"].outputs["output"][0].id)
        return result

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
            mo.md("**Created Parquet file**"),
            mo.plain_text(result["parquet_path"]),
            mo.json(result),
        ])

    return collection_parameters, execute_stage, extraction_parameters, processing_directory, show_result


@app.cell
def _(mo):
    """Choose the shared output root before preparing stage submissions.

    args:
        mo: marimo UI and display functions.
    returns:
        Storage type, local directory and optional registered S3 stack selector.
    """
    output_backend = mo.ui.dropdown(["Local", "S3"], value="Local", label="Output storage")
    output_directory = mo.ui.text(value="saos_datasets", label="Output directory for all stages",
                                  full_width=True)
    s3_stack = mo.ui.text(label="Registered ZenML S3 stack name", full_width=True)
    mo.vstack([
        mo.md("""
        # Run the judgment pipelines

        Choose **Local** and enter a directory, or choose **S3** and enter the name of
        a registered ZenML stack with an S3 artifact store and local orchestrator.
        Editing the selected destination resets stage forms. Only submitting a stage starts it.
        """),
        output_backend,
        output_directory,
        s3_stack,
    ])
    return output_backend, output_directory, s3_stack


@app.cell
def _(output_backend, output_directory, s3_stack):
    """Capture a destination without creating a stack or contacting S3.

    args:
        output_backend: Explicit Local/S3 selection.
        output_directory: Local path input.
        s3_stack: Registered stack name input.
    returns:
        Backend and destination shared by all stage forms.
    """
    output_destination = (output_backend.value, output_directory.value if output_backend.value == "Local" else s3_stack.value)
    return (output_destination,)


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
def _(mo):
    """Create consistent acquisition controls without triggering a run.

    args:
        mo: Marimo form components.
    returns:
        Function producing fresh acquisition controls for a form.
    """
    def collection_controls(default_cap):
        """Create acquisition controls with a mode-specific default cap.

        args:
            default_cap: Default maximum fetched records.
        returns:
            Collection form fields.
        """
        return {
            "start_date": mo.ui.date(value="2020-01-01", label="First judgment date"),
            "end_date": mo.ui.date(value="2020-12-31", label="Last judgment date"),
            "phrases": mo.ui.text_area(value="zadośćuczynienie", label="Search phrases — one per line"),
            "max_records": mo.ui.number(start=0, step=1, value=default_cap, label="Maximum fetched records (0 = all)"),
            "timeout": mo.ui.number(start=0.1, step=0.1, value=30.0, label="HTTP timeout (seconds)"),
            "drop_rejected": mo.ui.checkbox(value=False, label="Drop filtered/rejected rows at collection"),
        }

    return (collection_controls,)


@app.cell
def _(collection_controls, mo, output_destination):
    """Present a single submission for the full workflow.

    args:
        collection_controls: Acquisition field factory.
        mo: Marimo UI and display functions.
        output_destination: Selected artifact store.
    returns:
        Workflow form and its selected destination.
    """
    workflow_directory = output_destination
    workflow_form = mo.ui.dictionary({
        **collection_controls(200),
        "config_dir": mo.ui.text(value="configs/dataset/processing", label="Processing configuration directory"),
        "forecast_path": mo.ui.text(label="Optional CPI forecast CSV"),
        "review_model": mo.ui.text(label="Claude model ID (blank = tabular only)"),
    }).form(submit_button_label="Run all pipelines")
    mo.vstack([mo.md("""
    ## Run all pipelines
    Collect cases → Find targets → Build case dataset → Extract features → Prepare training data.

    A review model adds a reviewed text pass after tabular preparation, using the same split.
    It requires `ANTHROPIC_API_KEY` and sends candidate descriptions and their evidence to Anthropic.
    Preparation needs at least seven independent incident groups. If a stage fails, earlier outputs remain available.
    """), workflow_form])
    return workflow_directory, workflow_form


@app.cell
def _(build_case_dataset, collect_cases, collection_parameters, execute_stage, extract_features, find_targets,
      mo, prepare_training_data, processing_directory, workflow_directory, workflow_form):
    """Run the submitted workflow in order and retain completed artifact references.

    args:
        build_case_dataset: Case assembly pipeline.
        collect_cases: Acquisition pipeline.
        collection_parameters: Shared acquisition input builder.
        execute_stage: Isolated stage runner.
        extract_features: Case feature pipeline.
        find_targets: Judgment target pipeline.
        mo: Marimo progress and result display.
        prepare_training_data: Training preparation pipeline.
        processing_directory: Processing configuration validator.
        workflow_directory: Selected artifact store.
        workflow_form: Explicit workflow submission.
    returns:
        Completed stage summaries, even if a later stage fails.
    """
    workflow_results = []
    _result_widgets = []
    if workflow_form.value is not None:
        def _run(pipeline, **parameters):
            """Run one stage and save its result before starting the next one.

            args:
                pipeline: Decorated pipeline callable.
                parameters: Explicit inputs for that stage.
            returns:
                Completed artifact summary.
            """
            with mo.status.spinner(title=f"Running {_stage_labels[pipeline]}…"):
                result = execute_stage(pipeline, _stage_labels[pipeline], parameters, workflow_directory)
            workflow_results.append(result)
            return result

        _stage_labels = {collect_cases: "collect_cases", find_targets: "find_targets",
                         build_case_dataset: "build_case_dataset", extract_features: "extract_features",
                         prepare_training_data: "prepare_training_data"}
        try:
            _values = workflow_form.value
            _config = processing_directory(_values["config_dir"])
            _forecast = _values["forecast_path"].strip() or None
            _model = _values["review_model"].strip() or None
            _collection = _run(collect_cases, **collection_parameters(_values))
            _targets = _run(find_targets, artifact_id=_collection["artifact_id"], config_dir=_config)
            _cases = _run(build_case_dataset, artifact_id=_targets["artifact_id"])
            _features = _run(extract_features, artifact_id=_cases["artifact_id"], config_dir=_config)
            _baseline = _run(prepare_training_data, artifact_id=_features["artifact_id"], forecast_path=_forecast)
            if _model:
                _reviewed = _run(extract_features, artifact_id=_cases["artifact_id"], config_dir=_config, review_model=_model)
                _run(prepare_training_data, artifact_id=_reviewed["artifact_id"], forecast_path=_forecast,
                     split_artifact_id=_baseline["split_artifact_id"], include_text=True)
        except Exception as _error:
            _result_widgets.append(mo.callout(mo.plain_text(f"Workflow stopped: {_error}"), kind="danger"))
        _result_widgets.extend(mo.json(result) for result in workflow_results)
    mo.vstack(_result_widgets)
    return (workflow_results,)


@app.cell
def _(collection_controls, mo, output_destination):
    """Present collection controls without executing requests on control changes.

    args:
        collection_controls: Acquisition field factory.
        mo: marimo UI and display functions.
        output_destination: Shared backend and destination selection.
    returns:
        Submitted collection form.
    """
    collection_directory = output_destination
    collection_form = mo.ui.dictionary(collection_controls(4)).form(submit_button_label="Collect cases")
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
def _(collect_cases, collection_directory, collection_form, collection_parameters, execute_stage, mo, show_result):
    """Execute collection only from its submitted form snapshot.

    args:
        collect_cases: Existing collection pipeline.
        collection_directory: Destination captured when preparing the form.
        collection_form: Explicit collection submission.
        collection_parameters: Shared collection input builder.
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
            _parameters = collection_parameters(collection_form.value)
            with mo.status.spinner(title="Collecting cases…"):
                collection_result = execute_stage(collect_cases, "collect_cases", _parameters, collection_directory)
        except Exception as _exception:
            _error = f"Collection failed: {_exception}"
    show_result(collection_result, _error)
    return (collection_result,)


@app.cell
def _(catalogue_refresh, collection_result, dataset_selector, mo, output_destination):
    """Prepare target controls using the completed collection or an explicit UUID.

    args:
        catalogue_refresh: Explicit catalogue refresh trigger.
        collection_result: Optional completed collection summary.
        dataset_selector: Readable stage-specific dataset dropdown builder.
        mo: marimo UI and display functions.
        output_destination: Shared backend and destination selection.
    returns:
        Submitted target-extraction form.
    """
    target_directory = output_destination
    _refresh = catalogue_refresh.value
    _selector, _notice = dataset_selector("collect_cases", collection_result)
    target_form = mo.ui.dictionary({
        "artifact_id": _selector,
        "config_dir": mo.ui.text(value="configs/dataset/processing", label="Processing configuration directory",
                                 full_width=True),
        "max_rows": mo.ui.text(label="First N input rows (blank = all)"),
        "drop_rejected": mo.ui.checkbox(value=False, label="Drop rows without confirmed targets"),
    }).form(submit_button_label="Find targets")
    mo.vstack([
        mo.md("""
        ## 2. Find targets
        Select a saved collection dataset. The latest completed collection is preselected.
        Choose the directory containing `process.yaml`, `basal.yaml`, `features.yaml`
        and `targets.yaml`. Runtime environment overrides still apply.
        Leave the row limit blank and filtering off to build the case dataset next.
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
        target_directory: Destination captured when preparing the form.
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
def _(catalogue_refresh, dataset_selector, mo, output_destination, target_result):
    """Prepare the case assembly form without starting work.

    args:
        catalogue_refresh: Explicit catalogue refresh trigger.
        dataset_selector: Stage-specific dataset selector.
        mo: Marimo UI and display functions.
        output_destination: Selected artifact store.
        target_result: Optional newly completed target stage.
    returns:
        Case form and its selected destination.
    """
    _refresh = catalogue_refresh.value
    case_directory = output_destination
    _selector, _notice = dataset_selector("find_targets", target_result)
    case_form = mo.ui.dictionary({"artifact_id": _selector}).form(submit_button_label="Build case dataset")
    mo.vstack([mo.md("## 3. Build case dataset\nSelect a target artifact made without row limits or filtering."), _notice, case_form])
    return case_directory, case_form


@app.cell
def _(UUID, build_case_dataset, case_directory, case_form, execute_stage, mo, show_result):
    """Build cases on explicit submission.

    args:
        UUID: Artifact ID validator.
        build_case_dataset: Case assembly pipeline.
        case_directory: Selected artifact store.
        case_form: Case assembly submission.
        execute_stage: Isolated pipeline runner.
        mo: Marimo progress display.
        show_result: Publication result renderer.
    returns:
        Case artifact summary, if completed.
    """
    case_result, _error = None, None
    if case_form.value is not None:
        try:
            _parameters = {"artifact_id": str(UUID(case_form.value["artifact_id"] or ""))}
            with mo.status.spinner(title="Building cases…"):
                case_result = execute_stage(build_case_dataset, "build_case_dataset", _parameters, case_directory)
        except Exception as _exception:
            _error = f"Case assembly failed: {_exception}"
    show_result(case_result, _error)
    return (case_result,)


@app.cell
def _(case_result, catalogue_refresh, dataset_selector, mo, output_destination, target_result):
    """Prepare feature controls without automatically launching the next stage.

    args:
        case_result: Optional completed case assembly summary.
        catalogue_refresh: Explicit catalogue refresh trigger.
        dataset_selector: Readable stage-specific dataset dropdown builder.
        mo: marimo UI and display functions.
        output_destination: Shared backend and destination selection.
        target_result: Optional completed target summary.
    returns:
        Submitted feature-extraction form.
    """
    feature_directory = output_destination
    _refresh = catalogue_refresh.value
    _selector, _notice = dataset_selector("build_case_dataset", case_result)
    feature_form = mo.ui.dictionary({
        "artifact_id": _selector,
        "config_dir": mo.ui.text(
            value=target_result["parameters"]["config_dir"] if target_result else "configs/dataset/processing",
            label="Processing configuration directory", full_width=True,
        ),
        "review_model": mo.ui.text(label="Claude model ID (blank = tabular only)"),
    }).form(submit_button_label="Extract features")
    mo.vstack([
        mo.md("""
        ## 4. Extract features
        Select a saved case dataset. Set an explicit review model to extract and review
        descriptions. That mode sends candidate descriptions and their evidence to Anthropic
        and requires `ANTHROPIC_API_KEY`. Tabular-only extraction does not run Basal or Claude.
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
        feature_directory: Destination captured when preparing the form.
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
            _values = feature_form.value
            _parameters = extraction_parameters({**_values, "max_rows": "", "drop_rejected": False})
            _parameters.pop("max_rows")
            _parameters.pop("drop_rejected")
            _parameters["review_model"] = _values["review_model"].strip() or None
            with mo.status.spinner(title="Extracting features…"):
                feature_result = execute_stage(extract_features, "extract_features", _parameters, feature_directory)
        except Exception as _exception:
            _error = f"Feature extraction failed: {_exception}"
    show_result(feature_result, _error)
    return (feature_result,)


@app.cell
def _(catalogue_refresh, dataset_selector, feature_result, mo, output_destination):
    """Prepare training data controls without starting a pipeline.

    args:
        catalogue_refresh: Explicit catalogue refresh trigger.
        dataset_selector: Stage-specific dataset selector.
        feature_result: Optional completed feature stage summary.
        mo: Marimo UI and display functions.
        output_destination: Selected artifact store.
    returns:
        Training data form and its selected destination.
    """
    _refresh = catalogue_refresh.value
    training_directory = output_destination
    _selector, _notice = dataset_selector("extract_features", feature_result)
    training_form = mo.ui.dictionary({
        "artifact_id": _selector,
        "forecast_path": mo.ui.text(label="Optional CPI forecast CSV"),
        "split_artifact_id": mo.ui.text(label="Frozen split artifact UUID (required for reviewed features)"),
        "include_text": mo.ui.checkbox(label="Include text embeddings"),
        "same_text_subset": mo.ui.checkbox(label="Use only text-eligible cases for a tabular comparison"),
    }).form(submit_button_label="Prepare training data")
    mo.vstack([mo.md("## 5. Prepare training data"), _notice, training_form])
    return training_directory, training_form


@app.cell
def _(UUID, execute_stage, mo, prepare_training_data, show_result, training_directory, training_form):
    """Prepare the model inputs on explicit submission.

    args:
        UUID: Artifact ID validator.
        execute_stage: Isolated pipeline runner.
        mo: Marimo progress display.
        prepare_training_data: Training preparation pipeline.
        show_result: Publication result renderer.
        training_directory: Selected artifact store.
        training_form: Training preparation submission.
    returns:
        Training data artifact summary, if completed.
    """
    training_result, _error = None, None
    if training_form.value is not None:
        try:
            _values = training_form.value
            _split = _values["split_artifact_id"].strip()
            _parameters = {**_values, "artifact_id": str(UUID(_values["artifact_id"] or "")),
                           "split_artifact_id": str(UUID(_split)) if _split else None,
                           "forecast_path": _values["forecast_path"].strip() or None}
            with mo.status.spinner(title="Preparing training data…"):
                training_result = execute_stage(prepare_training_data, "prepare_training_data", _parameters, training_directory)
        except Exception as _exception:
            _error = f"Training preparation failed: {_exception}"
    show_result(training_result, _error)
    return (training_result,)


if __name__ == "__main__":
    app.run()
