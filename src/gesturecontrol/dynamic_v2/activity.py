"""Hand activity from wrist AND finger information (EXPERIMENTAL; advisory only).

dyn-v1's movement detector reads the wrist alone. Measured on DHG (docs/dynamic_feature_quality_review.md),
the wrist is nearly still for several classes, so five signals are tracked per frame:

  wrist_speed      wrist speed, palm sizes/s
  palm_rate        palm-size change rate (approach/retreat), 1/s
  finger_speed     mean landmark speed relative to the wrist, palm sizes/s (includes rotation)
  geometry_rate    rate of change of the rotation-invariant geometry (angles, straightness, spreads), 1/s
  orientation_rate hand rotation rate in the image plane, rad/s

Each is the mean of the raw values over `smoothing_ms`. A signal is "on" when it reaches its own
threshold. THE THRESHOLDS ARE PLACEHOLDERS (configs/dynamic_v2.json says so); they are to be
chosen on training participants and are not tuned anywhere yet.

This module never touches E8, the command engine or the robot. It reports evidence; the only
decision it offers is `static_mask`, which says whether activity is strong enough to justify
setting E8's static results aside. The rules, in order:

  1. An instant-stop label is NEVER masked, whatever the activity.
  2. No hand, or no reading: no mask.
  3. Activity that is only fingers, geometry, rotation or palm size is a reason to WATCH (open a
     collection window for a dynamic classifier), not to mask: no mask.
  4. Wrist motion that has lasted `wrist_min_ms` masks (the evidence the router already uses).
  5. A dynamic prediction that was accepted (passed in by the caller) masks.
"""

from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from gesturecontrol.features import geometry_features as gf
from gesturecontrol.features import normalization as nz
from gesturecontrol.vision.config import REPOSITORY

CONFIG = REPOSITORY / "configs" / "dynamic_v2.json"
SIGNALS = ("wrist_speed", "palm_rate", "finger_speed", "geometry_rate", "orientation_rate")
ARTICULATION_COLUMNS = [i for i, name in enumerate(gf.NAMES) if not name.startswith("dist_")]


@dataclass(frozen=True)
class ActivityConfig:
    smoothing_ms: float = 100.0
    max_gap_ms: float = 150.0     # a longer pause between two frames with a hand restarts the signals
    wrist_speed_on: float = 1.0   # PLACEHOLDERS: not tuned, see the module doc
    palm_rate_on: float = 0.5
    finger_speed_on: float = 1.0
    geometry_rate_on: float = 0.5
    orientation_rate_on: float = 2.0
    wrist_min_ms: float = 250.0   # wrist motion must last this long before static results are set aside

    def __post_init__(self) -> None:
        if min(self.smoothing_ms, self.max_gap_ms, self.wrist_min_ms) <= 0:
            raise ValueError("times must be positive")
        if min(self.wrist_speed_on, self.palm_rate_on, self.finger_speed_on,
               self.geometry_rate_on, self.orientation_rate_on) <= 0:
            raise ValueError("thresholds must be positive")

    def threshold(self, signal: str) -> float:
        return getattr(self, f"{signal}_on")


def load_config(path: Path = CONFIG) -> ActivityConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return ActivityConfig(**data["activity"])


