"""dyn-v2 feature builder (EXPERIMENTAL; separate from dyn-v1, which is untouched).

Input: the landmark arrays that dyn-v1 reads (`timestamp_ms`, `present`, `handedness`,
`landmarks`, `width`, `height`), the same dictionary the offline extraction saves and
`realtime.sequence.Sequence.arrays()` produces, plus the first and last frame of the segment.

Differences from dyn-v1, each measured in docs/dynamic_feature_quality_review.md:

* steps are linear interpolations between real frames, not the nearest frame, so a short
  segment is not made of repeated frames;
* velocities divide by real time, so they are not inflated at transitions and not zero at repeats;
* a velocity that cannot be computed (first step, after a gap) is flagged, not a silent 0;
* gaps of at most `max_bracket_ms` between two real frames are filled and flagged;
* finger articulation has its own block, hand orientation is explicit, the duration is kept.

`build_v1_compatible` builds the dyn-v1 column layout (plus `velocity_valid`) with each of
those changes switchable; with `resampling="nearest"` and `velocity="step_interval"` it
reproduces dyn-v1 exactly (tested), so the arms of the experiment differ by one change at a time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from gesturecontrol.dynamic import features as v1
from gesturecontrol.dynamic_v2 import schema as sc
from gesturecontrol.features import geometry_features as gf
from gesturecontrol.features import normalization as nz

EPSILON = 1e-9


class FeatureError(ValueError):
    pass


@dataclass(frozen=True)
class V2Config:
    steps: int = sc.STEPS
    max_bracket_ms: float = 100.0   # largest time between the two real frames an interpolated step uses
    resampling: str = "linear"      # "linear" | "nearest" (dyn-v1's rule)
    velocity: str = "real_time"     # "real_time" | "step_interval" (dyn-v1's rule)
    fill_gaps: bool = True

    def __post_init__(self) -> None:
        if self.steps < 2:
            raise FeatureError("steps must be at least 2")
        if self.resampling not in ("linear", "nearest"):
            raise FeatureError("resampling must be 'linear' or 'nearest'")
        if self.velocity not in ("real_time", "step_interval"):
            raise FeatureError("velocity must be 'real_time' or 'step_interval'")
        if self.max_bracket_ms <= 0:
            raise FeatureError("max_bracket_ms must be positive")


@dataclass(frozen=True)
class SequenceV2:
    values: np.ndarray            # (steps, features) float32
    extra: dict[str, float]
    names: tuple[str, ...]

    def group(self, groups) -> np.ndarray:
        return self.values[:, sc.columns(groups)]

    def arm(self, arm: str) -> np.ndarray:
        return self.values[:, sc.arm_columns(arm)]


@dataclass(frozen=True)
class Series:
    """The followed hand frame by frame; NaN where there is none."""

    t: np.ndarray       # (n,) ms
    found: np.ndarray   # (n,) bool
    shape: np.ndarray   # (n, 21, 3) normalised, wrist at the origin
    wrist: np.ndarray   # (n, 2) pixels
    palm: np.ndarray    # (n,) pixels
    right: np.ndarray   # (n,) bool


def hand_series(arrays: dict) -> Series:
    t = np.asarray(arrays["timestamp_ms"], np.float64)
    n = len(t)
    if n == 0:
        raise FeatureError("no frames")
    chosen = v1.primary_hand(arrays["present"], arrays["landmarks"])
    width, height = int(arrays["width"]), int(arrays["height"])
    shape = np.full((n, 21, 3), np.nan)
    wrist = np.full((n, 2), np.nan)
    palm = np.full(n, np.nan)
    right = np.zeros(n, bool)
    for i, j in enumerate(chosen):
        if j < 0:
            continue
        try:
            points = nz.to_pixel_space(arrays["landmarks"][i, j], width, height)
            normalised, size = nz.normalize(arrays["landmarks"][i, j], width, height)
        except nz.InvalidLandmarksError:
            continue
        shape[i], wrist[i], palm[i] = normalised, points[nz.WRIST, :2], size
        right[i] = arrays["handedness"][i, j] == 1
    return Series(t, ~np.isnan(palm), shape, wrist, palm, right)


def clip_window(n: int, first: int, last: int) -> tuple[int, int]:
    first = int(np.clip(first, 0, n - 1))
    return first, int(np.clip(last, first, n - 1))


def shift_boundaries(t_ms: np.ndarray, first: int, last: int, start_shift_ms: float = 0.0,
                     end_shift_ms: float = 0.0) -> tuple[int, int]:
    """First and last frame after moving the segment's ends in time (boundary-robustness tests)."""
    t = np.asarray(t_ms, np.float64)
    a = int(np.abs(t - (t[first] + start_shift_ms)).argmin())
    b = int(np.abs(t - (t[last] + end_shift_ms)).argmin())
    return clip_window(len(t), min(a, b), max(a, b))


# ------------------------------------------------------------------ resampling

