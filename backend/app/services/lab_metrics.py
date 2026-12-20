"""What a guided trial measured, and the totals over many trials. No I/O.

Frame scoring is the existing gesturecontrol.vision.guided.score_trial. The
command results come from a private copy of the command engine, so the real
robot cannot show the participant what was recognised.
"""

from __future__ import annotations

import csv
import io
import statistics
from collections import Counter
from dataclasses import dataclass

from app.api.websocket.manager import EventManager
from app.core.behaviour import Behaviour, load_behaviour
from app.schemas.prediction import Prediction
from app.services.command_service import CommandService
from app.services.robot_state_service import RobotStateService

NO_COMMAND_KINDS = ("quiet", "no_hand", "observe")


def command_gestures(behaviour: Behaviour | None = None) -> list[str]:
    """The model's labels that have a robot action, in configuration order. The pointing directions are not
    model classes and are not measured here."""
    return [k for k, v in (behaviour or load_behaviour()).mapping.items() if v and not k.startswith("point_")]


def expected_commands(kind: str, expected: tuple[str, ...], behaviour: Behaviour) -> list[str]:
    commands = [behaviour.mapping.get(label) for label in expected]
    if kind == "gesture":
        return [commands[0]]
    if kind == "two":  # two hands act only when they agree; the Stop gesture always wins
        if "stop" in commands:
            return ["stop"]
        return [commands[0]] if len(set(commands)) == 1 else []
    if kind == "transition":
        return commands
    return []


class ShadowEngine:
    """The real command engine on a robot nobody sees, prepared so that the
    expected command is possible (Continue needs a paused robot, and so on)."""

    def __init__(self, commands: list[str], behaviour: Behaviour | None = None):
        # Recognition is what is measured, so a held gesture counts once, without the hold-to-move repeats.
        self.behaviour = (behaviour or load_behaviour()).model_copy(update={"hold_to_repeat": frozenset(), "destination_gestures": {}})
        self.now = 0.0
        self.robot = RobotStateService(self.behaviour, clock=lambda: self.now)
        self.engine = CommandService(self.robot, EventManager(), clock=lambda: self.now)
        first = commands[0] if commands else None
        if first == "home":
            self.robot.perform("forward")
        if first in ("pause", "resume_pause"):
            self.robot.perform("start")
        if first == "resume_pause":
            self.robot.perform("pause")

    def frame(self, predictions: list[Prediction], now: float) -> dict | None:
        """The command issued on this frame, if any."""
        self.now = now
        already_stopped = self.robot.status().state == "stopped"
        decision = self.engine.process(predictions)
        self.robot.tick()
        if decision.kind == "stop":
            return None if already_stopped else {"command": "stop", "accepted": True,
                                                 "gesture": decision.gesture}
        if decision.kind in ("executed", "refused"):
            return {"command": decision.command, "accepted": decision.kind == "executed",
                    "gesture": decision.gesture}
        return None


def frame_command(predictions: list[Prediction], behaviour: Behaviour) -> str | None:
    """What one frame on its own asks for: no holding, no cooldown, no release."""
    commands = {behaviour.mapping.get(p.label) for p in predictions if p.status == "recognized"}
    commands.discard(None)
    if "stop" in commands:
        return "stop"
    return commands.pop() if len(commands) == 1 else None


def raw_commands(per_frame: list[str | None]) -> list[str]:
    """A controller with no stabilising: it acts whenever the frame's command changes."""
    return [now for before, now in zip([None, *per_frame], per_frame) if now and now != before]


