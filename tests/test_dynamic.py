import collections
import io
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pytest

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features, interference
from gesturecontrol.dynamic.extraction import Tracker, pack
from gesturecontrol.vision.hand_landmarker import DetectedHand, HandLandmarkerError

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ds.load_config()


def hand(x=0.5, y=0.5, scale=0.1, side="Right"):
    """A synthetic hand with its wrist at (x, y)."""
    rng = np.random.default_rng(3)
    offsets = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * scale
    offsets[0] = 0
    return DetectedHand(side, 0.9, offsets + np.array([x, y, 0], np.float32), None)


def arrays(frames, fps=30.0, width=640, height=360):
    """frames: a list of hand lists."""
    rows = [(i * 1000 / fps, False, hands) for i, hands in enumerate(frames)]
    return {**pack(rows), "width": np.int32(width), "height": np.int32(height)}


def column(name):
    return features.NAMES.index(name)


def everything():
    return [ds.Video(f"x/class_{c:02d}/User{p}_/User{p}_{t}.avi", c, p, t)
            for c in range(1, 28) for p in range(1, 22) for t in range(1, 4)]


def test_names_from_the_published_archive():
    video = ds.parse_name("hand_gesture_dataset_videos/class_07/User3_/User3_2.avi")
    assert (video.gesture, video.participant, video.take, video.key) == (7, 3, 2, "c07_u03_t2")
    assert ds.parse_name("d/class_01/User10_/User10_1.avi").participant == 10
    with pytest.raises(ds.DatasetError):
        ds.parse_name("class_01/notes.avi")


def test_split_is_by_participant_fixed_and_complete():
    split = ds.split_participants(CONFIG)
    assert split == ds.split_participants(CONFIG)
    assert [len(split[s]) for s in ds.SUBSETS] == [13, 4, 4]
    people = [p for s in ds.SUBSETS for p in split[s]]
    assert sorted(people) == list(range(1, 22))


def test_pilot_covers_every_class_and_never_a_test_participant():
    pilot = ds.pilot_selection(everything(), CONFIG)
    split = ds.split_participants(CONFIG)
    assert collections.Counter(v.gesture for v in pilot) == {c: 2 for c in range(1, 28)}
    assert {v.participant for v in pilot} == set(split["train"] + split["validation"])
    assert len({v.key for v in pilot}) == 54


def test_test_participants_are_written_under_sealed_test():
    for video in everything():
        sealed = "sealed_test" in str(ds.output_path(Path("o"), video, CONFIG))
        assert sealed == (ds.subset_of(video.participant, CONFIG) == "test")


def test_one_video_at_a_time_is_copied_and_removed(tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("class_01/User1_/User1_1.avi", b"abc")
    with zipfile.ZipFile(data) as z:
        video = ds.parse_name(z.namelist()[0])
        with ds.temporary_video(z, video, tmp_path) as path:
            assert path.read_bytes() == b"abc"
        assert not path.exists()
        with pytest.raises(RuntimeError):
            with ds.temporary_video(z, video, tmp_path) as path:
                raise RuntimeError
        assert not path.exists()


class FakeLandmarker:
    def __init__(self, fail_on=()):
        self.stamps, self.fail_on = [], set(fail_on)

    def detect_for_video(self, image, stamp):
        self.stamps.append(stamp)
        if len(self.stamps) in self.fail_on:
            raise HandLandmarkerError("no")
        assert image.shape == (90, 160, 3)
        return [hand()] if image.mean() > 20 else []


def write_video(path, frames=6):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 180))
    assert writer.isOpened()
    for i in range(frames):
        writer.write(np.full((180, 320, 3), 200 if i % 2 else 0, np.uint8))
    writer.release()


def test_frames_keep_order_timestamps_and_failures(tmp_path):
    write_video(tmp_path / "a.avi")
    landmarker = FakeLandmarker(fail_on={2 + 4})  # two reset frames, then the fourth frame
    tracker = Tracker(landmarker, 160, 90, 2)
    out, spent = tracker.process(tmp_path / "a.avi")
    assert spent["frames"] == 6 and int(out["expected_frames"]) == 6
    assert np.allclose(out["timestamp_ms"], np.arange(6) * 1000 / 30, atol=0.01)
    assert out["failed"].tolist() == [False, False, False, True, False, False]
    assert out["present"][:, 0].tolist() == [False, True, False, False, False, True]
    assert (out["source_width"], out["width"]) == (320, 160)
    tracker.process(tmp_path / "a.avi")
    assert all(a < b for a, b in zip(landmarker.stamps, landmarker.stamps[1:]))


