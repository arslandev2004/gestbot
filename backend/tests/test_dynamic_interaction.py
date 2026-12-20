"""Controlled dynamic command testing and the unified registry: off by default, STOP first, no duplicates."""

from __future__ import annotations

import json

import pytest

from app.api.websocket.manager import EventManager
from app.services import gesture_catalogue as gc
from app.services.dynamic_commands import DynamicCommandGate
from app.services.gesture_registry import build_registry, validate_actions
from app.services.robot_state_service import NAMES, RobotStateService
from gesturecontrol.vision.config import REPOSITORY


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def parts():
    clock = Clock()
    robot = RobotStateService(clock=clock)
    gate = DynamicCommandGate(robot, EventManager(8, 4, 1.0), clock=clock)
    return clock, robot, gate


def result(class_id=12, confidence=0.9, state="accepted"):
    return {"state": state, "class_id": class_id, "confidence": confidence}


def test_off_by_default_and_a_result_does_nothing(parts):
    _, robot, gate = parts
    assert gate.enabled is False and gate.classes == set()
    out = gate.attempt(1, result())
    assert out["executed"] is False and robot.status().last_action is None


def test_enabling_requires_a_mapped_reliable_gesture(parts):
    _, _, gate = parts
    out = gate.configure(True, [12])
    assert out["enabled"] and out["classes"] == [12]
    for refused in (3, 1, 21, 99):  # no robot action / unreliable / experimental / unknown
        assert gate.configure(True, [refused])["enabled"] is False
        assert str(refused) in gate.configure(True, [refused])["refused"]
    assert gate.configure(True, [])["enabled"] is False


def test_an_enabled_accepted_gesture_runs_the_mapped_command_once(parts):
    clock, robot, gate = parts
    gate.configure(True, [12])
    first = gate.attempt(1, result())
    assert first["executed"] and first["action"] == "greet"
    assert robot.status().last_action.source == "dynamic_gesture" and robot.status().last_action.command == "greet"
    assert gate.attempt(1, result())["executed"] is False  # the same capture can never run twice
    clock.t += 0.1
    assert "busy" in gate.attempt(2, result())["reason"] or "cooldown" in gate.attempt(2, result())["reason"]


def test_low_confidence_rejected_and_wrong_class_not_sent(parts):
    _, robot, gate = parts
    gate.configure(True, [12])
    assert gate.attempt(1, result(confidence=0.5))["executed"] is False
    assert gate.attempt(2, result(state="low_confidence", confidence=0.6))["executed"] is False
    assert gate.attempt(3, result(class_id=23))["executed"] is False  # 23 not enabled
    assert robot.status().last_action is None


def test_stop_always_wins(parts):
    _, robot, gate = parts
    gate.configure(True, [12])
    robot.stop("stop_button")
    out = gate.attempt(1, result())
    assert out["executed"] is False and "stopped" in out["reason"]
    assert robot.status().state.value == "stopped"


def test_a_static_gesture_that_just_acted_blocks_the_dynamic_one(parts):
    _, robot, gate = parts
    gate.configure(True, [12])
    robot.perform("happy", "gesture", "like")
    robot.tick()
    out = gate.attempt(1, result())
    assert out["executed"] is False


def test_disable_resets_everything(parts):
    _, _, gate = parts
    gate.configure(True, [12])
    gate.disable()
    assert gate.enabled is False and gate.attempt(1, result())["executed"] is False


def test_stop_can_not_be_enabled_even_in_a_crafted_catalogue():
    raw = json.loads(gc.CATALOGUE_PATH.read_text(encoding="utf-8"))
    raw["gestures"][11]["robot"].update(state="approved", action="stop")
    with pytest.raises(Exception):
        gc.parse(raw)


def test_registry_is_consistent_with_the_robot_and_the_engine_file():
    validate_actions()
    reg = build_registry()
    assert set(reg["actions"]) == set(NAMES)
    static = {s["label"]: s["action"] for s in reg["static"]}
    mapping = json.loads((REPOSITORY / "configs" / "gesture_commands.json").read_text())["mapping"]
    assert static == {k: v for k, v in mapping.items() if v}  # nothing duplicated or altered
    assert static["stop"] == "stop" and next(s for s in reg["static"] if s["label"] == "stop")["instant_stop"]
    assert len(reg["dynamic"]) == 27 and [d["class_id"] for d in reg["dynamic"]] == list(range(1, 28))
    assert all(d["label"] == f"class_{d['class_id']:02d}" for d in reg["dynamic"])  # model labels preserved
    assert "voice" in reg["command_sources"] and "voice" not in reg["implemented_sources"]
    assert not [d for d in reg["dynamic"] if d["robot"]["state"] == "approved"]
    unsupported = [d for d in reg["dynamic"] if d["functional_intent"] and not d["robot_supports_intent"]]
    assert {3, 10, 16, 17} <= {d["class_id"] for d in unsupported}  # intent without a robot action is shown, not faked


