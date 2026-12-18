"""Runtime diagnostics: timing, drops, hand detection, recognition status, threads."""

import json
import math
import statistics
import threading

import pytest

from gesturecontrol.diagnostics import Diagnostics, RecognitionMode, percentile


class Clock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


def feed(d, n, start=100.0, step=1 / 30, latency=0.02, first=1, hands=1):
    for i in range(n):
        captured = start + i * step
        assert d.record_frame(first + i, captured, captured + latency, hands=hands)


# --- empty sessions ---------------------------------------------------------------------

def test_an_empty_session_reports_unknown_not_zero():
    s = Diagnostics(clock=Clock()).snapshot()
    assert s.frames_processed == 0
    for name in ("camera_fps", "processing_fps", "latency_mean_ms", "latency_median_ms",
                 "latency_p95_ms", "dropped_percent", "hand_detection_percent",
                 "session_seconds", "last_gesture", "confidence", "movement_state",
                 "robot_connected", "robot_state", "frames_dropped"):
        assert getattr(s, name) is None, name
    assert s.recognition_mode == "unavailable"


def test_a_started_session_with_no_frames_has_a_duration_only():
    clock = Clock(10.0)
    d = Diagnostics(clock=clock)
    d.start()
    clock.now = 14.5
    s = d.snapshot()
    assert s.session_seconds == 4.5 and s.camera_fps is None and s.latency_p95_ms is None


def test_stop_freezes_the_duration_and_start_discards_the_old_session():
    clock = Clock(0.0)
    d = Diagnostics(clock=clock)
    d.start()
    clock.now = 5.0
    d.stop()
    clock.now = 50.0
    assert d.snapshot().session_seconds == 5.0
    d.record_gesture("fist", 0.9)
    d.start()
    assert d.snapshot().last_gesture is None


def test_the_snapshot_is_json_safe():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 5)
    d.record_gesture("palm", 0.8)
    text = json.dumps(d.snapshot().as_dict(), allow_nan=False)
    assert "palm" in text


# --- timestamp ordering -----------------------------------------------------------------

def test_out_of_order_records_are_rejected_and_change_nothing():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 3)
    before = d.snapshot()
    assert not d.record_frame(2, 101.0, 101.1)          # number goes back
    assert not d.record_frame(3, 101.0, 101.1)          # duplicate number
    assert not d.record_frame(9, 50.0, 50.1)            # capture time goes back
    assert not d.record_frame(9, 105.0, 104.0)          # finished before captured
    assert not d.record_frame(9, float("nan"), 105.0)
    assert not d.record_frame(9, 105.0, float("inf"))
    assert not d.record_frame(1.5, 105.0, 105.1)
    after = d.snapshot()
    assert after.frames_rejected == 7
    assert after.rejected_by_reason == {
        "frame_number_not_increasing": 2, "capture_time_went_backwards": 1,
        "finished_before_captured": 1, "non_finite_time": 2, "bad_frame_number": 1}
    for name in ("frames_processed", "frames_dropped", "latency_mean_ms", "camera_fps",
                 "latency_samples"):
        assert getattr(after, name) == getattr(before, name)


def test_equal_capture_times_are_accepted():
    d = Diagnostics(clock=Clock(0.0))
    assert d.record_frame(1, 5.0, 5.01)
    assert d.record_frame(2, 5.0, 5.02)
    assert d.snapshot().camera_fps is None  # zero time span: unknown, not infinite


# --- missing frames ---------------------------------------------------------------------

def test_gaps_in_frame_numbers_are_dropped_frames():
    d = Diagnostics(clock=Clock(200.0))
    for number in (1, 2, 5, 6, 10):  # 2 + 3 missing
        d.record_frame(number, 100 + number / 30, 100 + number / 30 + 0.01)
    s = d.snapshot()
    assert s.frames_processed == 5 and s.frames_dropped == 5
    assert s.dropped_percent == 50.0


def test_no_gaps_means_zero_percent_not_unknown():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 10)
    s = d.snapshot()
    assert s.frames_dropped == 0 and s.dropped_percent == 0.0


def test_the_first_frame_number_is_not_counted_as_a_drop():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 3, first=500)
    assert d.snapshot().frames_dropped == 0


def test_frames_without_numbers_leave_drops_unknown():
    d = Diagnostics(clock=Clock(200.0))
    for i in range(5):
        d.record_frame(None, 100 + i * 0.03, 100.04 + i * 0.03)
    s = d.snapshot()
    assert s.frames_dropped is None and s.dropped_percent is None
    assert s.frames_processed == 5 and s.camera_fps is None and s.processing_fps is not None