def test_an_unreadable_video_is_refused(tmp_path):
    (tmp_path / "b.avi").write_bytes(b"not a video")
    with pytest.raises(HandLandmarkerError):
        Tracker(FakeLandmarker(), 160, 90, 0).process(tmp_path / "b.avi")


def test_movement_direction_survives_and_is_not_mirrored():
    right = arrays([[hand(x=0.2 + 0.02 * i, side="Left")] for i in range(30)])
    left = arrays([[hand(x=0.8 - 0.02 * i, side="Left")] for i in range(30)])
    a, extra = features.segment_features(right, 0, 29)
    b, _ = features.segment_features(left, 0, 29)
    assert a.shape == (32, len(features.NAMES)) and a.dtype == np.float32
    assert a[-1, column("move_x")] > 1 and b[-1, column("move_x")] < -1
    assert a[5, column("velocity_x")] >= 0 and b[1:, column("velocity_x")].min() < 0
    assert np.allclose(a[:, :96], b[:, :96], atol=1e-4)  # same shape, only movement differs
    assert extra["detected_share"] == 1 and extra["duration_s"] == pytest.approx(29 / 30, abs=1e-3)


def test_frame_rate_does_not_change_the_features():
    fast = arrays([[hand(x=0.2 + 0.01 * i)] for i in range(61)], fps=30)
    slow = arrays([[hand(x=0.2 + 0.02 * i)] for i in range(31)], fps=15)
    a, _ = features.segment_features(fast, 0, 60)
    b, _ = features.segment_features(slow, 0, 30)
    assert np.allclose(a[:, column("move_x")], b[:, column("move_x")], atol=0.15)


def test_missing_hands_are_marked_not_invented():
    a, extra = features.segment_features(arrays([[hand()]] * 10 + [[]] * 10), 0, 19)
    detected = a[:, column("detected")]
    assert 0 < extra["detected_share"] < 1 and not a[detected == 0].any()
    empty, extra = features.segment_features(arrays([[]] * 5), 0, 4)
    assert extra["detected_share"] == 0 and not empty.any()


def test_the_followed_hand_does_not_jump_to_another():
    frames = [[hand(x=0.2, scale=0.1)]]
    frames += [[hand(x=0.8, scale=0.2), hand(x=0.22, scale=0.1)]] * 3
    data = arrays(frames)
    assert features.primary_hand(data["present"], data["landmarks"]).tolist() == [0, 1, 1, 1]


class Result:
    def __init__(self, status, label, score):
        self.status, self.label, self.score = status, label, score


def test_interference_counts_inside_and_outside_the_gesture():
    data = arrays([[hand()], [hand()], [hand()], []])
    answers = iter([Result("gesture", "palm", 0.95), Result("gesture", "stop", 0.9),
                    Result("uncertain", "one", 0.6)])
    commands = iter([None, "stop", None, None])
    records = interference.run_video(
        data, (1, 2), lambda hands, w, h: [next(answers)], lambda hands, results: results,
        lambda predictions, now: next(commands))
    out = interference.summarise([{"key": "k", "gesture": 4, "records": records}])
    assert out["during_gesture"]["stop_frames"] == 1 and out["during_gesture"]["uncertain"] == 1
    assert out["outside_gesture"]["accepted_labels"] == {"palm": 1}
    assert out["outside_gesture"]["frames_without_a_hand"] == 1
    assert out["videos"]["with_stop_during_gesture"] == 1
    assert out["per_class"][4]["commands"] == ["stop"]


def test_the_pilot_report_uses_the_real_engine_and_blocks_sealed_data():
    text = (ROOT / "scripts/report_dynamic_pilot.py").read_text(encoding="utf-8")
    assert "splits.block_sealed_test()" in text and "ShadowEngine" in text
    assert "to_prediction" in text and "load_e8_adapter" in text
