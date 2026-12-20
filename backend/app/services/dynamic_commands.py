"""Opt-in, per-session dynamic command testing. OFF by default; it never persists.

A dynamic gesture can drive the robot only when ALL of these hold:
  * a person switched the test mode on and named the class (nothing is enabled at start-up or after a camera restart);
  * the catalogue maps the class to a supported action (proposed or approved, never disabled, never stop, reliability not "low");
  * the SVM accepted the result at or above its threshold;
  * the robot is not stopped (STOP always wins; only Resume releases it), not busy, and no static gesture just acted;
  * this capture and this action have not already run (no duplicates, the engine's cooldown applies).
The command goes through `RobotStateService.perform`, the same single place every command uses. Only the timed
test capture can reach it: the live wrist-movement gate does not drive the robot.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone

from app.api.websocket.manager import EventManager
from app.core.behaviour import load_behaviour
from app.schemas.events import EventType
from app.services.gesture_catalogue import FORBIDDEN_ACTIONS, Catalogue, load_catalogue
from app.services.robot_state_service import RobotStateService

SOURCE = "dynamic_gesture"


class DynamicCommandGate:
    def __init__(self, robot: RobotStateService, events: EventManager, catalogue: Catalogue | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self.robot, self.events, self._clock = robot, events, clock
        self._catalogue = catalogue
        self.cooldown_s = load_behaviour().cooldown_ms / 1000
        self._lock = threading.Lock()
        self.enabled = False
        self.classes: set[int] = set()
        self._ran: dict[str, float] = {}
        self._done_captures: set[int] = set()
        self.executed = 0

    @property
    def catalogue(self) -> Catalogue:
        return self._catalogue or load_catalogue()

    def _entry(self, class_id: int):
        return next((g for g in self.catalogue.gestures if g.class_id == class_id), None)

    def why_not_allowed(self, class_id: int) -> str | None:
        """None when a class may be enabled for testing, otherwise the reason."""
        g = self._entry(class_id)
        if g is None:
            return "unknown class"
        if g.robot.state == "disabled" or not g.robot.action:
            return "no robot action is mapped to this gesture"
        if g.robot.action.lower() in FORBIDDEN_ACTIONS:
            return "a dynamic gesture can never stop the robot"
        if g.reliability.level == "low":
            return "recognition of this gesture is too unreliable"
        return None

    def configure(self, enabled: bool, classes: list[int]) -> dict:
        with self._lock:
            refused = {c: r for c in classes if (r := self.why_not_allowed(c))}
            self.enabled = bool(enabled and classes and not refused)
            self.classes = {c for c in classes if c not in refused} if self.enabled else set()
            self._ran.clear()
            return {**self.status(), "refused": {str(c): r for c, r in refused.items()}}

    def disable(self) -> None:
        with self._lock:
            self.enabled, self.classes = False, set()

    def status(self) -> dict:
        return {"enabled": self.enabled, "classes": sorted(self.classes), "executed": self.executed,
                "source": SOURCE, "default": "off", "live_gate_drives_robot": False}

    def attempt(self, capture_id: int, result: dict) -> dict:
        """Decide one finished capture. Always returns an outcome; never raises, never blocks a stop."""
        def no(reason: str) -> dict:
            return {"executed": False, "action": None, "reason": reason}
        try:
            with self._lock:
                if not self.enabled:
                    return no("Dynamic commands are off, so the robot was not moved.")
                if result.get("state") != "accepted" or not result.get("class_id"):
                    return no("No accepted gesture, so nothing was sent to the robot.")
                class_id, confidence = int(result["class_id"]), result.get("confidence") or 0.0
                if confidence < self.catalogue.threshold:
                    return no("Confidence below the threshold: rejected.")
                if class_id not in self.classes:
                    return no("This gesture is not enabled for robot testing.")
                reason = self.why_not_allowed(class_id)
                if reason:
                    return no(reason)
                action = self._entry(class_id).robot.action
                status = self.robot.status()
                if status.latched:
                    return no("The robot is stopped. Only the Resume button releases it.")
                if status.action is not None:
                    return no("The robot is busy with another action.")
                if capture_id in self._done_captures:
                    return no("This capture already ran.")
                now = self._clock()
                if now - self._ran.get(action, -1e9) < self.cooldown_s:
                    return no("The same command just ran: cooldown.")
                last = status.last_action
                if last and last.source == "gesture" and last.accepted \
                        and (datetime.now(timezone.utc) - last.at).total_seconds() < self.cooldown_s:
                    return no("A static gesture just acted, so the dynamic one was not sent.")
                self._done_captures.add(capture_id)
                self._ran[action] = now
                done = self.robot.perform(action, SOURCE, f"class_{class_id:02d}")
                if done:
                    self.executed += 1
                    self.events.publish(EventType.ROBOT_COMMAND, {"command": action, "source": SOURCE,
                                                                  "gesture": f"class_{class_id:02d}"})
                return {"executed": bool(done), "action": action,
                        "reason": self.robot.status().last_action.message if self.robot.status().last_action else ""}
        except Exception:  # a failure here must never reach the camera loop or a stop
            return no("The command could not be sent.")
