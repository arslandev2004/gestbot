import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from backend.tests.conftest import (ORIGIN, WS_URL, read_snapshot, connect,
                                    make_client, make_settings)


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1:9999", "localhost", "0.0.0.0:8000"])
def test_wrong_host_is_refused(client, host):
    response = client.get("/api/v1/health", headers={"host": host})
    assert response.status_code == 403 and response.json()["error"]["code"] == "INVALID_HOST"


@pytest.mark.parametrize("origin", ["http://evil.example", "null", "http://127.0.0.1:9999"])
def test_wrong_origin_is_refused(client, services, origin):
    response = client.post("/api/v1/robot/stop", headers={"origin": origin})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN_ORIGIN"
    assert services.robot.status().state == "idle"


def test_only_this_computer_may_connect():
    with make_client(client=("192.168.1.20", 40000)) as client:
        assert client.get("/api/v1/health").json()["error"]["code"] == "NOT_LOCAL"


def test_cors_allows_only_configured_origins(client):
    preflight = {"access-control-request-method": "POST",
                 "access-control-request-headers": "content-type"}
    allowed = client.options("/api/v1/robot/stop", headers={**preflight, "origin": ORIGIN})
    assert allowed.headers["access-control-allow-origin"] == ORIGIN
    refused = client.options("/api/v1/robot/stop",
                             headers={**preflight, "origin": "http://evil.example"})
    assert refused.status_code == 403
    assert "access-control-allow-origin" not in refused.headers


def test_extra_local_origin_can_be_configured():
    with make_client(extra_origins=("http://localhost:5173",)) as client:
        response = client.get("/api/v1/health", headers={"origin": "http://localhost:5173"})
        assert response.status_code == 200


def test_security_headers(client):
    headers = client.get("/api/v1/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-store"
    assert "server" not in headers


@pytest.mark.parametrize("url, headers", [
    (WS_URL, {"origin": "http://evil.example"}), (WS_URL, {}),
    (WS_URL, {"origin": ORIGIN, "host": "evil.example"})])
def test_websocket_origin_and_host_are_checked(client, url, headers):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(url, headers=headers) as socket:
            socket.receive_json()
    assert closed.value.code == 1008


@pytest.mark.parametrize("env", [
    {"GESTRO_HOST": "0.0.0.0"},
    {"GESTRO_ALLOWED_ORIGINS": "*"}, {"GESTRO_ALLOWED_ORIGINS": "http://evil.example:80"},
    {"GESTRO_PORT": "0"}, {"GESTRO_LOG_LEVEL": "LOUD"}])
def test_unsafe_configuration_is_refused(env):
    with pytest.raises(ValueError):
        Settings.from_env(env)


def test_configuration_defaults():
    defaults = Settings.from_env({})
    assert (defaults.host, defaults.port) == ("127.0.0.1", 8000)
    assert "localhost:8123" in Settings.from_env({"GESTRO_PORT": "8123"}).allowed_hosts
