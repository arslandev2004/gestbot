"""Predictions -> robot commands: safety first, then stability and cooldown.

A command in `hold_to_repeat` runs again each time the robot finishes it, for as long
as the gesture stays in view, and no more once it is gone. A refused one (the edge,
an obstacle) is not retried until the gesture changes or is released.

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
from app.services.robot_state_service import NAMES, WALKS, RobotStateService


def gesture_name(label: str) -> str:
    return label.replace("_", " ").capitalize()


class CommandService:
    def __init__(self, robot: RobotStateService, events: EventManager,
                 clock: Callable[[], float] = time.monotonic):
        self.robot, self.events, self._clock = robot, events, clock
        self.control = None  # HybridController: mission profile and arbitration (None = standard behaviour)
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
        self._seen_at = self._done_at = 0.0  # last frame with the command; last frame the robot was busy
        self._refused = False
        self._phase: bool | None = None  # choosing a house, or walking
        self._shown: str | None = None  # the last recognised gesture
        self._ignore: str | None = None  # in view when the stage changed: means nothing until it changes

    def _selecting(self) -> bool:
        mission = self.robot.status().mission
        walks = any(command in WALKS for command in self.behaviour.mapping.values())  # no walking, no choosing stage
        return bool(walks and self.behaviour.destination_gestures and mission and mission.selecting)

    def _robot_changed(self, status) -> None:
        if self._was_halted and not status.latched:
            self._needs_release, self._candidate, self._quiet = True, None, 0
        self._was_halted = status.latched

    def _mapping(self) -> dict:
        base = self.behaviour.mapping
        if self._selecting():  # finger counts choose a house; pointing does not walk
            kept = {k: v for k, v in base.items() if v in ("stop", "confirm_action")}
            return {**kept, **{k: f"select_{n}" for k, n in self.behaviour.destination_gestures.items()}}
        delivery = self.control.static_mapping() if self.control else None
        return base if delivery is None else delivery  # Package Delivery replaces the standard mapping, as a whole

    def active_mapping(self) -> dict:
        """The label -> command mapping in force right now."""
        return self._mapping()

    def _repeats(self) -> frozenset[str]:
        chosen = self.control.repeat_commands() if self.control else None
        return self.behaviour.hold_to_repeat if chosen is None else chosen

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
        mapping = self._mapping()
        recognised = [p for p in predictions if p.status == RecognitionState.RECOGNIZED]
        phase, before = self._selecting(), self._shown
        if self._phase is not None and phase != self._phase:
            self._ignore, self._candidate = before, None
        self._phase = phase
        self._shown = recognised[0].label if recognised else None
        if self._ignore and recognised and all(p.label == self._ignore for p in recognised):
            return Decision(kind="held", gesture=self._ignore, message="Lower your hand before the next gesture")
        if recognised or any(p.status == RecognitionState.NO_HAND for p in predictions):
            self._ignore = None
        commands = {mapping.get(p.label) for p in recognised} - {None}
        if commands and self.control and (why := self.control.static_block()):
            self._candidate, self._frames = None, 0
            return Decision(kind="held", message=why)
        if len(commands) != 1:
            return self._nothing(predictions, recognised, commands)

        command = commands.pop()
        shown = next(p for p in recognised if mapping.get(p.label) == command)
        gesture, name = gesture_name(shown.label), NAMES[command]
        result = {"command": command, "gesture": shown.label}
        self.robot.keep_alive()
        self._quiet = 0
        now = self._clock()
        repeats = command in self._repeats()
        self._seen_at = now
        if command != self._candidate:
            self._candidate, self._frames, self._since = command, 0, now
        self._frames += 1
        if command in WALKS and command != self._latched and self.robot.status().action is not None:
            return Decision(kind="holding", message=f"{gesture}: finishing the last step", **result)
        if self.control and command != self._latched and command in self.control.busy_gated() \
                and self.robot.status().action is not None:  # a move, turn or handover is not cut short by the next gesture
            return Decision(kind="holding", message=f"{gesture}: waiting for the robot to finish its move", **result)
        if self._needs_release:
            return Decision(kind="held", message=f"{gesture}: lower your hand first", **result)
        if command == self._latched and repeats and not self._refused:
            if self.robot.status().action is not None:
                self._done_at = now
                return Decision(kind="holding", message=f"{gesture}: {name}", **result)
            turning = command in ("rotate", "rotate_left")
            if turning and (now - self._done_at) * 1000 < self.behaviour.turn_gap_ms:
                return Decision(kind="holding", message=f"{gesture}: keep holding to turn again", **result)
        elif command == self._latched:
            return Decision(kind="held", message=f"{gesture}: lower your hand to repeat", **result)
        hold_ms = self.control.stable_ms(command, self.behaviour.stable_ms) if self.control else self.behaviour.stable_ms
        if self._frames < self.behaviour.stable_frames or (now - self._since) * 1000 < hold_ms:
            return Decision(kind="holding", message=f"{gesture}: hold for {name}", **result)
        if not repeats and (now - self._ran_at.get(command, -1e9)) * 1000 < self.behaviour.cooldown_ms:
            return Decision(kind="holding", message=f"{gesture}: waiting a moment", **result)

        self._latched, self._ran_at[command] = command, now
        done = self.robot.perform(command, "gesture", shown.label)
        self._refused, self._done_at = not done, now
        if self.control:
            self.control.note_static()
        if done:
            self._announce(command, shown)
        return Decision(kind="executed" if done else "refused",
                        message=self.robot.status().last_action.message, **result)

    def _observe_release(self, predictions: list[Prediction]) -> None:
        """One frame without a command. Frees the last command once it lasts."""
        released = bool(predictions) and all(
            p.status in (RecognitionState.NO_HAND, RecognitionState.NO_GESTURE)
            or (p.status == RecognitionState.RECOGNIZED and not self._mapping().get(p.label))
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
            self._latched, self._needs_release, self._refused = None, False, False

    def _nothing(self, predictions, recognised, commands) -> Decision:
        if (self._clock() - self._seen_at) * 1000 >= self.behaviour.flicker_ms or commands:
            self._candidate = None
        if len(commands) > 1:
            self._quiet = 0
            return Decision(kind="conflict",
                            message="Two hands show different commands. No action.")
        self._observe_release(predictions)
        if any(p.finger_angle is not None and p.finger_direction is None for p in predictions):
            return Decision(kind="neutral", message="Between directions: point clearly up, down, left or right")
        if recognised and recognised[0].label != "no_gesture":
            if self._selecting():
                return Decision(kind="unmapped", gesture=recognised[0].label,
                                message="Choose a house first: raise 1 to 4 fingers, then thumbs up")
            return Decision(kind="unmapped", gesture=recognised[0].label,
                            message=f"{gesture_name(recognised[0].label)} has no action")
        states = {p.status for p in predictions}
        if RecognitionState.UNCERTAIN in states:
            return Decision(kind="uncertain", message="Not sure what that is. Keep your whole hand in view and hold still")
        if RecognitionState.NO_HAND in states:
            return Decision(kind="neutral", message="No hand in view")
        return Decision(kind="neutral", message="No command gesture")
