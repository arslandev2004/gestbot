"""A stand-in recognizer and a client that looks like a local browser.

No camera, no MediaPipe and no trained model are needed.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.model import ModelDetails
from app.services.model_service import ModelService

TOKEN = "test-token-" + "x" * 32
ORIGIN = "http://127.0.0.1:8000"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
WS_URL = "ws://127.0.0.1:8000/ws/events"
DETAILS = ModelDetails(name="stand_in", version="v1", trees=100, input_features=96,
                       classes=("no_gesture", "palm", "stop", "stop_inverted"), threshold=0.8)


@dataclass
class FakeResult:
    status: str = "gesture"
    label: str | None = "stop"
    score: float = 0.95
    handedness: str = "Right"
    handedness_score: float = 0.9


class FakeRecognizer:
    details = DETAILS

    def __init__(self, results=None, error: Exception | None = None):
        self.results, self.error, self.calls = results or [FakeResult()], error, 0

    def recognize(self, hands, width, height):
        self.calls += 1
        if self.error:
            raise self.error
        return self.results[: len(hands)]


def make_settings(**changes) -> Settings:
    return Settings(**{"api_token": TOKEN, "ws_auth_timeout_s": 0.5, **changes})


def make_client(model: ModelService | None = None, client=("127.0.0.1", 50000),
                **settings) -> TestClient:
    app = create_app(make_settings(**settings), model or ModelService(FakeRecognizer),
                     frontend_dist=None)  # the same whether or not the web app is built
    return TestClient(app, base_url=ORIGIN, client=client, raise_server_exceptions=False)


@pytest.fixture
def client():
    with make_client() as test_client:
        yield test_client


@pytest.fixture
def services(client):
    return client.app.state.services


def connect(client, origin: str = ORIGIN, **headers):
    return client.websocket_connect(WS_URL, headers={"origin": origin, **headers})


def authenticate(socket) -> list[dict]:
    """Send the token and return the three snapshot events."""
    socket.send_json({"type": "auth", "token": TOKEN})
    return [socket.receive_json() for _ in range(3)]
