import json

import numpy as np
import pytest

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features as dyn
from gesturecontrol.dynamic.extraction import pack
from gesturecontrol.movement import pipeline as pl
from gesturecontrol.movement import signals as sg
from gesturecontrol.movement.detector import (COMMANDS, MovementConfig, MovementDetector, State,
                                              instant_stop_labels, static_allowed)
from gesturecontrol.vision.hand_landmarker import DetectedHand

CONFIG = ds.load_config()
MOVEMENT = pl.load_config()
SPLIT = ds.split_participants(CONFIG)


# ---------------------------------------------------------------- detector

def feed(detector, points, step_ms=33.0, palm=50.0, start=0.0):
    """points: wrist (x, y) in pixels, or None. Returns the state after every frame."""
    return [detector.update(start + i * step_ms, p, None if p is None else palm).state
            for i, p in enumerate(points)]


def line(n, speed_palms, step_ms=33.0, palm=50.0, x0=100.0):
    return [(x0 + speed_palms * palm * i * step_ms / 1000, 200.0) for i in range(n)]


def test_a_still_hand_with_jitter_stays_stationary():
    rng = np.random.default_rng(1)
    points = [(100 + rng.normal(0, 0.4), 200 + rng.normal(0, 0.4)) for _ in range(60)]
    assert set(feed(MovementDetector(), points)) == {State.STATIONARY}


def test_steady_movement_becomes_moving_then_a_candidate_then_settles():
    d = MovementDetector()
    states = feed(d, line(40, 3.0) + [line(40, 3.0)[-1]] * 20)
    assert State.MOVING in states
    first_moving, first_candidate = states.index(State.MOVING), states.index(State.CANDIDATE)
    assert first_moving < first_candidate
    assert (first_candidate - first_moving) * 33 <= MovementConfig().candidate_ms + 70
    assert states[-1] is State.STATIONARY


def test_a_brief_twitch_does_not_become_a_candidate():
    points = [(100.0, 200.0)] * 10 + [(130.0, 200.0), (160.0, 200.0)] + [(160.0, 200.0)] * 30
    assert State.CANDIDATE not in feed(MovementDetector(), points)


def test_hysteresis_stops_flicker_between_the_two_speeds():
    config = MovementConfig(speed_on=1.0, speed_off=0.5)
    d = MovementDetector(config)
    feed(d, line(30, 2.0))
    assert d.state is State.CANDIDATE
    states = feed(d, line(30, 0.8, x0=400.0), start=1000.0)  # between off and on
    assert set(states) == {State.CANDIDATE}


def test_speed_is_in_palm_sizes_so_distance_and_pixel_scale_do_not_matter():
    near = feed(MovementDetector(), line(40, 2.0, palm=100.0))
    far = feed(MovementDetector(), line(40, 2.0, palm=25.0))
    assert near == far


def test_frame_rate_does_not_change_the_outcome():
    slow = feed(MovementDetector(), line(30, 3.0, step_ms=66.0), step_ms=66.0)
    fast = feed(MovementDetector(), line(60, 3.0, step_ms=33.0), step_ms=33.0)
    assert State.CANDIDATE in slow and State.CANDIDATE in fast


def test_short_gap_keeps_the_state_and_a_long_gap_ends_the_track():
    d = MovementDetector()
    feed(d, line(30, 3.0))
    assert d.state is State.CANDIDATE
    assert d.update(1000.0).state is State.CANDIDATE  # 1000 - last seen: still the gap check
    d = MovementDetector()
    feed(d, line(30, 3.0))
    last = 29 * 33.0
    assert d.update(last + 66).state is State.CANDIDATE
    assert d.update(last + 500).state is State.NO_GESTURE
    assert d.update(last + 540, (100.0, 200.0), 50.0).state is State.STATIONARY


def test_no_hand_at_the_start_is_no_gesture():
    assert set(feed(MovementDetector(), [None] * 5)) == {State.NO_GESTURE}


