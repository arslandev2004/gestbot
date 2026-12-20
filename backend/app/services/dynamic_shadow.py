"""Dynamic gesture recognition in SHADOW MODE.

It watches the same frames as the static recogniser and reports what the dynamic model
would say, and nothing more:

* it never changes what E8 returns or what the command engine receives (the router's
  `static_allowed` / masking result is only recorded as `would_mask`);
* it has an empty command mapping, so no dynamic class can create a robot command;
* the STOP gesture is decided by E8 and the command engine before this runs;
* any failure in here is swallowed and counted: it cannot reach the camera loop.

Dynamic classes are shown as `class_NN` (the dataset's numbers); no class has a verified
name or an approved command.
"""

from __future__ import annotations

import collections
import itertools
import logging
import threading
import time
from dataclasses import dataclass

import numpy as np
from pathlib import Path

from app.api.websocket.manager import EventManager
from app.core.logging import log
from app.schemas.events import EventType
from gesturecontrol.diagnostics.monitor import Diagnostics, RecognitionMode
from gesturecontrol.realtime.dynamic_classifier import (DynamicInput, DynamicPrediction, DynamicStatus,
                                                        InvalidInput)
from gesturecontrol.realtime.router import (Frame, RecognitionRouter, Route, StaticObservation,
                                            load_config)
from gesturecontrol.movement.detector import MOVEMENT_STATES
from gesturecontrol.realtime.sequence import SequenceBuffer
from gesturecontrol.realtime.shadow_model import (DEFAULT_FOLDER, DEFAULT_NAME, ModelRejected,
                                                  load_dynamic_model)

HOLD_SECONDS = 4.0     # how long a finished dynamic result stays on screen
PUBLISH_INTERVAL = 0.1
CAPTURE_MIN_S, CAPTURE_MAX_S = 1.0, 6.0
# Live listening: classify the most recent frames in the background, and accept only a class seen twice in a row.
LIVE_INTERVAL_S = 0.4
LIVE_FRAMES = 75                      # about 2.5 s at 30 fps
LIVE_LENGTHS_MS = (1000.0, 1400.0, 2000.0)
LIVE_STRIDE_MS = 200.0
LIVE_RECENT_MS = 500.0                # the window must end within the last half second
LIVE_LOCKOUT_S = 2.0                  # after a result, ignore the same movement
LIVE_CONFIRMATIONS = 2


WINDOW_LENGTHS_MS = (800.0, 1000.0, 1400.0, 2000.0)  # the annotated DHG gestures last about 0.5 to 3.9 s, median 1.0 s
WINDOW_STRIDE_MS = 100.0


COACH_SECONDS = 4.0     # how long a piece of advice stays up
MIN_MOVE_S, MAX_MOVE_S = 0.45, 3.6   # movement lasting less / more than this earns "too fast" / "too slow" (training gestures run 1 to 2.3 s)
MIN_FOUND_FRAMES = 6   # a window needs this many real detections, whatever the frame rate
LOW_FPS = 8.0          # below this the camera loop is too slow for movements


def best_window(sequence, classifier, min_share: float, lengths=None, stride=None, recent_ms: float | None = None,
                min_frames: int = 0):
    """Classify every candidate window of a capture and return the most confident one.

    The wrist-speed gate cannot find finger gestures and a movement-energy cut proved unreliable (it selected a window
    of the wrong length), so a test capture is searched with sliding windows. Taking the maximum over ~50 windows
    makes acceptance MORE likely than the model's own calibration assumed (one window per gesture): the result is a
    test aid, not a calibrated decision, and its false-accept rate on non-gesture motion is measured separately.
    Returns (prediction, (start_ms, end_ms), windows_tried, the input of that window)."""
    best, span, tried, best_item = None, None, 0, None
    times = np.array([o.t_ms for o in sequence.observations])
    found = np.array([o.found for o in sequence.observations])
    stride = stride or WINDOW_STRIDE_MS
    for length in (lengths or WINDOW_LENGTHS_MS):
        start = sequence.start_ms
        while start + length <= sequence.end_ms + 1.0:
            lo, hi = start, start + length
            start += stride
            if recent_ms is not None and hi < sequence.end_ms - recent_ms:
                continue  # live listening only cares about a gesture that just ended
            try:
                vectors, extra = sequence.features(lo, hi)
            except ValueError:
                continue
            if extra["detected_share"] < min_share:
                continue
            inside = (times >= lo) & (times <= hi)
            if int(found[inside].sum()) < min_frames:
                continue  # too few real frames to describe a movement
            item = DynamicInput(vectors, "dyn-v1", extra["detected_share"], extra["duration_s"], float(lo), float(hi),
                                times[inside], found[inside], sequence.sequence_id)
            prediction = classifier.predict(item)
            tried += 1
            if prediction.confidence is not None and (best is None or prediction.confidence > best.confidence):
                best, span, best_item = prediction, (lo, hi), item
    return best, span, tried, best_item


