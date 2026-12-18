"""Frame-by-frame movement state of one hand.

Input per frame: a timestamp and, if a hand was found, its wrist position and palm
size in pixels. Speed (a short moving average, so a twitch leaves no tail) is measured in palm sizes per second, so it does not depend
on how far the hand is from the camera or on the frame rate. States:

  no_gesture  no hand for longer than max_gap_ms
  stationary  hand present, smoothed speed below speed_off
  moving      smoothed speed reached speed_on and has not yet lasted candidate_ms
  candidate   movement lasted candidate_ms: a dynamic gesture may be happening

Hysteresis (speed_on above speed_off) and settle_ms stop the state flickering.
The same class is used offline for evaluation and, later, for live frames.
"""

from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

from gesturecontrol.vision.config import REPOSITORY

COMMANDS = REPOSITORY / "configs" / "gesture_commands.json"


class State(str, Enum):
    NO_GESTURE = "no_gesture"
    STATIONARY = "stationary"
    MOVING = "moving"
    CANDIDATE = "candidate"


MOVEMENT_STATES = (State.MOVING, State.CANDIDATE)


@dataclass(frozen=True)
class MovementConfig:
    speed_on: float = 1.0        # palm sizes per second that start a movement
    speed_off: float = 0.5       # palm sizes per second below which it may end
    smoothing_ms: float = 100.0  # speed is the mean over this much time (ends abruptly)
    candidate_ms: float = 250.0  # movement this long becomes a gesture candidate
    settle_ms: float = 200.0     # speed this long below speed_off ends the movement
    max_gap_ms: float = 150.0    # a hand missing longer than this ends the track
    depth_weight: float = 0.0    # weight of palm-size change (hand toward the camera)
    unit_ms: float = 1000.0      # time constant of the palm-size reference

    def __post_init__(self) -> None:
        if not 0 <= self.speed_off <= self.speed_on:
            raise ValueError("speed_off must be between 0 and speed_on")
        if min(self.smoothing_ms, self.candidate_ms, self.settle_ms,
               self.max_gap_ms, self.unit_ms) <= 0 or self.depth_weight < 0:
            raise ValueError("times must be positive and depth_weight not negative")

    def with_(self, **changes) -> MovementConfig:
        return replace(self, **changes)


@dataclass
class Reading:
    state: State
    speed: float  # smoothed, palm sizes per second; 0 without a hand
    hand: bool


@dataclass
class MovementDetector:
    config: MovementConfig = field(default_factory=MovementConfig)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.state = State.NO_GESTURE
        self._speed = 0.0
        self._window = deque()  # (t_ms, raw speed)
        self._prev = None  # (t_ms, x, y, palm)
        self._unit = None
        self._last_seen = None
        self._moving = False
        self._moving_since = None
        self._still_since = None

    def update(self, t_ms: float, wrist: tuple[float, float] | None = None,
               palm: float | None = None) -> Reading:
        c = self.config
        if not math.isfinite(t_ms):  # nothing is known about this frame
            return Reading(self.state, self._speed, False)
        if wrist is None or palm is None or not math.isfinite(palm) or palm <= 0 \
                or not all(math.isfinite(v) for v in wrist):
            # no hand, or a measurement that cannot be used: treated exactly as a missing hand,
            # so a NaN can never poison the speed or the palm-size reference
            if self._last_seen is None or t_ms - self._last_seen > c.max_gap_ms:
                self.reset()
                return Reading(State.NO_GESTURE, 0.0, False)
            return Reading(self.state, self._speed, False)  # a short gap keeps the state
        x, y = wrist
        if self._prev is None or t_ms - self._prev[0] > c.max_gap_ms:
            self.reset()
            self._prev, self._unit, self._last_seen = (t_ms, x, y, palm), palm, t_ms
            self.state = State.STATIONARY
            return Reading(self.state, 0.0, True)
        dt = (t_ms - self._prev[0]) / 1000
        if dt <= 0:  # a repeated or reversed timestamp carries no information
            return Reading(self.state, self._speed, True)
        px, py, pp = self._prev[1], self._prev[2], self._prev[3]
        lateral = math.hypot(x - px, y - py) / self._unit / dt
        depth = abs(math.log(palm / pp)) / dt
        raw = math.hypot(lateral, c.depth_weight * depth)
        self._window.append((t_ms, raw))
        while len(self._window) > 1 and self._window[0][0] <= t_ms - c.smoothing_ms:
            self._window.popleft()
        self._speed = sum(v for _, v in self._window) / len(self._window)
        self._unit += (1 - math.exp(-dt * 1000 / c.unit_ms)) * (palm - self._unit)
        self._prev, self._last_seen = (t_ms, x, y, palm), t_ms
        self._advance(t_ms)
        return Reading(self.state, self._speed, True)

    def _advance(self, t_ms: float) -> None:
        c = self.config
        self._moving = self._speed > c.speed_off if self._moving else self._speed >= c.speed_on
        if self._moving:
            self._still_since = None
            if self._moving_since is None:
                self._moving_since = t_ms
            long_enough = t_ms - self._moving_since >= c.candidate_ms
            self.state = State.CANDIDATE if long_enough or self.state is State.CANDIDATE \
                else State.MOVING
        elif self.state in MOVEMENT_STATES:
            if self._still_since is None:
                self._still_since = t_ms
            if t_ms - self._still_since >= c.settle_ms:
                self.state, self._moving_since, self._still_since = State.STATIONARY, None, None
        else:
            self._moving_since = None


def instant_stop_labels(path: Path = COMMANDS) -> frozenset[str]:
    """The labels that act at once, read from the command configuration. `stop` must be one."""
    labels = frozenset(json.loads(Path(path).read_text(encoding="utf-8"))["instant_stop"])
    if "stop" not in labels:
        raise ValueError("stop must be an instant-stop label")
    return labels


def static_allowed(state: State, label: str, instant: frozenset[str] | None = None) -> bool:
    """May a static prediction be considered while the hand is in this state?

    Proposed policy, not connected to the command engine: static labels wait while
    the hand moves, but an instant-stop label (`stop`) is never held back.
    """
    instant = instant_stop_labels() if instant is None else instant
    return label in instant or state not in MOVEMENT_STATES
