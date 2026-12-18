from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import PillFeatures

client = TestClient(app)


# 사진을 올리면 AI가 읽은 특징이 응답에 그대로 나와야 한다.
def test_returns_features():
    features = PillFeatures(
        imprint_front="A15", imprint_back=None, color="하양", shape="원형"
    )

    with patch("app.routers.pills.read_pill_photo", return_value=features):
        response = client.post(
            "/identify", files={"photo": ("pill.jpg", b"fake photo", "image/jpeg")}
        )

    assert response.status_code == 200
    assert response.json()["features"]["imprint_front"] == "A15"
