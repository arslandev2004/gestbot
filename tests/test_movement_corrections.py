"""Task 05 corrections: movement metrics, NaN handling, separation, and output safety."""

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features as dyn
from gesturecontrol.movement import pipeline as pl
from gesturecontrol.movement import signals as sg
from gesturecontrol.movement.detector import MovementConfig, MovementDetector, State
from test_movement import CONFIG, MOVEMENT, SPLIT, line, feed, save_video, video

ROOT = Path(__file__).resolve().parents[1]
S, C = State.STATIONARY, State.CANDIDATE


# ---------------------------------------------------------------- NaN and bad input

def test_non_finite_measurements_are_treated_as_a_missing_hand_and_never_poison_the_detector():
    d = MovementDetector()
    states = []
    points = line(60, 3.0)
    for i, p in enumerate(points):
        t = i * 33.0
        if i == 20:
            reading = d.update(t, (float("nan"), 200.0), 50.0)
        elif i == 21:
            reading = d.update(t, p, float("nan"))
        elif i == 22:
            reading = d.update(t, (float("inf"), 200.0), 50.0)
        elif i == 23:
            reading = d.update(float("nan"), p, 50.0)
        else:
            reading = d.update(t, p, 50.0)
        assert math.isfinite(reading.speed)
        states.append(reading.state)
    assert states[-1] is State.CANDIDATE  # still tracking the movement after the bad frames
    assert math.isfinite(d._unit)


def test_a_non_finite_first_frame_does_not_start_a_track():
    d = MovementDetector()
    assert d.update(0.0, (float("nan"), 1.0), 50.0).state is State.NO_GESTURE
    assert d.update(33.0, (100.0, 100.0), float("inf")).state is State.NO_GESTURE
    assert d.update(66.0, (100.0, 100.0), 50.0).state is State.STATIONARY


def test_the_speed_never_becomes_nan_in_a_whole_video_with_bad_frames():
    track = sg.track_of(video())
    track.wrist[10] = np.nan  # a hand whose wrist could not be measured
    states, speeds = sg.run(track, MovementConfig())
    assert np.isfinite(speeds).all() and len(states) == len(speeds)


# ---------------------------------------------------------------- four kinds of observation

def manual_track(count=20, missing=(), step=33.3):
    palm = np.full(count, 50.0)
    palm[list(missing)] = np.nan
    wrist = np.column_stack([np.arange(count) * 5.0, np.full(count, 100.0)])
    wrist[list(missing)] = np.nan
    return sg.Track(np.arange(count) * step, wrist, palm)


def test_a_frame_without_a_hand_is_never_stationary_or_moving_even_when_the_detector_holds_a_state():
    track = manual_track(missing=(9, 10))
    states = [S] * 5 + [C] * 6 + [S] * 9  # the detector holds CANDIDATE through the 2-frame gap
    obs = sg.observations(track, states)
    assert obs[9] == obs[10] == sg.NO_HAND
    assert obs[7] == sg.MOVING and obs[2] == sg.STATIONARY


def test_evaluate_video_numbers_by_hand():
    track = manual_track()
    states = [S] * 5 + [C] * 6 + [S] * 9                  # candidate on frames 5..10
    speeds = np.linspace(0, 1, 20)
    r = sg.evaluate_video(track, states, speeds, first=8, last=14, margin=2)  # quiet: <6 and >16
    assert r["detected"] and not r["onset_inside"] and r["carry_over"] and r["latency_ms"] is None
    assert r["coverage"] == pytest.approx(3 / 7)                  # frames 8, 9, 10 of 8..14
    assert (r["inside_moving"], r["inside_stationary"], r["inside_no_hand"]) == (3, 4, 0)
    assert (r["margin_moving"], r["margin_stationary"]) == (2, 2)  # 6,7 and 15,16
    assert r["quiet_candidate"] and r["quiet_candidate_onsets"] == 1  # the run starts at 5, in quiet
    assert r["quiet_frames_with_hand"] == 9 and r["quiet_moving_share"] == pytest.approx(1 / 9)
    assert r["switches"] == 2
    assert r["quiet_seconds"] == pytest.approx(9 * 33.3 / 1000)


def test_a_movement_that_begins_inside_the_window_is_an_onset_with_a_latency():
    track = manual_track()
    states = [S] * 10 + [C] * 4 + [S] * 6                    # candidate on 10..13, window 8..14
    r = sg.evaluate_video(track, states, np.zeros(20), 8, 14, 2)
    assert r["onset_inside"] and not r["carry_over"]
    assert r["latency_ms"] == pytest.approx(2 * 33.3)


