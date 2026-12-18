"""Frames of one video -> hand landmarks per frame, in order, with timestamps.

The landmarker is the application's sandboxed VIDEO-mode one. No image is kept.
"""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from gesturecontrol.vision.hand_landmarker import HandLandmarkerError

MAX_HANDS = 2
SIDES = {"Left": 0, "Right": 1}


class Tracker:
    """One VIDEO-mode landmarker for many videos.

    Timestamps must keep rising, and tracking must not carry over, so a few black
    frames are sent before each video.
    """

    def __init__(self, landmarker, width: int, height: int, reset_frames: int):
        self.landmarker, self.size = landmarker, (width, height)
        self.reset_frames = reset_frames
        self._clock = 0

    def _detect(self, image, step_ms: int):
        self._clock += max(1, step_ms)
        return self.landmarker.detect_for_video(image, self._clock)

    def reset(self) -> None:
        blank = np.zeros((self.size[1], self.size[0], 3), np.uint8)
        for _ in range(self.reset_frames):
            self._detect(blank, 1000)

    def process(self, path: Path) -> tuple[dict, dict]:
        """(arrays to save, timings). A frame the detector fails on is marked, not dropped."""
        started = time.perf_counter()
        capture = cv2.VideoCapture(str(path))
        try:
            fps = capture.get(cv2.CAP_PROP_FPS)
            source = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
                      int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
            expected = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            if not capture.isOpened() or fps <= 0:
                raise HandLandmarkerError(f"Cannot read video {path.name}")
            self.reset()
            rows, decode, detect, index = [], 0.0, 0.0, 0
            while True:
                t0 = time.perf_counter()
                ok, frame = capture.read()
                if ok:
                    frame = cv2.resize(frame, self.size, interpolation=cv2.INTER_AREA)
                t1 = time.perf_counter()
                decode += t1 - t0
                if not ok:
                    break
                stamp = index * 1000 / fps
                try:
                    hands, failed = self._detect(frame, round(1000 / fps)), False
                except HandLandmarkerError:
                    hands, failed = [], True
                detect += time.perf_counter() - t1
                rows.append((stamp, failed, hands))
                index += 1
        finally:
            capture.release()
        if not rows:
            raise HandLandmarkerError(f"No frame could be read from {path.name}")
        arrays = pack(rows)
        arrays.update(width=np.int32(self.size[0]), height=np.int32(self.size[1]),
                      source_width=np.int32(source[0]), source_height=np.int32(source[1]),
                      fps=np.float32(fps), expected_frames=np.int32(expected))
        return arrays, {"decode_s": decode, "detect_s": detect,
                        "total_s": time.perf_counter() - started, "frames": len(rows)}


def pack(rows: list) -> dict:
    """[(timestamp_ms, failed, [DetectedHand])] -> fixed-size arrays."""
    n = len(rows)
    out = {"timestamp_ms": np.array([r[0] for r in rows], np.float32),
           "failed": np.array([r[1] for r in rows], bool),
           "present": np.zeros((n, MAX_HANDS), bool),
           "handedness": np.full((n, MAX_HANDS), -1, np.int8),
           "handedness_score": np.zeros((n, MAX_HANDS), np.float32),
           "landmarks": np.zeros((n, MAX_HANDS, 21, 3), np.float32),
           "world": np.zeros((n, MAX_HANDS, 21, 3), np.float32)}
    for i, (_, _, hands) in enumerate(rows):
        for j, hand in enumerate(hands[:MAX_HANDS]):
            out["present"][i, j] = True
            out["handedness"][i, j] = SIDES.get(hand.handedness, -1)
            out["handedness_score"][i, j] = hand.handedness_score
            out["landmarks"][i, j] = hand.landmarks
            if hand.world_landmarks is not None:
                out["world"][i, j] = hand.world_landmarks
    return out
