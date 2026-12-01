from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_endpoint() -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_versioned_health_endpoint() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "Psychiatry AI Platform API"
    assert body["version"] == "0.1.0"


def test_capabilities_are_explicit_about_development_limits() -> None:
    response = client.get("/api/v1/capabilities")

    assert response.status_code == 200
    body = response.json()
    assert "in-memory-lsm-key-value-engine" in body["capabilities"]
    assert body["storage"]["persistent"] is False
    assert body["storage"]["sensitive_data_allowed"] is False
    assert "multi-factor-authentication" in body["not_implemented"]
    assert "supervisor-and-covering-clinician-access" in body["not_implemented"]
    assert "approved-risk-term-list" in body["not_implemented"]
    assert "flag-reminders-and-notifications" in body["not_implemented"]
