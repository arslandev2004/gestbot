"""dyn-v1: a gesture segment -> a fixed-size sequence that keeps the hand's movement.

The static features put the wrist at the origin, so a swipe left and a swipe
right look the same. Here each step holds the hand's shape (the existing
normalization and geometry code) AND where the wrist has moved since the start.
Time is resampled by timestamps, so 30 and 15 frames a second look alike.
Nothing is mirrored: that would exchange left and right movements.
"""

from __future__ import annotations

import numpy as np

from gesturecontrol.features import geometry_features as gf
from gesturecontrol.features import normalization as nz

VERSION = "dyn-v1"
STEPS = 32
NAMES = (tuple(f"shape_{n}" for n in nz.FEATURE_NAMES) + tuple(gf.NAMES)
         + ("move_x", "move_y", "palm_log_ratio", "velocity_x", "velocity_y", "velocity_palm",
            "detected", "right_hand"))


def schema(steps: int = STEPS) -> dict:
    return {
        "version": VERSION, "steps": steps, "features": len(NAMES), "names": list(NAMES),
        "dtype": "float32", "extra": ["duration_s", "detected_share"],
        "shape": "wrist origin, palm units (features.normalization), then geom-v1; not mirrored",
        "move": "wrist position minus its first detected position, in median palm sizes; "
                "x to the image's right, y down",
        "palm_log_ratio": "log(palm size / median palm size); grows as the hand approaches",
        "velocity": "change of move_x, move_y, palm_log_ratio per second between steps",
        "missing": "a step without a hand is all zeros, detected = 0",
        "resampling": "evenly spaced times over the segment, nearest frame",
        "hand": "the largest hand first, then the one whose wrist is nearest the previous one",
    }


def primary_hand(present: np.ndarray, landmarks: np.ndarray) -> np.ndarray:
    """Index of the followed hand in every frame, -1 when there is none."""
    chosen, last = np.full(len(present), -1), None
    for i, row in enumerate(present):
        hands = np.flatnonzero(row)
        if not len(hands):
            continue
        if last is None:
            span = np.ptp(landmarks[i, hands, :, :2], axis=1)
            j = hands[int(np.argmax(span[:, 0] * span[:, 1]))]
        else:
            j = hands[int(np.argmin(np.linalg.norm(landmarks[i, hands, 0, :2] - last, axis=1)))]
        chosen[i], last = j, landmarks[i, j, 0, :2].copy()
    return chosen


def sample_indices(timestamps_ms: np.ndarray, first: int, last: int, steps: int) -> np.ndarray:
    """The frame nearest to each of `steps` evenly spaced times between two frames."""
    times = np.linspace(timestamps_ms[first], timestamps_ms[last], steps)
    window = timestamps_ms[first:last + 1]
    return first + np.abs(window[None, :] - times[:, None]).argmin(axis=1)


def segment_features(arrays: dict, first: int, last: int, steps: int = STEPS):
    """((steps, len(NAMES)) float32, {duration_s, detected_share}) for frames first..last."""
    stamps = arrays["timestamp_ms"]
    first = int(np.clip(first, 0, len(stamps) - 1))
    last = int(np.clip(last, first, len(stamps) - 1))
    width, height = int(arrays["width"]), int(arrays["height"])
    chosen = primary_hand(arrays["present"], arrays["landmarks"])
    out = np.zeros((steps, len(NAMES)), np.float32)
    frames = sample_indices(stamps, first, last, steps)
    wrists, sizes, shapes, sides, found = [], [], [], [], []
    for step, i in enumerate(frames):
        j = chosen[i]
        if j < 0:
            continue
        try:
            points = nz.to_pixel_space(arrays["landmarks"][i, j], width, height)
            shape, size = nz.normalize(arrays["landmarks"][i, j], width, height)
        except nz.InvalidLandmarksError:
            continue
        found.append(step)
        wrists.append(points[nz.WRIST, :2])
        sizes.append(size)
        shapes.append(shape.reshape(63))
        sides.append(arrays["handedness"][i, j] == 1)
    duration = float(stamps[last] - stamps[first]) / 1000
    extra = {"duration_s": duration, "detected_share": len(found) / steps}
    if not found:
        return out, extra
    unit = float(np.median(sizes))
    position = np.column_stack([(np.array(wrists) - wrists[0]) / unit,
                                np.log(np.array(sizes) / unit)])
    shapes = np.stack(shapes).astype(np.float32)
    n = len(nz.FEATURE_NAMES)
    out[found, :n] = shapes
    out[found, n:n + len(gf.NAMES)] = gf.geometry_features(shapes)
    move = n + len(gf.NAMES)
    out[found, move:move + 3] = position
    seconds = duration / (steps - 1) if steps > 1 else 0.0
    if seconds > 0:
        for a, b in zip(range(len(found) - 1), range(1, len(found))):
            gap = (found[b] - found[a]) * seconds
            out[found[b], move + 3:move + 6] = (position[b] - position[a]) / gap
    out[found, move + 6] = 1
    out[found, move + 7] = sides
    return out, extra
