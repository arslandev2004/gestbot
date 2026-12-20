"""The camera session, with a fake camera and detector. No webcam is opened."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass

import numpy as np
import pytest

from app.api.routes.frontend import mount_frontend
from app.main import create_app
from app.services import camera_session
from app.services.model_service import ModelService
from backend.tests.conftest import (ORIGIN, FakeRecognizer, FakeResult, read_snapshot, connect,
                      make_client, make_settings)
from fastapi.testclient import TestClient

BASE = "/api/v1"
VIDEO_URL = "ws://127.0.0.1:8000/ws/video"


@dataclass
class Hand:
    handedness: str = "Right"


class Devices:
    """Counts what is opened and released."""

    def __init__(self, hands=1, camera_error=None, sandbox_error=None, detect_error=None):
        self.hands = [Hand("Right"), Hand("Left")][:hands]
        self.camera_error, self.sandbox_error = camera_error, sandbox_error
        self.detect_error = detect_error
        self.open = {"camera": 0, "worker": 0}
        self.opened = {"camera": 0, "worker": 0}
        self.timestamps: list[int] = []
        self.release_camera = threading.Event()  # set to make reads fail

    def camera(self):
        return _Device(self, "camera", self.camera_error)

    def landmarker(self):
        return _Device(self, "worker", self.sandbox_error)


class _Device:
    last_inference_ms = 12.5

    def __init__(self, devices, kind, error):
        self.devices, self.kind, self.error = devices, kind, error

    def __enter__(self):
        if self.error:
            raise self.error
        self.devices.open[self.kind] += 1
        self.devices.opened[self.kind] += 1
        return self

    def __exit__(self, *details):
        self.devices.open[self.kind] -= 1

    def read(self):
        time.sleep(0.01)
        if self.devices.release_camera.is_set():
            raise CameraError("unplugged")
        return np.zeros((480, 640, 3), dtype=np.uint8)

    def detect_for_video(self, frame, timestamp_ms):
        self.devices.timestamps.append(timestamp_ms)
        if self.devices.detect_error:
            raise self.devices.detect_error
        return self.devices.hands


# Same names as the real exceptions: the service tells them apart by name.
class CameraError(Exception):
    pass


class IsolationError(Exception):
    pass


class HandLandmarkerError(Exception):
    pass


def use(client, devices: Devices):
    session = client.app.state.services.session
    session.camera_factory, session.landmarker_factory = devices.camera, devices.landmarker
    session.renderer = lambda frame, hands, mirror, skeleton: b"jpeg-%d" % len(hands)
    session._mirror = lambda: True
    return session


def wait_for(condition, seconds: float = 3.0):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.01)


def start(client):
    return client.post(f"{BASE}/session/start")


def stop(client):
    return client.post(f"{BASE}/session/stop")


def state(client) -> str:
    return client.get(f"{BASE}/session").json()["state"]


def robot(client) -> dict:
    return client.get(f"{BASE}/robot/state").json()


def stop_result():
    return ModelService(lambda: FakeRecognizer([FakeResult(label="no_gesture",
                                                           status="no_gesture")]))


def test_start_stop_and_start_again_release_everything():
    devices = Devices()
    with make_client(model=stop_result()) as client:
        use(client, devices)
        for round_number in (1, 2):
            response = start(client)
            assert response.status_code == 202 and response.json()["state"] == "starting"
            wait_for(lambda: state(client) == "running")
            assert devices.open == {"camera": 1, "worker": 1}
            assert stop(client).json()["state"] == "off"
            assert devices.open == {"camera": 0, "worker": 0}
            assert devices.opened == {"camera": round_number, "worker": round_number}
        assert stop(client).json()["state"] == "off"  # safe to repeat


def test_only_one_session_at_a_time():
    devices = Devices()
    with make_client(model=stop_result()) as client:
        use(client, devices)
        start(client)
        wait_for(lambda: state(client) == "running")
        second = start(client)
        assert second.status_code == 409 and second.json()["error"]["code"] == "SESSION_ACTIVE"
        assert devices.opened == {"camera": 1, "worker": 1}
        stop(client)


def test_shutdown_releases_camera_and_worker():
    devices = Devices()
    with make_client(model=stop_result()) as client:
        use(client, devices)
        start(client)
        wait_for(lambda: state(client) == "running")
    assert devices.open == {"camera": 0, "worker": 0}


def test_without_a_sandbox_the_camera_is_never_opened():
    devices = Devices(sandbox_error=IsolationError("cannot block the network"))
    with make_client() as client:
        use(client, devices)
        start(client)
        wait_for(lambda: state(client) == "error")
        body = client.get(f"{BASE}/session").json()
        assert body["error"]["code"] == "SANDBOX_UNAVAILABLE"
        assert devices.opened == {"camera": 0, "worker": 0}
        system = client.get(f"{BASE}/system/status").json()
        assert system["sandbox"] == "unavailable"
        assert robot(client)["state"] == "stopped"


@pytest.mark.parametrize("devices, code", [
    (Devices(camera_error=CameraError("busy")), "CAMERA_UNAVAILABLE"),
    (Devices(detect_error=HandLandmarkerError("bad frame")), "RECOGNITION_FAILED"),
    (Devices(detect_error=IsolationError("worker died")), "SANDBOX_UNAVAILABLE"),
])
def test_failures_end_the_session_and_stop_the_robot(devices, code):
    with make_client(model=stop_result()) as client:
        use(client, devices)
        start(client)
        wait_for(lambda: state(client) == "error")
        assert client.get(f"{BASE}/session").json()["error"]["code"] == code
        assert devices.open == {"camera": 0, "worker": 0}
        assert robot(client)["state"] == "stopped" and robot(client)["latched"]
        assert stop(client).json()["state"] == "off"  # clears the error


def test_unplugged_camera_stops_an_active_robot():
    devices = Devices()
    with make_client(model=stop_result()) as client:
        use(client, devices)
        start(client)
        wait_for(lambda: state(client) == "running")
        client.app.state.services.robot.activate("test")
        devices.release_camera.set()
        wait_for(lambda: state(client) == "error")
        assert robot(client)["state"] == "stopped"
        assert devices.open == {"camera": 0, "worker": 0}


def test_ending_a_session_stops_a_moving_robot():
    with make_client(model=stop_result()) as client:
        use(client, Devices())
        start(client)
        wait_for(lambda: state(client) == "running")
        client.app.state.services.robot.activate("test")
        stop(client)
        assert robot(client) | {"state": "stopped", "reason": "session_ended"} == robot(client)


@pytest.mark.parametrize("hands", [1, 2])
def test_stop_gesture_latches_through_the_session(hands):
    devices = Devices(hands=hands)
    model = ModelService(lambda: FakeRecognizer([FakeResult(), FakeResult(handedness="Left")]))
    with make_client(model=model) as client:
        use(client, devices)
        with connect(client) as socket:
            read_snapshot(socket)
            start(client)
            seen: dict[str, dict] = {}
            while {"recognition.prediction", "performance.metrics"} - seen.keys():
                event = socket.receive_json()
                seen[event["type"]] = event["payload"]
            assert len(seen["recognition.prediction"]["predictions"]) == hands
            assert seen["performance.metrics"]["fps"] > 0
            assert seen["performance.metrics"]["inference_ms"] == 12.5
            assert "camera_fps" in seen["performance.metrics"] and "dropped_percent" in seen["performance.metrics"]
            assert robot(client)["state"] == "stopped"
            # The gesture is still in view: Resume releases, the next frame stops again.
            client.post(f"{BASE}/robot/resume")
            wait_for(lambda: robot(client)["state"] == "stopped")
            stop(client)
        assert robot(client)["state"] == "stopped"  # ending the session releases nothing
    assert devices.timestamps == sorted(set(devices.timestamps))  # strictly increasing


def test_camera_is_released_when_no_browser_is_left(monkeypatch):
    monkeypatch.setattr(camera_session, "NO_CLIENT_GRACE", 0.2)
    devices = Devices()
    with make_client(model=stop_result()) as client:
        use(client, devices)
        start(client)
        wait_for(lambda: state(client) == "off" and devices.opened["camera"] == 1)
        assert devices.open == {"camera": 0, "worker": 0}


def test_video_socket_sends_one_frame_per_request():
    with make_client(model=stop_result()) as client:
        use(client, Devices(hands=2))
        with client.websocket_connect(VIDEO_URL, headers={"origin": ORIGIN}) as video:
            video.send_json({"type": "next"})
            assert video.receive_json() == {"type": "idle"}  # no session: no picture
            start(client)
            wait_for(lambda: state(client) == "running")
            for _ in range(3):
                video.send_json({"type": "next"})
                assert video.receive_bytes() == b"jpeg-2"
            stop(client)
            video.send_json({"type": "next"})
            assert video.receive_json() == {"type": "idle"}
        assert client.app.state.services.video_clients == 0


def test_preview_draws_a_skeleton_without_touching_the_frame():
    from app.adapters.vision_adapter import render_preview
    from gesturecontrol.vision.hand_landmarker import DetectedHand

    points = np.linspace([0.2, 0.2, 0.0], [0.8, 0.8, 0.0], 21)
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    hand = DetectedHand("Right", 0.9, points, points)
    drawn = render_preview(frame, [hand], True, True)
    plain = render_preview(frame, [hand], True, False)
    assert drawn.startswith(b"\xff\xd8") and len(drawn) > len(plain)
    assert not frame.any()


def test_the_built_web_app_is_served_without_hiding_the_api(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("1", encoding="utf-8")
    (tmp_path / "index.html").write_text("<title>Gestro</title>", encoding="utf-8")
    app = create_app(make_settings(), ModelService(FakeRecognizer), frontend_dist=None)
    mount_frontend(app, tmp_path, 8000)
    with TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 50000)) as client:
        page = client.get("/studio")
        assert "Gestro" in page.text and "default-src 'self'" in page.headers["content-security-policy"]
        assert client.get("/assets/app.js").text == "1"
        assert client.get("/api/v1/nothing").status_code == 404
        assert client.get("/", headers={"host": "evil.example"}).status_code == 403


def test_asl_context_never_runs_the_hand_gesture_models():
    """While ASL is switched on, no pose or movement may be recognised, not even while its worker is still starting."""
    devices = Devices()
    recognizer = FakeRecognizer([FakeResult(label="fist", status="gesture")])
    release = threading.Event()

    def slow_worker():  # an ASL worker that takes its time to start
        release.wait(10)
        raise RuntimeError("stand-in worker never becomes ready")

    with make_client(model=ModelService(lambda: recognizer)) as client:
        session = use(client, devices)
        session.asl._factory = slow_worker
        client.post(f"{BASE}/asl/activate")
        start(client)
        try:
            wait_for(lambda: state(client) == "running")
            time.sleep(0.5)  # many frames go by while the ASL worker is "starting"
            assert recognizer.calls == 0, "a hand-gesture model ran in the ASL context"
            assert devices.timestamps == [], "the hand detector ran in the ASL context"
        finally:
            release.set()
            stop(client)
