"""The only place the robot's state changes. Independent of the AI model.

Idle and active robots accept actions. An action (moving, rotating, an emotion,
attention) ends by itself and returns to active; with no valid gesture for a
while, the robot goes to idle. Pause freezes an action and Resume continues it.

Stopped (and disconnected) is latched. A stop made by the Stop gesture is left by
the next command gesture, or by `resume`, the on-screen button. A stop made by a
button, and disconnected, are left only by `resume`.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from app.core.behaviour import Behaviour, load_behaviour
from app.core.exceptions import InvalidStateTransition
from app.core.logging import log
from app.schemas.common import utcnow
from app.schemas.robot import (ENGAGED, HALTED, LastAction, Position, RobotState, RobotStatus)

HEADINGS = ("up", "right", "down", "left")  # clockwise
STEPS = {"up": (0, -1), "right": (1, 0), "down": (0, 1), "left": (-1, 0)}
NAMES = {"start": "Start", "pause": "Pause", "resume_pause": "Continue",
         "forward": "Go forward", "backward": "Go backward", "rotate": "Turn right",
         "rotate_left": "Turn left", "home": "Return to centre", "faster": "Speed up",
         "slower": "Slow down", "mute": "Mute", "greet": "Say hello", "happy": "Happy",
         "disappointed": "Sad", "celebrate": "Celebrate", "dance": "Dance", "confirm": "Nod yes",
         "attention": "Pay attention", "stop": "Stop"}
EXPRESSIONS = {"greet": RobotState.GREETING, "happy": RobotState.HAPPY,
               "disappointed": RobotState.DISAPPOINTED, "celebrate": RobotState.CELEBRATING,
               "dance": RobotState.DANCING, "attention": RobotState.ATTENTION,
               "confirm": RobotState.ACTIVE}


class RobotStateService:
    def __init__(self, behaviour: Behaviour | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self.behaviour = behaviour or load_behaviour()
        self._clock = clock
        self._lock = threading.RLock()  # the recognition thread and requests both call in
        self._listeners: list[Callable[[RobotStatus], None]] = []
        self._ends_at: float | None = None  # when the current action finishes
        self._remaining: tuple[RobotState, str | None, float] | None = None  # while paused
        self._last_input = clock()
        self._status = RobotStatus(state=RobotState.IDLE, latched=False, reason="startup",
                                   revision=0, updated_at=utcnow(),
                                   speed=self.behaviour.speed.default)

    def subscribe(self, listener: Callable[[RobotStatus], None]) -> None:
        self._listeners.append(listener)

    def status(self) -> RobotStatus:
        return self._status

    def _set(self, state: RobotState, reason: str, force: bool = False, **changes) -> bool:
        before = self._status
        changes = {k: v for k, v in changes.items() if getattr(before, k) != v}
        if state == before.state and not changes and not force:
            return False
        self._status = before.model_copy(update={
            **changes, "state": state, "latched": state in HALTED, "reason": reason,
            "revision": before.revision + 1, "updated_at": utcnow()})
        if state != before.state:
            log("robot_state", previous=str(before.state), state=str(state), reason=reason)
        for listener in self._listeners:
            try:
                listener(self._status)
            except Exception:  # telling others must never undo or block a stop
                log("robot_listener_failed", logging.ERROR, exc_info=True)
        return True

    def stop(self, reason: str, **changes) -> bool:
        """Always succeeds; repeating it changes nothing."""
        with self._lock:
            self._ends_at = self._remaining = None
            if self._status.state == RobotState.STOPPED:
                if self._status.reason.startswith("gesture:") and not reason.startswith("gesture:"):
                    # The button was pressed too: gestures no longer release this stop.
                    self._set(RobotState.STOPPED, reason, force=True)
                return False
            return self._set(RobotState.STOPPED, reason, action=None, **changes)

    def resume(self, reason: str = "resume_button") -> bool:
        with self._lock:
            state = self._status.state
            if state in HALTED:
                return self._set(RobotState.IDLE, reason, action=None)
            if state == RobotState.PAUSED:
                self._last_input = self._clock()
                then, action, left = self._remaining or (RobotState.ACTIVE, None, 0.0)
                self._remaining = None
                self._ends_at = self._clock() + left if left else None
                return self._set(then, reason, action=action)
            raise InvalidStateTransition("There is nothing to resume.", {"state": str(state)})

    def activate(self, reason: str) -> bool:
        with self._lock:
            state = self._status.state
            if state not in (RobotState.IDLE, RobotState.ACTIVE):
                raise InvalidStateTransition(details={"state": str(state)})
            self._last_input = self._clock()
            return self._set(RobotState.ACTIVE, reason)

    def pause(self, reason: str) -> bool:
        with self._lock:
            state = self._status.state
            if state not in ENGAGED:
                raise InvalidStateTransition(details={"state": str(state)})
            if state != RobotState.PAUSED:
                left = max(0.0, self._ends_at - self._clock()) if self._ends_at else 0.0
                self._remaining = (state, self._status.action, left)
                self._ends_at = None
            return self._set(RobotState.PAUSED, reason)

    def connection_lost(self) -> bool:
        with self._lock:
            if self._status.state not in ENGAGED:
                return False  # nothing is moving
            self._ends_at = self._remaining = None
            return self._set(RobotState.DISCONNECTED, "client_disconnected", action=None)

    def keep_alive(self) -> None:
        """A valid gesture is in view: not idle yet."""
        self._last_input = self._clock()

    def tick(self) -> None:
        """Ends finished actions, and goes idle when nothing has happened for a while."""
        with self._lock:
            now = self._clock()
            state = self._status.state
            if state not in ENGAGED or state == RobotState.PAUSED:
                return
            if self._ends_at is not None:
                if now >= self._ends_at:
                    self._ends_at = None
                    self._last_input = now  # the idle wait starts after the action
                    self._set(RobotState.ACTIVE, "action_finished", action=None)
            elif now - self._last_input >= self.behaviour.idle_after_s:
                self._set(RobotState.IDLE, "no_gesture_timeout", action=None)

    def perform(self, command: str, source: str = "button", gesture: str | None = None) -> bool:
        """Carry out one command, or record why not. True when it was carried out."""
        with self._lock:
            done, message = self._apply(command, f"{source}:{gesture or command}")
            record = LastAction(command=command, source=source, gesture=gesture, accepted=done,
                                message=message, at=utcnow())
            self._set(self._status.state, self._status.reason, last_action=record)
            return done

    def _apply(self, command: str, reason: str) -> tuple[bool, str]:
        behaviour, status = self.behaviour, self._status
        name = NAMES[command]
        if command == "stop":
            self.stop(reason)
            if reason.startswith("gesture:"):
                return True, "Stopped. Show another gesture to continue."
            return True, "Stopped. Only the Resume button releases it."
        if status.state == RobotState.STOPPED and status.reason.startswith("gesture:") \
                and reason.startswith("gesture:"):
            self._set(RobotState.IDLE, reason, action=None)
            if command in ("pause", "resume_pause"):
                return True, "Released"
            status = self._status
        if status.latched:
            return False, f"{name} ignored: the robot is stopped. Press Resume robot."
        self._last_input = self._clock()
        if command == "mute":
            self._set(status.state, reason, muted=not status.muted)
            return True, "Muted" if self._status.muted else "Sound on"
        if command in ("faster", "slower"):
            speed = status.speed + (1 if command == "faster" else -1)
            if not behaviour.speed.min <= speed <= behaviour.speed.max:
                return False, f"{name} ignored: speed {status.speed} is the limit"
            self._set(status.state, reason, speed=speed)
            return True, f"Speed {speed} of {behaviour.speed.max}"
        if command == "resume_pause":
            if status.state != RobotState.PAUSED:
                return False, "Continue ignored: the robot is not paused"
            self.resume(reason)
            return True, "Continuing"
        if command == "pause":
            if status.state not in ENGAGED or status.state == RobotState.PAUSED:
                return False, "Pause ignored: there is nothing to pause"
            self.pause(reason)
            return True, "Paused"
        if status.state == RobotState.PAUSED:
            return False, f"{name} ignored: the robot is paused. Show OK to continue."
        if command == "start":
            self._ends_at = None
            self._set(RobotState.ACTIVE, reason, action=None)
            return True, "Started"
        level = status.speed - 1
        if command in ("forward", "backward"):
            way = 1 if command == "forward" else -1  # backward keeps facing the same way
            dx, dy = (way * step for step in STEPS[status.heading])
            x, y = status.position.x + dx, status.position.y + dy
            if max(abs(x), abs(y)) > behaviour.grid:
                return False, f"{name} ignored: at the edge of the area"
            duration, state, changes = behaviour.move_ms[level], RobotState.MOVING, {
                "position": Position(x=x, y=y)}
            message = f"Stepping back, still facing {status.heading}" if way < 0 \
                else f"Moving one step {status.heading}"
        elif command == "home":
            if status.position == Position():
                return False, "Return ignored: already at the centre"
            duration, state, changes = behaviour.move_ms[level], RobotState.MOVING, {
                "position": Position()}
            message = "Going back to the centre"
        elif command in ("rotate", "rotate_left"):
            turn = 1 if command == "rotate" else -1
            heading = HEADINGS[(HEADINGS.index(status.heading) + turn) % 4]
            duration, state, changes = behaviour.rotate_ms[level], RobotState.ROTATING, {
                "heading": heading}
            message = f"Turned to face {heading}"
        else:
            state, changes, message = EXPRESSIONS[command], {}, name
            duration = {"attention": behaviour.attention_ms,
                        "confirm": behaviour.confirm_ms}.get(command, behaviour.emotion_ms)
        self._ends_at = self._clock() + duration / 1000
        self._set(state, reason, action=command, **changes)
        return True, message
