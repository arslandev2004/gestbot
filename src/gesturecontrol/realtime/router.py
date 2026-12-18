"""Decides, frame by frame, whether the hand is a static or a dynamic gesture.

        frame (time, hands, E8 results)
                  |
        STOP? --yes--> route STOP (always, whatever the hand is doing)
                  |
        sequence buffer -> movement detector
                  |
        stationary --> route STATIC   E8 results go to the command engine unchanged
        moving     --> route DYNAMIC  collecting; static results are masked
        movement ends or the hand leaves --> the segment is classified once, then reset
        no hand / out of order / too long --> route NONE with a reason

The router does not run E8, does not call the command engine and never creates a
command by itself: it returns a `Routing` for the caller to act on. A dynamic
command needs an accepted prediction AND a mapping for its class; today there is
neither a model nor a mapping, so `command` is always None.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import numpy as np

from gesturecontrol.movement.detector import (MOVEMENT_STATES, MovementConfig, MovementDetector,
                                              State, instant_stop_labels)
from gesturecontrol.realtime.dynamic_classifier import (DynamicClassifier, DynamicInput,
                                                        DynamicPrediction, DynamicStatus,
                                                        InvalidInput, UnavailableClassifier)
from gesturecontrol.realtime.sequence import PushResult, SequenceBuffer, SequenceConfig
from gesturecontrol.vision.config import REPOSITORY

CONFIG = REPOSITORY / "configs" / "realtime_dynamic.json"
MOVEMENT_CONFIG = REPOSITORY / "configs" / "movement.json"


class Route(StrEnum):
    STOP = "stop"        # the instant safety command
    STATIC = "static"    # E8's results drive the existing command engine
    DYNAMIC = "dynamic"  # a moving hand: collecting, or one classified segment
    NONE = "none"        # nothing to act on; see `reason`


@dataclass(frozen=True)
class StaticObservation:
    """One E8 result, reduced to what routing needs (the backend maps its Prediction to this)."""

    status: str  # recognized | no_gesture | uncertain | no_hand | not_detected | error
    label: str | None = None
    score: float | None = None


@dataclass(frozen=True)
class Frame:
    t_ms: float
    hands: list | None  # DetectedHand list, [] without a hand, None when detection failed
    width: int
    height: int
    static: tuple[StaticObservation, ...] = ()


@dataclass(frozen=True)
class RouterConfig:
    min_gesture_ms: float = 300.0   # provisional
    max_gesture_ms: float = 4000.0
    preroll_ms: float = 150.0
    min_detected_share: float = 0.6

    def __post_init__(self) -> None:
        if not 0 < self.min_gesture_ms < self.max_gesture_ms or self.preroll_ms < 0 \
                or not 0 <= self.min_detected_share <= 1:
            raise ValueError("invalid router limits")


@dataclass(frozen=True)
class Routing:
    route: Route
    reason: str
    state: State
    static_allowed: bool  # False: mask the static results (see mask_static)
    dynamic: DynamicPrediction | None = None
    command: str | None = None  # a robot command, only from an accepted, mapped dynamic prediction
    sequence_id: int | None = None


def mask_static(observations, routing: Routing, instant: frozenset[str]):
    """What the existing command engine should see this frame.

    While the hand moves, a recognised or "no gesture" result becomes `uncertain`: that
    cannot start a command and, by the engine's own rule, never counts as a release.
    Stop results and empty frames pass through unchanged.
    """
    if routing.static_allowed:
        return tuple(observations)
    return tuple(o if (o.status == "recognized" and o.label in instant)
                 or o.status not in ("recognized", "no_gesture")
                 else StaticObservation("uncertain", o.label, o.score) for o in observations)


class RecognitionRouter:
    def __init__(self, classifier: DynamicClassifier | None = None,
                 movement: MovementConfig | None = None, sequence: SequenceConfig | None = None,
                 config: RouterConfig = RouterConfig(), mapping: dict[int, str] | None = None,
                 instant: frozenset[str] | None = None):
        self.classifier = classifier or UnavailableClassifier()
        self.detector = MovementDetector(movement or MovementConfig())
        self.buffer = SequenceBuffer(sequence or SequenceConfig())
        self.config = config
        self.mapping = mapping or {}
        self.instant = instant_stop_labels() if instant is None else instant
        self.completed = 0
        self._segment: dict | None = None
        self._wait_for_stillness = False

    # ------------------------------------------------------------ helpers

    def _is_stop(self, frame: Frame) -> bool:
        return any(o.status == "recognized" and o.label in self.instant for o in frame.static)

    def _discard(self) -> None:
        self._segment = None
        self.buffer.reset("discarded")

    def _routing(self, route: Route, reason: str, allowed: bool, **fields) -> Routing:
        return Routing(route, reason, self.detector.state, allowed,
                       sequence_id=self.buffer.sequence_id, **fields)

    def _finish(self, sequence, end_ms: float, reason: str, reset: bool = True) -> Routing:
        """The movement is over: classify the segment once and reset.

        `reset` is False when the sequence was already closed by the buffer, because the
        buffer now holds the first frame of the next one."""
        segment, self._segment = self._segment, None
        if reset:
            self.buffer.reset("completed")
        c = self.config
        if sequence is None or not segment["candidate"]:
            return self._routing(Route.NONE, "movement_too_brief", False)
        if end_ms - segment["start_ms"] < c.min_gesture_ms:
            return self._routing(Route.NONE, "movement_too_short", False)
        start = max(sequence.start_ms, segment["start_ms"] - c.preroll_ms)
        if sequence.window(start, end_ms) is None:
            return self._routing(Route.NONE, "no_frames", False)
        vectors, extra = sequence.features(start, end_ms)
        if extra["detected_share"] < c.min_detected_share:
            prediction = DynamicPrediction(DynamicStatus.INSUFFICIENT_DATA, reason="hand missing too often")
        else:
            times = [o.t_ms for o in sequence.observations if start <= o.t_ms <= end_ms]
            found = [o.found for o in sequence.observations if start <= o.t_ms <= end_ms]
            item = DynamicInput(vectors, "dyn-v1", extra["detected_share"], extra["duration_s"],
                                float(start), float(end_ms), np.asarray(times, float), np.asarray(found, bool),
                                sequence.sequence_id)
            try:
                item.validate()
                prediction = self.classifier.predict(item)
            except InvalidInput as error:
                prediction = DynamicPrediction(DynamicStatus.ERROR, reason=str(error))
            except Exception:
                prediction = DynamicPrediction(DynamicStatus.ERROR, reason="the classifier failed")
        self.completed += 1
        command = self.mapping.get(prediction.label) if prediction.accepted else None
        why = reason if prediction.accepted and command else \
            (f"{prediction.status.value}" if not prediction.accepted else "no_mapping")
        return Routing(Route.DYNAMIC, why, self.detector.state, False, prediction, command,
                       sequence.sequence_id)

    # ------------------------------------------------------------ the frame

    def process(self, frame: Frame) -> Routing:
        stop = self._is_stop(frame)
        push = self.buffer.push(frame.t_ms, frame.hands, frame.width, frame.height)
        if not push.accepted:
            if stop:  # a stop never waits for a good timestamp
                self._discard()
                return self._routing(Route.STOP, "stop_gesture", True)
            return self._routing(Route.NONE, push.reason, False)  # unsure: nothing may start

        finished = None
        if push.closed is not None:  # a gap, another hand, a new frame size: the old sequence ended
            if push.reason in ("hand_jump", "frame_size_changed"):
                self.detector.reset()
            if self._segment is not None and not stop:
                finished = self._finish(push.closed, self._segment["last_active_ms"], push.reason,
                                        reset=False)
            else:
                self._segment = None

        reading = self.detector.update(frame.t_ms, push.wrist, push.palm)

        if stop:
            self._discard()
            self._wait_for_stillness = True  # the raised stop hand is not a gesture
            return self._routing(Route.STOP, "stop_gesture", True)
        if finished is not None:
            return finished
        if reading.state in MOVEMENT_STATES:
            return self._moving(frame, push, reading)
        self._wait_for_stillness = False
        if self._segment is not None:  # the hand stopped: the gesture is complete
            return self._finish(self.buffer.snapshot(), self._segment["last_active_ms"], "completed")
        return self._at_rest(frame, reading)

    def _moving(self, frame: Frame, push: PushResult, reading) -> Routing:
        if self._wait_for_stillness:
            return self._routing(Route.NONE, "waiting_for_stillness", False)
        if self._segment is None:
            self._segment = {"start_ms": frame.t_ms, "last_active_ms": frame.t_ms, "candidate": False}
        s = self._segment
        s["candidate"] |= reading.state is State.CANDIDATE
        if reading.speed > self.detector.config.speed_off:
            s["last_active_ms"] = frame.t_ms
        if frame.t_ms - s["start_ms"] > self.config.max_gesture_ms:
            self._discard()
            self._wait_for_stillness = True
            return self._routing(Route.NONE, "movement_too_long", False)
        return self._routing(Route.DYNAMIC, "collecting", False)

    def _at_rest(self, frame: Frame, reading) -> Routing:
        if reading.state is State.NO_GESTURE:
            return self._routing(Route.NONE, "no_hand", True)
        if not any(o.status in ("recognized", "no_gesture") for o in frame.static):
            reason = "low_confidence" if any(o.status == "uncertain" for o in frame.static) \
                else "no_static_result"
            return self._routing(Route.NONE, reason, True)
        return self._routing(Route.STATIC, "stationary_hand", True)


def load_config(path: Path = CONFIG, movement_path: Path = MOVEMENT_CONFIG) -> dict:
    """Router, sequence and movement settings from the two config files (all provisional)."""
    own = json.loads(Path(path).read_text(encoding="utf-8"))
    detector = json.loads(Path(movement_path).read_text(encoding="utf-8"))["detector"]
    return {"router": RouterConfig(**own["router"]), "sequence": SequenceConfig(**own["sequence"]),
            "movement": MovementConfig(**detector)}
