"""Detected hands -> predictions -> safety stop -> events.

The camera session calls `process_hands` once per frame from its own thread.
"""

from __future__ import annotations

import logging
import time

from app.api.websocket.manager import EventManager
from app.core.logging import log
from app.schemas.events import EventType
from app.schemas.prediction import (ACCEPTED, Decision, FramePredictions, Prediction,
                                    RecognitionState)
from app.schemas.robot import ENGAGED
from app.schemas.system import RecognitionStatus
from app.services.command_service import CommandService
from app.services.model_service import ModelService
from app.services.pointing import DirectionReader

OBSERVE_S = 5.0  # a page asking to observe must keep asking; it can never leave gestures switched off

# gesturecontrol.models.recognizer.Recognition.status -> public state
STATES = {"gesture": RecognitionState.RECOGNIZED, "no_gesture": RecognitionState.NO_GESTURE,
          "uncertain": RecognitionState.UNCERTAIN, "invalid": RecognitionState.ERROR}


def _with_pointing(prediction: Prediction, reading, mapping: dict) -> Prediction:
    """A pointing finger in one of the four directions replaces the model's answer, except a Stop, which wins."""
    if reading is None or (prediction.status == RecognitionState.RECOGNIZED and prediction.label in ("stop", "palm")):
        return prediction
    angle, direction, closeness = reading
    seen = {"finger_angle": round(angle, 1), "finger_direction": direction}
    if direction is None or f"point_{direction}" not in mapping:  # dead zone, or a direction with no use here
        return prediction.model_copy(update=seen)
    return prediction.model_copy(update={**seen, "status": RecognitionState.RECOGNIZED, "label": f"point_{direction}",
                                         "score": closeness, "accepted": True, "rejection_reason": None})


def _area(hand) -> float:
    points = getattr(hand, "landmarks", None)
    if points is None:
        return 0.0
    return float((points[:, 0].max() - points[:, 0].min())
                 * (points[:, 1].max() - points[:, 1].min()))


def to_prediction(result, hand_id: int) -> Prediction:
    state = STATES[result.status]
    classified = state != RecognitionState.ERROR
    reason = None if state in ACCEPTED else \
        ("below_threshold" if classified else "invalid_landmarks")
    return Prediction(
        status=state, hand_id=hand_id, accepted=state in ACCEPTED, rejection_reason=reason,
        label=result.label if classified else None, score=result.score if classified else None,
        handedness=result.handedness if result.handedness in ("Left", "Right") else None)


class RecognitionService:
    def __init__(self, model: ModelService, commands: CommandService, events: EventManager,
                 lab=None, shadow=None):
        self.model, self.commands, self.events, self.lab = model, commands, events, lab
        self.shadow = shadow  # dynamic recognition in shadow mode; observes only
        self.directions = DirectionReader()
        self._observe_until = 0.0
        self._results: list = []  # the recognizer's own results for the latest frame
        self.status = RecognitionStatus.INACTIVE  # set by the camera session
        self.decision: Decision | None = None  # about the latest frame

    def observe(self, on: bool) -> None:
        """While on, gestures are recognised and shown but drive nothing. The Stop gesture still stops a robot
        that is doing something; the Stop button always works. Pointing is reported beside the model's answer."""
        self._observe_until = time.monotonic() + OBSERVE_S if on else 0.0
        self.commands.reset()

    @property
    def observing(self) -> bool:
        return time.monotonic() < self._observe_until

    def process_hands(self, hands: list | None, width: int, height: int,
                      publish: bool = True, captured: float | None = None,
                      number: int | None = None) -> list[Prediction]:
        """`hands` is None when detection failed, and empty when there is no hand."""
        self._results = []
        if not hands:
            self.directions.forget()  # tracking lost: no direction survives it
        if hands is None:
            predictions = [Prediction(status=RecognitionState.NOT_DETECTED,
                                      rejection_reason="detector_failed")]
        elif not hands:
            predictions = [Prediction(status=RecognitionState.NO_HAND,
                                      rejection_reason="no_hand")]
        else:
            predictions = self._classify(hands, width, height)
        if self.lab and self.lab.holds_gestures:
            self.decision = self._record(hands, predictions, captured)
        elif self.observing:  # an open hand is often part of a gesture: it latches only a robot that is doing something
            if self.commands.robot.status().state in ENGAGED:
                for prediction in predictions:
                    self.commands.handle(prediction)
            self.decision = Decision(kind="neutral", message="Observing only: gestures do not move the delivery robot")
        elif self.directions.capturing:  # calibrating: pointing must not drive the robot, Stop still works
            for prediction in predictions:
                self.commands.handle(prediction)
            self.decision = Decision(kind="neutral", message="Calibrating your pointing")
        else:
            self.decision = self.commands.process(predictions)  # act first, tell the clients after
        if self.shadow is not None:  # after the decision, so it can never delay or change it
            self.shadow.observe(hands, width, height, predictions, captured, number)
        if publish:
            self.publish(predictions)
        return predictions

    def shadow_start(self) -> None:
        if self.shadow is not None:
            try:
                self.shadow.start()
            except Exception:
                log("dynamic_shadow_start_failed", logging.ERROR, exc_info=True)

    def shadow_stop(self) -> None:
        if self.shadow is not None:
            try:
                self.shadow.stop()
            except Exception:
                pass

    def _record(self, hands, predictions: list[Prediction], captured) -> Decision:
        """A guided test is open: the frame is recorded and does not drive the robot.
        The Stop gesture still stops a robot that is doing something."""
        if self.commands.robot.status().state in ENGAGED:
            for prediction in predictions:
                self.commands.handle(prediction)
        order = range(len(self._results))
        if hands and len(self._results) > 1:  # largest hand first, as in the plan
            order = sorted(order, key=lambda i: -_area(hands[i]))
        self.lab.observe([self._results[i] for i in order], predictions, captured)
        return Decision(kind="neutral", message="Guided test: gestures do not drive Joint")

    def publish(self, predictions: list[Prediction]) -> None:
        self.events.publish(EventType.PREDICTION,
                            FramePredictions(predictions=predictions, decision=self.decision).model_dump(mode="json"))

    def _classify(self, hands: list, width: int, height: int) -> list[Prediction]:
        try:
            results = self.model.adapter().recognize(hands, width, height)
            self._results = list(results)
            if self.observing:
                mapping = {}  # pointing is reported beside the model's answer, never acted on
            elif self.lab and self.lab.holds_gestures:
                mapping = self.commands.behaviour.mapping  # the Practice Lab tests the standard gestures
            else:
                mapping = self.commands.active_mapping()
            # Package Delivery uses recognised static gestures only: geometric pointing is not read at all there.
            pointing = bool(mapping) is False or any(label.startswith("point_") for label in mapping) \
                or self.directions.capturing
            return [_with_pointing(to_prediction(result, index),
                                   self.directions.read(index, hands[index], width, height) if pointing else None,
                                   mapping)
                    for index, result in enumerate(results)]
        except Exception:
            log("recognition_failed", logging.ERROR, exc_info=True)
            robot = self.commands.robot
            if robot.status().state in ENGAGED:
                robot.stop("recognition_failed")  # a failure halts, and never resumes
            self.events.publish(EventType.ERROR, {"code": "RECOGNITION_FAILED",
                                                  "message": "Recognition failed."})
            return [Prediction(status=RecognitionState.ERROR,
                               rejection_reason="recognition_failed")]
