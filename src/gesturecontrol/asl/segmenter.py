"""Decides when one sign starts and ends from hand visibility alone. Pure logic, no camera, no model.

A sign starts when a hand has been visible for START_FRAMES frames and ends when no hand has been seen for
END_GAP_MS, or after MAX_MS. Signs with fewer than MIN_USABLE_FRAMES frames that contain a hand are rejected as too
short, not guessed. Nothing is faked: the segment length is exactly the frames the camera delivered.
"""

from __future__ import annotations

from dataclasses import dataclass

START_FRAMES = 2
END_GAP_MS = 400.0
MAX_MS = 4000.0
MIN_HAND_FRAMES = 6
PRE_ROLL = 3


@dataclass
class Segment:
    frames: int         # how many of the newest frames belong to this sign (including a short pre-roll)
    hand_frames: int
    duration_ms: float
    reason: str         # "ended" | "max_length" | "too_short"


class Segmenter:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.active = False
        self._run = 0
        self._frames = 0
        self._hand_frames = 0
        self._started = 0.0
        self._last_hand = 0.0

    @property
    def collecting(self) -> bool:
        return self.active

    def update(self, now_ms: float, hands: int) -> Segment | None:
        """Feed one frame. Returns a Segment when a sign has just ended."""
        if not self.active:
            self._run = self._run + 1 if hands else 0
            if self._run >= START_FRAMES:
                self.active = True
                self._frames = self._run + PRE_ROLL
                self._hand_frames = self._run
                self._started = now_ms
                self._last_hand = now_ms
            return None
        self._frames += 1
        if hands:
            self._hand_frames += 1
            self._last_hand = now_ms
        gap = now_ms - self._last_hand
        length = now_ms - self._started
        if gap >= END_GAP_MS or length >= MAX_MS:
            reason = "max_length" if length >= MAX_MS and gap < END_GAP_MS else "ended"
            if self._hand_frames < MIN_HAND_FRAMES:
                reason = "too_short"
            segment = Segment(self._frames, self._hand_frames, self._last_hand - self._started, reason)
            self.reset()
            return segment
        return None