def test_frames_without_a_hand_are_not_evidence_of_movement_and_are_separated_in_the_counts():
    track = manual_track(missing=(9, 10))
    states = [S] * 5 + [C] * 6 + [S] * 9
    r = sg.evaluate_video(track, states, np.zeros(20), 8, 14, 2)
    assert r["inside_no_hand"] == 2 and r["inside_with_hand"] == 5
    assert r["coverage"] == pytest.approx(1 / 5)             # only frame 8 is a seen, moving frame
    only_gap = [S] * 9 + [C] * 2 + [S] * 9                   # the candidate exists only on the gap frames
    gap_only = sg.evaluate_video(track, only_gap, np.zeros(20), 8, 14, 2)
    assert not gap_only["detected"] and gap_only["coverage"] == 0


def test_a_short_gap_does_not_split_one_movement_into_two_onsets():
    track = manual_track(missing=(9,))
    states = [S] * 5 + [C] * 8 + [S] * 7
    r = sg.evaluate_video(track, states, np.zeros(20), 4, 16, 1)
    assert r["quiet_candidate_onsets"] == 0 and r["candidate_runs_inside"] >= 1
    assert sg.runs(np.array([1, 1, 0, 1, 1], bool)) == 2     # runs counts separate runs, as defined


def test_the_speed_auc_is_the_probability_that_a_gesture_frame_is_faster():
    assert sg.auc([3, 4], [1, 2]) == 1.0
    assert sg.auc([1, 2], [3, 4]) == 0.0
    assert sg.auc([1, 1], [1, 1]) == 0.5
    assert sg.auc([2, 2, 5], [1, 3]) == pytest.approx((1 + 0.0 + 1 + 0.0 + 1 + 1) / 6)
    assert sg.auc([], [1]) is None


# ---------------------------------------------------------------- aggregation

def item(track, first, last, key=(1, 1, 1)):
    return {"key": key, "track": track, "first": first, "last": last}


def test_videos_without_a_hand_in_the_window_are_left_out_not_counted_as_missed():
    moving = sg.track_of(video())
    blind = sg.Track(moving.t_ms.copy(), np.full((120, 2), np.nan), np.full(120, np.nan))
    summary, rows = pl.measure([item(moving, 40, 79), item(blind, 40, 79, (1, 2, 1))],
                               MovementConfig(), MOVEMENT["evaluation"])
    assert summary["videos"] == 2 and summary["videos_usable_inside"] == 1
    assert summary["videos_without_enough_hand_inside"] == 1
    assert summary["movement_detected_rate"] == 1.0 and summary["missed_rate"] == 0.0
    assert summary["inside_no_hand_share"] == pytest.approx(40 / 80)


def test_the_selection_score_refuses_to_score_when_nothing_is_usable():
    with pytest.raises(pl.AnalysisError):
        pl.selection_score({"movement_detected_rate": None, "quiet_candidate_rate": 0.1})
    assert pl.selection_score({"movement_detected_rate": 0.8, "quiet_candidate_rate": 0.2}) == pytest.approx(0.8)


def test_path_length_does_not_count_the_jump_across_a_missing_stretch():
    palm = np.full(20, 50.0)
    wrist = np.column_stack([np.arange(20) * 10.0, np.full(20, 100.0)])
    palm[8:12] = np.nan
    wrist[8:12] = np.nan
    track = sg.Track(np.arange(20) * 33.3, wrist, palm)
    rows = pl.velocity_analysis({"train": [item(track, 0, 19)]}, MovementConfig(), {"margin_ms": 0})
    # 16 frames seen: consecutive steps of 10 px between frames 0..7 (7) and 12..19 (7) = 140 px
    assert rows[0]["path_palms"] == pytest.approx(140 / 50)
    assert rows[0]["net_displacement_palms"] == pytest.approx(190 / 50)  # first and last seen frame


def test_the_grid_has_no_validation_numbers_and_validation_is_measured_once_for_the_chosen_setting(
        tmp_path, monkeypatch):
    train, valid = SPLIT["train"][0], SPLIT["validation"][0]
    for key in [(1, train, 1), (2, train, 1), (1, valid, 1)]:
        save_video(tmp_path, key, video(), 40, 79)
    small = {**MOVEMENT, "grid": {"speed_on": [0.5, 1.0], "candidate_ms": [150, 250],
                                  "depth_weight": [0.0], "off_ratio": 0.5}}
    tracks = pl.load_tracks(tmp_path, CONFIG)
    calls = []
    real = pl.measure
    monkeypatch.setattr(pl, "measure", lambda items, cfg, ev: (calls.append(items is tracks["validation"]),
                                                                real(items, cfg, ev))[1])
    result = pl.thresholds(tmp_path, CONFIG, small, tracks)
    assert calls.count(True) == 1
    assert not any(k.startswith("validation") for row in result["grid"] for k in row)
    assert any(row["pareto"] for row in result["grid"])
    assert "Hand movement only" in result["scope"]
    assert "validation" in result["metrics"]


