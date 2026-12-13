from backend.tests.conftest import AUTH


def test_status_reports_only_what_is_known(client):
    status = client.get("/api/v1/system/status", headers=AUTH).json()
    assert status["application"] == "running" and status["backend_ready"] is True
    assert status["model"] == "loaded"
    assert status["camera"] == "not_initialized"  # nothing opened it
    assert status["recognition"] == "inactive"
    assert status["robot"] == "idle"
    assert status["sandbox"] in ("not_checked", "unsupported_platform")
    assert status["version"]


def test_openapi_is_protected_and_versioned(client):
    assert client.get("/api/v1/openapi.json").status_code == 401
    paths = client.get("/api/v1/openapi.json", headers=AUTH).json()["paths"]
    assert {"/api/v1/health", "/api/v1/ready", "/api/v1/system/status", "/api/v1/model/info",
            "/api/v1/robot/state", "/api/v1/robot/stop", "/api/v1/robot/resume"} <= set(paths)


def test_documentation_pages_that_load_remote_scripts_are_off(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_errors_have_one_shape(client):
    for response, code in ((client.get("/nothing"), "NOT_FOUND"),
                           (client.post("/api/v1/health"), "METHOD_NOT_ALLOWED")):
        error = response.json()["error"]
        assert error["code"] == code and error["message"] and error["timestamp"]


def test_unexpected_errors_reveal_nothing(client, services, monkeypatch):
    def broken():
        raise RuntimeError(r"secret detail C:\private\path")

    monkeypatch.setattr(services.model, "info", broken)
    response = client.get("/api/v1/model/info", headers=AUTH)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private" not in response.text and "Traceback" not in response.text
