"""Requests of the Testing Lab. Participants are anonymous codes, never names."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.behaviour import load_behaviour

Purpose = Literal["development", "evaluation"]
ExclusionReason = Literal["wrong_gesture_performed", "wrong_hand", "interrupted",
                          "camera_or_software_fault", "other"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Conditions(Strict):
    lighting: Literal["bright", "normal", "dim"] = "normal"
    background: Literal["plain", "cluttered"] = "plain"
    distance: Literal["near", "medium", "far"] = "medium"
    notes: str = Field("", max_length=200)


class GuidedSetup(Strict):
    participant: str = Field(pattern=r"^P[0-9]{2,3}$")
    purpose: Purpose
    gestures: list[str] = Field(default_factory=list, max_length=18)  # empty: all of them
    hands: Literal["Left", "Right", "both"] = "both"
    repetitions: int = Field(1, ge=1, le=5)
    shuffle: bool = True
    include_reliability: bool = False
    conditions: Conditions = Conditions()

    @field_validator("gestures")
    @classmethod
    def only_command_gestures(cls, value: list[str]) -> list[str]:
        mapping = load_behaviour().mapping
        if any(not mapping.get(label) or label.startswith("point_") for label in value) or len(set(value)) != len(value):
            raise ValueError("unknown or repeated gesture")
        return value


class Confirmation(Strict):
    performed: bool
    reason: ExclusionReason | None = None
    note: str = Field("", max_length=200)

    @model_validator(mode="after")
    def exclusions_are_documented(self) -> "Confirmation":
        if not self.performed and self.reason is None:
            raise ValueError("an excluded trial needs a reason")
        if self.reason == "other" and not self.note.strip():
            raise ValueError("describe the other reason")
        return self


class DatasetRun(Strict):
    partition: Literal["train", "validation"]  # the test set cannot be named
    gestures: list[str] = Field(default_factory=list, max_length=19)
    per_gesture: int = Field(1, ge=1, le=10)
    seed: int = Field(0, ge=0, le=1_000_000)