# ---------------------------------------------------------------- separation and safety of files

def test_no_gesture_window_lengths_come_from_training_gestures_only(tmp_path):
    train, valid = SPLIT["train"][0], SPLIT["validation"][0]
    save_video(tmp_path, (1, train, 1), video(), 40, 79)       # 1.3 s
    save_video(tmp_path, (2, train, 1), video(), 40, 79)
    save_video(tmp_path, (1, valid, 1), video(), 10, 100)      # 3 s: must not influence the lengths
    durations = pl.gesture_durations(tmp_path, CONFIG, MOVEMENT)
    assert len(durations) == 2 and durations.max() < 1600


def test_outputs_are_refused_inside_the_extraction_files(tmp_path):
    for bad in (tmp_path / "landmarks" / "development" / "x.json", tmp_path / "features" / "a.csv",
                tmp_path / "sealed_test" / "a.json", tmp_path / "videos.csv", tmp_path / "run.json"):
        with pytest.raises(pl.AnalysisError):
            pl.write_json(bad, {})
        with pytest.raises(pl.AnalysisError):
            pl.write_csv(bad, [{"a": 1}])
        assert not bad.exists()


def test_reports_can_be_protected_from_overwriting_and_are_written_whole(tmp_path):
    path = tmp_path / "out" / "r.json"
    pl.write_json(path, {"a": 1}, overwrite=False)
    with pytest.raises(pl.AnalysisError):
        pl.write_json(path, {"a": 2}, overwrite=False)
    assert json.loads(path.read_text()) == {"a": 1}
    pl.write_json(path, {"a": 3})
    assert json.loads(path.read_text()) == {"a": 3}
    pl.write_csv(tmp_path / "out" / "r.csv", [{"x": 1, "y": "é"}])
    assert list(csv.DictReader(open(tmp_path / "out" / "r.csv", encoding="utf-8")))[0]["y"] == "é"
    assert not list((tmp_path / "out").glob("*.partial"))


def hashes(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(folder).rglob("*")) if p.is_file()}


@pytest.fixture()
def extraction(tmp_path):
    root = tmp_path / "all"
    train, valid = SPLIT["train"][0], SPLIT["validation"][0]
    for key in [(1, train, 1), (2, train, 1), (1, valid, 1)]:
        save_video(root, key, video(), 40, 79)
    return root


def test_verify_build_and_thresholds_never_change_the_extraction_files(extraction, tmp_path):
    before = hashes(extraction)
    pl.verify(extraction, CONFIG, deep=True)
    pl.build(extraction, CONFIG, MOVEMENT, tmp_path / "datasets", allow_partial=True)
    tracks = pl.load_tracks(extraction, CONFIG)
    small = {**MOVEMENT, "grid": {"speed_on": [1.0], "candidate_ms": [250], "depth_weight": [0.0],
                                  "off_ratio": 0.5}}
    pl.thresholds(extraction, CONFIG, small, tracks)
    assert hashes(extraction) == before


def test_build_is_staged_and_never_leaves_a_half_finished_folder(extraction, tmp_path):
    output = tmp_path / "datasets"
    with pytest.raises(pl.AnalysisError):
        pl.build(extraction, CONFIG, MOVEMENT, output)  # most outputs are missing: refused
    assert not output.exists() and not (tmp_path / "datasets.building").exists()
    (tmp_path / "datasets.building").mkdir()
    with pytest.raises(pl.AnalysisError):
        pl.build(extraction, CONFIG, MOVEMENT, output, allow_partial=True)
    assert (tmp_path / "datasets.building").exists()  # a left-over folder is reported, not deleted
    (tmp_path / "datasets.building").rmdir()
    pl.build(extraction, CONFIG, MOVEMENT, output, allow_partial=True)
    assert (output / "train.npz").exists() and not (tmp_path / "datasets.building").exists()


