"""Validated row-selection controls for independent pipeline runs."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictBool


RowLimit = Annotated[int, Field(strict=True, gt=0)]


class RowSelectionSettings(BaseModel):
    """Limit input rows before extraction and optionally omit unsuccessful output."""

    model_config = ConfigDict(strict=True, extra="forbid")

    max_rows: RowLimit | None = None
    drop_rejected: StrictBool = False
