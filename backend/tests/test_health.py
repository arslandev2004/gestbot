from app.core.exceptions import ModelUnavailable
from app.services.model_service import ModelService

from backend.tests.conftest import make_client


def test_health_is_open_and_minimal(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200 and response.json() == {"status": "alive"}


def test_ready_when_the_model_is_loaded(client):
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {"ready": True, "checks": {"model": True}}


def test_not_ready_without_a_model():
    def missing():
        raise ModelUnavailable()

    with make_client(ModelService(missing)) as client:
        assert client.get("/api/v1/health").status_code == 200  # alive, but not ready
        response = client.get("/api/v1/ready")
        assert response.status_code == 503 and response.json()["ready"] is False
