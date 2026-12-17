"""Predictions -> robot commands: safety first, then stability and cooldown.

A gesture in `instant_stop` stops on one accepted frame. Every other command
needs the same result on several frames in a row, runs once, and does not repeat
until it is released. Anything not recognised, not mapped or contradictory does
nothing.

Release: no hand, or a confident non-command gesture, for `release_frames` frames
and `release_ms` without interruption. An uncertain or failed frame is not
evidence that the hand was taken away, so it never counts. A different command
held long enough to run also replaces the previous one.

After a stop is released (Resume), no command runs until a release has been seen,
so a hand already in view cannot move the robot. The Stop gesture always works.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from app.api.websocket.manager import EventManager
from app.core.behaviour import load_behaviour
from app.schemas.events import EventType
from app.schemas.prediction import Decision, Prediction, RecognitionState
from app.services.robot_state_service import NAMES, RobotStateService


def gesture_name(label: str) -> str:
    return label.replace("_", " ").capitalize()


class CommandService:
    def __init__(self, robot: RobotStateService, events: EventManager,
                 clock: Callable[[], float] = time.monotonic):
        self.robot, self.events, self._clock = robot, events, clock
        self.behaviour = load_behaviour()
        self._was_halted = robot.status().latched
        self._needs_release = False  # set by Resume; reset() deliberately keeps it
        self.reset()
        robot.subscribe(self._robot_changed)

    def reset(self) -> None:
        self._candidate: str | None = None
        self._frames, self._since = 0, 0.0
        self._quiet, self._quiet_since = 0, 0.0  # the release being observed
        self._latched: str | None = None  # ran already; waits for the hand to change
        self._ran_at: dict[str, float] = {}

    def _robot_changed(self, status) -> None:
        if self._was_halted and not status.latched:
            self._needs_release, self._candidate, self._quiet = True, None, 0
        self._was_halted = status.latched

    def _announce(self, command: str, prediction: Prediction) -> None:
        self.events.publish(EventType.ROBOT_COMMAND, {
            "command": command, "source": "gesture", "gesture": prediction.label,
            "prediction_id": prediction.prediction_id})

    def handle(self, prediction: Prediction) -> bool:
        """The instant safety stop. True when this prediction called for it."""
        if prediction.status != RecognitionState.RECOGNIZED \
                or prediction.label not in self.behaviour.instant_stop:
            return False
        if self.robot.status().state != "stopped":
            self.robot.perform("stop", "gesture", prediction.label)
            self._announce("stop", prediction)
        return True

    def process(self, predictions: list[Prediction]) -> Decision:
        """One frame. Called with every hand in it."""
        stops = [p for p in predictions if self.handle(p)]  # every stop first
        if stops:
            self._candidate, self._latched, self._quiet = None, "stop", 0
            return Decision(kind="stop", command="stop", gesture=stops[0].label,
                            message=f"{gesture_name(stops[0].label)}: emergency stop")
        recognised = [p for p in predictions if p.status == RecognitionState.RECOGNIZED]
        commands = {self.behaviour.mapping.get(p.label) for p in recognised} - {None}
        if len(commands) != 1:
            return self._nothing(predictions, recognised, commands)

        command = commands.pop()
        shown = next(p for p in recognised if self.behaviour.mapping.get(p.label) == command)
        gesture, name = gesture_name(shown.label), NAMES[command]
        result = {"command": command, "gesture": shown.label}
        self.robot.keep_alive()
        self._quiet = 0
        now = self._clock()
        if command != self._candidate:
            self._candidate, self._frames, self._since = command, 0, now
        self._frames += 1
        if self._needs_release:
            return Decision(kind="held", message=f"{gesture}: lower your hand first", **result)
        if command == self._latched:
            return Decision(kind="held", message=f"{gesture}: lower your hand to repeat", **result)
        if self._frames < self.behaviour.stable_frames \
                or (now - self._since) * 1000 < self.behaviour.stable_ms:
            return Decision(kind="holding", message=f"{gesture}: hold for {name}", **result)
        if (now - self._ran_at.get(command, -1e9)) * 1000 < self.behaviour.cooldown_ms:
            return Decision(kind="holding", message=f"{gesture}: waiting a moment", **result)

        self._latched, self._ran_at[command] = command, now
        done = self.robot.perform(command, "gesture", shown.label)
        if done:
            self._announce(command, shown)
        return Decision(kind="executed" if done else "refused",
                        message=self.robot.status().last_action.message, **result)

    def _observe_release(self, predictions: list[Prediction]) -> None:
        """One frame without a command. Frees the last command once it lasts."""
        released = bool(predictions) and all(
            p.status in (RecognitionState.NO_HAND, RecognitionState.NO_GESTURE)
            or (p.status == RecognitionState.RECOGNIZED and not self.behaviour.mapping.get(p.label))
            for p in predictions)
        if not released:
            self._quiet = 0
            return
        now = self._clock()
        if not self._quiet:
            self._quiet_since = now
        self._quiet += 1
        if self._quiet >= self.behaviour.release_frames \
                and (now - self._quiet_since) * 1000 >= self.behaviour.release_ms:
            self._latched, self._needs_release = None, False

    def _nothing(self, predictions, recognised, commands) -> Decision:
        self._candidate = None
        if len(commands) > 1:
            self._quiet = 0
            return Decision(kind="conflict",
                            message="Two hands show different commands. No action.")
        self._observe_release(predictions)
        if recognised and recognised[0].label != "no_gesture":
            return Decision(kind="unmapped", gesture=recognised[0].label,
                            message=f"{gesture_name(recognised[0].label)} has no action")
        states = {p.status for p in predictions}
        if RecognitionState.UNCERTAIN in states:
            return Decision(kind="uncertain", message="Uncertain: score below the threshold")
        if RecognitionState.NO_HAND in states:
            return Decision(kind="neutral", message="No hand in view")
        return Decision(kind="neutral", message="No command gesture")
