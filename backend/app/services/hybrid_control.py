"""One place that decides whether a recognised gesture may become a robot command in the delivery mission.

Static gestures reach the robot through `CommandService` (stability, hold, release, cooldown). Dynamic gestures arrive
here from the live listener. Both end in `RobotStateService.perform`, the same call the buttons use, so collisions,
mission rules and the STOP latch apply to every source.

Arbitration (rules, not a model; documented limits in docs/hybrid_gesture_control.md):
  * STOP is never touched here: the static Stop gesture is handled first and a dynamic class can never stop.
  * While the hand is moving (the movement detector says static results are masked) no static command runs, and for a
    moment after a static command acted no dynamic command runs, so a swipe is not read as a pose and a pose is not
    read as a swipe.
  * A dynamic result must be accepted by the SVM at or above its validated threshold, be mapped in the mission
    profile, and be the newest result of an evaluation that started after the last STOP / reset / disconnect.
  * The person chooses the sources explicitly: hybrid, static only or dynamic only.
Everything here is off by default.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from pathlib import Path

from app.api.websocket.manager import EventManager
from app.core.behaviour import load_behaviour
from app.schemas.events import EventType
from app.services.gesture_catalogue import load_catalogue
from app.services.robot_state_service import NAMES, RobotStateService
from gesturecontrol.vision.config import REPOSITORY

CONFIG = REPOSITORY / "configs" / "mission_gestures.json"
DELIVERY_CONFIG = REPOSITORY / "configs" / "delivery_gestures.json"
SOURCE = "dynamic_gesture"
SWAP = {"rotate": "rotate_left", "rotate_left": "rotate", "forward": "backward", "backward": "forward"}


def load_profile(path: Path = CONFIG) -> dict:
    return json.loads(path.read_text(encoding="utf8"))


def load_delivery(path: Path = DELIVERY_CONFIG) -> dict:
    """The Package Delivery static gesture profile. Refuses a file that could weaken the safety stop."""
    delivery = json.loads(path.read_text(encoding="utf8"))
    mapping = delivery["mapping"]
    stops = load_behaviour().instant_stop
    if any(mapping.get(label) != "stop" for label in stops) or \
            any(command == "stop" and label not in stops for label, command in mapping.items()):
        raise ValueError("delivery gestures: the stop gestures must map to stop, and only they may")
    unknown = {command for command in mapping.values() if command not in NAMES}
    if unknown or any(label.startswith("point_") for label in mapping):
        raise ValueError(f"delivery gestures: unknown commands {sorted(unknown)} or geometric pointing in the mapping")
    return delivery


class HybridController:
    def __init__(self, robot: RobotStateService, events: EventManager, profile: dict | None = None,
                 threshold: float | None = None, clock: Callable[[], float] = time.monotonic,
                 delivery: dict | None = None):
        self.robot, self.events, self._clock = robot, events, clock
        self.profile = profile or load_profile()
        self.delivery = delivery or load_delivery()
        self._threshold = threshold
        self._lock = threading.RLock()
        self.mode = self.delivery.get("default_mode", "standard")  # "mission": the Package Delivery gestures (on by default)
        self.sources = "hybrid"     # "hybrid" | "static" | "dynamic"
        self.dynamic = False        # opt-in; never persists past a camera session
        self.swap = False           # flip left/right (and up/down) if the camera or the person is reversed
        self.epoch = 0              # bumped by STOP / reset / disconnect: older recognition results are discarded
        self._motion_until = 0.0
        self._static_at = -1e9
        self._seen_seq = 0
        self._reset_seq = robot.status().mission.last_event.seq if robot.status().mission and robot.status().mission.last_event else 0
        self.executed = 0
        self.last: dict | None = None
        self._cancel_hooks: list[Callable[[], None]] = []
        self.observing: Callable[[], bool] = lambda: False  # a page that only watches recognition
        robot.subscribe(self._robot_changed)

    # ---------------------------------------------------------------- configuration
    @property
    def threshold(self) -> float:
        return self._threshold if self._threshold is not None else load_catalogue().threshold

    def configure(self, mode: str | None = None, sources: str | None = None, dynamic: bool | None = None,
                  swap: bool | None = None) -> dict:
        with self._lock:
            if mode in ("standard", "mission"):
                self.mode = mode
            if sources in ("hybrid", "static", "dynamic"):
                self.sources = sources
            if dynamic is not None:
                self.dynamic = bool(dynamic)
            if swap is not None:
                self.swap = bool(swap)
            self.cancel("configuration changed")
            return self.state()

    def disable_dynamic(self) -> None:
        """A camera session ended: test modes never survive it."""
        with self._lock:
            self.dynamic = False
            self.cancel("camera session ended")

    def static_mapping(self) -> dict[str, str] | None:
        """The whole static mapping while the delivery gestures are on (it replaces the standard one), else None."""
        return dict(self.delivery["mapping"]) if self.mode == "mission" else None

    def static_overrides(self) -> dict[str, str]:
        """What the delivery gestures add to or change in the standard mapping (informational)."""
        mapping = self.static_mapping()
        return {} if mapping is None else {k: v for k, v in mapping.items() if v != "stop"}

    def repeat_commands(self) -> frozenset[str] | None:
        """Commands that repeat while the gesture stays in view, in delivery mode; None = use the standard setting."""
        return frozenset(self.delivery.get("repeat_while_held", [])) if self.mode == "mission" else None

    def stable_ms(self, command: str, default: int) -> int:
        return int(self.delivery.get("stable_ms", {}).get(command, default)) if self.mode == "mission" else default

    def busy_gated(self) -> frozenset[str]:
        """Commands that wait for the robot to finish what it is doing instead of cutting it short."""
        return frozenset(self.delivery.get("busy_gated", [])) if self.mode == "mission" else frozenset()

    def dynamic_map(self) -> dict[int, str]:
        if self.mode != "mission":
            return {}
        out = {}
        for key, entry in self.profile["dynamic"].items():
            action = entry["action"]
            out[int(key)] = SWAP.get(action, action) if self.swap else action
        return out

    def on_cancel(self, hook: Callable[[], None]) -> None:
        self._cancel_hooks.append(hook)

    # ---------------------------------------------------------------- cancel
    def cancel(self, why: str) -> None:
        """Forget anything in flight: a result still being computed is now stale."""
        with self._lock:
            self.epoch += 1
            self._motion_until = 0.0
        for hook in self._cancel_hooks:
            try:
                hook()
            except Exception:  # cancelling must never raise
                pass

    def _robot_changed(self, status) -> None:
        reset_seq = status.mission.last_event.seq if status.mission and status.mission.last_event \
            and status.mission.last_event.kind == "reset" else 0
        if status.latched or reset_seq != self._reset_seq:
            self._reset_seq = reset_seq or self._reset_seq
            self.cancel("stop, reset or disconnect")

    # ---------------------------------------------------------------- static side (called by CommandService)
    def note_motion(self, moving: bool) -> None:
        if moving:
            self._motion_until = self._clock() + self.profile["arbitration"]["static_hold_after_motion_ms"] / 1000

    def static_block(self) -> str | None:
        """Why a static (non-stop) command must wait, or None."""
        if self.sources == "dynamic":
            return "Dynamic-only mode: static gestures are ignored (Stop still works)."
        if self.dynamic and self.sources == "hybrid" and self._clock() < self._motion_until:
            return "Your hand is moving: waiting for a steady pose."
        return None

    def note_static(self) -> None:
        self._static_at = self._clock()

    # ---------------------------------------------------------------- dynamic side
    def _outcome(self, accepted: bool, reason: str, class_id: int | None, confidence: float | None,
                 action: str | None) -> dict:
        self.last = {"seq": (self.last["seq"] + 1) if self.last else 1, "accepted": accepted, "reason": reason,
                     "class_id": class_id, "confidence": confidence, "action": action,
                     "name": NAMES.get(action) if action else None}
        return self.last

    def on_dynamic_result(self, class_id: int, confidence: float, result_seq: int, epoch: int) -> dict:
        """One accepted live result. Always returns an outcome; never raises."""
        try:
            with self._lock:
                def no(reason: str, action: str | None = None) -> dict:
                    return self._outcome(False, reason, class_id, confidence, action)
                if self.observing():
                    return no("Observing only.")
                if not self.dynamic:
                    return no("Dynamic commands are off.")
                if self.sources == "static":
                    return no("Static-only mode.")
                if epoch != self.epoch:
                    return no("Cancelled by Stop, reset or a disconnect.")
                if result_seq <= self._seen_seq:
                    return no("This result was already used.")
                self._seen_seq = result_seq
                if confidence < self.threshold:
                    return no("Confidence below the validated threshold.")
                action = self.dynamic_map().get(class_id)
                if action is None:
                    return no("This gesture has no mission command.")
                status = self.robot.status()
                if status.latched:
                    return no("The robot is stopped. Only Resume releases it.", action)
                if status.action is not None:
                    return no("The robot is still busy; the gesture was not queued.", action)
                if (self._clock() - self._static_at) * 1000 < self.profile["arbitration"]["dynamic_hold_after_static_ms"]:
                    return no("A static gesture just acted.", action)
                done = self.robot.perform(action, SOURCE, f"class_{class_id:02d}")
                message = self.robot.status().last_action.message if self.robot.status().last_action else ""
                if done:
                    self.executed += 1
                    self.events.publish(EventType.ROBOT_COMMAND, {"command": action, "source": SOURCE,
                                                                  "gesture": f"class_{class_id:02d}"})
                return self._outcome(bool(done), message, class_id, confidence, action)
        except Exception:
            return self._outcome(False, "The command could not be sent.", class_id, confidence, None)

    def state(self) -> dict:
        return {"mode": self.mode, "sources": self.sources, "dynamic": self.dynamic, "swap_directions": self.swap,
                "direction_space": self.profile["direction_space"], "executed": self.executed,
                "static_overrides": self.static_overrides(), "dynamic_map": {str(k): v for k, v in self.dynamic_map().items()},
                "dynamic_status": self.profile["dynamic_status"], "threshold": self.threshold, "last": self.last}
