"""The interface a dynamic gesture classifier must meet. No model exists yet.

Input: one dyn-v1 sequence (32 steps x 104 features) with its hand-detection status
and timestamps. Output: a class number, a confidence and a status. Classes are the
dataset's numbers 1 to 27 (the dataset publishes no names), and 0 means "no gesture".

`UnavailableClassifier` is the placeholder until training is done: it never returns a
class or a confidence. `decide` is the one rule that turns class probabilities into a
prediction, so every future model rejects low confidence in the same way.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np

from gesturecontrol.dynamic import features as dyn
from gesturecontrol.vision.config import REPOSITORY

NO_GESTURE_CLASS = 0
MAPPING = REPOSITORY / "configs" / "dynamic_commands.json"


class DynamicStatus(StrEnum):
    ACCEPTED = "accepted"                    # a gesture class at or above the threshold
    NO_GESTURE = "no_gesture"                # the model's own "nothing" class won
    LOW_CONFIDENCE = "low_confidence"        # best confidence below the threshold: no command
    INSUFFICIENT_DATA = "insufficient_data"  # too few frames with a hand: not classified
    UNAVAILABLE = "unavailable"              # no trained classifier
    ERROR = "error"                          # the input or the model failed: no command


class InvalidInput(ValueError):
    pass


@dataclass(frozen=True)
class DynamicInput:
    sequence: np.ndarray            # (steps, features) float32, dyn-v1
    schema: str                     # must equal dynamic.features.VERSION
    detected_share: float           # share of the steps that had a hand
    duration_s: float
    start_ms: float
    end_ms: float
    frame_timestamps_ms: np.ndarray  # every observation inside the segment, rising
    hand_found: np.ndarray           # bool per observation
    sequence_id: int

    def validate(self) -> None:
        shape = (dyn.STEPS, len(dyn.NAMES))
        if self.schema != dyn.VERSION:
            raise InvalidInput(f"schema {self.schema!r}, expected {dyn.VERSION!r}")
        if self.sequence.shape != shape:
            raise InvalidInput(f"sequence shape {self.sequence.shape}, expected {shape}")
        if not np.isfinite(self.sequence).all():
            raise InvalidInput("the sequence contains non-finite values")
        if not 0 <= self.detected_share <= 1 or self.duration_s < 0 or self.end_ms < self.start_ms:
            raise InvalidInput("detected_share, duration or span out of range")
        times = np.asarray(self.frame_timestamps_ms)
        if len(times) != len(self.hand_found) or (np.diff(times) <= 0).any():
            raise InvalidInput("timestamps must rise and match the detection flags")


@dataclass(frozen=True)
class DynamicPrediction:
    status: DynamicStatus
    label: int | None = None         # dataset class 1..27, 0 for no gesture; None when rejected
    confidence: float | None = None  # the model's probability for `label`, same meaning as the threshold
    reason: str | None = None
    classifier: str | None = None

    @property
    def accepted(self) -> bool:
        return self.status is DynamicStatus.ACCEPTED


@runtime_checkable
class DynamicClassifier(Protocol):
    name: str
    classes: tuple[int, ...]

    def predict(self, item: DynamicInput) -> DynamicPrediction: ...


class UnavailableClassifier:
    """The placeholder. It makes no prediction, so no command can come from it."""

    name = "unavailable"
    classes: tuple[int, ...] = ()

    def predict(self, item: DynamicInput) -> DynamicPrediction:
        return DynamicPrediction(DynamicStatus.UNAVAILABLE, reason="no trained dynamic classifier",
                                 classifier=self.name)


def decide(probabilities: Sequence[float], classes: Sequence[int], threshold: float,
           name: str) -> DynamicPrediction:
    """The rejection rule. Below the threshold nothing is returned, not even the best guess."""
    p = np.asarray(probabilities, np.float64)
    if p.shape != (len(classes),) or not np.isfinite(p).all() or (p < 0).any() \
            or not math.isclose(float(p.sum()), 1.0, abs_tol=1e-3):
        return DynamicPrediction(DynamicStatus.ERROR, reason="invalid probabilities", classifier=name)
    if not 0 < threshold <= 1:
        raise ValueError("threshold must be in (0, 1]")
    best = int(np.argmax(p))
    confidence = float(p[best])
    if confidence < threshold:
        return DynamicPrediction(DynamicStatus.LOW_CONFIDENCE, None, confidence,
                                 "best confidence below the threshold", name)
    if classes[best] == NO_GESTURE_CLASS:
        return DynamicPrediction(DynamicStatus.NO_GESTURE, NO_GESTURE_CLASS, confidence, None, name)
    return DynamicPrediction(DynamicStatus.ACCEPTED, int(classes[best]), confidence, None, name)


class ScoringClassifier:
    """Any model that returns class probabilities, wrapped with the shared rule.

    `scorer(sequence)` -> probabilities in the order of `classes`. The threshold must
    be chosen on validation data by whoever trains the model; there is no default.
    """

    def __init__(self, scorer: Callable[[np.ndarray], Sequence[float]], classes: Sequence[int],
                 threshold: float, name: str):
        if not classes or not 0 < threshold <= 1:
            raise ValueError("classes and a threshold in (0, 1] are required")
        self.scorer, self.classes, self.threshold, self.name = scorer, tuple(classes), threshold, name

    def predict(self, item: DynamicInput) -> DynamicPrediction:
        try:
            item.validate()
            return decide(self.scorer(item.sequence), self.classes, self.threshold, self.name)
        except InvalidInput as error:
            return DynamicPrediction(DynamicStatus.ERROR, reason=str(error), classifier=self.name)
        except Exception:  # a failing model must never produce a command
            return DynamicPrediction(DynamicStatus.ERROR, reason="the classifier failed",
                                     classifier=self.name)


def load_mapping(path: Path = MAPPING, commands: Sequence[str] | None = None) -> dict[int, str]:
    """Dynamic class number -> robot command. Empty until the classes are named and approved.

    `commands`, when given, is the set of commands the robot accepts; anything else, or
    `stop`, is refused (a stop is only ever started by the static Stop gesture).
    """
    raw = json.loads(Path(path).read_text(encoding="utf-8")).get("mapping", {})
    mapping = {}
    for key, command in raw.items():
        number = int(key)
        if not 1 <= number <= 27:
            raise ValueError(f"class {key} is not a dataset class")
        if command == "stop" or (commands is not None and command not in commands):
            raise ValueError(f"class {key}: {command!r} is not an allowed dynamic command")
        mapping[number] = command
    return mapping
