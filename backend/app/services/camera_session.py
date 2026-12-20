"""One camera session: capture, sandboxed detection, recognition, preview.

Two threads. The grabber owns the camera and keeps only the newest frame, so
old frames never queue up. The worker takes that frame, sends it to the
sandboxed detector and hands the result to the recognition service, which
applies the safety stop before anything is published.
"""

from __future__ import annotations

import logging
import statistics
import threading
import time
from collections.abc import Callable

from app.adapters import vision_adapter
from app.api.websocket.manager import EventManager
from app.core.exceptions import SessionActive
from app.core.logging import log
from app.schemas.events import EventType
from app.schemas.robot import ENGAGED
from app.schemas.session import SessionError, SessionState, SessionStatus
from app.schemas.system import CameraStatus, RecognitionStatus, SandboxStatus
from app.services.asl_service import AslService
from app.services.model_service import ModelService
from app.services.recognition_service import RecognitionService
from app.services.robot_state_service import RobotStateService

PUBLISH_INTERVAL = 0.1   # predictions to the browser: at most 10 a second, plus every change
METRICS_INTERVAL = 1.0
MAX_FAILURES = 30        # consecutive frames that fail before the session ends
NO_CLIENT_GRACE = 5.0    # the camera is released this long after the last browser leaves
ERRORS = {
    "SANDBOX_UNAVAILABLE": "The secure sandbox could not run, so no frame was processed.",
    "CAMERA_UNAVAILABLE": "The camera could not be opened or stopped delivering frames. "
                          "Close other applications that use it, then try again.",
    "RECOGNITION_FAILED": "Hand detection or recognition kept failing.",
    "INTERNAL_ERROR": "The camera session failed.",
}


