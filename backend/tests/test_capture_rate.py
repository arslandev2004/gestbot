"""Slow cameras: the sequence buffer keeps real timestamps but tolerates the longer gaps a slow loop leaves."""
import numpy as np

from gesturecontrol.realtime.sequence import SequenceBuffer, SequenceConfig


class Hand:
    handedness = "Right"

    def __init__(self, x: float):
        self.landmarks = np.array([[x + 0.01 * i, 0.5 + 0.005 * (i % 5), 0.0] for i in range(21)], np.float32)
        self.world_landmarks = None


def run(config: SequenceConfig, interval_ms: float, frames: int = 20) -> SequenceBuffer:
    buffer = SequenceBuffer(config)
    for i in range(frames):
        buffer.push(i * interval_ms, [Hand(0.3 + 0.005 * i)], 640, 480)
    return buffer


def test_fixed_limit_cuts_a_slow_stream():
    buffer = run(SequenceConfig(), 250.0)
    assert buffer.closed_total >= 10  # every frame is a new, one-frame sequence


def test_adaptive_limit_keeps_it_and_keeps_real_timestamps():
    buffer = run(SequenceConfig(max_gap_ceiling_ms=400.0), 120.0)
    assert buffer.closed_total == 0
    times = [o.t_ms for o in buffer.snapshot().observations]
    assert times == [i * 120.0 for i in range(20)]  # nothing resampled or invented


def test_adaptive_limit_still_cuts_a_real_pause():
    buffer = run(SequenceConfig(max_gap_ceiling_ms=400.0), 66.0, frames=10)
    buffer.push(10 * 66.0 + 900.0, [Hand(0.5)], 640, 480)
    assert buffer.closed_total == 1


def test_limit_never_exceeds_the_ceiling():
    buffer = run(SequenceConfig(max_gap_ceiling_ms=400.0), 500.0)  # 2 frames a second: too slow for any movement
    assert buffer.closed_total >= 10