@dataclass(frozen=True)
class Reading:
    t_ms: float
    found: bool
    values: dict[str, float | None]      # smoothed; None until two frames with a hand are known
    on: tuple[str, ...]                  # signals at or above their threshold
    wrist_on_ms: float                   # how long the wrist signal has been on without a break
    activity: float | None               # max over signals of value / threshold (1.0 = a signal at its threshold)

    @property
    def wrist_on(self) -> bool:
        return "wrist_speed" in self.on

    @property
    def other_on(self) -> tuple[str, ...]:
        return tuple(s for s in self.on if s != "wrist_speed")


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class ActivityTracker:
    """One frame in, one `Reading` out. Timestamps must rise; a frame that does not is ignored
    (the previous reading is returned) and nothing changes."""

    def __init__(self, config: ActivityConfig = ActivityConfig()):
        self.config = config
        self.reset()

    def reset(self) -> None:
        self._prev: dict | None = None
        self._window: deque[tuple[float, dict[str, float]]] = deque()
        self._wrist_since: float | None = None
        self._last_t: float | None = None
        self._last: Reading | None = None

    def update(self, t_ms: float, hand: dict | None) -> Reading:
        """hand: None, or {"shape": (21, 3) wrist-relative palm units, "wrist": (2,) px, "palm": px}
        (use `hand_from_landmarks` to build it from MediaPipe's landmarks)."""
        cfg = self.config
        if not _finite(t_ms) or (self._last_t is not None and t_ms <= self._last_t):
            return self._last or Reading(float("nan"), False, dict.fromkeys(SIGNALS), (), 0.0, None)
        self._last_t = t_ms
        usable = hand is not None and _valid_hand(hand)
        if not usable:
            if self._prev is None or t_ms - self._prev["t"] > cfg.max_gap_ms:
                self._restart()
            return self._emit(t_ms, False)
        if self._prev is not None and t_ms - self._prev["t"] > cfg.max_gap_ms:
            self._restart()
        if self._prev is not None:
            self._window.append((t_ms, self._raw(self._prev, t_ms, hand)))
        self._prev = {"t": t_ms, **hand}
        while self._window and t_ms - self._window[0][0] > cfg.smoothing_ms:
            self._window.popleft()
        return self._emit(t_ms, True)

    def _restart(self) -> None:
        self._prev, self._wrist_since = None, None
        self._window.clear()

    @staticmethod
    def _raw(prev: dict, t_ms: float, hand: dict) -> dict[str, float]:
        seconds = (t_ms - prev["t"]) / 1000
        unit = float(np.sqrt(prev["palm"] * hand["palm"]))
        shape0, shape1 = np.asarray(prev["shape"], float), np.asarray(hand["shape"], float)
        geo0 = gf.geometry_features(shape0.reshape(1, 63).astype(np.float32))[0][ARTICULATION_COLUMNS]
        geo1 = gf.geometry_features(shape1.reshape(1, 63).astype(np.float32))[0][ARTICULATION_COLUMNS]
        a0 = math.atan2(shape0[9, 1], shape0[9, 0])
        a1 = math.atan2(shape1[9, 1], shape1[9, 0])
        turn = math.atan2(math.sin(a1 - a0), math.cos(a1 - a0))
        return {
            "wrist_speed": float(np.linalg.norm(np.asarray(hand["wrist"]) - np.asarray(prev["wrist"])) / unit / seconds),
            "palm_rate": abs(math.log(hand["palm"] / prev["palm"])) / seconds,
            "finger_speed": float(np.linalg.norm(shape1[1:] - shape0[1:], axis=1).mean() / seconds),
            "geometry_rate": float(np.linalg.norm(geo1 - geo0) / seconds),
            "orientation_rate": abs(turn) / seconds,
        }

    def _emit(self, t_ms: float, found: bool) -> Reading:
        cfg = self.config
        values: dict[str, float | None] = dict.fromkeys(SIGNALS)
        if found and self._window:
            for s in SIGNALS:
                values[s] = float(np.mean([raw[s] for _, raw in self._window]))
        on = tuple(s for s in SIGNALS if values[s] is not None and values[s] >= cfg.threshold(s))
        if "wrist_speed" in on:
            self._wrist_since = t_ms if self._wrist_since is None else self._wrist_since
        else:
            self._wrist_since = None
        ratios = [values[s] / cfg.threshold(s) for s in SIGNALS if values[s] is not None]
        reading = Reading(t_ms, found, values, on,
                          0.0 if self._wrist_since is None else t_ms - self._wrist_since,
                          max(ratios) if ratios else None)
        self._last = reading
        return reading


def _valid_hand(hand: dict) -> bool:
    try:
        shape = np.asarray(hand["shape"], float)
        wrist = np.asarray(hand["wrist"], float)
        palm = float(hand["palm"])
    except (KeyError, TypeError, ValueError):
        return False
    return (shape.shape == (21, 3) and wrist.shape == (2,) and np.isfinite(shape).all()
            and np.isfinite(wrist).all() and math.isfinite(palm) and palm > 0
            and float(np.hypot(shape[9, 0], shape[9, 1])) > 1e-6)


def hand_from_landmarks(landmarks: np.ndarray, width: int, height: int) -> dict | None:
    """MediaPipe landmarks (21, 3) normalised -> the dict `update` takes, or None if unusable."""
    try:
        points = nz.to_pixel_space(landmarks, width, height)
        shape, size = nz.normalize(landmarks, width, height)
    except nz.InvalidLandmarksError:
        return None
    hand = {"shape": shape.astype(float), "wrist": points[nz.WRIST, :2], "palm": float(size)}
    return hand if _valid_hand(hand) else None


@dataclass(frozen=True)
class MaskDecision:
    mask: bool
    reason: str
    evidence: dict = field(default_factory=dict)


def static_mask(reading: Reading | None, config: ActivityConfig, *, is_instant_stop: bool = False,
                dynamic_accepted: bool = False) -> MaskDecision:
    """Whether E8's static results should be set aside. Default is NO; see the module doc for the rules."""
    if is_instant_stop:
        return MaskDecision(False, "instant_stop_never_masked")
    if reading is None or not reading.found:
        return MaskDecision(False, "no_hand")
    if dynamic_accepted:
        return MaskDecision(True, "dynamic_prediction_accepted")
    if reading.wrist_on and reading.wrist_on_ms >= config.wrist_min_ms:
        return MaskDecision(True, "wrist_motion_sustained", {"wrist_on_ms": reading.wrist_on_ms})
    if reading.wrist_on:
        return MaskDecision(False, "wrist_motion_too_short", {"wrist_on_ms": reading.wrist_on_ms})
    if reading.other_on:
        return MaskDecision(False, "finger_or_orientation_activity_is_not_enough",
                            {"signals": list(reading.other_on)})
    return MaskDecision(False, "no_activity")


def should_watch(reading: Reading | None) -> bool:
    """Open or keep a collection window for a dynamic classifier: any signal on. Never masks anything."""
    return bool(reading is not None and reading.found and reading.on)