def test_repeated_timestamp_is_ignored():
    d = MovementDetector()
    d.update(0.0, (100.0, 200.0), 50.0)
    d.update(33.0, (110.0, 200.0), 50.0)
    before = d.update(33.0, (900.0, 900.0), 50.0)
    assert before.speed < 10


def test_config_is_validated():
    with pytest.raises(ValueError):
        MovementConfig(speed_on=0.5, speed_off=1.0)
    with pytest.raises(ValueError):
        MovementConfig(candidate_ms=0)


def test_stop_is_never_held_back_while_other_labels_wait():
    instant = instant_stop_labels()
    assert "stop" in instant
    for state in State:
        assert static_allowed(state, "stop", instant)
    assert static_allowed(State.STATIONARY, "thumbs_up", instant)
    assert static_allowed(State.NO_GESTURE, "thumbs_up", instant)
    assert not static_allowed(State.MOVING, "thumbs_up", instant)
    assert not static_allowed(State.CANDIDATE, "like", instant)


def test_the_instant_stop_labels_come_from_the_command_configuration(tmp_path):
    assert "stop" in json.loads(COMMANDS.read_text(encoding="utf-8"))["instant_stop"]
    broken = tmp_path / "c.json"
    broken.write_text(json.dumps({"instant_stop": ["fist"]}), encoding="utf-8")
    with pytest.raises(ValueError):
        instant_stop_labels(broken)


# ---------------------------------------------------------------- signals

def hand(x, y=0.5, scale=0.1):
    rng = np.random.default_rng(3)
    offsets = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * scale
    offsets[0] = 0
    return DetectedHand("Right", 0.9, offsets + np.array([x, y, 0], np.float32), None)


def video(frames=120, still_until=40, moving_until=80, fps=30.0, absent=()):
    """A hand that rests, moves across the picture, then rests again."""
    rows, x = [], 0.2
    for i in range(frames):
        if still_until <= i < moving_until:
            x += 0.008
        rows.append((i * 1000 / fps, False, [] if i in absent else [hand(x)]))
    return {**pack(rows), "width": np.int32(640), "height": np.int32(360)}


def test_track_follows_the_wrist_in_pixels():
    track = sg.track_of(video())
    assert track.found.all()
    assert track.wrist[0, 0] == pytest.approx(0.2 * 640, abs=1)
    assert track.wrist[-1, 0] > track.wrist[0, 0]


def test_missing_hands_are_nan_in_the_track():
    track = sg.track_of(video(absent=(5, 6)))
    assert not track.found[5] and not track.found[6] and track.found[7]


def test_runs_and_regions():
    assert sg.runs(np.array([0, 1, 1, 0, 1, 0, 1], bool)) == 3
    assert sg.runs(np.array([], bool)) == 0
    inside, quiet = sg.regions(10, 4, 5, 1)
    assert inside.sum() == 2 and not (inside & quiet).any()
    assert list(np.flatnonzero(quiet)) == [0, 1, 2, 7, 8, 9]


def test_the_detector_finds_the_annotated_movement_and_stays_quiet_outside():
    track = sg.track_of(video())
    config = MovementConfig(speed_on=1.0, speed_off=0.5)
    states, speeds = sg.run(track, config)
    result = sg.evaluate_video(track, states, speeds, 40, 79, 9)
    assert result["detected"] and result["onset_inside"] and result["latency_ms"] < 500
    assert not result["quiet_candidate"] and result["candidate_runs_inside"] == 1
    assert result["speed_inside"]["p50"] > result["speed_quiet"]["p50"]


def test_a_gesture_without_movement_is_a_miss():
    track = sg.track_of(video(still_until=999, moving_until=999))
    states, speeds = sg.run(track, MovementConfig())
    result = sg.evaluate_video(track, states, speeds, 40, 79, 9)
    assert not result["detected"] and not result["onset_inside"] and result["coverage"] == 0