def percentile(values: list[float], share: float) -> float | None:
    """Linear interpolation between the closest ranks."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * share
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return round(ordered[low] + (ordered[high] - ordered[low]) * (position - low), 1)


@dataclass
class Frame:
    results: list  # Recognition per hand, largest first
    predictions: list[Prediction]
    captured: float
    done: float


def _name(result) -> str:
    if result.status == "invalid":
        return "invalid"
    return "uncertain" if result.status == "uncertain" else result.label


def measure_trial(trial, frames: list[Frame], duration: float,
                  behaviour: Behaviour | None = None) -> dict:
    """Everything recorded about one trial. Labels, scores and times only."""
    from gesturecontrol.vision.guided import score_trial

    behaviour = behaviour or load_behaviour()
    scored = score_trial(trial, [frame.results for frame in frames])
    wanted = expected_commands(trial.kind, trial.expected, behaviour)
    shadow = ShadowEngine(wanted, behaviour)
    issued, first_seen, per_frame, processing = [], {}, [], []
    for frame in frames:
        now_command = frame_command(frame.predictions, behaviour)
        per_frame.append(now_command)
        first_seen.setdefault(now_command, frame.captured)
        processing.append(round((frame.done - frame.captured) * 1000, 1))
        done = shadow.frame(frame.predictions, frame.done)
        if done:
            since = first_seen.get(done["command"], frame.captured)
            issued.append({**done, "latency_ms": round((frame.done - since) * 1000, 1)})
    raw = raw_commands(per_frame)

    seen = ["+".join(_name(r) for r in f.results) or "no hand" for f in frames]
    majority = Counter(seen).most_common(1)[0][0] if seen else None
    scores = [f.results[0].score for f, name in zip(frames, seen)
              if name == majority and f.results and f.results[0].status != "invalid"]
    changes = sum(a != b for a, b in zip(seen, seen[1:]))

    success = raw_success = None
    if trial.kind == "gesture":
        success = [c["command"] for c in issued] == wanted and issued[0]["accepted"]
        raw_success = raw == wanted
    elif wanted:
        success = [c["command"] for c in issued] == wanted
        raw_success = raw == wanted
    else:
        success, raw_success = not issued, not raw

    verdict = scored["verdict"]
    if trial.kind in NO_COMMAND_KINDS or (trial.kind == "two" and not wanted):
        verdict = "passed" if not issued else "false_command"
    elif trial.kind == "transition":
        verdict = "passed" if success else "failed"
    command_latency = next((c["latency_ms"] for c in issued
                            if wanted and c["command"] == wanted[0] and c["accepted"]), None)
    return {
        "kind": trial.kind, "title": trial.title, "expected": list(trial.expected),
        "expected_commands": wanted, "requested_hand": trial.hand, "verdict": verdict,
        "predicted": majority, "score": round(statistics.median(scores), 3) if scores else None,
        "frames": len(frames), "outcomes": scored["outcomes"], "sequence": scored["sequence"],
        "handedness": scored["handedness"], "commands": issued, "raw_commands": raw,
        "command_success": success, "raw_success": raw_success,
        "command_latency_ms": command_latency,
        # A hand that was never seen has no stability to speak of.
        "stability": round(seen.count(majority) / len(seen), 3)
        if seen and majority != "no hand" else None,
        "label_changes": changes, "duration_s": round(duration, 2),
        "fps": round(len(frames) / duration, 1) if duration > 0 else None,
        "processing_ms": processing,
    }


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def _counts(trials: list[dict]) -> dict:
    verdicts = Counter(t["verdict"] for t in trials)
    frames = sum(t["frames"] for t in trials)
    correct_frames = sum(t["outcomes"].get("correct", 0) for t in trials)
    return {
        "trials": len(trials),
        **{name: verdicts.get(name, 0) for name in
           ("correct", "incorrect", "rejected", "missed", "invalid")},
        "accuracy": _rate(verdicts.get("correct", 0), len(trials)),
        "rejection_rate": _rate(verdicts.get("rejected", 0), len(trials)),
        "missed_rate": _rate(verdicts.get("missed", 0), len(trials)),
        "frames": frames, "correct_frames": correct_frames,
        "rejected_frames": sum(t["outcomes"].get("rejected", 0) for t in trials),
        "missed_frames": sum(t["outcomes"].get("missed", 0) for t in trials),
        "frame_accuracy": _rate(correct_frames, frames),
    }


def summarize(sessions: list[dict]) -> dict:
    """Totals over the valid trials of the given sessions. None means not measured."""
    everything = [t for s in sessions for t in s["trials"]]
    valid = [t for t in everything if t["status"] == "valid"]
    gestures = [t for t in valid if t["kind"] == "gesture"]
    negative = [t for t in valid if not t["expected_commands"]]
    measured = [s for s in sessions if any(t["status"] == "valid" for t in s["trials"])]
    others = [t for t in valid if t["kind"] != "gesture"]
    minutes = sum(t["duration_s"] for t in negative) / 60
    stable_false = sum(len(t["commands"]) for t in negative)
    raw_false = sum(len(t["raw_commands"]) for t in negative)
    latencies = [t["command_latency_ms"] for t in gestures if t["command_latency_ms"] is not None]
    processing = [value for t in valid for value in t["processing_ms"]]
    seconds = sum(t["duration_s"] for t in valid)
    stability = [t["stability"] for t in gestures if t["stability"] is not None]
    wrong = Counter((t["expected"][0], t["predicted"]) for t in gestures
                    if t["verdict"] == "incorrect")

    def controller(success: str, false: int) -> dict:
        return {
            "gesture_success": sum(bool(t[success]) for t in gestures),
            "gesture_trials": len(gestures),
            "success_rate": _rate(sum(bool(t[success]) for t in gestures), len(gestures)),
            "false_activations": false,
            "false_per_minute": round(false / minutes, 2) if minutes else None,
        }

    return {
        "sessions": len(measured),
        "participants": len({s["participant"] for s in measured}),
        "valid_trials": len(valid),
        "excluded": dict(Counter(t["exclusion_reason"] for t in everything
                                 if t["status"] == "excluded")),
        "aborted": sum(len(s["aborted"]) for s in sessions),
        "gestures": _counts(gestures),
        "per_gesture": {label: _counts([t for t in gestures if t["expected"][0] == label])
                        for label in sorted({t["expected"][0] for t in gestures})},
        "by_hand": {side: _counts([t for t in gestures if t["requested_hand"] == side])
                    for side in ("Left", "Right")},
        "confusions": [{"expected": e, "predicted": p, "trials": n}
                       for (e, p), n in wrong.most_common()],
        "stabilized": controller("command_success", stable_false),
        "raw": controller("raw_success", raw_false),
        "no_command_minutes": round(minutes, 2),
        "stability": round(statistics.mean(stability), 3) if stability else None,
        "fps": round(sum(t["frames"] for t in valid) / seconds, 1) if seconds else None,
        "processing_ms": {"median": percentile(processing, 0.5), "p95": percentile(processing, 0.95),
                          "frames": len(processing)},
        "command_latency_ms": {"median": percentile(latencies, 0.5),
                               "p95": percentile(latencies, 0.95), "commands": len(latencies)},
        "reliability": [{"title": t["title"], "kind": t["kind"], "verdict": t["verdict"],
                         "expected": t["expected_commands"],
                         "issued": [c["command"] for c in t["commands"]],
                         "passed": bool(t["command_success"])} for t in others],
    }


COLUMNS = (
    "data_type", "session_id", "participant", "purpose", "lighting", "background", "distance",
    "notes", "trial_number", "repetition", "kind", "title", "expected", "requested_hand", "status",
    "exclusion_reason", "verdict", "predicted", "score", "frames", "correct_frames",
    "incorrect_frames", "rejected_frames", "missed_frames", "stability", "commands", "raw_commands",
    "command_success", "raw_success", "command_latency_ms", "processing_median_ms",
    "processing_p95_ms", "fps", "recorded_at")


def _safe(value):
    """A spreadsheet must not read typed text as a formula."""
    if isinstance(value, str) and value[:1] in "=+-@\t\r":
        return "'" + value
    return "" if value is None else value


def to_csv(rows: list[dict], columns: tuple[str, ...]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows([_safe(row.get(column)) for column in columns] for row in rows)
    return buffer.getvalue()


def trial_rows(sessions: list[dict]) -> list[dict]:
    rows = []
    for session in sessions:
        for t in session["trials"]:
            rows.append({
                **t, **session["conditions"], "data_type": "live_guided",
                "session_id": session["session_id"], "participant": session["participant"],
                "purpose": session["purpose"], "trial_number": t["number"],
                "expected": "+".join(t["expected"]),
                "commands": " ".join(c["command"] for c in t["commands"]),
                "raw_commands": " ".join(t["raw_commands"]),
                **{f"{name}_frames": t["outcomes"].get(name, 0)
                   for name in ("correct", "incorrect", "rejected", "missed")},
                "processing_median_ms": percentile(t["processing_ms"], 0.5),
                "processing_p95_ms": percentile(t["processing_ms"], 0.95),
            })
    return rows


def verify_mappings(behaviour: Behaviour | None = None) -> list[dict]:
    """Each gesture, held on scripted frames, through the real engine. No camera."""
    behaviour = behaviour or load_behaviour()
    rows = []
    for label in command_gestures(behaviour):
        command = behaviour.mapping[label]
        shadow = ShadowEngine([command], behaviour)
        before = shadow.robot.status()
        shown = [Prediction(status="recognized", label=label, score=0.95, accepted=True)]
        issued, states = [], []
        for frame in range(90):  # three seconds at 30 frames a second, held throughout
            done = shadow.frame(shown, (frame + 1) / 30)
            if done:
                issued.append(done)
                states.append(str(shadow.robot.status().state))
                after = shadow.robot.status()
        passed = [c["command"] for c in issued] == [command] and issued[0]["accepted"]
        changed = [] if not issued else [
            name for name in ("state", "speed", "muted", "position", "heading")
            if getattr(before, name) != getattr(after, name)]
        rows.append({"gesture": label, "command": command, "times_issued": len(issued),
                     "state_before": str(before.state),
                     "state_after": states[0] if states else str(before.state),
                     "changed": changed, "passed": bool(passed)})
    return rows
