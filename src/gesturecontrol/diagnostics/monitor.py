"""Thread-safe runtime diagnostics.

The camera thread already stamps every frame with a number and a time.perf_counter() reading
(`FrameGrabber`). This module reuses those values; it never reads the camera or a second
clock for capture times. Anything that was not measured is None, never 0 and never NaN.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from enum import Enum


class RecognitionMode(str, Enum):
    STATIC = "static"
    DYNAMIC = "dynamic"
    UNAVAILABLE = "unavailable"


def _finite(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def percentile(values: Sequence[float], q: float) -> float | None:
    """q in [0, 100], linear interpolation between ranks. None for no data."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * min(max(q, 0.0), 100.0) / 100.0
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _median(values: Sequence[float]) -> float | None:
    return percentile(values, 50)


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


@dataclass(frozen=True)
class DiagnosticsSnapshot:
    session_seconds: float | None
    frames_processed: int
    frames_dropped: int | None
    frames_failed: int
    frames_rejected: int
    rejected_by_reason: dict
    camera_fps: float | None  # frames the camera delivered, dropped ones included
    processing_fps: float | None  # frames that were analysed
    last_capture_time: float | None  # perf_counter of the newest accepted frame
    seconds_since_last_frame: float | None
    latency_samples: int
    latency_mean_ms: float | None
    latency_median_ms: float | None
    latency_p95_ms: float | None
    latency_max_ms: float | None
    dropped_percent: float | None
    hand_detection_percent: float | None
    hand_frames_measured: int
    movement_state: str | None
    recognition_mode: str
    last_gesture: str | None
    confidence: float | None
    invalid_confidences: int
    robot_connected: bool | None
    robot_state: str | None

    def as_dict(self) -> dict:
        """JSON-safe: every number is finite or None."""
        return asdict(self)


