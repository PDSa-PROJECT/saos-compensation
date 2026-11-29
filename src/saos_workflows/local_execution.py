"""Run notebook stages with a selected local ZenML artifact-store root."""

import hashlib
from pathlib import Path

from zenml.client import Client
from zenml.enums import StackComponentType
from zenml.utils.env_utils import temporary_environment


def run_local_stage(pipeline, parameters, output_directory):
    """Reuse a path-specific stack for one run without changing the active default.

    args:
        pipeline: Decorated pipeline to execute synchronously.
        parameters: Explicit submitted pipeline arguments.
        output_directory: Local root for all published stage artifacts.
    returns:
        Completed ZenML pipeline run.
    """
    if not output_directory.strip():
        raise ValueError("Choose an output directory before running a stage.")
    directory = Path(output_directory).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    client = Client()
    base = client.active_stack_model
    kind = StackComponentType.ARTIFACT_STORE
    digest = hashlib.sha256(str(directory).encode()).hexdigest()[:20]
    store_name = f"notebook-local-{digest}"
    try:
        store = client.get_stack_component(kind, store_name)
    except KeyError:
        store = client.create_stack_component(
            name=store_name, flavor="local", component_type=kind,
            configuration={"path": str(directory)},
        )
    if store.flavor_name != "local" or Path(store.configuration["path"]).resolve() != directory:
        raise ValueError(f"Artifact store {store_name} does not match the selected directory.")
    components = {key: [component.id for component in values] for key, values in base.components.items()}
    components[kind] = [store.id]
    stack_name = f"{store_name}-{base.id}"
    try:
        stack = client.get_stack(stack_name)
    except KeyError:
        stack = client.create_stack(name=stack_name, components=components)
    if {key: [component.id for component in values] for key, values in stack.components.items()} != components:
        raise ValueError(f"Stack {stack_name} does not match the selected components.")
    with temporary_environment({"ZENML_ACTIVE_STACK_ID": str(stack.id)}):
        return pipeline(**parameters)