# ---------------------------------------------------------------- pipeline

def save_video(root, key, arrays, first, last):
    target = pl.landmark_path(root, key, CONFIG)
    sequence, extra = dyn.segment_features(arrays, first, last)
    ident = {"gesture": np.int32(key[0]), "participant": np.int32(key[1]), "take": np.int32(key[2]),
             "segment": np.array([first, last], np.int32)}
    target.parent.mkdir(parents=True, exist_ok=True)
    pl.feature_path(target).parent.mkdir(parents=True, exist_ok=True)
    np.savez(pl.feature_path(target), sequence=sequence, **ident,
             **{k: np.float32(v) for k, v in extra.items()})
    np.savez(target, **arrays, expected_frames=np.int32(len(arrays["timestamp_ms"])), **ident)


@pytest.fixture()
def root(tmp_path):
    train, valid = SPLIT["train"][0], SPLIT["validation"][0]
    for key in [(1, train, 1), (2, train, 1), (1, valid, 1)]:
        save_video(tmp_path, key, video(), 40, 79)
    return tmp_path


def test_sample_windows_stay_outside_the_gesture_and_its_margin():
    t = np.arange(120) * 33.3
    found = np.ones(120, bool)
    durations = np.array([800.0, 1000.0])
    setting = {**MOVEMENT["no_gesture"], "margin_ms": 300}
    for seed in range(20):
        windows = pl.sample_windows(t, found, 40, 79, durations, np.random.default_rng(seed), setting)
        assert 1 <= len(windows) <= 2
        for a, b in windows:
            assert b < 40 - 9 or a > 79 + 9
            assert 0 <= a <= b < 120


def test_sample_windows_need_the_hand_and_are_repeatable():
    t = np.arange(120) * 33.3
    setting = MOVEMENT["no_gesture"]
    none = pl.sample_windows(t, np.zeros(120, bool), 40, 79, np.array([800.0]),
                             np.random.default_rng(1), setting)
    assert none == []
    a = pl.sample_windows(t, np.ones(120, bool), 40, 79, np.array([800.0]), np.random.default_rng(5), setting)
    b = pl.sample_windows(t, np.ones(120, bool), 40, 79, np.array([800.0]), np.random.default_rng(5), setting)
    assert a == b


def test_verify_reports_missing_outputs_and_the_split_counts(root):
    report = pl.verify(root, CONFIG, deep=True)
    assert report["expected"] == 27 * 21 * 3 == 1701
    assert report["present"] == 3 and not report["complete"]
    assert report["missing_files"] == (1701 - 3) * 2
    assert report["per_subset"] == {"train": 2, "validation": 1, "test": 0}
    assert report["deep"]["problem_count"] == 0
    row = report["distribution"][0]
    assert row["train_expected"] == 39 and row["validation_expected"] == 12 and row["test_expected"] == 12


def test_verify_catches_wrong_ids_and_never_opens_sealed_test_files(root, monkeypatch):
    test_person = SPLIT["test"][0]
    sealed = pl.landmark_path(root, (1, test_person, 1), CONFIG)
    sealed.parent.mkdir(parents=True, exist_ok=True)
    sealed.write_bytes(b"not an npz")
    pl.feature_path(sealed).parent.mkdir(parents=True, exist_ok=True)
    pl.feature_path(sealed).write_bytes(b"not an npz")
    opened = []
    real = np.load
    monkeypatch.setattr(np, "load", lambda path, *a, **k: (opened.append(str(path)), real(path, *a, **k))[1])
    report = pl.verify(root, CONFIG, deep=True)
    assert report["per_subset"]["test"] == 1  # counted by name
    assert not any("sealed_test" in p for p in opened)
    wrong = pl.landmark_path(root, (1, SPLIT["train"][0], 1), CONFIG)
    data = {k: v for k, v in np.load(wrong).items()}
    data["participant"] = np.int32(99)
    np.savez(wrong, **data)
    assert any("ids inside the landmark file" in p for p in pl.verify(root, CONFIG, deep=True)["problems"])


