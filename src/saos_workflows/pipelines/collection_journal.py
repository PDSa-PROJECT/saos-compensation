"""Durable checkpoints for one collection, separate from published artifacts."""

import json
from uuid import UUID, uuid4

from saos_dataset.storage.files import write_json
from saos_workflows.progress import log_progress


class CollectionJournal:
    """Store one record per object so an interrupted run does not lose prior work."""

    def __init__(self, store, parameters, resume_id):
        """Create a fresh collection or check that a resume uses the original scope.

        args:
            store: Active ZenML artifact store.
            parameters: Collection inputs that determine the resulting dataset.
            resume_id: Existing collection UUID, or None to start a new one.
        returns:
            None.
        """
        self.store = store
        self.id = str(UUID(resume_id)) if resume_id is not None else str(uuid4())
        self.resuming = resume_id is not None
        self.failures = 0
        self.root = f"{store.path.rstrip('/')}/_saos_collection/{self.id}"
        description = {"version": 1, "parameters": parameters}
        if self.resuming:
            saved = self.read("collection")
            if saved is None:
                raise ValueError(f"Collection {self.id} not found in the selected store: {self.root}")
            if saved != description:
                raise ValueError(f"Resume {self.id} with the original dates, phrases, cap and rejection filter.")
        else:
            self.write("collection", description)
        log_progress("collect_cases", f"Collection ID: {self.id}; checkpoints: {self.root}")

    def read(self, name):
        """Read a saved checkpoint; only an absent object is treated as unfinished.

        args:
            name: Internal key relative to this collection.
        returns:
            Decoded checkpoint, or None if missing.
        """
        try:
            with self.store.open(f"{self.root}/{name}.json", "rb") as source:
                return json.load(source)
        except FileNotFoundError:
            return None

    def write(self, name, value):
        """Commit a checkpoint before moving on, using an atomic local write or S3 PUT.

        args:
            name: Internal key relative to this collection.
            value: JSON-compatible checkpoint data.
        returns:
            None.
        """
        path = f"{self.root}/{name}.json"
        if path.startswith("s3://"):
            payload = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
            with self.store.open(path, "wb") as destination:
                destination.write(payload)
        else:
            write_json(path, value)

    def record_failure(self, identifier, error):
        """Record a failed fetch separately from successfully processed rows.

        args:
            identifier: Judgment ID that must be retried on resume.
            error: Error returned by the SAOS client.
        returns:
            None.
        """
        self.write(f"errors/{identifier}", {"saos_id": identifier, "error": str(error)})
        self.failures += 1
        log_progress("collect_cases", f"Judgment {identifier} will be retried on resume: {error}")
