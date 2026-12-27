from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_icon_served():
    response = client.get("/static/icon.svg")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"


def test_no_folder_list():
    response = client.get("/static/")

    assert response.status_code == 404
