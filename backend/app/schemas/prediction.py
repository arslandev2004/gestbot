"""One recognition result. Never carries landmarks, images or dataset information."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import utcnow
from app.schemas.model import SCORE_MEANING


class RecognitionState(StrEnum):
    RECOGNIZED = "recognized"      # a gesture at or above the threshold
    UNCERTAIN = "uncertain"        # best score below the threshold
    NO_GESTURE = "no_gesture"      # the model's "no command" class
    NO_HAND = "no_hand"            # the frame has no hand
    NOT_DETECTED = "not_detected"  # hand detection itself failed on this frame
    ERROR = "error"                # a hand that could not be classified


ACCEPTED = (RecognitionState.RECOGNIZED, RecognitionState.NO_GESTURE)
CLASSIFIED = (*ACCEPTED, RecognitionState.UNCERTAIN)


class Prediction(BaseModel):
    prediction_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: datetime = Field(default_factory=utcnow)
    status: RecognitionState
    label: str | None = None
    score: float | None = Field(None, ge=0, le=1, description=SCORE_MEANING)
    handedness: Literal["Left", "Right"] | None = None
    hand_id: int | None = Field(None, ge=0, description="Position within the frame, not tracked")
    accepted: bool = False
    finger_angle: float | None = Field(None, description="Degrees, 0 = the person's right, 90 = up; pointing hands only")
    finger_direction: Literal["up", "down", "left", "right"] | None = None
    rejection_reason: Literal["below_threshold", "invalid_landmarks", "no_hand",
                              "detector_failed", "recognition_failed"] | None = None

    @model_validator(mode="after")
    def consistent(self) -> "Prediction":
        if self.accepted != (self.status in ACCEPTED):
            raise ValueError("accepted must match the recognition state")
        if self.accepted == (self.rejection_reason is not None):
            raise ValueError("exactly the rejected predictions need a reason")
        if (self.status in CLASSIFIED) != (self.label is not None and self.score is not None):
            raise ValueError("label and score belong to classified hands only")
        return self


class Decision(BaseModel):
    """What was made of one frame, in words the user can read."""

    kind: Literal["stop", "holding", "executed", "refused", "held", "conflict", "unmapped",
                  "uncertain", "neutral"]
    message: str
    command: str | None = None
    gesture: str | None = None


class FramePredictions(BaseModel):
    predictions: list[Prediction] = Field(max_length=8)
    decision: Decision | None = None
