"""dyn-v2: the column layout, defined once and hashed (EXPERIMENTAL, not integrated anywhere).

dyn-v1 (`gesturecontrol.dynamic.features`) is never changed. dyn-v2 is a second, separate
representation built from the same landmark arrays.

A step has 144 columns in five groups:

  posture       93   60 wrist-relative shape coordinates (landmarks 1..20) + 33 geom-v1 values
  finger        38   33 time derivatives of the geom-v1 values + 5 per-finger landmark speeds
  orientation    3   sin and cos of the wrist-to-middle-knuckle angle, and its rate
  kinematics     6   wrist position (2), palm-size log ratio, and their velocities (3)
  masks          4   detected, gap_filled, velocity_valid, right_hand

and a few per-sequence scalars (`EXTRA`), among them the duration.
"""

from __future__ import annotations

import hashlib
import json

from gesturecontrol.features import geometry_features as gf
from gesturecontrol.features import normalization as nz

VERSION = "dyn-v2"
STEPS = 32
FINGERS = gf.FINGERS

POSTURE_SHAPE = tuple(f"shape_{axis}{i}" for i in range(1, 21) for axis in "xyz")  # wrist (0) is always 0
POSTURE_GEOMETRY = tuple(gf.NAMES)
FINGER_DERIVATIVES = tuple(f"d_{name}" for name in gf.NAMES)
FINGER_SPEEDS = tuple(f"finger_speed_{finger}" for finger in FINGERS)
ORIENTATION = ("orient_sin", "orient_cos", "orient_rate")
KINEMATICS = ("move_x", "move_y", "palm_log_ratio", "velocity_x", "velocity_y", "velocity_palm")
MASKS = ("detected", "gap_filled", "velocity_valid", "right_hand")

GROUPS = {
    "posture": POSTURE_SHAPE + POSTURE_GEOMETRY,
    "finger": FINGER_DERIVATIVES + FINGER_SPEEDS,
    "orientation": ORIENTATION,
    "kinematics": KINEMATICS,
    "masks": MASKS,
}
NAMES = tuple(name for group in GROUPS.values() for name in group)
EXTRA = ("duration_s", "detected_share", "gap_filled_share", "source_frames", "source_frames_with_hand",
         "frame_interval_ms", "step_interval_ms", "start_ms", "end_ms")

# Experiment arms (docs/task06_experiment_plan.md). A1 is dyn-v1 itself, A2 is `dyn-v1i`
# (see features.build_v1_compatible); these two select columns of dyn-v2.
ARMS = {
    "v2f_finger": ("posture", "finger", "orientation", "masks"),
    "v2c_combined": ("posture", "finger", "orientation", "kinematics", "masks"),
    "v2k_kinematics": ("kinematics", "orientation", "masks"),
    "v2p_posture": ("posture", "masks"),
}

# dyn-v1 layout, plus one column (see features.build_v1_compatible).
V1_NAMES = tuple(f"shape_{n}" for n in nz.FEATURE_NAMES) + tuple(gf.NAMES) + (
    "move_x", "move_y", "palm_log_ratio", "velocity_x", "velocity_y", "velocity_palm",
    "detected", "right_hand")
V1I_NAMES = V1_NAMES + ("velocity_valid",)


def columns(groups: tuple[str, ...] | list[str]) -> list[int]:
    """Column indices of the named groups, in layout order."""
    unknown = set(groups) - set(GROUPS)
    if unknown:
        raise ValueError(f"unknown groups: {sorted(unknown)}")
    wanted = {name for g in groups for name in GROUPS[g]}
    return [i for i, name in enumerate(NAMES) if name in wanted]


def arm_columns(arm: str) -> list[int]:
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm!r}; known: {sorted(ARMS)}")
    return columns(ARMS[arm])


def schema(steps: int = STEPS) -> dict:
    return {
        "version": VERSION, "steps": steps, "features": len(NAMES), "dtype": "float32",
        "groups": {g: list(n) for g, n in GROUPS.items()}, "names": list(NAMES),
        "extra": list(EXTRA), "arms": {a: list(g) for a, g in ARMS.items()},
        "shape": "wrist origin, palm units (features.normalization); wrist row omitted; not mirrored",
        "geometry": "geom-v1 recomputed from the interpolated shape",
        "resampling": "evenly spaced times over the segment, linear interpolation between real frames",
        "gaps": "a step between two real frames at most max_bracket_ms apart is interpolated and "
                "flagged gap_filled when frames were missing between them; otherwise zeros, detected = 0",
        "derivatives": "(x_k - x_(k-1)) / (t_k - t_(k-1)) between adjacent valid steps, in real seconds; "
                       "velocity_valid = 0 and the value 0 otherwise (first step, after a gap)",
        "move": "wrist position minus its first valid position, in the segment's median palm size",
        "orientation": "angle of the wrist-to-middle-knuckle vector in the image plane",
        "finger_speed": "mean speed of the landmarks of one finger relative to the wrist (palm sizes/s); "
                        "includes hand rotation, unlike the geometry derivatives",
        "reference": "dyn-v1 is unchanged; v2 reuses its hand-following rule (dynamic.features.primary_hand)",
    }


def schema_hash(steps: int = STEPS) -> str:
    return hashlib.sha256(json.dumps(schema(steps), sort_keys=True).encode()).hexdigest()[:16]