@dataclass(frozen=True)
class Resampled:
    ts: np.ndarray          # (steps,) requested times, ms
    data_t: np.ndarray      # (steps,) time the data belongs to (differs from ts for "nearest")
    valid: np.ndarray       # (steps,) bool
    gap_filled: np.ndarray  # (steps,) bool
    shape: np.ndarray       # (steps, 21, 3) zeros where invalid
    wrist: np.ndarray       # (steps, 2)
    palm: np.ndarray        # (steps,)
    right: np.ndarray       # (steps,) float 0/1
    step_ms: float


def resample(series: Series, first: int, last: int, config: V2Config) -> Resampled:
    t, steps = series.t, config.steps
    first, last = clip_window(len(t), first, last)
    ts = np.linspace(t[first], t[last], steps)
    out_shape = np.zeros((steps, 21, 3))
    out_wrist, out_palm, out_right = np.zeros((steps, 2)), np.zeros(steps), np.zeros(steps)
    valid, filled = np.zeros(steps, bool), np.zeros(steps, bool)
    data_t = ts.copy()

    if config.resampling == "nearest":
        window = t[first:last + 1]
        index = first + np.abs(window[None, :] - ts[:, None]).argmin(axis=1)
        for k, i in enumerate(index):
            data_t[k] = t[i]
            if series.found[i]:
                valid[k] = True
                out_shape[k], out_wrist[k], out_palm[k] = series.shape[i], series.wrist[i], series.palm[i]
                out_right[k] = float(series.right[i])
    else:
        found_at = np.flatnonzero(series.found[first:last + 1]) + first
        tf = t[found_at]
        for k, time in enumerate(ts):
            if not len(tf):
                break
            j = int(np.searchsorted(tf, time))
            if j < len(tf) and abs(tf[j] - time) <= 1e-6:
                i = found_at[j]
                out_shape[k], out_wrist[k], out_palm[k] = series.shape[i], series.wrist[i], series.palm[i]
                out_right[k], valid[k] = float(series.right[i]), True
                continue
            if j == 0 or j >= len(tf):
                continue                                   # outside the real frames: no extrapolation
            left, right = found_at[j - 1], found_at[j]
            adjacent = right - left == 1
            if not adjacent and not config.fill_gaps:
                continue
            if tf[j] - tf[j - 1] > config.max_bracket_ms + 1e-3 and not adjacent:
                continue
            w = (time - tf[j - 1]) / (tf[j] - tf[j - 1])
            out_shape[k] = series.shape[left] * (1 - w) + series.shape[right] * w
            out_wrist[k] = series.wrist[left] * (1 - w) + series.wrist[right] * w
            out_palm[k] = series.palm[left] * (1 - w) + series.palm[right] * w
            out_right[k] = float(series.right[left] if w < 0.5 else series.right[right])
            valid[k], filled[k] = True, not adjacent
    step_ms = float(ts[-1] - ts[0]) / (steps - 1)
    return Resampled(ts, data_t, valid, filled, out_shape, out_wrist, out_palm, out_right, step_ms)


# ------------------------------------------------------------------ derived columns

def _positions(r: Resampled) -> tuple[np.ndarray, float]:
    """(steps, 3): wrist x, y from the first valid step in median palm units, and log palm ratio."""
    out = np.zeros((len(r.valid), 3))
    if not r.valid.any():
        return out, float("nan")
    unit = float(np.median(r.palm[r.valid]))
    first = np.flatnonzero(r.valid)[0]
    out[r.valid, :2] = (r.wrist[r.valid] - r.wrist[first]) / unit
    out[r.valid, 2] = np.log(r.palm[r.valid] / unit)
    return out, unit


def _pairs(r: Resampled, mode: str) -> list[tuple[int, int, float]]:
    """(previous step, step, seconds) for every step whose derivative can be computed."""
    pairs, valid = [], np.flatnonzero(r.valid)
    if mode == "step_interval":                 # dyn-v1: previous found step, step interval times the gap
        for a, b in zip(valid[:-1], valid[1:]):
            pairs.append((int(a), int(b), (b - a) * r.step_ms / 1000))
    else:                                       # real time between adjacent valid steps
        for b in valid:
            a = b - 1
            if a >= 0 and r.valid[a]:
                dt = (r.data_t[b] - r.data_t[a]) / 1000
                if dt > EPSILON:
                    pairs.append((int(a), int(b), dt))
    return pairs


def _geometry(r: Resampled) -> np.ndarray:
    out = np.zeros((len(r.valid), len(gf.NAMES)), np.float32)
    if r.valid.any():
        out[r.valid] = gf.geometry_features(r.shape[r.valid].reshape(-1, 63).astype(np.float32))
    return out


def _velocities(position: np.ndarray, pairs) -> tuple[np.ndarray, np.ndarray]:
    velocity = np.zeros_like(position)
    ok = np.zeros(len(position), bool)
    for a, b, seconds in pairs:
        if seconds > 0:
            velocity[b], ok[b] = (position[b] - position[a]) / seconds, True
    return velocity, ok


