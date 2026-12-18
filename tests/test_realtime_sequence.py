import numpy as np
import pytest

from gesturecontrol.dynamic import features as dyn
from gesturecontrol.realtime.sequence import SequenceBuffer, SequenceConfig
from gesturecontrol.vision.hand_landmarker import DetectedHand

W, H = 640, 360


def hand(x=0.3, y=0.5, scale=0.1, side="Right", seed=3):
    rng = np.random.default_rng(seed)
    offsets = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * scale
    offsets[0] = 0
    return DetectedHand(side, 0.9, offsets + np.array([x, y, 0], np.float32), None)


def push(buffer, t, x=0.3, **kw):
    return buffer.push(t, [hand(x, **kw)], W, H)


def fill(buffer, n, start=0.0, step=33.0, x0=0.3, dx=0.0):
    return [push(buffer, start + i * step, x0 + dx * i) for i in range(n)]


# ---------------------------------------------------------------- rolling

def test_consecutive_frames_form_one_sequence_with_one_id():
    b = SequenceBuffer()
    results = fill(b, 10)
    assert all(r.accepted and r.hand_found for r in results)
    assert results[0].new_sequence and not any(r.new_sequence for r in results[1:])
    assert {r.sequence_id for r in results} == {1}
    snap = b.snapshot()
    assert len(snap) == 10 and snap.start_ms == 0 and snap.end_ms == 297


def test_the_buffer_rolls_by_time_and_by_frame_count():
    by_time = SequenceBuffer(SequenceConfig(max_span_ms=500.0))
    fill(by_time, 60)
    snap = by_time.snapshot()
    assert snap.end_ms - snap.start_ms <= 500 and snap.sequence_id == 1
    by_count = SequenceBuffer(SequenceConfig(max_frames=20))
    fill(by_count, 60)
    assert len(by_count) == 20 and by_count.snapshot().end_ms == 59 * 33.0


def test_rolling_never_starts_a_new_sequence():
    b = SequenceBuffer(SequenceConfig(max_frames=5))
    assert {r.sequence_id for r in fill(b, 40)} == {1}


# ---------------------------------------------------------------- missing hands

def test_a_short_gap_is_kept_as_missing_frames_in_the_same_sequence():
    b = SequenceBuffer()
    fill(b, 5)
    gap = [b.push(165.0 + i * 33, [], W, H) for i in range(2)]
    assert all(r.accepted and not r.hand_found and r.closed is None for r in gap)
    back = push(b, 165.0 + 66.0)
    assert back.sequence_id == 1 and not back.new_sequence
    assert [o.found for o in b.snapshot().observations] == [True] * 5 + [False, False, True]


def test_a_detector_failure_counts_as_a_missing_hand():
    b = SequenceBuffer()
    fill(b, 3)
    assert not b.push(100.0, None, W, H).hand_found
    assert len(b) == 4


def test_a_long_gap_closes_the_sequence_and_drops_the_trailing_gaps():
    b = SequenceBuffer(SequenceConfig(max_gap_ms=150.0))
    fill(b, 5)  # last hand at 132 ms
    for t in (165.0, 198.0):
        assert b.push(t, [], W, H).closed is None
    lost = b.push(300.0, [], W, H)
    assert lost.reason == "hand_lost" and lost.closed is not None
    assert lost.closed.sequence_id == 1 and len(lost.closed) == 5
    assert lost.closed.observations[-1].found
    assert b.sequence_id is None and len(b) == 0


def test_the_next_hand_after_a_long_gap_is_a_new_sequence_never_a_continuation():
    b = SequenceBuffer(SequenceConfig(max_gap_ms=150.0))
    fill(b, 5)
    again = push(b, 1000.0)  # no empty frames in between were seen at all
    assert again.reason == "gap" and again.closed is not None and again.closed.sequence_id == 1
    assert again.new_sequence and again.sequence_id == 2 and len(b) == 1


def test_no_hand_and_nothing_buffered_does_nothing():
    b = SequenceBuffer()
    r = b.push(0.0, [], W, H)
    assert r.accepted and r.reason == "no_hand" and b.snapshot() is None and len(b) == 0


def test_non_finite_landmarks_count_as_missing():
    b = SequenceBuffer()
    fill(b, 3)
    bad = hand()
    bad.landmarks[5, 0] = np.nan
    assert not b.push(100.0, [bad], W, H).hand_found
    assert np.isfinite(b.snapshot().arrays()["landmarks"]).all()


# ---------------------------------------------------------------- timestamps