def class_label(number: int | None) -> str | None:
    return None if number is None else f"class_{number:02d}"


@dataclass
class _Last:
    status: str
    label: str | None
    class_id: int | None
    confidence: float | None
    reason: str | None
    sequence_id: int | None
    at: float


class DynamicShadowService:
    def __init__(self, events: EventManager, folder: Path = DEFAULT_FOLDER, name: str = DEFAULT_NAME,
                 clock=time.perf_counter):
        self.events, self.folder, self.name, self._clock = events, Path(folder), name, clock
        self.diagnostics = Diagnostics()
        self.router: RecognitionRouter | None = None
        self.model_status = "not_loaded"   # not_loaded | loading | loaded | unavailable
        self.model_detail: str | None = None
        self.model_sha256: str | None = None
        self.threshold: float | None = None
        self._lock = threading.Lock()
        self._last: _Last | None = None
        self._published_at = -1.0
        self._signature = None
        self.errors = 0
        self.frames = 0
        self.segments = 0
        self.accepted = 0
        self.predict_ms: list[float] = []
        self.frame_ms: list[float] = []
        self._loaded = None
        self.would_mask_frames = 0
        self.commands_created = 0   # must stay 0: shadow mode never produces a command
        self._capture: dict | None = None   # a timed capture in progress, or the last finished one
        self._capture_ids = itertools.count(1)
        self._mv_start = self._mv_end = self._mv_ended_at = self._hint = None
        self._live_log = collections.deque(maxlen=20)  # (time, class label, confidence) of live detections
        self.live_enabled = True               # live listening (experimental); shadow only, never a command
        self._live = collections.deque(maxlen=LIVE_FRAMES)
        self._live_busy = False
        self._live_next = 0.0
        self._live_streak: tuple[int | None, int] = (None, 0)
        self._live_lock_until = 0.0
        self.live_evals = 0
        self.result_seq = 0                    # counts reported dynamic results, so a page can tell a new one from an old one
        self.live_ms: list[float] = []
        self.hybrid = None  # HybridController: delivery-mission arbitration and dynamic commands (off by default)
        self.gate = None  # DynamicCommandGate: opt-in testing only, off by default

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        """Called when a camera session starts. Never waits for the model: it loads in the background
        (about 3 s the first time) and the router starts using it as soon as it is verified."""
        self._reset_run()
        self.diagnostics.start()
        with self._lock:
            if self.model_status != "not_loaded":
                return
            self.model_status = "loading"
        threading.Thread(target=self._load, name="dynamic-model-load", daemon=True).start()

    def _load(self) -> None:
        try:
            loaded = load_dynamic_model(self.folder, self.name)
        except ModelRejected as error:
            status, detail = "unavailable", str(error)
            log("dynamic_model_unavailable", logging.WARNING, reason=detail)
        except Exception as error:  # an unexpected failure is the same: no dynamic model
            status, detail = "unavailable", "the model could not be loaded"
            log("dynamic_model_unavailable", logging.WARNING, error=type(error).__name__)
        else:
            self._loaded, self.model_sha256, self.threshold = loaded, loaded.sha256, loaded.threshold
            status, detail = "loaded", None
        self.model_detail = detail
        self.model_status = status  # last: observers check this before using the model
        if status == "loaded" and self.router is not None:
            self.router.classifier = self._loaded.classifier

    def _reset_run(self) -> None:
        self._mv_start = self._mv_end = None   # when the hand movement began / ended (this service's clock)
        self._mv_ended_at = None
        self._hint = None                      # (class label, confidence, time) of the best guess that was not accepted
        cfg = load_config()
        classifier = self._loaded.classifier if self.model_status == "loaded" else None
        # mapping={}: a dynamic class can never become a robot command here.
        self.router = RecognitionRouter(classifier, cfg["movement"], cfg["sequence"], cfg["router"], mapping={})
        with self._lock:
            self._last, self._signature, self._published_at = None, None, -1.0
            self.frames = self.segments = self.accepted = self.errors = self.would_mask_frames = 0
            self.predict_ms, self.frame_ms = [], []
        self.diagnostics.set_recognition_mode(RecognitionMode.UNAVAILABLE if self.model_status != "loaded"
                                              else RecognitionMode.STATIC)

    def stop(self) -> None:
        self.diagnostics.stop()
        if self.gate is not None:
            self.gate.disable()  # test mode never survives a camera session
        if self.hybrid is not None:
            self.hybrid.disable_dynamic()

    # ------------------------------------------------------------------ per frame

    def observe(self, hands, width: int, height: int, predictions, captured: float | None,
                number: int | None = None) -> None:
        """Never raises. Called after the command engine has already acted on this frame."""
        try:
            self._observe(hands, width, height, predictions, captured, number)
        except Exception:
            self.errors += 1
            if self.errors <= 3:
                log("dynamic_shadow_failed", logging.ERROR, exc_info=True)

    def _observe(self, hands, width, height, predictions, captured, number) -> None:
        router = self.router
        if router is None:
            return
        now = self._clock()
        t0 = now
        stamp = captured if captured is not None else now
        static = tuple(StaticObservation(p.status.value, p.label, p.score) for p in predictions)
        routing = router.process(Frame(stamp * 1000.0, hands, width, height, static))
        self.frames += 1
        if self.model_status == "loaded" and routing.dynamic is not None:
            self.segments += 1
            self.accepted += routing.dynamic.accepted
            self.predict_ms.append((self._clock() - t0) * 1000.0)
            self.predict_ms = self.predict_ms[-500:]
            self.result_seq += 1
            self._last = _Last(routing.dynamic.status.value, class_label(routing.dynamic.label), routing.dynamic.label,
                               routing.dynamic.confidence, routing.dynamic.reason, routing.sequence_id, now)
            if routing.dynamic.accepted:
                self.diagnostics.record_gesture(class_label(routing.dynamic.label), routing.dynamic.confidence)
        self._track_movement(routing, now)
        if self.hybrid is not None and not routing.static_allowed:
            self.hybrid.note_motion(True)  # the hand is moving: static poses wait
        if routing.command is not None:  # impossible with an empty mapping; counted so a test can prove it
            self.commands_created += 1
        if not routing.static_allowed:
            self.would_mask_frames += 1
        finished = self._clock()
        self.frame_ms.append((finished - t0) * 1000.0)
        self.frame_ms = self.frame_ms[-2000:]
        self.diagnostics.record_frame(number, stamp, max(finished, stamp), hands=None if hands is None else len(hands))
        self.diagnostics.set_movement(routing.state.value)
        mode = (RecognitionMode.UNAVAILABLE if self.model_status != "loaded"
                else RecognitionMode.DYNAMIC if routing.route is Route.DYNAMIC else RecognitionMode.STATIC)
        self.diagnostics.set_recognition_mode(mode)
        self._capture_frame(hands, width, height, stamp, now)
        self._live_frame(hands, width, height, stamp, now)
        self._publish(routing, now)

    def _track_movement(self, routing, now: float) -> None:
        moving = routing.state in MOVEMENT_STATES
        if moving and self._mv_start is None:
            self._mv_start, self._mv_ended_at = now, None
        elif not moving and self._mv_start is not None:
            self._mv_end, self._mv_ended_at = now - self._mv_start, now
            self._mv_start = None

    def coach(self, now: float) -> dict | None:
        """One plain instruction when a movement was not recognised. Built only from what was measured: how long the
        movement lasted, how often the hand was in view, how fast frames arrive and the model's own best guess."""
        last = self._last
        fresh = last is not None and now - last.at <= HOLD_SECONDS and last.status == "accepted"
        quality = self.capture_quality()
        if self.model_status != "loaded" or fresh:
            return None
        if quality["ok"] is False:
            return {"code": "slow_camera", "message": f"The camera loop is too slow ({quality['fps']} frames/s): close other programs or tabs"}
        recent = list(self._live)[-20:]
        share = sum(1 for f in recent if f[1]) / len(recent) if recent else 0.0
        moving = self._mv_start is not None
        ended = self._mv_ended_at is not None and now - self._mv_ended_at < COACH_SECONDS
        if moving and recent and share < 0.6:
            return {"code": "hand_lost", "message": "Keep your whole hand in view during the movement"}
        if moving and now - self._mv_start > MAX_MOVE_S:
            return {"code": "too_long", "message": "That is taking too long: make the movement once, then stop and hold still"}
        if ended and self._mv_end is not None and now - self._mv_ended_at > 1.0:
            if self._mv_end < MIN_MOVE_S:
                return {"code": "too_fast", "message": "Too fast: slow down and make the whole movement"}
            if self._mv_end > MAX_MOVE_S:
                return {"code": "too_slow", "message": "Too slow: make it a little quicker, in one smooth movement"}
            hint = self._hint
            if hint is not None and now - hint[2] < COACH_SECONDS:
                name = hint[0]
                return {"code": "unclear", "message": f"Not clear enough ({name}? {hint[1]:.2f}, needs {self.threshold:.2f}): "
                        "make it larger and steadier, then hold still", "guess": name, "confidence": hint[1]}
            return {"code": "unclear", "message": "Not recognised: make the movement once, clearly, then hold still"}
        return None

    # ------------------------------------------------------------------ live listening

    def set_live(self, enabled: bool) -> dict:
        self.live_enabled = bool(enabled)
        with self._lock:
            self._live.clear()
            self._live_streak = (None, 0)
        return {"live_listening": self.live_enabled}

    def _live_frame(self, hands, width, height, stamp, now) -> None:
        """Keep the latest frames; now and then hand them to a worker thread. The camera thread only appends."""
        c = self._capture
        if not self.live_enabled or self.model_status != "loaded" or (c is not None and c["phase"] != "done"):
            return
        self._live.append((stamp * 1000.0, hands, width, height))
        if self._live_busy or now < self._live_next or now < self._live_lock_until or len(self._live) < 20:
            return
        if self.capture_quality()["ok"] is False:
            return  # below LOW_FPS movements cannot be told apart anyway; do not steal processor time from detection
        recent = list(self._live)[-20:]
        if sum(1 for f in recent if f[1]) < 12:  # no hand: nothing to listen to
            return
        self._live_busy = True
        self._live_next = now + max(LIVE_INTERVAL_S, 2.0 * (sum(self.live_ms[-5:]) / max(1, len(self.live_ms[-5:]))) / 1000.0)
        threading.Thread(target=self._live_eval, args=(list(self._live),), name="dynamic-live", daemon=True).start()

    def _live_eval(self, frames: list) -> None:
        t0 = self._clock()
        epoch = self.hybrid.epoch if self.hybrid is not None else 0  # a Stop/reset while this runs makes the result stale
        try:
            cfg = load_config()
            buffer = SequenceBuffer(cfg["sequence"])
            for t_ms, hands, width, height in frames:
                buffer.push(t_ms, hands, width, height)
            sequence = buffer.snapshot()
            if sequence is None or len(sequence) < 15:
                self._live_streak = (None, 0)
                return
            prediction, _, _, _ = best_window(sequence, self._loaded.classifier, cfg["router"].min_detected_share,
                                              LIVE_LENGTHS_MS, LIVE_STRIDE_MS, LIVE_RECENT_MS, MIN_FOUND_FRAMES)
            self.live_evals += 1
            if prediction is None or prediction.status.value != "accepted":
                self._live_streak = (None, 0)
                if prediction is not None and prediction.confidence is not None and prediction.label is not None:
                    self._hint = (class_label(prediction.label), float(prediction.confidence), self._clock())
                return
            cls, count = self._live_streak
            count = count + 1 if cls == prediction.label else 1
            self._live_streak = (prediction.label, count)
            if count < LIVE_CONFIRMATIONS:
                return
            now = self._clock()
            self._live_streak = (None, 0)
            self._live_lock_until = now + LIVE_LOCKOUT_S
            with self._lock:
                self._live.clear()
                self.segments += 1
                self.accepted += 1
                self.result_seq += 1
                self._last = _Last("accepted", class_label(prediction.label), prediction.label, prediction.confidence,
                                   "live listening", None, now)
            self._live_log.append((self._clock(), class_label(prediction.label), float(prediction.confidence)))
            self.diagnostics.record_gesture(class_label(prediction.label), prediction.confidence)
            if self.hybrid is not None and self.hybrid.dynamic:
                self.hybrid.on_dynamic_result(int(prediction.label), float(prediction.confidence), self.result_seq, epoch)
            self.events.publish(EventType.DYNAMIC, self.payload())
        except Exception:
            self.errors += 1
            if self.errors <= 3:
                log("dynamic_live_failed", logging.ERROR, exc_info=True)
        finally:
            self.live_ms.append((self._clock() - t0) * 1000.0)
            self.live_ms = self.live_ms[-50:]
            self._live_busy = False

    # ------------------------------------------------------------------ timed capture

    def begin_capture(self, seconds: float) -> dict:
        """Record the next `seconds` of frames and classify them once, whatever the wrist does.

        This bypasses the wrist-movement gate (which cannot see finger gestures) for testing the model itself.
        Shadow only: the result is reported, never turned into a command."""
        if not CAPTURE_MIN_S <= seconds <= CAPTURE_MAX_S:
            raise ValueError(f"seconds must be between {CAPTURE_MIN_S} and {CAPTURE_MAX_S}")
        with self._lock:
            if self._capture is not None and self._capture["phase"] == "recording":
                raise RuntimeError("a capture is already running")
            self._capture = {"id": next(self._capture_ids), "phase": "recording", "seconds": seconds,
                             "frames": [], "ends": self._clock() + seconds}
            return self.capture_info()

    def capture_info(self) -> dict | None:
        c = self._capture
        if c is None:
            return None
        return {k: v for k, v in c.items() if k not in ("frames", "ends")}

    def _capture_frame(self, hands, width, height, stamp, now) -> None:
        c = self._capture
        if c is None or c["phase"] != "recording":
            return
        c["frames"].append((stamp * 1000.0, hands, width, height))
        if now >= c["ends"]:
            frames, c["frames"] = c["frames"], []
            c["phase"] = "classifying"  # about 1 s of work: never on the camera thread, so STOP and frames are not delayed
            threading.Thread(target=self._finish_capture, args=(c, frames), name="dynamic-capture", daemon=True).start()

    def _finish_capture(self, c: dict, frames: list) -> None:
        try:
            c.update(self._classify_capture(frames))
            c["diagnostics"] = self._capture_diagnostics(frames, c)
        except Exception:
            c.update(state="error", label=None, class_id=None, confidence=None, reason="the capture could not be classified")
            self.errors += 1
        watching = self.hybrid is not None and self.hybrid.observing()
        c["command"] = (self.gate.attempt(c["id"], c) if self.gate is not None and not watching
                        else {"executed": False, "action": None, "reason": "Dynamic commands are off."})
        if c["command"]["executed"]:
            self.commands_created += 1
        c["phase"] = "done"
        self.events.publish(EventType.DYNAMIC, self.payload())

    def _classify_capture(self, frames) -> dict:
        base = {"state": "unavailable", "label": None, "class_id": None, "confidence": None, "reason": None,
                "frames": len(frames), "window_ms": None, "hand_frames": sum(1 for f in frames if f[1])}
        if self.model_status != "loaded" or self._loaded is None:
            return {**base, "reason": "the dynamic model is not loaded"}
        cfg = load_config()
        buffer = SequenceBuffer(cfg["sequence"])
        for t_ms, hands, width, height in frames:
            buffer.push(t_ms, hands, width, height)
        sequence = buffer.snapshot()
        if sequence is None or len(sequence) < 5:
            return {**base, "state": "insufficient_data", "reason": "the hand was not followed long enough"}
        prediction, span, tried, item = best_window(sequence, self._loaded.classifier, cfg["router"].min_detected_share)
        if prediction is None:
            return {**base, "state": "insufficient_data", "reason": "hand missing too often"}
        guess = self._closest_class(item)  # for the test page only: the model's nearest class even when it is not accepted
        return {**base, **guess, "state": prediction.status.value, "label": class_label(prediction.label),
                "class_id": prediction.label, "confidence": prediction.confidence, "reason": prediction.reason,
                "window_ms": round(span[1] - span[0]), "windows_tried": tried}

    def _capture_diagnostics(self, frames: list, c: dict) -> dict:
        """What the recording looked like to the model, for finding out why a test failed. Measured, not judged."""
        stamps = np.array([f[0] for f in frames], float)
        hand = np.array([bool(f[1]) for f in frames])
        gaps = np.diff(stamps) if len(stamps) > 1 else np.array([])
        span_s = (stamps[-1] - stamps[0]) / 1000.0 if len(stamps) > 1 else 0.0
        first, last = (int(np.argmax(hand)), len(hand) - 1 - int(np.argmax(hand[::-1]))) if hand.any() else (0, 0)
        sides = collections.Counter(h[0].handedness for f in frames if f[1] for h in [f[1]])
        wrist_dx = None
        xs = [float(f[1][0].landmarks[0][0]) for f in frames if f[1]]  # wrist x, 0..1 across the unmirrored image
        if len(xs) >= 4:
            wrist_dx = round(float(np.mean(xs[-3:]) - np.mean(xs[:3])), 3)
        whole = None
        try:
            buffer = SequenceBuffer(load_config()["sequence"])
            for t_ms, hands, width, height in frames:
                buffer.push(t_ms, hands, width, height)
            sequence = buffer.snapshot()
            if sequence is not None and len(sequence) >= 5 and self._loaded is not None:
                vectors, extra = sequence.features(sequence.start_ms, sequence.end_ms)
                item = DynamicInput(vectors, "dyn-v1", extra["detected_share"], extra["duration_s"], float(sequence.start_ms),
                                    float(sequence.end_ms), np.array([o.t_ms for o in sequence.observations]),
                                    np.array([o.found for o in sequence.observations]), sequence.sequence_id)
                p = self._loaded.classifier.predict(item)
                whole = {"label": class_label(p.label), "confidence": p.confidence, "accepted": p.accepted, "reason": p.reason,
                         "duration_ms": round(sequence.end_ms - sequence.start_ms)}
        except Exception:
            whole = None
        ends = c.get("ends") or self._clock()
        live = [(l, round(conf, 3)) for t, l, conf in self._live_log if ends - c.get("seconds", 3) - 0.5 <= t <= ends + 2.0]
        return {"processing_fps": round(len(frames) / span_s, 1) if span_s > 0 else None, "frames": len(frames),
                "hand_frames": int(hand.sum()), "hand_share": round(float(hand.mean()), 2) if len(hand) else 0.0,
                "hand_span_ms": round(float(stamps[last] - stamps[first])) if hand.any() else 0,
                "gap_median_ms": round(float(np.median(gaps))) if len(gaps) else None,
                "gap_max_ms": round(float(gaps.max())) if len(gaps) else None,
                "handedness": dict(sides), "wrist_dx": wrist_dx, "whole_sequence": whole, "live_detections": live}

    def _closest_class(self, item) -> dict:
        try:
            probabilities = np.asarray(self._loaded.classifier.scorer(item.sequence), float)
            best = int(np.argmax(probabilities))
            return {"closest_label": class_label(int(self._loaded.classifier.classes[best])),
                    "closest_confidence": float(probabilities[best])}
        except Exception:
            return {"closest_label": None, "closest_confidence": None}

    # ------------------------------------------------------------------ reporting

    def capture_quality(self) -> dict:
        """How fast frames really arrive (their own timestamps over the last second) and whether that is enough."""
        stamps = [f[0] for f in list(self._live)[-40:]]
        if len(stamps) < 5 or stamps[-1] <= stamps[0]:
            return {"fps": None, "ok": None}
        recent = [t for t in stamps if t >= stamps[-1] - 1500.0]
        if len(recent) < 3:
            return {"fps": None, "ok": None}
        fps = (len(recent) - 1) * 1000.0 / (recent[-1] - recent[0])
        return {"fps": round(fps, 1), "ok": fps >= LOW_FPS}

    def payload(self, routing=None, now: float | None = None) -> dict:
        now = self._clock() if now is None else now
        last = self._last
        held = last is not None and now - last.at <= HOLD_SECONDS
        route = routing.route.value if routing else "none"
        if self.model_status == "loading":
            state = "loading"
        elif self.model_status != "loaded":
            state = "unavailable"
        elif routing is not None and routing.route is Route.DYNAMIC and routing.reason == "collecting":
            state = "collecting"
        elif held:
            state = last.status
        else:
            state = "idle"
        return {
            "shadow": True,
            "command_enabled": bool(self.gate and self.gate.enabled),
            "model": self.model_status,
            "route": route,
            "route_reason": routing.reason if routing else None,
            "movement": routing.state.value if routing else None,
            "state": state,
            "class_id": last.class_id if held else None,
            "label": last.label if held else None,
            "confidence": last.confidence if held else None,
            "threshold": self.threshold,
            "age_s": round(now - last.at, 2) if held else None,
            "would_mask_static": bool(routing and not routing.static_allowed),
            "segments": self.segments,
            "accepted": self.accepted,
            "capture": self.capture_info(),
            "live_listening": self.live_enabled,
            "result_seq": self.result_seq,
            "capture_quality": self.capture_quality(),
            "coach": self.coach(now),
            "interaction": self.hybrid.state() if self.hybrid is not None else None,
        }

    def _publish(self, routing, now: float) -> None:
        payload = self.payload(routing, now)
        c = payload["capture"]
        signature = (payload["route"], payload["state"], payload["label"], payload["movement"], c and (c["id"], c["phase"]),
                     payload["capture_quality"]["ok"], payload["coach"] and payload["coach"]["code"])
        if signature == self._signature and now - self._published_at < PUBLISH_INTERVAL:
            return
        self._signature, self._published_at = signature, now
        self.events.publish(EventType.DYNAMIC, payload)

    def status(self) -> dict:
        snap = self.diagnostics.snapshot()
        p = sorted(self.predict_ms)
        f = sorted(self.frame_ms)
        return {
            "shadow": True, "command_enabled": bool(self.gate and self.gate.enabled), "model": self.model_status,
            "detail": self.model_detail, "model_sha256": self.model_sha256, "threshold": self.threshold,
            "classes": "class_01..class_27 (dataset numbers; no verified names)",
            "live_listening": self.live_enabled, "live_evaluations": self.live_evals,
            "live_eval_ms": {"n": len(self.live_ms), "median": sorted(self.live_ms)[len(self.live_ms) // 2] if self.live_ms else None},
            "frames": self.frames, "segments_classified": self.segments, "accepted": self.accepted,
            "frames_that_would_mask_static": self.would_mask_frames,
            "commands_created": self.commands_created, "errors": self.errors,
            "segment_latency_ms": {"n": len(p), "median": p[len(p) // 2] if p else None,
                                   "max": p[-1] if p else None},
            "frame_overhead_ms": {"n": len(f), "median": f[len(f) // 2] if f else None,
                              "p95": f[int(len(f) * 0.95)] if f else None, "max": f[-1] if f else None},
            "diagnostics": snap.as_dict(),
        }