class Diagnostics:
    """Records what the pipeline reports and summarises it on demand.

    window: frames used for the FPS figures. latency_samples: most recent latencies kept.
    """

    def __init__(self, window: int = 60, latency_samples: int = 5000,
                 clock: Callable[[], float] = time.perf_counter):
        if window < 2:
            raise ValueError("window must be at least 2")
        if latency_samples < 1:
            raise ValueError("latency_samples must be at least 1")
        self._clock = clock
        self._window = window
        self._lock = threading.Lock()
        self._latency_capacity = latency_samples
        self._reset_locked()

    # -- session ---------------------------------------------------------------------------

    def _reset_locked(self) -> None:
        self._started: float | None = None
        self._stopped: float | None = None
        self._frames: deque[tuple[float, float, int | None]] = deque(maxlen=self._window)
        self._latency: deque[float] = deque(maxlen=self._latency_capacity)
        self._processed = 0
        self._numbered = 0
        self._dropped = 0
        self._failed = 0
        self._rejected: dict[str, int] = {}
        self._hands_known = 0
        self._hands_found = 0
        self._last_number: int | None = None
        self._last_captured: float | None = None
        self._movement: str | None = None
        self._mode = RecognitionMode.UNAVAILABLE
        self._gesture: str | None = None
        self._confidence: float | None = None
        self._bad_confidence = 0
        self._robot_connected: bool | None = None
        self._robot_state: str | None = None

    def start(self) -> None:
        """Begin a new session; earlier figures are discarded."""
        with self._lock:
            self._reset_locked()
            self._started = self._clock()

    def stop(self) -> None:
        """Freeze the session duration. Figures stay readable."""
        with self._lock:
            if self._started is not None and self._stopped is None:
                self._stopped = self._clock()

    def reset(self) -> None:
        with self._lock:
            self._reset_locked()

    # -- frames ----------------------------------------------------------------------------

    def record_frame(self, number: int | None, captured: float, finished: float,
                     hands: int | None = None, failed: bool = False) -> bool:
        """One analysed frame.

        number: the grabber's frame counter; gaps in it are frames the pipeline never saw.
        captured / finished: perf_counter readings (the grabber's stamp, and the moment
        analysis ended). hands: hands found, None if unknown. failed: analysis raised.
        Returns False, and changes no statistic except the rejection counters, when the
        record is not usable.
        """
        with self._lock:
            reason = self._reject_reason(number, captured, finished)
            if reason:
                self._rejected[reason] = self._rejected.get(reason, 0) + 1
                return False
            if self._started is None:
                self._started = captured
            self._last_captured = captured
            self._processed += 1
            if number is not None:
                if self._last_number is not None:
                    self._dropped += number - self._last_number - 1
                self._numbered += 1
                self._last_number = number
            self._frames.append((captured, finished, number))
            self._latency.append((finished - captured) * 1000.0)
            if failed:
                self._failed += 1
            elif isinstance(hands, int) and not isinstance(hands, bool) and hands >= 0:
                self._hands_known += 1
                self._hands_found += hands > 0
            return True

    def _reject_reason(self, number, captured, finished) -> str | None:
        if not _finite(captured) or not _finite(finished):
            return "non_finite_time"
        if number is not None and (isinstance(number, bool) or not isinstance(number, int)):
            return "bad_frame_number"
        if finished < captured:
            return "finished_before_captured"
        if self._last_captured is not None and captured < self._last_captured:
            return "capture_time_went_backwards"
        if number is not None and self._last_number is not None and number <= self._last_number:
            return "frame_number_not_increasing"
        return None

    # -- state set by other components ------------------------------------------------------

    def set_movement(self, state: str | None) -> None:
        with self._lock:
            self._movement = state if isinstance(state, str) and state else None

    def set_recognition_mode(self, mode: RecognitionMode | str | None) -> None:
        with self._lock:
            try:
                self._mode = RecognitionMode(mode)
            except ValueError:
                self._mode = RecognitionMode.UNAVAILABLE

    def record_gesture(self, gesture: str | None, confidence: float | None = None) -> None:
        """A recognised gesture. Without a label nothing changes: the last one is kept."""
        if not isinstance(gesture, str) or not gesture:
            return
        with self._lock:
            self._gesture = gesture
            if confidence is None:
                self._confidence = None
            elif _finite(confidence) and 0.0 <= confidence <= 1.0:
                self._confidence = float(confidence)
            else:
                self._confidence = None
                self._bad_confidence += 1

    def set_robot(self, connected: bool | None, state: str | None = None) -> None:
        with self._lock:
            self._robot_connected = connected if isinstance(connected, bool) else None
            self._robot_state = state if isinstance(state, str) and state else None

    # -- report ----------------------------------------------------------------------------

    def snapshot(self) -> DiagnosticsSnapshot:
        with self._lock:
            now = self._clock()
            frames = list(self._frames)
            latencies = list(self._latency)
            end = self._stopped if self._stopped is not None else now
            duration = max(0.0, end - self._started) if self._started is not None else None

            camera_fps = processing_fps = None
            if len(frames) >= 2:
                span = frames[-1][0] - frames[0][0]
                if span > 0:
                    processing_fps = (len(frames) - 1) / span
                    if frames[0][2] is not None and frames[-1][2] is not None:
                        camera_fps = (frames[-1][2] - frames[0][2]) / span
            seen = self._numbered + self._dropped
            return DiagnosticsSnapshot(
                session_seconds=_round(duration, 3),
                frames_processed=self._processed,
                frames_dropped=self._dropped if self._numbered else None,
                frames_failed=self._failed,
                frames_rejected=sum(self._rejected.values()),
                rejected_by_reason=dict(self._rejected),
                camera_fps=_round(camera_fps),
                processing_fps=_round(processing_fps),
                last_capture_time=self._last_captured,
                seconds_since_last_frame=(_round(max(0.0, now - self._last_captured), 3)
                                          if self._last_captured is not None else None),
                latency_samples=len(latencies),
                latency_mean_ms=_round(sum(latencies) / len(latencies)) if latencies else None,
                latency_median_ms=_round(_median(latencies)),
                latency_p95_ms=_round(percentile(latencies, 95)),
                latency_max_ms=_round(max(latencies)) if latencies else None,
                dropped_percent=_round(100.0 * self._dropped / seen) if self._numbered else None,
                hand_detection_percent=(_round(100.0 * self._hands_found / self._hands_known)
                                        if self._hands_known else None),
                hand_frames_measured=self._hands_known,
                movement_state=self._movement,
                recognition_mode=self._mode.value,
                last_gesture=self._gesture,
                confidence=self._confidence,
                invalid_confidences=self._bad_confidence,
                robot_connected=self._robot_connected,
                robot_state=self._robot_state,
            )
