import numpy as np
import pytest

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic_v2 import background as bg
from gesturecontrol.dynamic_v2 import scaling
from gesturecontrol.dynamic_v2 import evaluation as ev

CONFIG = ds.load_config()
SETTINGS = {"min_window_ms": 300, "max_window_ms": 4000, "margin_ms": 300, "transition_ms": 500,
            "min_detected_share": 0.8, "max_windows_per_video": 4}


def video(participant=1):
    return ds.Video(f"x/class_05/User{participant}_/User{participant}_1.avi", 5, participant, 1)


def stamps(n=240):
    return np.arange(n) * 1000 / 30


def good():
    return bg.NegativeExample("a", "consented_recording", "bg_p01", "train", "idle_hand", 0, 1000,
                              how_identified="protocol B", limitations="one room", consent_ref="C-001")


def test_candidates_stay_outside_the_annotation_with_a_margin():
    t = stamps()
    found = bg.select_dhg_candidates(video(1), CONFIG, t, np.ones(240, bool), (90, 150), SETTINGS)
    assert found
    for e in found:
        assert e.end_ms <= t[90] - 300 + 1e-6 or e.start_ms >= t[150] + 300 - 1e-6
        assert e.confirmation == "rule_only" and e.limitations and e.how_identified
        assert e.subtype != "stationary"
        assert not bg.validate(e)


def test_nothing_is_called_still_without_motion_evidence():
    found = bg.select_dhg_candidates(video(1), CONFIG, stamps(), np.ones(240, bool), (90, 150), SETTINGS)
    assert {e.subtype for e in found} <= {"pre_gesture_transition", "post_gesture_transition"}


def test_low_activity_needs_motion_evidence():
    t = stamps(400)
    motion = np.ones(400)
    motion[:100] = 0.0
    found = bg.select_dhg_candidates(video(1), CONFIG, t, np.ones(400, bool), (250, 330), SETTINGS, motion)
    assert any(e.subtype == "low_activity_candidate" for e in found)


def test_windows_with_missing_hand_are_skipped():
    found = bg.select_dhg_candidates(video(1), CONFIG, stamps(), np.zeros(240, bool), (90, 150), SETTINGS)
    assert found == []


def test_test_participants_are_refused():
    test_person = ds.split_participants(CONFIG)["test"][0]
    with pytest.raises(bg.BackgroundError):
        bg.select_dhg_candidates(video(test_person), CONFIG, stamps(), np.ones(240, bool), (90, 150), SETTINGS)
    assert bg.validate(bg.NegativeExample("t", "consented_recording", "p", "test", "idle_hand", 0, 5,
                                          how_identified="x", limitations="y", consent_ref="c"))


def test_validation_catches_missing_provenance():
    assert bg.validate(good()) == []
    bad = bg.NegativeExample("b", "consented_recording", "bg_p01", "train", "idle_hand", 0, 1000)
    problems = " ".join(bg.validate(bad))
    assert "how_identified" in problems and "limitations" in problems and "consent_ref" in problems
    assert bg.validate(bg.NegativeExample("c", "dhg_outside_annotation", "1", "train", "idle_hand", 0, 5,
                                          how_identified="r", limitations="l"))      # no video_key
    assert bg.validate(bg.NegativeExample("d", "consented_recording", "jane@x.com", "train", "idle_hand", 0, 5,
                                          how_identified="r", limitations="l", consent_ref="c"))
    assert bg.validate_manifest([good(), good()])                                    # duplicate id


def test_manifest_round_trip_and_no_overwrite(tmp_path):
    path = tmp_path / "negatives.csv"
    bg.write_manifest(path, [good()])
    assert bg.read_manifest(path) == [good()]
    with pytest.raises(FileExistsError):
        bg.write_manifest(path, [good()])


def test_scaler_uses_training_rows_only():
    train = np.random.default_rng(0).normal(0, 1, (500, 3))
    scaler = scaling.RobustClipper(5).fit(train)
    before = scaler.center_.copy()
    out = scaler.transform(np.array([[1000.0, 0, 0]]))
    assert out[0, 0] == 5 and np.allclose(scaler.center_, before)
    masked = np.vstack([train, np.full((100, 3), 1e6)])
    fitted = scaling.RobustClipper().fit(masked, np.r_[np.ones(500, bool), np.zeros(100, bool)])
    assert np.allclose(fitted.center_, before)


def test_leave_one_participant_out_has_no_leakage_and_skips_other_subsets():
    people = np.repeat(np.arange(1, 22), 3)
    folds = list(ev.leave_one_participant_out(people, [1, 2, 3, 4, 6]))
    assert len(folds) == 5
    for train, test, held in folds:
        assert set(people[test]) == {held}
        assert held not in set(people[train])
        assert set(people[train]) <= {1, 2, 3, 4, 6}
    with pytest.raises(ev.LeakageError):
        ev.assert_no_leakage(people, np.array([0, 1]), np.array([2]))


def test_paired_bootstrap_resamples_participants():
    people = np.repeat(np.arange(8), 5)
    a = np.zeros(40)
    b = np.full(40, 0.2)
    r = ev.paired_participant_bootstrap(people, a, b, n=500)
    assert r["mean_difference"] == pytest.approx(0.2) and r["ci_excludes_zero"] and r["participants"] == 8


def test_false_activation_by_subtype_and_participant():
    act_peak = [0.2, 1.5, 0.1, 2.0]
    r = ev.false_activation(act_peak, [1, 1, 2, 2], ["idle_hand", "idle_hand", "everyday_movement", "everyday_movement"],
                            1.0, durations_s=[30, 30, 30, 30])
    assert r["rate"] == 0.5 and r["by_participant"] == {1: 0.5, 2: 0.5}
    assert r["per_minute"] == pytest.approx(1.0)
    assert ev.threshold_sweep(act_peak, [1, 1, 2, 2], ["a"] * 4, [0.1, 1.0, 3.0])[-1]["rate"] == 0
    with pytest.raises(ValueError):
        ev.false_activation([], [], [], 1.0)
    ci = ev.cluster_bootstrap_rate([1, 0, 0, 0], [1, 1, 2, 2], n=200)
    assert ci["ci_low"] <= ci["rate"] <= ci["ci_high"]