# --- FPS --------------------------------------------------------------------------------

def test_fps_uses_intervals_not_frames():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 31, step=1 / 30)
    s = d.snapshot()
    assert s.processing_fps == pytest.approx(30.0, abs=0.01)
    assert s.camera_fps == pytest.approx(30.0, abs=0.01)


def test_camera_fps_counts_dropped_frames_but_processing_fps_does_not():
    d = Diagnostics(clock=Clock(200.0))
    for i in range(11):  # every second camera frame reaches the pipeline
        d.record_frame(1 + 2 * i, 100 + 2 * i / 30, 100.01 + 2 * i / 30)
    s = d.snapshot()
    assert s.camera_fps == pytest.approx(30.0, abs=0.01)
    assert s.processing_fps == pytest.approx(15.0, abs=0.01)


def test_one_frame_is_not_enough_for_fps():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 1)
    s = d.snapshot()
    assert s.camera_fps is None and s.processing_fps is None


def test_fps_follows_the_recent_window_only():
    d = Diagnostics(window=10, clock=Clock(500.0))
    feed(d, 20, step=1 / 10)
    feed(d, 20, start=110.0, step=1 / 50, first=21)
    assert d.snapshot().camera_fps == pytest.approx(50.0, abs=0.1)


def test_window_must_allow_an_interval():
    with pytest.raises(ValueError):
        Diagnostics(window=1)


# --- latency ----------------------------------------------------------------------------

def test_latency_statistics():
    d = Diagnostics(clock=Clock(200.0))
    for i, ms in enumerate(range(10, 110, 10)):  # 10..100 ms
        d.record_frame(i + 1, 100 + i, 100 + i + ms / 1000)
    s = d.snapshot()
    assert s.latency_mean_ms == 55.0
    assert s.latency_median_ms == 55.0
    assert s.latency_p95_ms == pytest.approx(95.5)
    assert s.latency_max_ms == 100.0 and s.latency_samples == 10


def test_percentile_matches_a_reference_implementation():
    data = [3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0, 5.0, 3.0, 5.0]
    assert percentile(data, 50) == statistics.median(data)
    assert percentile(data, 95) == pytest.approx(statistics.quantiles(data, n=100, method="inclusive")[94])
    assert percentile(data, 0) == 1.0 and percentile(data, 100) == 9.0
    assert percentile([7.0], 95) == 7.0
    assert percentile([], 95) is None


def test_old_latencies_fall_out_of_a_bounded_buffer():
    d = Diagnostics(latency_samples=5, clock=Clock(200.0))
    for i in range(10):
        d.record_frame(i + 1, 100 + i, 100 + i + (1.0 if i < 5 else 0.01))
    s = d.snapshot()
    assert s.latency_samples == 5 and s.latency_max_ms == 10.0


def test_a_failed_frame_still_counts_its_latency_but_not_hand_detection():
    d = Diagnostics(clock=Clock(200.0))
    d.record_frame(1, 100.0, 100.05, hands=1)
    d.record_frame(2, 100.1, 100.2, failed=True)
    s = d.snapshot()
    assert s.frames_failed == 1 and s.latency_samples == 2
    assert s.hand_frames_measured == 1 and s.hand_detection_percent == 100.0


# --- hand detection ---------------------------------------------------------------------

def test_hand_detection_percentage_ignores_unknown_frames():
    d = Diagnostics(clock=Clock(200.0))
    for i, hands in enumerate([1, 0, 2, 0, None, None]):
        d.record_frame(i + 1, 100 + i * 0.03, 100.01 + i * 0.03, hands=hands)
    s = d.snapshot()
    assert s.hand_frames_measured == 4 and s.hand_detection_percent == 50.0


def test_no_hand_information_gives_unknown_not_zero_percent():
    d = Diagnostics(clock=Clock(200.0))
    feed(d, 3, hands=None)
    assert d.snapshot().hand_detection_percent is None


# --- recognition, movement, robot -------------------------------------------------------

def test_recognition_values_default_to_unknown():
    d = Diagnostics(clock=Clock())
    d.set_movement(None)
    d.record_gesture(None, 0.9)
    d.record_gesture("", 0.9)
    s = d.snapshot()
    assert s.last_gesture is None and s.confidence is None and s.movement_state is None
    assert s.recognition_mode == "unavailable"


