from fastapi.testclient import TestClient
from healthlink.main import app

client = TestClient(app)


def test_live():
    assert client.get("/health/live").json() == {"status": "ok"}


def test_migrated():
    assert client.get("/health/ready").status_code == 200


def test_missing_configuration(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"detail": "Service unavailable"}
