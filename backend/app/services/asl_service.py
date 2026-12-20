"""Pretrained ASL recognition. Active only while a person has switched it on (the ASL context).

Frames go to a sandboxed Holistic worker instead of the hand detector, so only one landmark model runs at a time.
Nothing here sends a robot command: ASL results are events for display and the humanoid only.
"""

from __future__ import annotations

import base64
import io
import json
import re
import statistics
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.api.websocket.manager import EventManager
from app.core.logging import log
from app.schemas.events import EventType
from gesturecontrol.asl.segmenter import END_GAP_MS, Segmenter
from gesturecontrol.vision.hand_landmarker import DetectedHand

DUMP_DIR = Path(__file__).resolve().parents[3] / "results" / "asl_segments"

THRESHOLD = 0.5  # the standalone test's default; the real accuracy at this value is still unmeasured
CANDIDATES = ["hello", "bye", "thankyou", "please", "yes", "no", "wait", "go", "water", "food", "happy", "sad",
              "sleep", "open", "close"]


@dataclass
class Counters:
    segments: int = 0
    accepted: int = 0
    rejected_low_confidence: int = 0
    rejected_too_short: int = 0
    frames: int = 0
    extract_ms: list[float] = field(default_factory=list)
    infer_ms: list[float] = field(default_factory=list)
    gaps_ms: list[float] = field(default_factory=list)