def test_the_audit_hook_blocks_sealed_files_while_the_analysis_runs(extraction, tmp_path):
    """The real audit hook is installed in a fresh process; nothing may open a sealed file."""
    test_person = SPLIT["test"][0]
    sealed = pl.landmark_path(extraction, (1, test_person, 1), CONFIG)
    sealed.parent.mkdir(parents=True, exist_ok=True)
    sealed.write_bytes(b"secret")
    pl.feature_path(sealed).parent.mkdir(parents=True, exist_ok=True)
    pl.feature_path(sealed).write_bytes(b"secret")
    code = f"""
import sys
from pathlib import Path
from gesturecontrol.dataset import splits
splits.block_sealed_test()
from gesturecontrol.movement import pipeline as pl
from gesturecontrol.dynamic import dataset as ds
config, movement = ds.load_config(), pl.load_config()
root = Path(sys.argv[1])
report = pl.verify(root, config, deep=True)
assert report['per_subset']['test'] == 1, report['per_subset']
pl.build(root, config, movement, Path(sys.argv[2]), allow_partial=True)
pl.thresholds(root, config, {{**movement, 'grid': {{'speed_on': [1.0], 'candidate_ms': [250],
              'depth_weight': [0.0], 'off_ratio': 0.5}}}})
try:
    open(sys.argv[3], 'rb')
except Exception as error:
    print('BLOCKED', type(error).__name__)
else:
    sys.exit('the sealed file could be opened')
"""
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    done = subprocess.run([sys.executable, "-c", code, str(extraction), str(tmp_path / "ds"), str(sealed)],
                          capture_output=True, text=True, env=env, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "BLOCKED" in done.stdout


def full_layout(root, with_run=True, ledger_missing=0, tmp_leftover=False):
    """All 1,701 empty output files and a ledger, to test the completeness decision."""
    split = {p: s for s, people in SPLIT.items() for p in people}
    rows, made = [], set()
    for c, p, t in pl.all_keys(CONFIG):
        target = pl.landmark_path(root, (c, p, t), CONFIG)
        for path in (target, pl.feature_path(target)):
            if path.parent not in made:
                path.parent.mkdir(parents=True, exist_ok=True)
                made.add(path.parent)
            path.write_bytes(b"")
        rows.append({"key": f"c{c:02d}_u{p:02d}_t{t}", "subset": split[p], "frames": 120,
                     "expected_frames": 120, "frames_with_hand": 80, "frames_two_hands": 0,
                     "detector_errors": 0, "segment_detected_share": 1.0, "total_s": 7.0})
    rows = rows[ledger_missing:]
    with open(root / "videos.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    if with_run:
        (root / "run.json").write_text("{}")
    if tmp_leftover:
        (root / "tmp").mkdir()
        (root / "tmp" / "c01_u01_t1.avi").write_bytes(b"")


def test_complete_means_every_output_a_ledger_row_the_finished_marker_and_no_leftovers(tmp_path):
    ok = tmp_path / "ok"
    full_layout(ok)
    report = pl.verify(ok, CONFIG)
    assert report["complete"] and report["present"] == 1701 and report["problems"] == []
    assert report["per_subset"] == {"train": 1053, "validation": 324, "test": 324}
    assert all(r["train"] == 39 and r["validation"] == 12 and r["test"] == 12 for r in report["distribution"])
    for name, kwargs, fragment in (("no_run", {"with_run": False}, "run.json"),
                                   ("short_ledger", {"ledger_missing": 3}, "have no ledger row"),
                                   ("leftover", {"tmp_leftover": True}, "left in tmp")):
        folder = tmp_path / name
        full_layout(folder, **kwargs)
        bad = pl.verify(folder, CONFIG)
        assert not bad["complete"] and any(fragment in p for p in bad["problems"]), (name, bad["problems"])


def test_deep_check_recomputes_stored_features(extraction):
    assert pl.verify(extraction, CONFIG, deep=True)["deep"]["problem_count"] == 0
    key = (1, SPLIT["train"][0], 1)
    path = pl.feature_path(pl.landmark_path(extraction, key, CONFIG))
    data = {k: v for k, v in np.load(path).items()}
    data["sequence"] = data["sequence"] + 1.0
    np.savez(path, **data)
    problems = pl.verify(extraction, CONFIG, deep=True)["problems"]
    assert any("differ from a recomputation" in p for p in problems)


def test_the_ledger_statistics_and_distribution_never_report_test_participants(tmp_path):
    full_layout(tmp_path)
    detection = pl.ledger_rows(tmp_path, CONFIG)["detection"]
    assert set(detection) == {"all_development", "train", "validation"}
    assert detection["all_development"]["videos"] == 1053 + 324
    assert "segment_detected_share" not in json.dumps(pl.verify(tmp_path, CONFIG)["distribution"])