class SessionFailure(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class FrameGrabber(threading.Thread):
    """Opens, reads and releases the camera, all in this thread."""

    def __init__(self, factory: Callable, stop: threading.Event):
        super().__init__(name="gestro-camera", daemon=True)
        self._factory, self._stop_event = factory, stop
        self._halt = threading.Event()  # set by close()
        self._ready = threading.Condition()
        self._latest = None  # (number, frame, captured at)
        self._finished = False
        self.error: BaseException | None = None

    def run(self) -> None:
        number = 0
        try:
            with self._factory() as camera:
                while not (self._stop_event.is_set() or self._halt.is_set()):
                    frame = camera.read()
                    if frame is None:
                        continue
                    number += 1
                    with self._ready:
                        self._latest = (number, frame, time.perf_counter())
                        self._ready.notify_all()
        except BaseException as error:  # reported to the worker thread
            self.error = error
        finally:
            with self._ready:
                self._finished = True
                self._ready.notify_all()

    def newer_than(self, number: int, timeout: float):
        """The newest frame if it is newer than `number`, else None."""
        with self._ready:
            self._ready.wait_for(
                lambda: self._finished or (self._latest and self._latest[0] > number), timeout)
            if self.error:
                raise SessionFailure("CAMERA_UNAVAILABLE") from self.error
            return self._latest if self._latest and self._latest[0] > number else None

    def newest(self):
        """The newest frame, whether or not anyone has used it: (number, frame, captured at) or None."""
        return self._latest

    @property
    def finished(self) -> bool:
        return self._finished

    def close(self) -> None:
        self._halt.set()
        self.join(10)


class CameraSessionService:
    def __init__(self, model: ModelService, recognition: RecognitionService,
                 robot: RobotStateService, events: EventManager,
                 landmarker_factory: Callable = vision_adapter.open_landmarker,
                 camera_factory: Callable = vision_adapter.open_camera,
                 renderer: Callable = vision_adapter.render_preview,
                 mirror: Callable[[], bool] = vision_adapter.mirrored):
        self.model, self.recognition, self.robot, self.events = model, recognition, robot, events
        self.landmarker_factory, self.camera_factory = landmarker_factory, camera_factory
        self.renderer, self._mirror = renderer, mirror
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._latest = None  # (number, frame, hands): the newest frame analysed
        self._grabber: FrameGrabber | None = None  # its newest frame goes to the preview, hands drawn from _latest
        self._status = SessionStatus()
        self.camera = CameraStatus.NOT_INITIALIZED
        self.sandbox: SandboxStatus | None = None  # unknown until a session tries it
        self.skeleton = True
        self.on_change: Callable[[], None] = lambda: None
        self.asl = AslService(events)
        self.encode_ms: list[float] = []

    def status(self) -> SessionStatus:
        return self._status

    @property
    def active(self) -> bool:
        return self._status.state in (SessionState.STARTING, SessionState.RUNNING,
                                      SessionState.STOPPING)

    def _set(self, state: SessionState, **fields) -> None:
        self._status = SessionStatus(state=state, **fields)
        self.recognition.status = (RecognitionStatus.ACTIVE if state == SessionState.RUNNING
                                   else RecognitionStatus.INACTIVE)
        log("session_state", state=str(state), stage=fields.get("stage"))
        self.on_change()

    def start(self) -> SessionStatus:
        """Returns at once; progress arrives as system.status events."""
        self.model.adapter()  # refuses before the camera opens
        with self._lock:
            if self.active or (self._thread and self._thread.is_alive()):
                raise SessionActive()
            self._stop = threading.Event()
            self._latest = None
            self.encode_ms = []
            self.recognition.commands.reset()
            self._set(SessionState.STARTING, stage="sandbox")
            self._thread = threading.Thread(target=self._run, name="gestro-session", daemon=True)
            self._thread.start()
        return self._status

    def stop(self, timeout: float = 30.0) -> SessionStatus:
        """Safe to repeat. Returns after the camera and worker are released."""
        with self._lock:
            thread = self._thread
            if not (thread and thread.is_alive()):
                if self._status.state == SessionState.ERROR:
                    self._set(SessionState.OFF)
                return self._status
            self._stop.set()
            if self._status.state != SessionState.STOPPING:
                self._set(SessionState.STOPPING)
        if thread is not threading.current_thread():
            thread.join(timeout)
        return self._status

    def preview(self, after: int) -> tuple[int, bytes] | None:
        """The newest frame as JPEG if it is newer than `after`. Encodes on request."""
        latest = self._latest
        if latest is None or self._status.state != SessionState.RUNNING:
            return None
        # With the skeleton on, the picture is the frame the landmarks were found on, so the skeleton sits exactly on
        # the hand however fast it moves. (Drawing an older skeleton on a newer camera frame made it trail the hand by
        # the detection delay.) Without a skeleton there is nothing to trail, so the newest camera frame is shown.
        number, frame, hands = latest
        if not self.skeleton:
            grabber = self._grabber
            live = grabber.newest() if grabber is not None else None
            if live is not None and live[0] > number:
                number, frame = live[0], live[1]
        if number <= after:
            return None
        start = time.perf_counter()
        data = self.renderer(frame, hands, self._mirror(), self.skeleton)
        self.encode_ms = [*self.encode_ms[-49:], (time.perf_counter() - start) * 1000]
        return number, data

    def _run(self) -> None:
        failure = None
        try:
            self._session()
        except SessionFailure as error:
            failure = error.code
            log("session_failed", logging.ERROR, exc_info=True, code=failure)
        except Exception as error:
            failure = {"IsolationError": "SANDBOX_UNAVAILABLE",
                       "CameraError": "CAMERA_UNAVAILABLE"}.get(type(error).__name__,
                                                               "INTERNAL_ERROR")
            log("session_failed", logging.ERROR, exc_info=True, code=failure)
        finally:
            self._latest = None
            self.recognition.shadow_stop()
            if failure == "SANDBOX_UNAVAILABLE":
                self.sandbox = SandboxStatus.UNAVAILABLE
            if failure == "CAMERA_UNAVAILABLE":
                self.camera = CameraStatus.UNAVAILABLE
            elif self.camera == CameraStatus.INITIALIZED:
                self.camera = CameraStatus.NOT_INITIALIZED
            # Safety: a failure always stops; a normal end stops a moving robot.
            if failure:
                self.robot.stop("session_failed")
            elif self.robot.status().state in ENGAGED:
                self.robot.stop("session_ended")
            if failure:
                error = SessionError(code=failure, message=ERRORS[failure])
                self.events.publish(EventType.ERROR, error.model_dump())
                self._set(SessionState.ERROR, error=error)
            else:
                self._set(SessionState.OFF)

    def _session(self) -> None:
        adapter = self.model.adapter()
        self.recognition.shadow_start()  # loads the dynamic model before the camera is on
        # The sandbox first, so the camera is not on while it starts.
        with self.landmarker_factory() as landmarker:
            self.sandbox = SandboxStatus.AVAILABLE
            if self._stop.is_set():
                return
            with self._lock:
                if not self._stop.is_set():
                    self._set(SessionState.STARTING, stage="camera")
            grabber = FrameGrabber(self.camera_factory, self._stop)
            grabber.start()
            self._grabber = grabber
            try:
                self._process(grabber, landmarker, adapter)
            finally:
                self._grabber = None
                grabber.close()
                self.asl.release()  # no Holistic worker outlives the camera session
                self.asl.deactivate()  # and the next session starts with the hand detector

    def _process(self, grabber: FrameGrabber, landmarker, adapter) -> None:
        number = processed_total = detect_failures = recognition_failures = 0
        started = window_start = published_at = last_client = time.perf_counter()
        last_signature, last_timestamp = None, -1
        window: dict[str, list[float]] = {"inference": [], "processing": [], "latency": [], "detect": [], "recognition": []}
        skipped = 0
        window_number = window_skipped = 0  # frame counter and skips at the start of the metrics window
        while not self._stop.is_set():
            item = grabber.newer_than(number, 0.5)
            now = time.perf_counter()
            if self.events.clients:
                last_client = now
            elif now - last_client > NO_CLIENT_GRACE:
                log("session_no_clients", logging.WARNING)
                return
            if item is None:
                if grabber.finished and not self._stop.is_set():
                    raise SessionFailure("CAMERA_UNAVAILABLE")
                continue
            skipped += item[0] - number - 1
            number, frame, captured = item
            height, width = frame.shape[:2]
            if self._status.state == SessionState.STARTING:
                self.camera = CameraStatus.INITIALIZED
                self._set(SessionState.RUNNING, width=width, height=height)
                window_start, window_number, window_skipped = now, number - 1, skipped
            last_timestamp = max(int((now - started) * 1000), last_timestamp + 1)
            # ASL context: once its worker is ready Holistic replaces the hand detector, never both. While the
            # worker starts (about 10 s) the hand pipeline keeps the camera and the preview alive.
            asl_on = self.asl.wanted
            asl_hands = self.asl.process(frame, captured * 1000.0) if asl_on else self.asl.idle()
            asl_mode = asl_hands is not None
            if asl_mode:
                hands = asl_hands
            elif asl_on:
                # ASL is switched on but its worker is still starting (or just failed): the hand-gesture models stay
                # paused. Only ASL signs may be recognised in the ASL context, never a pose or a movement.
                hands = []
            else:
                detect_start = time.perf_counter()
                try:
                    hands = landmarker.detect_for_video(frame, last_timestamp)
                    detect_failures = 0
                except Exception as error:
                    if type(error).__name__ != "HandLandmarkerError":
                        raise  # the sandbox itself failed: no retry, no fallback
                    hands, detect_failures = None, detect_failures + 1
                if self._stop.is_set():
                    return
                self._latest = (number, frame, hands or [])  # to the preview now, not after recognition

                recognise_start = time.perf_counter()
                window["detect"].append((recognise_start - detect_start) * 1000)
                signature = None if hands is None else tuple(h.handedness for h in hands)
                due = time.perf_counter() - published_at >= PUBLISH_INTERVAL
                predictions = self.recognition.process_hands(hands, width, height, publish=False,
                                                             captured=captured, number=number)
                window["recognition"].append((time.perf_counter() - recognise_start) * 1000)
                signature = (signature, tuple((p.status, p.label) for p in predictions),
                             self.recognition.decision.message)
                if due or signature != last_signature:
                    self.recognition.publish(predictions)
                    published_at, last_signature = time.perf_counter(), signature
                failed = any(p.rejection_reason == "recognition_failed" for p in predictions)
                recognition_failures = recognition_failures + 1 if failed else 0
                if max(detect_failures, recognition_failures) >= MAX_FAILURES:
                    raise SessionFailure("RECOGNITION_FAILED")

            self._latest = (number, frame, hands or [])
            processed_total += 1
            done = time.perf_counter()
            window["processing"].append((done - now) * 1000)
            window["latency"].append((done - captured) * 1000)
            if not asl_mode and hands is not None and getattr(landmarker, "last_inference_ms", None) is not None:
                window["inference"].append(landmarker.last_inference_ms)
            if done - window_start >= METRICS_INTERVAL:
                self._publish_metrics(window, done - window_start, processed_total, skipped,
                                      number - window_number, skipped - window_skipped)
                window_start, window_number, window_skipped = done, number, skipped
                window = {key: [] for key in window}

    def _publish_metrics(self, window: dict, seconds: float, total: int, skipped: int,
                         captured_frames: int = 0, skipped_in_window: int = 0) -> None:
        def median(values):
            return round(statistics.median(values), 1) if values else None

        self.events.publish(EventType.METRICS, {
            "fps": round(len(window["processing"]) / seconds, 1),
            "inference_ms": median(window["inference"]),
            "processing_ms": median(window["processing"]),
            "latency_ms": median(window["latency"]),
            "detect_ms": median(window["detect"]),  # camera frame handed to the sandbox until the landmarks are back
            "recognition_ms": median(window["recognition"]),  # landmarks to decision, in the backend
            "preview_encode_ms": median(self.encode_ms),
            "frames_processed": total,
            "frames_skipped": skipped,
            # measured over this window: frames the camera delivered per second, and the share of them not analysed
            "camera_fps": round(captured_frames / seconds, 1) if seconds > 0 and captured_frames > 0 else None,
            "dropped_percent": (round(100.0 * skipped_in_window / captured_frames, 1)
                                if captured_frames > 0 else None),
        })
