import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from backend.tests.conftest import (AUTH, ORIGIN, TOKEN, WS_URL, authenticate, connect,
                                    make_client, make_settings)

PROTECTED = [("get", "/api/v1/system/status"), ("get", "/api/v1/model/info"),
             ("get", "/api/v1/robot/state"), ("post", "/api/v1/robot/stop"),
             ("post", "/api/v1/robot/resume"), ("get", "/api/v1/openapi.json")]


@pytest.mark.parametrize("method, path", PROTECTED)
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer " + "y" * 43},
                                     {"Authorization": TOKEN}])
def test_protected_endpoints_need_the_token(client, services, method, path, headers):
    response = client.request(method, path, headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"
    assert services.robot.status().state == "idle"  # an unauthorised command did nothing


def test_a_token_in_the_query_string_is_not_accepted(client):
    assert client.get(f"/api/v1/system/status?token={TOKEN}").status_code == 401


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1:9999", "localhost", "0.0.0.0:8000"])
def test_wrong_host_is_refused(client, host):
    response = client.get("/api/v1/health", headers={"host": host})
    assert response.status_code == 403 and response.json()["error"]["code"] == "INVALID_HOST"


@pytest.mark.parametrize("origin", ["http://evil.example", "null", "http://127.0.0.1:9999"])
def test_wrong_origin_is_refused_even_with_the_token(client, services, origin):
    response = client.post("/api/v1/robot/stop", headers={**AUTH, "origin": origin})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN_ORIGIN"
    assert services.robot.status().state == "idle"


def test_only_this_computer_may_connect():
    with make_client(client=("192.168.1.20", 40000)) as client:
        assert client.get("/api/v1/health").json()["error"]["code"] == "NOT_LOCAL"


def test_cors_allows_only_configured_origins(client):
    preflight = {"access-control-request-method": "POST",
                 "access-control-request-headers": "authorization"}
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


def test_logs_never_contain_the_token(client, caplog):
    caplog.set_level("DEBUG", logger="gestro")
    client.get(f"/api/v1/system/status?token={TOKEN}", headers=AUTH)
    client.get("/api/v1/system/status", headers={"Authorization": "Bearer wrong"})
    with connect(client) as socket:
        authenticate(socket)
    records = [f"{r.getMessage()} {getattr(r, 'fields', '')}" for r in caplog.records]
    assert any("authentication_failed" in r for r in records)
    assert not any(TOKEN in r or "wrong" in r for r in records)


@pytest.mark.parametrize("env", [
    {"GESTRO_HOST": "0.0.0.0"}, {"GESTRO_API_TOKEN": "short-secret"},
    {"GESTRO_ALLOWED_ORIGINS": "*"}, {"GESTRO_ALLOWED_ORIGINS": "http://evil.example:80"},
    {"GESTRO_PORT": "0"}, {"GESTRO_LOG_LEVEL": "LOUD"}])
def test_unsafe_configuration_is_refused(env):
    with pytest.raises(ValueError) as refused:
        Settings.from_env(env)
    assert "short-secret" not in str(refused.value)


def test_configuration_defaults_and_generated_tokens():
    first, second = Settings.from_env({}), Settings.from_env({})
    assert (first.host, first.port, first.token_generated) == ("127.0.0.1", 8000, True)
    assert first.api_token.get_secret_value() != second.api_token.get_secret_value()
    assert "x" * 32 not in repr(make_settings())  # secrets do not print
    configured = Settings.from_env({"GESTRO_API_TOKEN": TOKEN, "GESTRO_PORT": "8123"})
    assert not configured.token_generated and "localhost:8123" in configured.allowed_hosts
