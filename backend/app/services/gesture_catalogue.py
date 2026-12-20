"""The validated catalogue of the 27 dynamic gestures: the single source of truth for names and meanings.

It is read-only descriptive data. Nothing here executes anything: `executable_action` returns an
action only for an explicitly APPROVED mapping, and nothing is approved in the shipped file.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from gesturecontrol.vision.config import REPOSITORY

CATALOGUE_PATH = REPOSITORY / "configs" / "dynamic_gesture_catalogue.json"
ACTIONS_PATH = REPOSITORY / "configs" / "robot_actions.json"
Category = Literal["navigation", "robot_movement", "social", "system", "experimental"]
MappingState = Literal["proposed", "approved", "disabled"]
FORBIDDEN_ACTIONS = {"stop"}  # STOP is never available to a dynamic class


@lru_cache(maxsize=1)
def robot_actions(path: Path = ACTIONS_PATH) -> dict:
    """The canonical actions the robot implements (configs/robot_actions.json)."""
    return json.loads(path.read_text(encoding="utf-8"))


class Robot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: MappingState
    action: str | None = None  # the command this gesture may trigger (proposed/approved only)
    candidate_action: str | None = None  # a held-back idea on a disabled mapping; never executable
    note: str = ""

    @model_validator(mode="after")
    def _check(self) -> "Robot":
        if self.action and self.action.lower() in FORBIDDEN_ACTIONS:
            raise ValueError("a dynamic gesture can never be linked to stop")
        if self.action and self.action not in robot_actions()["actions"]:
            raise ValueError(f"{self.action!r} is not an action the robot implements")
        if self.candidate_action and self.candidate_action not in robot_actions()["actions"]:
            raise ValueError(f"{self.candidate_action!r} is not an action the robot implements")
        if self.candidate_action and self.candidate_action.lower() in FORBIDDEN_ACTIONS:
            raise ValueError("a dynamic gesture can never be linked to stop")
        if self.state != "disabled" and not self.action:
            raise ValueError("a proposed or approved mapping needs an action")
        if self.state == "disabled" and self.action:
            raise ValueError("a disabled mapping carries no action")
        return self


class Reliability(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: Literal["good", "moderate", "low", "experimental"]
    cv_recall: float = Field(ge=0, le=1)
    cv_accepted_share: float = Field(ge=0, le=1)
    accepted_wrong: int = Field(ge=0)


class Gesture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int = Field(ge=1, le=27)
    label: str
    name: str = Field(min_length=3)  # the project-defined PHYSICAL gesture name
    functional_name: str = Field(min_length=3)  # what the user wants the robot to do
    functional_intent: str | None = None  # the intended meaning, even where the robot cannot do it
    model: Literal["dynamic_svm"] = "dynamic_svm"
    min_confidence: float = Field(gt=0, le=1)
    demonstration_asset: str
    name_status: Literal["provisional", "verified"]
    category: Category
    motion: str
    summary: str = Field(min_length=10)
    instructions: list[str] = Field(min_length=1)
    starting_position: str = Field(min_length=3)
    movement: str = Field(min_length=3)
    orientation: str
    robot_meaning: str
    robot: Robot
    verification: Literal["verified", "provisional", "needs_review"]
    reliability: Reliability
    limitations: list[str]
    evidence: str

    @field_validator("label")
    @classmethod
    def _label(cls, value: str) -> str:
        if not (value.startswith("class_") and value[6:].isdigit()):
            raise ValueError("label must look like class_NN")
        return value

    @model_validator(mode="after")
    def _agree(self) -> "Gesture":
        if self.label != f"class_{self.class_id:02d}":
            raise ValueError("label and class_id disagree")
        return self


class Catalogue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    source: str
    threshold: float
    gestures: list[Gesture]

    @model_validator(mode="after")
    def _whole(self) -> "Catalogue":
        ids = [g.class_id for g in self.gestures]
        if sorted(ids) != list(range(1, 28)):
            raise ValueError("the catalogue must hold exactly the classes 1..27, once each")
        for field in ("name", "functional_name"):
            names = Counter(getattr(g, field).casefold() for g in self.gestures)
            if any(count > 1 for count in names.values()):
                raise ValueError(f"{field} values must be unique")
        if any(g.min_confidence != self.threshold for g in self.gestures):
            raise ValueError("every gesture must use the model threshold")
        return self


def parse(raw: object) -> Catalogue:
    return Catalogue.model_validate(raw)


@lru_cache(maxsize=1)
def load_catalogue(path: Path = CATALOGUE_PATH) -> Catalogue:
    try:
        return parse(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, ValidationError) as error:
        raise RuntimeError(f"the dynamic gesture catalogue is invalid: {error}") from error


def describe(class_id: int | None, catalogue: Catalogue | None = None) -> dict:
    """The entry for a class, or a safe 'unknown' entry (disabled, needs review) for anything else."""
    catalogue = catalogue or load_catalogue()
    for gesture in catalogue.gestures:
        if gesture.class_id == class_id:
            return gesture.model_dump()
    return {"class_id": class_id, "label": None, "name": "Unknown gesture", "functional_name": "Unknown gesture", "name_status": "provisional",
            "category": "experimental", "verification": "needs_review",
            "robot": {"state": "disabled", "action": None, "note": "Unknown class: no robot action."}}


def executable_action(class_id: int | None, catalogue: Catalogue | None = None) -> str | None:
    """The robot action a class may trigger: only an APPROVED mapping, never stop. Proposed, disabled and unknown give None."""
    robot = describe(class_id, catalogue)["robot"]
    if robot["state"] != "approved" or not robot["action"] or robot["action"].lower() in FORBIDDEN_ACTIONS:
        return None
    return robot["action"]
