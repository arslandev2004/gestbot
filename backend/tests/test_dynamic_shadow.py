"""Dynamic recognition in shadow mode: it observes, it never acts."""

from __future__ import annotations

import json
import shutil
import time

import numpy as np
import pytest

from app.core.config import Settings
from app.dependencies import build_services
from app.schemas.events import EventType
from app.services.dynamic_shadow import DynamicShadowService, class_label
from app.services.model_service import ModelService
from backend.tests.conftest import FakeRecognizer, FakeResult
from gesturecontrol.realtime.shadow_model import (DEFAULT_FOLDER, DEFAULT_NAME, ModelRejected,
                                                  load_dynamic_model)
from gesturecontrol.vision.config import REPOSITORY
from gesturecontrol.vision.hand_landmarker import DetectedHand

HAS_MODEL = (DEFAULT_FOLDER / f"{DEFAULT_NAME}.joblib").exists()
needs_model = pytest.mark.skipif(not HAS_MODEL, reason="the selected model file is not on this machine")
STEP = 1 / 30


def hand(x):
    rng = np.random.default_rng(3)
    offsets = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * 0.1
    offsets[0] = 0
    return DetectedHand("Right", 0.9, offsets + np.array([x, 0.5, 0], np.float32), None)


class Scripted(FakeRecognizer):
    """Returns whatever label the test sets for the next frame."""

    def __init__(self):
        super().__init__([FakeResult("gesture", "like", 0.95)])
        self.label = "like"

    def recognize(self, hands, width, height):
        self.results = [FakeResult("gesture", self.label, 0.95)]
        return super().recognize(hands, width, height)


def make(folder=DEFAULT_FOLDER, shadow=True):
    rec = Scripted()
    services = build_services(Settings(), ModelService(lambda: rec))
    services.model.load()
    if shadow:
        services.shadow.folder = folder
    else:
        services.recognition.shadow = None
    services.recognition.shadow_start()
    deadline = time.monotonic() + 30
    while services.shadow.model_status == "loading" and time.monotonic() < deadline:
        time.sleep(0.02)
    return services, rec


def play(services, steps):
    """steps: (x, label) per frame. Returns (predictions, decision message, robot state) per frame."""
    out, t = [], 1000.0
    for number, (x, label) in enumerate(steps):
        services.model.adapter()  # the scripted recogniser
        services.model._adapter.label = label
        predictions = services.recognition.process_hands([hand(x)], 640, 360, publish=False,
                                                         captured=t, number=number)
        out.append(([(p.status, p.label, p.score) for p in predictions],
                    services.recognition.decision.message, services.robot.status().state))
        t += STEP
    return out


def gesture_steps(label="like"):
    still = [(0.2, label)] * 20
    x, move = 0.2, []
    for _ in range(25):
        x += 0.008
        move.append((x, label))
    return still + move + [(x, label)] * 25


# ------------------------------------------------------------------ loading and verification

@needs_model
def test_verified_model_loads_with_the_stored_threshold():
    loaded = load_dynamic_model()
    assert loaded.classes == tuple(range(1, 28))
    assert abs(loaded.threshold - 0.647685) < 1e-9
    assert loaded.classifier.threshold == loaded.threshold


def test_altered_model_file_is_refused(tmp_path):
    (tmp_path / "m.joblib").write_bytes(b"not the model")
    contract = {"condition": "A", "schema_version": "dyn-v1", "source_hash": "x", "steps": 32,
                "names_hash": "x", "width": 104, "labels": list(range(28)),
                "model_sha256": "0" * 64, "threshold": {"threshold": 0.6}}
    (tmp_path / "m.contract.json").write_text(json.dumps(contract))
    with pytest.raises(ModelRejected):
        load_dynamic_model(tmp_path, "m")


@needs_model
def test_a_contract_for_another_feature_layout_is_refused(tmp_path):
    contract = json.loads((DEFAULT_FOLDER / f"{DEFAULT_NAME}.contract.json").read_text())
    contract["source_hash"] = "0" * 16
    shutil.copy(DEFAULT_FOLDER / f"{DEFAULT_NAME}.joblib", tmp_path / "m.joblib")
    (tmp_path / "m.contract.json").write_text(json.dumps(contract))
    with pytest.raises(ModelRejected, match="incompatible"):
        load_dynamic_model(tmp_path, "m")