class AslService:
    def __init__(self, events: EventManager, factory: Callable | None = None):
        self.events = events
        self._factory = factory
        self.wanted = False
        self.state = "off"      # off | starting | ready | error
        self.error: str | None = None
        self.last: dict | None = None
        self.counters = Counters()
        self._worker = None
        self._segmenter = Segmenter()
        self._lock = threading.Lock()
        self._last_frame_ms: float | None = None
        self._started = 0.0
        self._starting = False
        self.phase = "waiting"          # waiting | signing | deciding: what the page tells the person to do
        self.target: str | None = None   # the word the person says they are signing (set by the ASL Test page)
        self.record = False              # save landmark NUMBERS (no images) of each sign for offline diagnosis

    def _make(self):
        if self._factory:
            return self._factory()
        from gesturecontrol.asl.client import AslWorker
        return AslWorker()

    # --- control (API thread) ---
    def activate(self) -> dict:
        with self._lock:
            self.wanted, self.error = True, None
            self.state = "starting" if self._worker is None else "ready"
            self.counters, self.last = Counters(), None
        return self.status()

    def deactivate(self) -> dict:
        with self._lock:
            self.wanted = False
            if self.state != "error":
                self.state = "off"
        return self.status()

    def status(self) -> dict:
        c = self.counters
        seconds = max(time.perf_counter() - self._started, 1e-6) if self._started else 0.0
        return {"active": self.wanted, "state": self.state, "phase": self.phase, "error": self.error,
                "hand_gestures_paused": self.wanted, "threshold": THRESHOLD, "last": self.last,
                "segments": c.segments, "accepted": c.accepted,
                "rejected_low_confidence": c.rejected_low_confidence, "rejected_too_short": c.rejected_too_short,
                "processing_fps": round(c.frames / seconds, 1) if seconds and c.frames else None,
                "extract_ms": round(statistics.median(c.extract_ms), 1) if c.extract_ms else None,
                "inference_ms": round(statistics.median(c.infer_ms), 1) if c.infer_ms else None,
                "max_frame_gap_ms": round(max(c.gaps_ms), 0) if c.gaps_ms else None}

    # --- session thread ---
    def set_target(self, word: str | None, record: bool) -> dict:
        self.target = word if word and re.fullmatch(r"[a-zA-Z]{1,30}", word) else None
        self.record = bool(record)
        return self.status()

    def _start_worker(self) -> None:
        try:
            worker = self._make()
            with self._lock:
                if not self.wanted:
                    worker.close()
                    return
                self._worker = worker
                self._segmenter.reset()
                self._started, self._last_frame_ms = time.perf_counter(), None
                self.state = "ready"
        except Exception as error:
            log("asl_failed", error=type(error).__name__)
            with self._lock:
                self.wanted, self.state = False, "error"
                self.error = f"{type(error).__name__}: {str(error)[:300]}"
        finally:
            self._starting = False
            self._publish()

    def process(self, frame, now_ms: float) -> list[DetectedHand] | None:
        """One camera frame while ASL is on. Returns the hands to draw, or None while the worker is still starting
        (the hand pipeline keeps the camera alive meanwhile). Never raises: a failed worker turns ASL off."""
        if self._worker is None:
            if not self._starting:
                self._starting = True
                self.state = "starting"
                self._publish()
                threading.Thread(target=self._start_worker, name="gestro-asl-start", daemon=True).start()
            return None
        try:
            c = self.counters
            if self._last_frame_ms is not None:
                c.gaps_ms.append(now_ms - self._last_frame_ms)
                del c.gaps_ms[:-300]
            self._last_frame_ms = now_ms
            reply = self._worker.frame(frame, now_ms)
            c.frames += 1
            c.extract_ms.append(reply["ms"])
            del c.extract_ms[:-300]
            segment = self._segmenter.update(now_ms, reply["hands"])
            if segment is not None:
                self.phase = "deciding"
                self._publish()
                self._finish(segment)
                self.phase = "waiting"
                self._publish()
            elif (self._segmenter.active and self.phase != "signing") or (not self._segmenter.active and self.phase == "signing"):
                self.phase = "signing" if self._segmenter.active else "waiting"
                self._publish()
            return [DetectedHand(side, 1.0, np.array(points, np.float32), None)
                    for side, points in (("Left", reply.get("lh")), ("Right", reply.get("rh"))) if points]
        except Exception as error:
            log("asl_failed", error=type(error).__name__)
            self.release()
            with self._lock:
                self.wanted, self.state = False, "error"
                self.error = f"{type(error).__name__}: {str(error)[:300]}"
            self._publish()
            return None

    def _finish(self, segment) -> None:
        c = self.counters
        c.segments += 1
        base = {"duration_ms": round(segment.duration_ms), "frames": segment.frames, "category": "asl",
                "source": "pretrained_asl", "threshold": THRESHOLD}
        if segment.reason == "too_short":
            c.rejected_too_short += 1
            self.last = {**base, "status": "rejected", "reason": "too_short", "id": None, "confidence": None,
                         "top": [], "inference_ms": None}
            self._publish()
            return
        start = time.perf_counter()
        reply = self._worker.predict(segment.frames, dump=self.record)
        if self.record and "landmarks" in reply:
            self._save(reply)
        compute = (time.perf_counter() - start) * 1000
        top = [{"id": w, "confidence": round(p, 3)} for w, p in reply["top"]]
        c.infer_ms.append(reply["ms"])
        if not top:
            c.rejected_too_short += 1
            self.last = {**base, "status": "rejected", "reason": "no_usable_landmarks", "id": None,
                         "confidence": None, "top": [], "inference_ms": None}
        elif top[0]["confidence"] >= THRESHOLD:
            c.accepted += 1
            self.last = {**base, "status": "accepted", "reason": None, "id": top[0]["id"],
                         "confidence": top[0]["confidence"], "top": top, "inference_ms": round(reply["ms"], 1),
                         "latency_ms": round(compute, 1), "end_wait_ms": END_GAP_MS}
        else:
            c.rejected_low_confidence += 1
            self.last = {**base, "status": "rejected", "reason": "low_confidence", "id": top[0]["id"],
                         "confidence": top[0]["confidence"], "top": top, "inference_ms": round(reply["ms"], 1),
                         "latency_ms": round(compute, 1), "end_wait_ms": END_GAP_MS}
        self._publish()

    def _save(self, reply: dict) -> None:
        """Landmark numbers of one sign and what the model said, so a failure can be analysed offline. No images."""
        try:
            DUMP_DIR.mkdir(parents=True, exist_ok=True)
            frames = np.load(io.BytesIO(base64.b64decode(reply["landmarks"])))
            name = f"{time.strftime('%Y%m%d_%H%M%S')}_{self.counters.segments:03d}_{self.target or 'untargeted'}.npz"
            np.savez_compressed(DUMP_DIR / name, landmarks=frames, ts=np.array(reply["ts"]), target=self.target or "",
                                top=json.dumps(reply["top"]))
        except Exception as error:  # diagnosis must never break recognition
            log("asl_dump_failed", error=type(error).__name__)

    def idle(self) -> None:
        """ASL is off: make sure no Holistic worker keeps running."""
        if self._worker is not None:
            self.release()
        return None

    def release(self) -> None:
        worker, self._worker = self._worker, None
        if worker is not None:
            try:
                worker.close()
            except Exception:
                pass
        self._segmenter.reset()

    def _publish(self) -> None:
        self.events.publish(EventType.ASL, self.status())
