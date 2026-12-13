"""What may be said about the model. No file names, paths or checksums."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from app.schemas.system import ModelStatus

SCORE_MEANING = "Share of the trees voting for the label. Not a calibrated probability."


class Verification(StrEnum):
    NOT_VERIFIED = "not_verified"
    VERIFIED = "verified"
    FAILED = "failed"


class ModelDetails(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    version: str
    trees: int
    input_features: int
    classes: tuple[str, ...]
    threshold: float


class ModelInfo(BaseModel):
    status: ModelStatus
    verification: Verification
    name: str | None = None
    version: str | None = None
    trees: int | None = None
    input_features: int | None = None
    class_count: int | None = None
    classes: tuple[str, ...] | None = None
    threshold: float | None = None
    score_meaning: str = SCORE_MEANING
