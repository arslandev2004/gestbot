"""A rolling buffer of one hand's landmarks, cut into separate sequences.

One frame in, one `PushResult` out. Rules:

* Timestamps must rise. A frame that does not is dropped and changes nothing.
* The followed hand is the largest one when a sequence starts, afterwards the one
  whose wrist is nearest the previous wrist (the same rule as the offline dyn-v1
  extraction, applied online).
* A frame without a usable hand is kept as a gap for up to `max_gap_ms`. A longer
  gap closes the sequence. Trailing gaps are dropped from the closed sequence.
* Two gestures are never mixed: a sequence is also closed (and a new one started)
  when the wrist jumps further than `max_jump_palms` between frames (another hand),
  when the frame size changes, and on `reset()`.
* The buffer keeps at most `max_span_ms` and `max_frames`; the oldest frames go first.
* A `Sequence` snapshot converts to the arrays that `dynamic.features.segment_features`
  reads, so the live features are the dyn-v1 features and not a second implementation.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from gesturecontrol.dynamic import features as dyn
from gesturecontrol.features import normalization as nz

SIDES = {"Left": 0, "Right": 1}


@dataclass(frozen=True)
class SequenceConfig:
    max_gap_ms: float = 150.0    # provisional: the movement detector's value, see configs/movement.json
    max_span_ms: float = 4000.0  # the longest annotated DHG gesture is 118 frames, about 3.9 s
    max_frames: int = 240
    max_jump_palms: float = 3.0  # wrist displacement between two frames that cannot be one hand
    max_gap_ceiling_ms: float = 0.0  # 0: the gap limit is fixed. Else it grows to 3 frame intervals, up to this

    def __post_init__(self) -> None:
        if min(self.max_gap_ms, self.max_span_ms, self.max_jump_palms) <= 0 or self.max_frames < 2:
            raise ValueError("limits must be positive and max_frames at least 2")


@dataclass(frozen=True)
class Observation:
    t_ms: float
    found: bool
    landmarks: np.ndarray | None = None  # (21, 3), image fractions as MediaPipe gives them
    side: int = -1                       # 0 left, 1 right, -1 unknown
    wrist: tuple[float, float] | None = None  # pixels
    palm: float | None = None            # pixels


@dataclass(frozen=True)
class Sequence:
    """An immutable snapshot of one sequence."""

    sequence_id: int
    observations: tuple[Observation, ...]
    width: int
    height: int

    def __len__(self) -> int:
        return len(self.observations)

    @property
    def start_ms(self) -> float:
        return self.observations[0].t_ms

    @property
    def end_ms(self) -> float:
        return self.observations[-1].t_ms

    def arrays(self) -> dict:
        """The layout of the extracted landmark files, with the followed hand in slot 0."""
        n = len(self.observations)
        out = {"timestamp_ms": np.array([o.t_ms for o in self.observations], np.float64),
               "failed": np.zeros(n, bool), "present": np.zeros((n, 2), bool),
               "handedness": np.full((n, 2), -1, np.int8),
               "landmarks": np.zeros((n, 2, 21, 3), np.float32),
               "width": np.int32(self.width), "height": np.int32(self.height)}
        for i, o in enumerate(self.observations):
            if o.found:
                out["present"][i, 0] = True
                out["handedness"][i, 0] = o.side
                out["landmarks"][i, 0] = o.landmarks
        return out

    def window(self, start_ms: float, end_ms: float) -> tuple[int, int] | None:
        """Frame indices (first, last) covering a time span, or None when it has no frame."""
        times = np.array([o.t_ms for o in self.observations])
        inside = np.flatnonzero((times >= start_ms) & (times <= end_ms))
        return (int(inside[0]), int(inside[-1])) if len(inside) else None

    def features(self, start_ms: float, end_ms: float, steps: int = dyn.STEPS):
        """dyn-v1 features of a time span: ((steps, 104) float32, {duration_s, detected_share})."""
        span = self.window(start_ms, end_ms)
        if span is None:
            raise ValueError("The span contains no frame of this sequence")
        return dyn.segment_features(self.arrays(), span[0], span[1], steps)


class PushResult(NamedTuple):
    accepted: bool                 # False: dropped, nothing changed
    reason: str | None             # why dropped, or why a sequence was closed or started
    sequence_id: int | None        # the sequence this frame belongs to; None when there is none
    hand_found: bool
    new_sequence: bool
    wrist: tuple[float, float] | None
    palm: float | None
    closed: Sequence | None        # the sequence this frame ended, if any


def _area(landmarks: np.ndarray) -> float:
    return float(np.ptp(landmarks[:, 0]) * np.ptp(landmarks[:, 1]))


class SequenceBuffer:
    def __init__(self, config: SequenceConfig = SequenceConfig()):
        self.config = config
        self.dropped_out_of_order = 0
        self.closed_total = 0
        self._next_id = 1
        self._clear()
        self._last_t = -math.inf  # survives a sequence closing: time never goes back
        self._interval: float | None = None  # smoothed time between frames, from their real timestamps

    def _clear(self) -> None:
        self._items: deque[Observation] = deque()
        self._id: int | None = None
        self._size: tuple[int, int] | None = None
        self._last_found: Observation | None = None

    # ------------------------------------------------------------ reading

    def __len__(self) -> int:
        return len(self._items)

    @property
    def sequence_id(self) -> int | None:
        return self._id

    def snapshot(self) -> Sequence | None:
        """The current sequence without trailing gaps, or None when empty."""
        items = list(self._items)
        while items and not items[-1].found:
            items.pop()
        if not items or self._size is None:
            return None
        return Sequence(self._id, tuple(items), *self._size)

    # ------------------------------------------------------------ closing

    def _close(self, reason: str) -> Sequence | None:
        snapshot = self.snapshot()
        if snapshot is not None:
            self.closed_total += 1
        self._clear()
        return snapshot

    def reset(self, reason: str = "reset") -> Sequence | None:
        """Throw the sequence away (after a gesture, after a stop). Returns what was dropped."""
        return self._close(reason)

    # ------------------------------------------------------------ pushing

    def _choose(self, hands, width: int, height: int):
        """(landmarks, side, wrist, palm) of the followed hand, or None."""
        usable = []
        for hand in hands or []:
            points = np.asarray(hand.landmarks, np.float32)
            if points.shape != (21, 3) or not np.isfinite(points).all():
                continue
            try:
                pixels = nz.to_pixel_space(points, width, height)
                _, palm = nz.normalize(points, width, height)
            except nz.InvalidLandmarksError:
                continue
            if not math.isfinite(palm) or palm <= 0:
                continue
            usable.append((hand, points, pixels[nz.WRIST, :2], float(palm)))
        if not usable:
            return None
        if self._last_found is not None and self._last_found.wrist is not None:
            last = np.array(self._last_found.wrist)
            pick = min(usable, key=lambda u: float(np.linalg.norm(u[2] - last)))
        else:
            pick = max(usable, key=lambda u: _area(u[1]))
        hand, points, wrist, palm = pick
        return points, SIDES.get(hand.handedness, -1), (float(wrist[0]), float(wrist[1])), palm

    def push(self, t_ms: float, hands, width: int, height: int) -> PushResult:
        """`hands` is a list of DetectedHand, empty without a hand, None when detection failed."""
        if not math.isfinite(t_ms) or t_ms <= self._last_t:
            self.dropped_out_of_order += 1
            return PushResult(False, "out_of_order", self._id, False, False, None, None, None)
        if math.isfinite(self._last_t):
            step = t_ms - self._last_t
            self._interval = step if self._interval is None else 0.9 * self._interval + 0.1 * min(step, 1000.0)
        self._last_t = t_ms
        closed, reason, started = None, None, False
        if self._size is not None and self._size != (width, height):
            closed, reason = self._close("frame_size_changed"), "frame_size_changed"
        chosen = self._choose(hands, width, height)

        if chosen is None:
            if self._last_found is None:  # nothing to keep a gap for
                return PushResult(True, "no_hand", self._id, False, False, None, None, closed)
            if t_ms - self._last_found.t_ms > self._gap_limit():
                return PushResult(True, "hand_lost", None, False, False, None, None,
                                  self._close("hand_lost"))
            self._items.append(Observation(t_ms, False))
            self._trim()
            return PushResult(True, reason, self._id, False, False, None, None, closed)

        points, side, wrist, palm = chosen
        last = self._last_found
        if last is not None:
            gap = t_ms - last.t_ms
            jump = math.dist(wrist, last.wrist) / last.palm
            if gap > self._gap_limit():
                closed, reason = closed or self._close("gap"), "gap"
            elif jump > self.config.max_jump_palms:
                closed, reason = closed or self._close("hand_jump"), "hand_jump"
        if self._id is None:
            self._id, self._next_id, started = self._next_id, self._next_id + 1, True
            self._size = (width, height)
            reason = reason or "new_sequence"
        observation = Observation(t_ms, True, points, side, wrist, palm)
        self._items.append(observation)
        self._last_found = observation
        self._trim()
        return PushResult(True, reason, self._id, True, started, wrist, palm, closed)

    def _gap_limit(self) -> float:
        """A slower camera loop leaves longer gaps between frames. They are real: the timestamps stay as measured and
        features are resampled by them. Only how long a gap may last before the movement is cut adapts."""
        c = self.config
        if c.max_gap_ceiling_ms <= c.max_gap_ms or self._interval is None:
            return c.max_gap_ms
        return min(c.max_gap_ceiling_ms, max(c.max_gap_ms, 3.0 * self._interval))

    @property
    def frame_interval_ms(self) -> float | None:
        return self._interval

    def _trim(self) -> None:
        c = self.config
        while len(self._items) > c.max_frames or \
                (len(self._items) > 1 and self._items[-1].t_ms - self._items[0].t_ms > c.max_span_ms):
            self._items.popleft()