def test_reading_a_sealed_test_file_is_refused(root):
    sealed = pl.landmark_path(root, (1, SPLIT["test"][0], 1), CONFIG)
    with pytest.raises(pl.AnalysisError):
        pl.read_development(sealed)


def test_build_writes_gestures_and_no_gesture_windows_and_refuses_to_overwrite(root, tmp_path_factory):
    output = tmp_path_factory.mktemp("datasets") / "out"
    meta = pl.build(root, CONFIG, MOVEMENT, output, allow_partial=True)
    train = np.load(output / "train.npz")
    assert train["X"].shape[1:] == (dyn.STEPS, len(dyn.NAMES))
    assert np.isfinite(train["X"]).all()
    assert set(np.unique(train["y"])) == {0, 1, 2}
    assert meta["summary"]["train"]["gestures"] == 2 and meta["summary"]["train"]["no_gesture"] >= 2
    assert set(train["participant"].tolist()) == {SPLIT["train"][0]}
    assert set(np.load(output / "validation.npz")["participant"].tolist()) == {SPLIT["validation"][0]}
    manifest = np.genfromtxt(output / "train_manifest.csv", delimiter=",", names=True, dtype=None, encoding="utf-8")
    for row in manifest[manifest["kind"] == "no_gesture"]:
        assert row["last"] < 40 - 9 or row["first"] > 79 + 9
    with pytest.raises(pl.AnalysisError):
        pl.build(root, CONFIG, MOVEMENT, output, allow_partial=True)
    assert json.loads((output / "dataset.json").read_text())["sealed_test"] == "not included"


def test_build_requires_every_output_unless_partial_is_allowed(root, tmp_path_factory):
    with pytest.raises(pl.AnalysisError):
        pl.build(root, CONFIG, MOVEMENT, tmp_path_factory.mktemp("d") / "out")


def test_thresholds_are_chosen_on_train_and_validation_is_only_reported(root):
    small = {**MOVEMENT, "grid": {"speed_on": [0.5, 1.0, 50.0], "candidate_ms": [150, 250],
                                  "depth_weight": [0.0], "off_ratio": 0.5}}
    tracks = pl.load_tracks(root, CONFIG)
    result = pl.thresholds(root, CONFIG, small, tracks)
    assert result["chosen"]["speed_on"] in (0.5, 1.0)  # 50 palms per second would miss the gesture
    assert result["metrics"]["train"]["movement_detected_rate"] == 1.0
    assert "validation" in result["metrics"]
    # changing only validation data must not change the choice
    tracks["validation"] = []
    assert pl.thresholds(root, CONFIG, small, tracks)["chosen"] == result["chosen"]


def test_velocity_analysis_has_one_row_per_class_and_subset(root):
    rows = pl.velocity_analysis(pl.load_tracks(root, CONFIG), MovementConfig(), {"margin_ms": 300})
    assert {(r["subset"], r["class"]) for r in rows} == {("train", 1), ("train", 2), ("validation", 1)}
    assert all(r["speed_p50"] > 0 and r["path_palms"] > 0 for r in rows)


def test_ledger_statistics_leave_out_test_participants(tmp_path):
    header = ("key,gesture,participant,take,subset,frames,expected_frames,frames_with_hand,frames_two_hands,"
              "detector_errors,segment_first,segment_last,segment_detected_share,total_s\n")
    rows = ["a,1,1,1,train,120,120,60,0,0,1,2,1.0,7\n", "b,1,2,1,test,120,120,10,0,0,1,2,0.1,7\n"]
    (tmp_path / "videos.csv").write_text(header + "".join(rows), encoding="utf-8")
    result = pl.ledger_rows(tmp_path, CONFIG)
    assert result["rows"] == 2
    assert result["detection"]["all_development"]["videos"] == 1
    assert "test" not in result["detection"]
