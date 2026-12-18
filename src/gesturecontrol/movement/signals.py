"""Landmark arrays of one video -> wrist track -> movement states -> measurements.

Only the wrist position and palm size are used, taken from the hand the dyn-v1
features follow (dynamic.features.primary_hand).

What is measured here is HAND MOVEMENT (the wrist moves) and nothing else. Whether a
movement is an intentional gesture is not decided by wrist speed: a hand being raised
or lowered moves as well, and finger gestures barely move the wrist. The annotated
gesture segment is only a reference window to compare the movement against.

Every frame is one of three observations, never mixed up:
  no_hand     no usable hand in this frame (whatever state the detector holds)
  stationary  a hand was found and the detector says it is not moving
  moving      a hand was found and the detector says it moves (moving or candidate)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from gesturecontrol.dynamic import features as dyn
from gesturecontrol.features import normalization as nz
from gesturecontrol.movement.detector import (MOVEMENT_STATES, MovementConfig,
                                              MovementDetector, State)


@dataclass(frozen=True)
class Track:
    t_ms: np.ndarray    # (T,) float64
    wrist: np.ndarray   # (T, 2) pixels, NaN without a hand
    palm: np.ndarray    # (T,) pixels, NaN without a hand

    @property
    def found(self) -> np.ndarray:
        return ~np.isnan(self.palm)


def track_of(arrays: dict) -> Track:
    chosen = dyn.primary_hand(arrays["present"], arrays["landmarks"])
    width, height = int(arrays["width"]), int(arrays["height"])
    n = len(chosen)
    wrist, palm = np.full((n, 2), np.nan), np.full(n, np.nan)
    for i, j in enumerate(chosen):
        if j < 0:
            continue
        try:
            points = nz.to_pixel_space(arrays["landmarks"][i, j], width, height)
            _, size = nz.normalize(arrays["landmarks"][i, j], width, height)
        except nz.InvalidLandmarksError:
            continue
        wrist[i], palm[i] = points[nz.WRIST, :2], size
    return Track(np.asarray(arrays["timestamp_ms"], np.float64), wrist, palm)


def run(track: Track, config: MovementConfig) -> tuple[list[State], np.ndarray]:
    """(state per frame, smoothed speed per frame)."""
    detector, states, speeds = MovementDetector(config), [], np.zeros(len(track.t_ms))
    for i, t in enumerate(track.t_ms):
        if track.found[i]:
            reading = detector.update(float(t), (float(track.wrist[i, 0]), float(track.wrist[i, 1])),
                                      float(track.palm[i]))
        else:
            reading = detector.update(float(t))
        states.append(reading.state)
        speeds[i] = reading.speed
    return states, speeds


NO_HAND, STATIONARY, MOVING = 0, 1, 2
OBSERVATION_NAMES = {NO_HAND: "no_hand", STATIONARY: "stationary", MOVING: "moving"}


def observations(track: Track, states: list[State]) -> np.ndarray:
    """The three-way observation per frame. A frame without a hand is never 'stationary'."""
    obs = np.full(len(states), NO_HAND, np.int8)
    moving = np.array([s in MOVEMENT_STATES for s in states], bool)
    found = track.found[:len(states)]
    obs[found & ~moving] = STATIONARY
    obs[found & moving] = MOVING
    return obs


def speed_summary(speeds: np.ndarray, mask: np.ndarray) -> dict:
    values = speeds[mask]
    if not len(values):
        return {"n": 0, "p50": None, "p90": None, "max": None}
    return {"n": int(len(values)), "p50": float(np.percentile(values, 50)),
            "p90": float(np.percentile(values, 90)), "max": float(values.max())}


def regions(count: int, first: int, last: int, margin: int) -> tuple[np.ndarray, np.ndarray]:
    """Frame masks: the annotated gesture, and the quiet frames well away from it."""
    index = np.arange(count)
    inside = (index >= first) & (index <= last)
    quiet = (index < first - margin) | (index > last + margin)
    return inside, quiet


def run_starts(flags: np.ndarray) -> np.ndarray:
    """Indices where a run of True begins."""
    flags = np.asarray(flags, bool)
    if not len(flags):
        return np.array([], int)
    begins = np.concatenate([[flags[0]], flags[1:] & ~flags[:-1]])
    return np.flatnonzero(begins)


def runs(flags: np.ndarray) -> int:
    """Number of separate runs of True."""
    return int(len(run_starts(flags)))


def auc(positive: np.ndarray, negative: np.ndarray) -> float | None:
    """Probability that a random positive value exceeds a random negative one (ties count half)."""
    positive, negative = np.asarray(positive, float), np.asarray(negative, float)
    if not len(positive) or not len(negative):
        return None
    ranks = rankdata(np.concatenate([positive, negative]))
    u = ranks[:len(positive)].sum() - len(positive) * (len(positive) + 1) / 2
    return float(u / (len(positive) * len(negative)))


def evaluate_video(track: Track, states: list[State], speeds: np.ndarray,
                   first: int, last: int, margin: int) -> dict:
    """What the movement detector did against the annotated gesture window of one video.

    Three frame regions: `inside` (annotated gesture), `margin` (within `margin` frames of it)
    and `quiet` (the rest). The dataset annotates gestures only, not rest, so movement in
    quiet frames (a hand raised or lowered) is counted as "false" here; those rates are
    upper bounds. `detected` is movement-candidate frames inside the window;
    `onset_inside` means the candidate began inside it, `carry_over` that it was already
    running when the window started (the hand was moving before the gesture was annotated).
    """
    count = len(states)
    inside, quiet = regions(count, first, last, margin)
    near = ~inside & ~quiet
    obs = observations(track, states)
    seen = obs != NO_HAND
    held = np.array([s is State.CANDIDATE for s in states], bool)  # the detector's state, even through a gap
    candidate = held & seen  # a frame without a hand is never evidence of movement
    starts = run_starts(held)  # a short gap must not split one movement into two
    in_window = starts[(starts >= first) & (starts <= last)] if len(starts) else starts
    onset = len(in_window) > 0
    carry = bool(0 <= first < count and candidate[first]) and first not in starts
    gap = float(np.diff(track.t_ms).mean()) if count > 1 else 0.0
    cross = {f"{region}_{OBSERVATION_NAMES[o]}": int(((mask) & (obs == o)).sum())
             for region, mask in (("inside", inside), ("margin", near), ("quiet", quiet))
             for o in (NO_HAND, STATIONARY, MOVING)}
    in_seen, quiet_seen = int((inside & seen).sum()), int((quiet & seen).sum())
    moving = obs == MOVING
    found_obs = obs[seen]
    return {
        "frames": count, **cross, "inside_with_hand": in_seen, "quiet_frames_with_hand": quiet_seen,
        "quiet_seconds": float(quiet_seen * gap / 1000),
        "coverage": float((moving & inside).sum() / in_seen) if in_seen else None,
        "detected": bool((candidate & inside).any()), "onset_inside": bool(onset), "carry_over": carry,
        "latency_ms": float(track.t_ms[in_window[0]] - track.t_ms[first]) if onset else None,
        "candidate_runs_inside": runs(candidate & inside),
        "quiet_candidate_onsets": int(sum(1 for i in starts if quiet[i])),
        "quiet_candidate": bool((candidate & quiet).any()),
        "quiet_moving_share": float((moving & quiet).sum() / quiet_seen) if quiet_seen else None,
        "switches": int((np.diff(found_obs) != 0).sum()) if len(found_obs) > 1 else 0,
        "speed_inside": speed_summary(speeds, inside & seen),
        "speed_quiet": speed_summary(speeds, quiet & seen),
    }
