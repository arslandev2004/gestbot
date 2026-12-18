import numpy as np
import pytest

from gesturecontrol.dynamic_v2 import activity as act

CFG = act.ActivityConfig()


def shape(seed=3, spread=0.0):
    rng = np.random.default_rng(seed)
    s = rng.uniform(-1, 1, (21, 3))
    s[0] = 0
    s[9] = [0.0, -1.0, 0.0]            # a clear middle knuckle direction
    s[1:, :] *= 1 + spread
    return s


def run(frames, dt=33.3):
    tracker = act.ActivityTracker(CFG)
    return [tracker.update(i * dt, h) for i, h in enumerate(frames)]


def hand(x=300.0, y=200.0, palm=100.0, s=None):
    return {"shape": shape() if s is None else s, "wrist": np.array([x, y]), "palm": palm}


def test_a_still_hand_is_not_active():
    r = run([hand()] * 30)[-1]
    assert r.found and r.on == () and r.activity == pytest.approx(0, abs=1e-9)
    assert not act.static_mask(r, CFG).mask and not act.should_watch(r)


def test_wrist_motion_masks_only_after_it_is_sustained():
    reads = run([hand(x=300 + 4 * i) for i in range(40)])       # 4 px / 33 ms = 1.2 palm/s
    assert reads[3].wrist_on and not act.static_mask(reads[3], CFG).mask
    final = act.static_mask(reads[-1], CFG)
    assert final.mask and final.reason == "wrist_motion_sustained"


def test_finger_only_activity_watches_but_never_masks():
    frames = [hand(s=shape(spread=0.4 * np.sin(i / 2))) for i in range(40)]
    r = run(frames)[-1]
    assert not r.wrist_on and r.other_on
    assert act.should_watch(r)
    decision = act.static_mask(r, CFG)
    assert not decision.mask and "not_enough" in decision.reason


def test_instant_stop_is_never_masked_even_with_strong_activity_or_accepted_dynamic():
    r = run([hand(x=300 + 8 * i) for i in range(40)])[-1]
    assert act.static_mask(r, CFG).mask
    assert not act.static_mask(r, CFG, is_instant_stop=True, dynamic_accepted=True).mask


def test_missing_hand_never_masks_and_resets():
    tracker = act.ActivityTracker(CFG)
    for i in range(20):
        tracker.update(i * 33.3, hand(x=300 + 8 * i))
    gone = tracker.update(20 * 33.3, None)
    assert not gone.found and not act.static_mask(gone, CFG, dynamic_accepted=True).mask
    back = tracker.update(40 * 33.3, hand(x=900))               # long gap: no velocity across it
    assert back.activity is None or not back.wrist_on


def test_accepted_dynamic_prediction_masks_without_motion():
    r = run([hand()] * 10)[-1]
    assert act.static_mask(r, CFG, dynamic_accepted=True).mask


def test_non_increasing_time_and_bad_input_are_ignored():
    tracker = act.ActivityTracker(CFG)
    tracker.update(100, hand())
    again = tracker.update(100, hand(x=999))
    assert again.t_ms == 100
    bad = {"shape": np.full((21, 3), np.nan), "wrist": np.array([1.0, 2.0]), "palm": 50.0}
    assert not tracker.update(200, bad).found
    assert not tracker.update(float("nan"), hand()).found


def test_signals_are_rotation_aware():
    angle = lambda i: 0.1 * i
    def rotated(i):
        s = shape()
        c, sn = np.cos(angle(i)), np.sin(angle(i))
        s[:, :2] = s[:, :2] @ np.array([[c, sn], [-sn, c]])
        return hand(s=s)
    r = run([rotated(i) for i in range(30)])[-1]
    assert "orientation_rate" in r.on and "geometry_rate" not in r.on


def test_config_validation_and_file_loads():
    with pytest.raises(ValueError):
        act.ActivityConfig(wrist_speed_on=0)
    assert act.load_config().wrist_min_ms > 0
