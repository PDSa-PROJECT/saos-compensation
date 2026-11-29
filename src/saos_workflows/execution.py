"""Run notebook stages on a scoped local-orchestrator ZenML stack."""

import hashlib
from pathlib import Path

from zenml.client import Client
from zenml.enums import StackComponentType
from zenml.utils.env_utils import temporary_environment


def run_s3_stage(pipeline, parameters, stack_name):
    """Run with an explicitly registered S3 stack without changing the default.

    args:
        pipeline: Decorated pipeline to execute synchronously.
        parameters: Explicit submitted pipeline arguments.
        stack_name: Exact name of an existing ZenML local-orchestrator S3 stack.
    returns:
        Completed ZenML pipeline run.
    """
    if not stack_name.strip():
        raise ValueError("Enter the name of a registered ZenML S3 stack.")
    client = Client()
    stack = client.get_stack(stack_name.strip())
    if stack.name != stack_name.strip():
        raise ValueError("Enter the exact name of a registered ZenML S3 stack.")
    stores = stack.components.get(StackComponentType.ARTIFACT_STORE, [])
    orchestrators = stack.components.get(StackComponentType.ORCHESTRATOR, [])
    if (len(stores) != 1 or stores[0].flavor_name != "s3"
            or len(orchestrators) != 1 or orchestrators[0].flavor_name != "local"
            or stack.components.get(StackComponentType.STEP_OPERATOR)):
        raise ValueError("Choose an S3 artifact store with a local orchestrator and no step operator.")
    with temporary_environment({"ZENML_ACTIVE_STACK_ID": str(stack.id)}):
        return pipeline(**parameters)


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