@pytest.mark.parametrize("t", [100.0, 50.0, float("nan"), float("inf")])
def test_timestamps_that_do_not_rise_are_dropped_and_change_nothing(t):
    b = SequenceBuffer()
    fill(b, 4)  # last t = 99
    before = (len(b), b.snapshot().end_ms)
    if t == 100.0:
        push(b, 100.0)  # accepted, now 100 is the last
        before = (len(b), b.snapshot().end_ms)
    result = push(b, t)
    assert not result.accepted and result.reason == "out_of_order"
    assert (len(b), b.snapshot().end_ms) == before and b.dropped_out_of_order == 1


def test_ordering_survives_a_closed_sequence():
    b = SequenceBuffer()
    fill(b, 3, start=1000.0)
    b.reset()
    assert not push(b, 500.0).accepted  # an earlier time is still wrong after a reset
    assert push(b, 1100.0).accepted


# ---------------------------------------------------------------- which hand, which sequence

def test_the_largest_hand_starts_the_sequence_and_the_nearest_wrist_is_followed():
    b = SequenceBuffer()
    big, small = hand(0.2, scale=0.15, seed=1), hand(0.7, scale=0.05, seed=2)
    first = b.push(0.0, [small, big], W, H)
    assert abs(first.wrist[0] - 0.2 * W) < 1
    # the small hand is now closer to nothing: the followed one stays the one near 0.2
    second = b.push(33.0, [hand(0.71, scale=0.05, seed=2), hand(0.21, scale=0.15, seed=1)], W, H)
    assert abs(second.wrist[0] - 0.21 * W) < 1 and second.sequence_id == 1


def test_a_jump_to_another_hand_starts_a_new_sequence():
    b = SequenceBuffer(SequenceConfig(max_jump_palms=3.0))
    fill(b, 5)
    jump = push(b, 165.0, x=0.9)  # 0.6 of the picture = several palm sizes in one frame
    assert jump.reason == "hand_jump" and jump.new_sequence
    assert jump.closed.sequence_id == 1 and len(jump.closed) == 5
    assert jump.sequence_id == 2


def test_a_fast_but_possible_movement_stays_one_sequence():
    b = SequenceBuffer()
    results = fill(b, 30, dx=0.01)  # about 2 to 3 palm sizes per second
    assert {r.sequence_id for r in results} == {1}


def test_a_change_of_frame_size_never_mixes_sequences():
    b = SequenceBuffer()
    fill(b, 4)
    r = b.push(200.0, [hand()], 1280, 720)
    assert r.reason == "frame_size_changed" and r.closed is not None and r.sequence_id == 2
    assert b.snapshot().width == 1280


def test_reset_returns_the_dropped_sequence_and_the_next_id_is_new():
    b = SequenceBuffer()
    fill(b, 4)
    dropped = b.reset("completed")
    assert dropped.sequence_id == 1 and len(b) == 0 and b.snapshot() is None
    assert push(b, 500.0).sequence_id == 2
    assert b.reset() is not None and b.reset() is None  # resetting an empty buffer is harmless


# ---------------------------------------------------------------- dyn-v1 compatibility

def test_the_live_features_are_the_offline_dyn_v1_features():
    b = SequenceBuffer()
    fill(b, 40, dx=0.005)
    snap = b.snapshot()
    vectors, extra = snap.features(0.0, snap.end_ms)
    assert vectors.shape == (dyn.STEPS, len(dyn.NAMES)) and vectors.dtype == np.float32
    expected, expected_extra = dyn.segment_features(snap.arrays(), 0, 39)
    assert np.array_equal(vectors, expected) and extra == expected_extra
    assert extra["detected_share"] == 1.0 and np.isfinite(vectors).all()
    assert vectors[:, dyn.NAMES.index("detected")].min() == 1


def test_missing_frames_lower_the_detected_share_and_are_zero_in_the_features():
    b = SequenceBuffer()
    for i in range(30):
        b.push(i * 33.0, [] if i in (10, 11, 12) else [hand(0.3 + 0.004 * i)], W, H)
    snap = b.snapshot()
    vectors, extra = snap.features(snap.start_ms, snap.end_ms, steps=30)
    assert extra["detected_share"] == pytest.approx(27 / 30)
    assert (vectors[10:13] == 0).all()


def test_a_span_without_frames_cannot_be_featurised():
    b = SequenceBuffer()
    fill(b, 5)
    with pytest.raises(ValueError):
        b.snapshot().features(5000.0, 6000.0)


def test_limits_are_validated():
    with pytest.raises(ValueError):
        SequenceConfig(max_frames=1)
    with pytest.raises(ValueError):
        SequenceConfig(max_gap_ms=0)
