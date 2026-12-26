from unittest.mock import patch

from fastapi.testclient import TestClient

from app.clients.llm import LLMUnavailableError
from app.main import app
from app.models import Pill
from app.schemas import PillFeatures

client = TestClient(app)


# 사진을 올리면 AI가 읽은 특징이 응답에 그대로 나와야 한다.
def test_returns_features():
    features = PillFeatures(
        imprint_front="A15", imprint_back=None, color="하양", shape="원형"
    )
    with (
        patch("app.routers.pills.read_pill_photo", return_value=features),
        patch("app.routers.pills.search_pills", return_value=[]),
    ):
        response = client.post(
            "/identify", files={"photo": ("pill.jpg", b"fake photo", "image/jpeg")}
        )

    assert response.status_code == 200
    assert response.json()["features"]["imprint_front"] == "A15"


# OpenAI가 멈추면 500에러가 아니라 외부 장애 503으로 알려야 화면에 사진 인식 실패 등으로 알려 줄 수가 있게 된다.
def test_llm_error_503():
    with patch("app.routers.pills.read_pill_photo", side_effect=LLMUnavailableError):
        response = client.post(
            "/identify", files={"photo": ("pill.jpg", b"fake photo", "image/jpeg")}
        )

    assert response.status_code == 503


# 반대쪽 면 사진도 올리면, 그 사진에서 읽은 각인도 검색으로 넘어가야 한다.
# 500처럼 흔한 각인은 한 면만으로는 찾을 수 없음
def test_second_photo():
    first = PillFeatures(
        imprint_front="500", imprint_back=None, color="하양", shape="타원형"
    )
    second = PillFeatures(
        imprint_front="TYLENOL", imprint_back=None, color="노랑", shape="장방형"
    )
    with (
        patch("app.routers.pills.read_pill_photo", side_effect=[first, second]),
        patch("app.routers.pills.search_pills", return_value=[]) as fake_search,
    ):
        client.post(
            "/identify",
            files={
                "photo": ("pill.jpg", b"fake photo", "image/jpeg"),
                "second_photo": ("back.jpg", b"fake photo", "image/jpeg"),
            },
        )

    sent = fake_search.call_args.kwargs

    assert sent["imprint"] == "500"
    assert sent["second_imprint"] == "TYLENOL"


# 사진 두 장(빈 면 + Hanmi/`100 면)이면 사진마다 한 칸만 꺼내서 100을 버리는 문제(한 장일 땐 찾던 약).
# 두 장일 때도 그 사진의 두 칸을 이어 붙여 `Hanmi 100`으로 넘겨야 한다.
def test_second_photo_joined():
    first = PillFeatures(
        imprint_front=None, imprint_back=None, color="하양", shape="장방형"
    )
    second = PillFeatures(
        imprint_front="Hanmi", imprint_back="100", color="하양", shape="장방형"
    )
    with (
        patch("app.routers.pills.read_pill_photo", side_effect=[first, second]),
        patch("app.routers.pills.search_pills", return_value=[]) as fake_search,
    ):
        client.post(
            "/identify",
            files={
                "photo": ("pill.jpg", b"fake photo", "image/jpeg"),
                "second_photo": ("back.jpg", b"fake photo", "image/jpeg"),
            },
        )
    assert fake_search.call_args.kwargs["second_imprint"] == "Hanmi 100"


# 반대 쪽면도 AI가 읽은 특징 오게 하기
def test_second_features():
    first = PillFeatures(
        imprint_front="500", imprint_back=None, color="하양", shape="타원형"
    )
    second = PillFeatures(
        imprint_front="TYLENOL", imprint_back=None, color="노랑", shape="장방형"
    )
    with (
        patch("app.routers.pills.read_pill_photo", side_effect=[first, second]),
        patch("app.routers.pills.search_pills", return_value=[]),
    ):
        response = client.post(
            "/identify",
            files={
                "photo": ("front.jpg", b"fake photo", "image/jpeg"),
                "second_photo": ("back.jpg", b"fake photo", "image/jpeg"),
            },
        )
    assert response.json()["second_features"]["imprint_front"] == "TYLENOL"


# 사진 올리면 검색으로 찾은 후보 약이 응답에 나와야 한다.
def test_returns_candidates():
    features = PillFeatures(
        imprint_front="A15", imprint_back=None, color="하양", shape="원형"
    )

    pills = [Pill(item_seq="1", print_front="A15")]

    with (
        patch("app.routers.pills.read_pill_photo", return_value=features),
        patch("app.routers.pills.search_pills", return_value=pills),
    ):
        response = client.post(
            "/identify", files={"photo": ("pill.jpg", b"fake photo", "image/jpeg")}
        )
    assert response.status_code == 200
    assert response.json()["candidates"][0]["item_seq"] == "1"


# AI가 읽은 각인, 색, 모양이 검색했을 때 빠짐없이 잘 넘어가야 한다.
def test_pass_features():
    features = PillFeatures(
        imprint_front="A15", imprint_back="B2", color="하양", shape="원형"
    )
    with (
        patch("app.routers.pills.read_pill_photo", return_value=features),
        patch("app.routers.pills.search_pills", return_value=[]) as fake_search,
    ):
        client.post(
            "/identify", files={"photo": ("pill.jpg", b"fake photo", "image/jpeg")}
        )

    sent = fake_search.call_args.kwargs

    assert sent["imprint"] == "A15"
    assert sent["second_imprint"] == "B2"
    assert sent["color"] == "하양"
    assert sent["shape"] == "원형"
