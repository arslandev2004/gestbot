"""Startup, shutdown, and what must not happen on import."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from starlette.websockets import WebSocketDisconnect

from app.services.model_service import ModelService
from backend.tests.conftest import FakeRecognizer, authenticate, connect, make_client

REPOSITORY = Path(__file__).resolve().parents[2]
E8 = REPOSITORY / "artifacts/models/experiments/random_forest_exp_e8_v1.joblib"


def test_the_model_loads_at_startup_not_at_creation():
    built = []
    client = make_client(ModelService(lambda: built.append(1) or FakeRecognizer()))
    assert built == []
    with client:
        assert built == [1]


def test_shutdown_closes_sockets():
    with make_client() as client, connect(client) as socket:
        authenticate(socket)
        client.portal.call(client.app.state.services.events.close_all)
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1001


PROBE = """
import sys, json
sys.path[:0] = [r"{backend}"]
import cv2
def forbidden(*a, **k): raise AssertionError("the camera must not be opened")
cv2.VideoCapture = forbidden
from app.main import create_app
after_import = sorted(m for m in ("mediapipe", "sklearn") if m in sys.modules)
{body}
"""


def probe(body: str) -> dict:
    code = PROBE.format(backend=REPOSITORY / "backend", body=body)
    done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True,
                          cwd=REPOSITORY, timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.splitlines()[-1])


def test_importing_the_application_loads_nothing_heavy():
    assert probe("print(json.dumps(after_import))") == []


@pytest.mark.skipif(not E8.is_file(), reason="the private E8 model is not on this computer")
def test_the_real_model_starts_without_mediapipe_or_camera():
    result = probe("""
from fastapi.testclient import TestClient
from app.core.config import Settings
app = create_app(Settings(api_token="p" * 40))
with TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 1)) as client:
    info = client.get("/api/v1/model/info", headers={"Authorization": "Bearer " + "p" * 40}).json()
info["mediapipe"] = "mediapipe" in sys.modules
print(json.dumps(info))
""")
    assert result["mediapipe"] is False
    assert (result["status"], result["verification"]) == ("loaded", "verified")
    assert (result["name"], result["version"], result["trees"], result["input_features"],
            result["class_count"], result["threshold"]) == \
        ("random_forest_exp_e8", "v1", 100, 96, 19, 0.8)