def test_missing_model_means_unavailable_and_static_recognition_is_untouched(tmp_path):
    services, _ = make(tmp_path)
    assert services.shadow.model_status == "unavailable"
    rows = play(services, gesture_steps())
    assert all(r[0][0][0] == "recognized" for r in rows)
    assert services.shadow.payload()["state"] == "unavailable"
    assert services.shadow.commands_created == 0


# ------------------------------------------------------------------ shadow behaviour

def test_static_results_and_decisions_are_identical_with_and_without_shadow():
    with_shadow, _ = make()
    without, _ = make(shadow=False)
    steps = gesture_steps() + gesture_steps("fist") + gesture_steps("stop")
    assert play(with_shadow, steps) == play(without, steps)  # E8 output, decisions, robot state


@needs_model
def test_a_moving_segment_is_classified_but_no_command_or_mask_reaches_the_engine():
    services, _ = make()
    events = []
    services.events.publish = lambda kind, payload: events.append((kind, payload))
    play(services, gesture_steps())
    s = services.shadow
    assert s.model_status == "loaded" and s.segments >= 1
    assert s.commands_created == 0 and s.router.mapping == {}
    dynamic = [p for k, p in events if k == EventType.DYNAMIC]
    assert dynamic and all(p["shadow"] and p["command_enabled"] is False for p in dynamic)
    assert any(p["route"] == "dynamic" for p in dynamic)
    labels = {p["label"] for p in dynamic if p["label"]}
    assert all(label.startswith("class_") for label in labels)
    assert s.would_mask_frames > 0  # recorded only: the engine still saw the real E8 results


@needs_model
def test_stop_is_never_delayed_or_suppressed_by_shadow_mode():
    services, rec = make()
    moving = [(0.2 + 0.01 * i, "stop") for i in range(5)]
    rows = play(services, moving)
    assert rows[0][2] == "stopped", rows  # on the very first stop frame, while the hand moves


def test_shadow_failure_cannot_reach_the_static_path(monkeypatch):
    services, _ = make()
    monkeypatch.setattr(services.shadow, "_observe", lambda *a, **k: 1 / 0)
    rows = play(services, gesture_steps())
    assert all(r[0][0][0] == "recognized" for r in rows)
    assert services.shadow.errors == len(rows)


def test_dynamic_command_mapping_is_still_empty():
    assert json.loads((REPOSITORY / "configs" / "dynamic_commands.json").read_text())["mapping"] == {}


def test_class_labels_are_numbers_only():
    assert class_label(7) == "class_07" and class_label(None) is None


@needs_model
def test_status_route_reports_shadow_and_no_commands():
    from fastapi.testclient import TestClient
    from backend.tests.conftest import make_client
    with make_client() as client:
        body = client.get("/api/v1/dynamic/status").json()
    assert body["shadow"] is True and body["command_enabled"] is False
    assert body["commands_created"] == 0


def test_examples_route_serves_only_numbers_1_to_27():
    from backend.tests.conftest import make_client
    with make_client() as client:
        listing = client.get("/api/v1/dynamic/examples").json()
        assert set(listing["available"]) <= set(range(1, 28)) and "CC BY 4.0" in listing["source"]
        assert client.get("/api/v1/dynamic/examples/0").status_code == 404
        assert client.get("/api/v1/dynamic/examples/28").status_code == 404
        assert client.get("/api/v1/dynamic/examples/abc").status_code == 422
        for n in listing["available"][:1]:
            reply = client.get(f"/api/v1/dynamic/examples/{n}")
            assert reply.status_code == 200 and reply.headers["content-type"] == "image/jpeg"


def test_poster_route_serves_a_still_only_for_clips_that_exist():
    from backend.tests.conftest import make_client
    with make_client() as client:
        assert client.get("/api/v1/dynamic/posters/0").status_code == 404
        assert client.get("/api/v1/dynamic/posters/28").status_code == 404
        assert client.get("/api/v1/dynamic/posters/abc").status_code == 422
        for n in client.get("/api/v1/dynamic/examples").json()["videos"][:1]:
            reply = client.get(f"/api/v1/dynamic/posters/{n}")
            assert reply.status_code == 200 and reply.headers["content-type"] == "image/jpeg" and reply.content[:2] == b"\xff\xd8"


