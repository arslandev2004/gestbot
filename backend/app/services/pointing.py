"""Which way the index finger points, read from the landmarks: a geometric rule, not a trained model.

The index finger must be straight and the other three folded. Angles are in the PERSON's coordinates
(0 = their right, 90 = up). The camera frame is unmirrored, so their right is the image's left. A direction is
reported only near its centre; the gaps between the four sectors are a neutral dead zone. Calibration moves the
centres to the person's own natural angles and detects a camera that already mirrors the picture.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

import numpy as np

CENTRES = {"right": 0.0, "up": 90.0, "left": 180.0, "down": -90.0}
ENTER_DEG, STAY_DEG = 32.0, 42.0  # hysteresis: easier to stay in a direction than to enter it
MIN_REACH = 0.5  # index length against palm length; shorter means it points at the camera
SMOOTHING, JUMP_DEG = 0.6, 60.0  # weight of the newest frame; a bigger change is followed at once
SAMPLES, CAPTURE_S, ACCEPT_DEG, MAX_OFFSET_DEG = 8, 10.0, 45.0, 25.0


def difference(a: float, b: float) -> float:
    """a - b in degrees, from -180 to 180."""
    return (a - b + 180) % 360 - 180


def finger_angle(hand, width: int, height: int) -> float | None:
    """The angle of a pointing index finger, or None when the hand is not pointing."""
    landmarks = getattr(hand, "landmarks", None)
    if landmarks is None:
        return None
    points = np.asarray(landmarks, dtype=float)[:, :2] * (width, height)

    def length(a: int, b: int) -> float:
        return float(np.linalg.norm(points[a] - points[b]))

    if any(length(tip, 0) > length(tip - 2, 0) * 1.1 for tip in (12, 16, 20)):
        return None  # another finger is open
    base, tip = points[6] - points[5], points[8] - points[6]
    norms = np.linalg.norm(base) * np.linalg.norm(tip)
    if not norms or float(base @ tip) / norms < 0.8 or length(8, 0) < length(6, 0) * 1.15:
        return None  # the index finger is bent
    finger = points[8] - points[5]
    if float(np.linalg.norm(finger)) < MIN_REACH * length(0, 9):
        return None
    return math.degrees(math.atan2(-float(finger[1]), -float(finger[0])))


class DirectionReader:
    """Smoothed directions per hand, with calibration. Called by the camera thread and by requests."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock, self._lock = clock, threading.RLock()
        self._hands: dict[int, tuple[complex, str | None]] = {}  # index -> (smoothed vector, direction)
        self.restore(dict(CENTRES), False)
        self.calibrated = False

    # ---------------------------------------------------------------- reading
    def read(self, index: int, hand, width: int, height: int) -> tuple[float, str | None, float] | None:
        """(angle, direction or None in the dead zone, closeness to the centre 0..1). None forgets the hand."""
        with self._lock:
            raw = finger_angle(hand, width, height)
            if raw is None:
                self._hands.pop(index, None)
                return None
            if self._capture and index == 0:
                self._sample(raw)
            angle = 180 - raw if self.flip_x else raw
            vector = complex(math.cos(math.radians(angle)), math.sin(math.radians(angle)))
            previous, direction = self._hands.get(index, (None, None))
            if previous is not None and abs(difference(angle, math.degrees(math.atan2(previous.imag, previous.real)))) < JUMP_DEG:
                vector = SMOOTHING * vector + (1 - SMOOTHING) * previous
            smooth = math.degrees(math.atan2(vector.imag, vector.real))
            if direction is None or abs(difference(smooth, self.centres[direction])) > STAY_DEG:
                nearest = min(self.centres, key=lambda d: abs(difference(smooth, self.centres[d])))
                direction = nearest if abs(difference(smooth, self.centres[nearest])) <= ENTER_DEG else None
            self._hands[index] = (vector, direction)
            closeness = math.cos(math.radians(difference(smooth, self.centres[direction]))) if direction else 0.0
            return smooth, direction, max(0.0, min(1.0, closeness))

    def forget(self) -> None:
        with self._lock:
            self._hands.clear()

    # ---------------------------------------------------------------- calibration
    @property
    def capturing(self) -> bool:
        with self._lock:
            if self._capture and self._clock() - self._started > CAPTURE_S:
                self.message = "No pointing finger was seen. Try again."
                self._capture = None  # never leaves gestures switched off
            return self._capture is not None

    def capture(self, direction: str) -> None:
        with self._lock:
            self._capture, self._samples, self._started = direction, [], self._clock()
            self.message = f"Point {direction} and hold."

    def cancel(self) -> None:
        with self._lock:
            self._capture, self._samples = None, []

    def restore(self, centres: dict[str, float], flip_x: bool) -> None:
        with self._lock:
            self._capture, self._samples, self._started, self.message = None, [], 0.0, ""
            self.centres = {d: n + max(-MAX_OFFSET_DEG, min(MAX_OFFSET_DEG, difference(centres.get(d, n), n)))
                            for d, n in CENTRES.items()}
            self.flip_x, self.calibrated = bool(flip_x), True
            self._hands.clear()

    def reset(self) -> None:
        self.restore(dict(CENTRES), False)
        self.calibrated = False

    def _sample(self, raw: float) -> None:
        self._samples.append(complex(math.cos(math.radians(raw)), math.sin(math.radians(raw))))
        if len(self._samples) < SAMPLES:
            return
        direction, total = self._capture, sum(self._samples)
        self._capture, self._samples = None, []
        angle = math.degrees(math.atan2(total.imag, total.real))
        nominal = CENTRES[direction]
        if direction in ("left", "right"):  # sideways shows whether this camera mirrors the picture
            mirrored = abs(difference(180 - angle, nominal)) < abs(difference(angle, nominal))
        else:
            mirrored = self.flip_x
        if mirrored:
            angle = 180 - angle
        offset = difference(angle, nominal)
        if abs(offset) > ACCEPT_DEG:
            self.message = f"That did not look like pointing {direction}. Try again."
            return
        self.flip_x, self.calibrated = mirrored, True
        self.centres[direction] = nominal + max(-MAX_OFFSET_DEG, min(MAX_OFFSET_DEG, offset))
        self.message = f"Saved: {direction}."

    def state(self) -> dict:
        capturing = self.capturing
        with self._lock:
            return {"capturing": self._capture if capturing else None, "samples": len(self._samples), "needed": SAMPLES,
                    "centres": {d: round(v, 1) for d, v in self.centres.items()}, "flip_x": self.flip_x,
                    "calibrated": self.calibrated, "message": self.message}


def pointing(hand, width: int, height: int) -> tuple[str, float] | None:
    """One frame with the default centres: ("point_up" | ... , closeness to the centre)."""
    found = DirectionReader().read(0, hand, width, height)
    return (f"point_{found[1]}", found[2]) if found and found[1] else None
