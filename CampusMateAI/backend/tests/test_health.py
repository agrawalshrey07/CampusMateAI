from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "CampusMate AI"
    assert data["health"] == "/api/v1/health"


def test_health_endpoint() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "CampusMate AI"
    assert "gemini_configured" in data


def test_notices_scaffold_endpoint() -> None:
    response = client.get("/api/v1/notices")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "scaffold"
    assert data["items"] == []


def test_chat_scaffold_endpoint() -> None:
    response = client.post("/api/v1/chat", json={"query": "Any exam notices this week?"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "scaffold"
    assert isinstance(data["answer"], str)
    assert len(data["answer"]) > 0
