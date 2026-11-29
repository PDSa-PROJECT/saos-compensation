"""Validated row controls and optional container identity for workflow runs."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictBool
from pydantic_settings import BaseSettings, SettingsConfigDict

from saos_dataset.settings import NonblankString


RowLimit = Annotated[int, Field(strict=True, gt=0)]


class RowSelectionSettings(BaseModel):
    """Limit input rows before extraction and optionally omit unsuccessful output."""

    model_config = ConfigDict(strict=True, extra="forbid")

    max_rows: RowLimit | None = None
    drop_rejected: StrictBool = False


class ExecutionSettings(BaseSettings):
    """Read an optional image tag supplied by the container runtime or local dotenv."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", cli_parse_args=False,
    )

    docker_image_tag: NonblankString | None = None