def _extra(series: Series, first: int, last: int, r: Resampled) -> dict[str, float]:
    t = series.t
    frames = np.arange(first, last + 1)
    diffs = np.diff(t[first:last + 1])
    return {
        "duration_s": float(t[last] - t[first]) / 1000,
        "detected_share": float(r.valid.mean()),
        "gap_filled_share": float(r.gap_filled.mean()),
        "source_frames": float(len(frames)),
        "source_frames_with_hand": float(series.found[first:last + 1].sum()),
        "frame_interval_ms": float(np.median(diffs)) if len(diffs) else 0.0,
        "step_interval_ms": r.step_ms,
        "start_ms": float(t[first]), "end_ms": float(t[last]),
    }


# ------------------------------------------------------------------ builders

def build_sequence(arrays: dict, first: int, last: int, config: V2Config = V2Config()) -> SequenceV2:
    """The dyn-v2 sequence of frames first..last: (steps, 144) float32 and the scalars."""
    if (config.resampling, config.velocity) != ("linear", "real_time"):
        raise FeatureError("dyn-v2 always uses linear resampling and real-time velocity; "
                           "use build_v1_compatible for the other combinations")
    series = hand_series(arrays)
    first, last = clip_window(len(series.t), first, last)
    r = resample(series, first, last, config)
    steps = config.steps
    pos, _ = _positions(r)
    pairs = _pairs(r, "real_time")
    geometry = _geometry(r)

    velocity, ok = _velocities(pos, pairs)
    d_geometry = np.zeros((steps, len(gf.NAMES)))
    finger_speed = np.zeros((steps, len(sc.FINGERS)))
    angle = np.zeros(steps)
    angle_ok = r.valid & (np.linalg.norm(r.shape[:, 9, :2], axis=1) > 1e-6)
    angle[angle_ok] = np.arctan2(r.shape[angle_ok, 9, 1], r.shape[angle_ok, 9, 0])
    rate = np.zeros(steps)
    for a, b, seconds in pairs:
        d_geometry[b] = (geometry[b].astype(np.float64) - geometry[a]) / seconds
        for f, chain in enumerate(gf.CHAINS):
            finger_speed[b, f] = np.linalg.norm(r.shape[b, list(chain)] - r.shape[a, list(chain)],
                                                axis=1).mean() / seconds
        if angle_ok[a] and angle_ok[b]:
            delta = math.atan2(math.sin(angle[b] - angle[a]), math.cos(angle[b] - angle[a]))
            rate[b] = delta / seconds

    values = np.zeros((steps, len(sc.NAMES)), np.float32)
    names = list(sc.NAMES)

    def put(group: str, block: np.ndarray) -> None:
        cols = [names.index(n) for n in sc.GROUPS[group]]
        values[:, cols] = block

    put("posture", np.concatenate([r.shape[:, 1:, :].reshape(steps, 60), geometry], axis=1))
    put("finger", np.concatenate([d_geometry, finger_speed], axis=1))
    put("orientation", np.column_stack([np.where(angle_ok, np.sin(angle), 0.0),
                                        np.where(angle_ok, np.cos(angle), 0.0), rate]))
    put("kinematics", np.concatenate([pos, velocity], axis=1))
    put("masks", np.column_stack([r.valid, r.gap_filled, ok, r.right * r.valid]))
    if not np.isfinite(values).all():
        raise FeatureError("non-finite value in the dyn-v2 sequence")
    return SequenceV2(values, _extra(series, first, last, r), sc.NAMES)


def build_v1_compatible(arrays: dict, first: int, last: int,
                        config: V2Config = V2Config()) -> SequenceV2:
    """The dyn-v1 column layout plus `velocity_valid` (105 columns), with each dyn-v2 change switchable.

    resampling "nearest" and velocity "step_interval" reproduce dyn-v1 (columns 0..103 equal
    `dynamic.features.segment_features`; `velocity_valid` is 0 only for the first valid step).
    """
    series = hand_series(arrays)
    first, last = clip_window(len(series.t), first, last)
    r = resample(series, first, last, config)
    steps = config.steps
    pos, _ = _positions(r)
    pairs = _pairs(r, config.velocity)
    velocity, ok = _velocities(pos, pairs)
    geometry = _geometry(r)
    values = np.zeros((steps, len(sc.V1I_NAMES)), np.float32)
    valid = r.valid
    values[valid, :63] = r.shape[valid].reshape(-1, 63)
    values[:, 63:96] = geometry
    values[valid, 96:99] = pos[valid]
    values[valid, 99:102] = velocity[valid]
    values[:, 102] = valid
    values[:, 103] = r.right * valid
    values[:, 104] = ok
    return SequenceV2(values, _extra(series, first, last, r), sc.V1I_NAMES)