def test_api_registry_and_interaction_defaults(client):
    assert client.get("/api/v1/gestures/registry").status_code == 200
    state = client.get("/api/v1/dynamic/interaction").json()
    assert state["enabled"] is False
    assert client.post("/api/v1/dynamic/interaction", json={"enabled": True, "classes": [12]}).status_code == 409  # camera not running
    assert client.post("/api/v1/dynamic/interaction", json={"enabled": True, "classes": [12], "x": 1}).status_code == 422
    assert client.get("/api/v1/dynamic/status").json()["command_enabled"] is False


def test_capture_result_reaches_the_robot_only_through_the_gate(parts):
    """Webcam result -> shadow capture -> gate -> robot: off by default, on only when opted in, STOP still wins."""
    from app.services.dynamic_shadow import DynamicShadowService
    clock, robot, gate = parts
    events = EventManager(8, 4, 1.0)
    shadow = DynamicShadowService(events)
    shadow.gate = gate
    shadow._classify_capture = lambda frames: {"state": "accepted", "label": "class_12", "class_id": 12, "confidence": 0.9}

    def run(i):
        c = {"id": i, "phase": "classifying"}
        shadow._finish_capture(c, [])
        return c

    off = run(1)
    assert off["command"]["executed"] is False and robot.status().last_action is None and shadow.commands_created == 0
    gate.configure(True, [12])
    on = run(2)
    assert on["command"] == {**on["command"], "executed": True, "action": "greet"} and shadow.commands_created == 1
    assert shadow.payload()["command_enabled"] is True
    clock.t += 10
    robot.tick()
    robot.stop("stop_button")
    assert run(3)["command"]["executed"] is False
    shadow.stop()
    assert gate.enabled is False and shadow.payload()["command_enabled"] is False


def test_live_listening_needs_two_agreeing_results_locks_out_and_never_commands(monkeypatch):
    from types import SimpleNamespace
    from app.services import dynamic_shadow as ds
    clock = Clock()
    shadow = ds.DynamicShadowService(EventManager(8, 4, 1.0), clock=clock)
    shadow._loaded = SimpleNamespace(classifier=None)
    shadow.model_status = "loaded"

    class Buf:
        def __init__(self, cfg): pass
        def push(self, *a): pass
        def snapshot(self): return [0] * 40
    monkeypatch.setattr(ds, "SequenceBuffer", Buf)
    answers = []
    monkeypatch.setattr(ds, "best_window", lambda *a, **k: (answers.pop(0), None, 1, None))
    pred = lambda label, ok=True: SimpleNamespace(label=label, confidence=0.9, status=SimpleNamespace(value="accepted" if ok else "low_confidence"))
    frames = [(i * 33.0, [], 640, 480) for i in range(40)]

    answers[:] = [pred(12)]
    shadow._live_eval(frames)
    assert shadow._last is None  # one result is not enough
    answers[:] = [pred(23)]
    shadow._live_eval(frames)
    assert shadow._last is None  # a different class restarts the count
    answers[:] = [pred(23)]
    shadow._live_eval(frames)
    assert shadow._last.label == "class_23" and shadow._last.status == "accepted"
    assert shadow.commands_created == 0 and shadow.payload()["command_enabled"] is False
    answers[:] = [pred(23, ok=False)]
    shadow._live_eval(frames)
    assert shadow._live_streak == (None, 0)  # a rejected window resets the streak
    assert shadow._live_lock_until > clock.t  # the same movement is ignored for a moment
    assert shadow.set_live(False) == {"live_listening": False} and shadow.payload()["live_listening"] is False


def test_live_endpoint(client):
    assert client.post("/api/v1/dynamic/live", json={"enabled": False}).json() == {"live_listening": False}
    assert client.post("/api/v1/dynamic/live", json={"enabled": True, "x": 1}).status_code == 422
    assert client.post("/api/v1/dynamic/live", json={"enabled": True}).json() == {"live_listening": True}