def test_starting_a_session_does_not_wait_for_the_model():
    services = build_services(Settings(), ModelService(lambda: Scripted()))
    began = time.perf_counter()
    services.recognition.shadow_start()
    assert time.perf_counter() - began < 1.0  # the model loads in the background
    assert services.shadow.payload()["state"] in ("loading", "idle", "unavailable")
    deadline = time.monotonic() + 30
    while services.shadow.model_status == "loading" and time.monotonic() < deadline:
        time.sleep(0.02)
    assert services.shadow.model_status in ("loaded", "unavailable")


def test_video_route_serves_only_numbers_1_to_27():
    from backend.tests.conftest import make_client
    with make_client() as client:
        assert client.get("/api/v1/dynamic/videos/0").status_code == 404
        assert client.get("/api/v1/dynamic/videos/28").status_code == 404
        listing = client.get("/api/v1/dynamic/examples").json()
        for n in listing.get("videos", [])[:1]:
            reply = client.get(f"/api/v1/dynamic/videos/{n}")
            assert reply.status_code == 200 and reply.headers["content-type"] in ("video/mp4", "video/webm")


# ------------------------------------------------------------------ timed capture (no movement gate)

def finger_hand(step, wobble=0.0):
    """A hand whose wrist stays put while the fingertips move: the wrist-speed gate cannot see this."""
    rng = np.random.default_rng(3)
    pts = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * 0.1
    pts[0] = 0
    pts[8:21, 1] += wobble * np.sin(step / 4.0)  # fingers curl in and out
    pts[8:21, 0] += wobble * np.cos(step / 3.0)
    return DetectedHand("Right", 0.9, pts + np.array([0.5, 0.5, 0], np.float32), None)


def feed(services, n, wobble, start_number=0, start_t=2000.0):
    t = start_t
    for i in range(n):
        services.shadow._clock = lambda t=t: t  # a hand-driven clock: the capture ends by frame time
        services.recognition.process_hands([finger_hand(i, wobble)], 640, 360, publish=False, captured=t, number=start_number + i)
        t += STEP
    return t


@needs_model
def test_capture_classifies_a_finger_only_gesture_the_gate_never_sees():
    services, _ = make()
    shadow = services.shadow
    shadow._clock = lambda: 2000.0
    info = shadow.begin_capture(2.0)
    assert info["phase"] == "recording"
    feed(services, 90, wobble=0.08)  # 3 s of finger movement, wrist still
    assert shadow.capture_info()["phase"] in ("classifying", "done")  # classified off the camera thread
    done = wait_capture(shadow)
    assert done["phase"] == "done" and done["id"] == info["id"]
    assert done["state"] in ("accepted", "low_confidence", "no_gesture"), done  # the model was asked
    assert done["window_ms"] and done["window_ms"] >= 800 and done["windows_tried"] > 5
    assert shadow.router.completed == 0, "the wrist gate classified nothing: that is exactly the gap the capture closes"
    assert shadow.commands_created == 0
    payload = shadow.payload()
    assert payload["capture"]["id"] == info["id"] and payload["command_enabled"] is False


def wait_capture(shadow, seconds=30.0):
    end = time.monotonic() + seconds
    while shadow.capture_info()["phase"] != "done" and time.monotonic() < end:
        time.sleep(0.05)
    return shadow.capture_info()


def test_capture_rules_and_route(monkeypatch):
    from backend.tests.conftest import make_client
    services, _ = make(DEFAULT_FOLDER)
    with pytest.raises(ValueError):
        services.shadow.begin_capture(0.2)
    services.shadow._clock = lambda: 1.0
    services.shadow.begin_capture(2.0)
    with pytest.raises(RuntimeError):
        services.shadow.begin_capture(2.0)  # one at a time
    with make_client() as client:
        assert client.post("/api/v1/dynamic/capture", json={"seconds": 2.5}).status_code == 409  # camera not running
        assert client.post("/api/v1/dynamic/capture", json={"seconds": 99}).status_code == 422
        assert client.post("/api/v1/dynamic/capture", json={"seconds": 2.5, "x": 1}).status_code == 422
