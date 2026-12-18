import numpy as np
import pytest

from gesturecontrol.dynamic import features as v1
from gesturecontrol.dynamic.extraction import pack
from gesturecontrol.dynamic_v2 import features as f2
from gesturecontrol.dynamic_v2 import schema as sc
from gesturecontrol.vision.hand_landmarker import DetectedHand

V1_MODE = f2.V2Config(resampling="nearest", velocity="step_interval")


def hand(x, y, scale=0.1, side="Right", seed=3, turn=0.0):
    rng = np.random.default_rng(seed)
    offsets = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * scale
    offsets[0] = 0
    if turn:
        c, s = np.cos(turn), np.sin(turn)
        offsets[:, :2] = offsets[:, :2] @ np.array([[c, s], [-s, c]], np.float32)
    return DetectedHand(side, 0.9, offsets + np.array([x, y, 0], np.float32), None)


def clip(n, fps=30.0, missing=(), motion=lambda i: (0.2 + 0.01 * i, 0.5), turn=lambda i: 0.0, fixed=False, size=(640, 360)):
    rows = []
    for i in range(n):
        hands = [] if i in missing else [hand(*motion(i), seed=3 if fixed else 3 + (i % 5), turn=turn(i))]
        rows.append((i * 1000 / fps, False, hands))
    return {**pack(rows), "width": np.int32(size[0]), "height": np.int32(size[1])}


def test_schema_is_complete_and_hashed():
    assert len(sc.NAMES) == 144 and len(set(sc.NAMES)) == 144
    assert len(sc.V1_NAMES) == 104 and sc.V1I_NAMES[:104] == sc.V1_NAMES and len(sc.V1I_NAMES) == 105
    assert sc.schema_hash() == sc.schema_hash() and len(sc.schema_hash()) == 16
    for arm in sc.ARMS:
        assert len(set(sc.arm_columns(arm))) == len(sc.arm_columns(arm))
    assert set(sc.arm_columns("v2f_finger")).isdisjoint(sc.columns(["kinematics"]))


@pytest.mark.parametrize("n,missing", [(120, ()), (120, (10, 11, 40)), (20, ()), (20, (3, 9)), (12, (0,))])
def test_legacy_mode_reproduces_dyn_v1(n, missing):
    arr = clip(n, missing=missing)
    expected, extra = v1.segment_features(arr, 0, n - 1)
    got = f2.build_v1_compatible(arr, 0, n - 1, V1_MODE)
    np.testing.assert_allclose(got.values[:, :104], expected, rtol=1e-5, atol=1e-5)
    assert got.extra["duration_s"] == pytest.approx(extra["duration_s"])
    assert got.extra["detected_share"] == pytest.approx(extra["detected_share"])


def test_short_segments_have_no_repeats_or_inflated_velocity():
    arr = clip(14)                      # 14 frames resampled to 32 steps
    old, _ = v1.segment_features(arr, 0, 13)
    new = f2.build_sequence(arr, 0, 13)
    vx = sc.NAMES.index("velocity_x")
    true_speed = 0.01 * 30 * 640                      # px per second
    assert (old[:, 99] == 0).sum() > 1                # dyn-v1: repeated frames give zero velocity
    valid = new.values[:, sc.NAMES.index("velocity_valid")] == 1
    assert valid.sum() == 31                          # all but the first step
    assert np.all(new.values[valid, vx] != 0)
    speeds = new.values[valid, vx]
    assert speeds.std() < 0.05 * abs(speeds.mean())   # constant motion stays constant


def test_first_step_is_flagged_not_hidden():
    new = f2.build_sequence(clip(60), 0, 59)
    col = sc.NAMES.index("velocity_valid")
    assert new.values[0, col] == 0 and new.values[1:, col].all()


def test_gap_is_filled_and_flagged_only_within_the_limit():
    short = f2.build_sequence(clip(60, missing=(20,)), 0, 59)
    assert short.values[:, sc.NAMES.index("gap_filled")].sum() >= 1
    assert short.values[:, sc.NAMES.index("detected")].all()
    long_gap = f2.build_sequence(clip(60, missing=tuple(range(20, 30))), 0, 59)
    detected = long_gap.values[:, sc.NAMES.index("detected")]
    assert 0 < detected.sum() < 32                    # a 330 ms hole is not invented
    assert long_gap.extra["detected_share"] < 1


def test_no_hand_at_all_is_finite_and_marked():
    arr = clip(40, missing=tuple(range(40)))
    out = f2.build_sequence(arr, 0, 39)
    assert np.isfinite(out.values).all()
    assert out.values[:, sc.NAMES.index("detected")].sum() == 0


def test_rotation_moves_orientation_not_articulation():
    still = f2.build_sequence(clip(60, motion=lambda i: (0.4, 0.5), fixed=True), 0, 59)
    turning = f2.build_sequence(clip(60, motion=lambda i: (0.4, 0.5), turn=lambda i: 0.03 * i, fixed=True, size=(500, 500)), 0, 59)
    rate = sc.NAMES.index("orient_rate")
    assert np.abs(still.values[:, rate]).max() < 1e-4
    assert np.abs(turning.values[1:, rate]).mean() > 0.5


def test_all_values_finite_and_shape():
    out = f2.build_sequence(clip(100, missing=(5, 6, 50)), 10, 90)
    assert out.values.shape == (32, 144) and out.values.dtype == np.float32
    assert np.isfinite(out.values).all()
    assert set(out.extra) >= set(sc.EXTRA)


def test_arm_selection():
    out = f2.build_sequence(clip(60), 0, 59)
    for arm in sc.ARMS:
        assert out.arm(arm).shape == (32, len(sc.arm_columns(arm)))
    assert "velocity_x" not in [sc.NAMES[i] for i in sc.arm_columns("v2f_finger")]


def test_dyn_v1_is_untouched_by_importing_v2():
    assert v1.NAMES == sc.V1_NAMES
    assert len(v1.NAMES) == 104


def test_rotation_leaves_articulation_derivatives_near_zero():
    turning = f2.build_sequence(clip(60, motion=lambda i: (0.4, 0.5), turn=lambda i: 0.03 * i, fixed=True, size=(500, 500)), 0, 59)
    angles = [sc.NAMES.index(f"d_{n}") for n in sc.POSTURE_GEOMETRY if not n.startswith("dist_")]
    assert np.abs(turning.values[1:, angles]).max() < 1e-2
    assert np.abs(turning.values[1:, sc.NAMES.index("orient_rate")]).mean() > 0.5
