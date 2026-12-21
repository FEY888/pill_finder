from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.models import Pill

client = TestClient(app)


# 약사가 직접 고친 각인으로 다시 찾으면 후보 약이 나와야 한다.
def test_search_candidates():
    pills = [Pill(item_seq="1", print_front="A15")]

    with patch("app.routers.pills.search_pills", return_value=pills):
        response = client.post("/search", json={"imprint": "A15"})

    assert response.status_code == 200
    assert response.json()[0]["item_seq"] == "1"


# 개발자가 칸 이름 틀리게 보내면 422로 막는다 (shape -> shpae 같은 오타)
def test_unknown_field():
    response = client.post("/search", json={"imprint": "A15", "shpae": "원형"})

    assert response.status_code == 422
