"""The guided test: plan, countdown, recording, confirmation and local storage.

The camera thread calls `observe` once per frame; the browser calls the rest.
A trial is judged only after the participant has said whether it was performed
as asked, and its result is not shown before that. Sessions are saved as JSON
(labels, scores and times; never pictures or landmarks).
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from app.core.behaviour import load_behaviour
from app.core.exceptions import InvalidStateTransition
from app.core.logging import log
from app.schemas.common import utcnow
from app.schemas.lab import GuidedSetup
from app.services import lab_metrics as metrics

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "configs" / "testing_lab.json"
SIDES = {"Left": ("Left",), "Right": ("Right",), "both": ("Right", "Left")}


def build_trials(setup: GuidedSetup, seed: int) -> list[tuple[object, int]]:
    """(trial, repetition) in order. Reuses the plan of the command line test."""
    from gesturecontrol.vision import guided

    hands = SIDES[setup.hands]
    labels = setup.gestures or metrics.command_gestures()
    gestures = [(trial, repetition + 1)
                for repetition in range(setup.repetitions)
                for trial in guided.build_plan(hands, only=labels)]
    if setup.shuffle:
        random.Random(seed).shuffle(gestures)
    if not setup.include_reliability:
        return gestures
    extras = [t for t in guided.build_plan(hands) if t.kind != "gesture"]
    extras.append(guided.Trial("observe", "unknown shape",
                               "make a hand shape that is not in the gesture guide, and hold it"))
    return gestures + [(trial, 1) for trial in extras]


class LabService:
    def __init__(self, model, folder: Path | None = None,
                 clock: Callable[[], float] = time.perf_counter):
        self.model, self._clock = model, clock
        self.settings = json.loads(CONFIG.read_text(encoding="utf-8"))
        self.folder = Path(folder) if folder else ROOT / self.settings["results_folder"]
        self._lock = threading.RLock()
        self.session: dict | None = None
        self._plan: list = []
        self._index = 0
        self.phase = "none"  # none, ready, countdown, recording, confirm, finished
        self.paused = False
        self._since = 0.0
        self._frames: list[metrics.Frame] = []
        self._pending: dict | None = None
        self.notice: str | None = None  # why the last trial was not kept

    # --- what the camera thread uses -------------------------------------------------

    @property
    def holds_gestures(self) -> bool:
        """While a session is open, gestures do not drive the real robot."""
        return self.phase not in ("none", "finished")

    def observe(self, results: list, predictions: list, captured: float | None) -> None:
        """`results` are the recognizer's, largest hand first."""
        with self._lock:
            now = self._clock()
            self._advance(now)
            if self.phase == "recording" and not self.paused:
                self._frames.append(metrics.Frame(
                    list(results), list(predictions), now if captured is None else captured, now))

    def interrupted(self, reason: str) -> None:
        """The camera stopped or failed: a trial in progress is not an outcome."""
        with self._lock:
            if self.phase in ("countdown", "recording"):
                self._abort(reason)

    # --- time ------------------------------------------------------------------------

    def _record_seconds(self) -> float:
        trial = self._plan[self._index][0]
        key = "gesture_record_s" if trial.kind in ("gesture", "two", "transition") \
            else "no_command_record_s"
        return self.settings[key]

    def _advance(self, now: float) -> None:
        if self.paused:
            return
        if self.phase == "countdown" and now - self._since >= self.settings["countdown_s"]:
            self.phase, self._frames = "recording", []
            self._since += self.settings["countdown_s"]
        if self.phase == "recording" and now - self._since >= self._record_seconds():
            duration = self._record_seconds()
            # Frames that stop early would pass for missed detections.
            if not self._frames or self._frames[-1].done < self._since + duration - 1.0:
                self._abort("the camera did not send frames for the whole trial")
                return
            self._pending = metrics.measure_trial(self._plan[self._index][0], self._frames,
                                                  duration)
            self._frames, self.phase = [], "confirm"

    # --- what the browser uses -------------------------------------------------------

    def create(self, setup: GuidedSetup) -> None:
        with self._lock:
            if self.holds_gestures:
                raise InvalidStateTransition("End the open session first.")
            seed = random.randrange(1_000_000)
            self._plan = build_trials(setup, seed)
            details = self.model.adapter().details
            behaviour = load_behaviour()
            self.session = {
                "session_id": f"{utcnow():%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}",
                "participant": setup.participant, "purpose": setup.purpose,
                "conditions": setup.conditions.model_dump(),
                "setup": {**setup.model_dump(exclude={"participant", "purpose", "conditions"}),
                          "seed": seed},
                "model": {"name": details.name, "version": details.version,
                          "threshold": details.threshold},
                "engine": {name: getattr(behaviour, name) for name in
                           ("stable_frames", "stable_ms", "release_frames", "release_ms",
                            "cooldown_ms")},
                "started_at": utcnow().isoformat(), "planned_trials": len(self._plan),
                "trials": [], "aborted": [], "skipped": [],
            }
            self._index, self.phase, self.paused = 0, "ready", False
            self._pending, self.notice = None, None

    def _require(self, *phases: str) -> None:
        self._advance(self._clock())
        if self.phase not in phases or self.paused:
            raise InvalidStateTransition("That is not possible at this point of the test.",
                                         {"phase": self.phase, "paused": self.paused})

    def start_trial(self) -> None:
        with self._lock:
            self._require("ready")
            self.phase, self._since, self.notice = "countdown", self._clock(), None

    def _abort(self, reason: str) -> None:
        trial = self._plan[self._index][0]
        self.session["aborted"].append({"title": trial.title, "reason": reason,
                                        "at": utcnow().isoformat()})
        self.phase, self._frames, self._pending = "ready", [], None
        self.notice = f"The trial was not recorded: {reason}. Do it again."
        self._save()

    def pause(self) -> None:
        with self._lock:
            self._require("ready", "countdown", "recording", "confirm")
            if self.phase in ("countdown", "recording"):
                self._abort("paused during the trial")
            self.paused = True

    def resume(self) -> None:
        with self._lock:
            if not (self.paused and self.holds_gestures):
                raise InvalidStateTransition("The test is not paused.")
            self.paused = False

    def confirm(self, performed: bool, reason: str | None, note: str) -> None:
        with self._lock:
            self._require("confirm")
            trial, repetition = self._plan[self._index]
            self.session["trials"].append({
                **self._pending, "number": len(self.session["trials"]) + 1,
                "repetition": repetition, "status": "valid" if performed else "excluded",
                "exclusion_reason": None if performed else reason,
                "exclusion_note": "" if performed else note, "recorded_at": utcnow().isoformat()})
            self._pending, self.phase = None, "ready"
            if performed:
                self._next()
            else:
                self.notice = "Excluded with its reason. The same trial comes again."
            self._save()

    def skip(self, note: str = "") -> None:
        with self._lock:
            self._require("ready")
            self.session["skipped"].append({"title": self._plan[self._index][0].title,
                                            "note": note, "at": utcnow().isoformat()})
            self._next()
            self._save()

    def _next(self) -> None:
        self._index += 1
        if self._index >= len(self._plan):
            self.phase = "finished"

    def end(self) -> None:
        with self._lock:
            if self.phase == "none":
                return
            if self.phase in ("countdown", "recording", "confirm"):
                self._abort("the session was ended")
            self.phase, self.paused, self.notice = "finished", False, None
            self.session["ended_at"] = utcnow().isoformat()
            self._save()

    def state(self) -> dict:
        with self._lock:
            now = self._clock()
            if self.phase != "none":
                self._advance(now)
            if self.session is None:
                return {"phase": "none", "paused": False, "session": None, "trial": None,
                        "index": 0, "total": 0, "remaining_s": None, "duration_s": None,
                        "results": [], "notice": None}
            trial = repetition = remaining = duration = None
            if self.holds_gestures:
                trial, repetition = self._plan[self._index]
                if self.phase in ("countdown", "recording"):
                    duration = self.settings["countdown_s"] if self.phase == "countdown" \
                        else self._record_seconds()
                    remaining = round(max(0.0, duration - (now - self._since)), 1)
            return {
                "phase": self.phase, "paused": self.paused, "notice": self.notice,
                "index": self._index, "total": len(self._plan),
                "remaining_s": remaining, "duration_s": duration,
                "session": {name: self.session[name] for name in
                            ("session_id", "participant", "purpose", "conditions", "setup")},
                "trial": None if trial is None else {
                    "kind": trial.kind, "title": trial.title, "instruction": trial.instruction,
                    "expected": list(trial.expected), "hand": trial.hand,
                    "repetition": repetition},
                # Confirmed trials only; a pending one stays hidden.
                "results": [{k: v for k, v in t.items() if k not in ("processing_ms", "sequence")}
                            for t in self.session["trials"]],
            }

    # --- storage and results ---------------------------------------------------------

    def _save(self) -> None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / f"session_{self.session['session_id']}.json"
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self.session, indent=1), encoding="utf-8")
            temporary.replace(path)
        except OSError:
            log("lab_save_failed", logging.ERROR, exc_info=True)
            self.notice = "The results could not be saved to disk. Export them before closing."

    def sessions(self, purpose: str) -> list[dict]:
        """Saved sessions of one purpose. Development and evaluation are never mixed."""
        found = {}
        for path in sorted(self.folder.glob("session_*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                found[data["session_id"]] = data
            except (OSError, ValueError, KeyError):
                log("lab_session_unreadable", logging.WARNING, file=path.name)
        if self.session:  # the memory copy is never older than the file
            with self._lock:
                found[self.session["session_id"]] = json.loads(json.dumps(self.session))
        return [s for _, s in sorted(found.items()) if s["purpose"] == purpose]