def test_a_gesture_without_confidence_has_no_confidence():
    d = Diagnostics(clock=Clock())
    d.record_gesture("fist", 0.9)
    d.record_gesture("palm")
    s = d.snapshot()
    assert s.last_gesture == "palm" and s.confidence is None and s.invalid_confidences == 0


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 1.5, "0.9", True])
def test_an_invalid_confidence_is_dropped_and_counted(bad):
    d = Diagnostics(clock=Clock())
    d.record_gesture("fist", bad)
    s = d.snapshot()
    assert s.last_gesture == "fist" and s.confidence is None and s.invalid_confidences == 1


def test_a_label_missing_later_keeps_the_last_gesture():
    d = Diagnostics(clock=Clock())
    d.record_gesture("fist", 0.75)
    d.record_gesture(None, None)
    s = d.snapshot()
    assert s.last_gesture == "fist" and s.confidence == 0.75


def test_recognition_mode_values():
    d = Diagnostics(clock=Clock())
    d.set_recognition_mode("static")
    assert d.snapshot().recognition_mode == "static"
    d.set_recognition_mode(RecognitionMode.DYNAMIC)
    assert d.snapshot().recognition_mode == "dynamic"
    for unknown in ("nonsense", None, 3):
        d.set_recognition_mode(unknown)
        assert d.snapshot().recognition_mode == "unavailable"


def test_movement_and_robot_state():
    d = Diagnostics(clock=Clock())
    d.set_movement("moving")
    d.set_robot(True, "idle")
    s = d.snapshot()
    assert s.movement_state == "moving" and s.robot_connected is True and s.robot_state == "idle"
    d.set_robot("yes", 5)  # not usable: unknown rather than guessed
    s = d.snapshot()
    assert s.robot_connected is None and s.robot_state is None
    d.set_robot(False)
    assert d.snapshot().robot_connected is False


def test_seconds_since_the_last_frame_uses_the_injected_clock():
    clock = Clock(100.0)
    d = Diagnostics(clock=clock)
    d.record_frame(1, 100.0, 100.01)
    clock.now = 102.5
    assert d.snapshot().seconds_since_last_frame == 2.5


# --- thread safety ----------------------------------------------------------------------

def test_concurrent_writers_and_readers_lose_nothing():
    d = Diagnostics(window=50, latency_samples=100000)
    d.start()
    frames, errors = 4000, []

    def camera():  # strictly increasing numbers and times, as the real grabber produces
        try:
            for n in range(1, frames + 1):
                t = float(n)
                d.record_frame(n, t, t + 0.01, hands=n % 2)
        except Exception as error:  # pragma: no cover
            errors.append(error)

    def others(i):
        try:
            for k in range(frames):
                d.record_gesture(f"g{i}", (k % 100) / 100)
                d.set_movement("moving" if k % 2 else "stationary")
                d.set_recognition_mode("static" if k % 2 else "dynamic")
                d.set_robot(bool(k % 2), "idle")
        except Exception as error:  # pragma: no cover
            errors.append(error)

    def reader():
        try:
            for _ in range(500):
                s = d.snapshot()
                json.dumps(s.as_dict(), allow_nan=False)
                for value in (s.camera_fps, s.latency_p95_ms, s.dropped_percent):
                    assert value is None or math.isfinite(value)
        except Exception as error:  # pragma: no cover
            errors.append(error)

    threads = [threading.Thread(target=camera), threading.Thread(target=reader),
               threading.Thread(target=reader)]
    threads += [threading.Thread(target=others, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not errors
    s = d.snapshot()
    assert s.frames_processed == frames and s.frames_dropped == 0
    assert s.latency_samples == frames and s.hand_frames_measured == frames
    assert s.hand_detection_percent == 50.0


def test_concurrent_writers_with_interleaved_order_never_corrupt_counters():
    d = Diagnostics()
    accepted = []

    def writer(offset):
        for i in range(500):
            n = i * 4 + offset + 1
            accepted.append(d.record_frame(n, float(n), n + 0.01))

    threads = [threading.Thread(target=writer, args=(k,)) for k in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    s = d.snapshot()
    assert s.frames_processed == sum(accepted)
    assert s.frames_processed + s.frames_rejected == 2000
    assert s.frames_dropped >= 0


def test_the_module_stays_independent_of_the_recognition_stack():
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parents[1] / "src/gesturecontrol/diagnostics"
    forbidden = re.compile(
        r"^\s*(?:from|import)\s+(?:gesturecontrol\.(?:models|movement|realtime|dynamic|vision"
        r"|features|dataset)|app\b|backend\b|cv2|mediapipe|numpy)", re.M)
    for path in root.glob("*.py"):
        assert not forbidden.search(path.read_text(encoding="utf-8")), path.name
