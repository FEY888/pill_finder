import logging
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# 요청이 끝나고 방법, 주소, 상태를 남긴다
def test_logs_request(caplog):
    caplog.set_level(logging.INFO, logger="app.main")

    client.get("/health")

    logs = []
    for record in caplog.records:
        if record.name == "app.main":
            logs.append(record.getMessage())

    assert len(logs) == 1
    assert "GET /health 200" in logs[0]


# 각인 같은 요청 본문이랑 ?nmae= 검색어는 사용자 입력이라 로그에 남기지 않기로 한다.
def test_no_user_input(caplog):
    caplog.set_level(logging.DEBUG)

    with patch("app.routers.pills.search_pills", return_value=[]):
        client.post("/search", json={"imprint": "SECRET1"})
    with patch("app.routers.pills.list_confirmations", return_value=[]):
        client.get("confirmations", params={"name": "SECRET2"})

    # 요청을 보내는 테스트 도구(httpx2)의 로그는 빼고, 받는 쪽(우리 앱) 로그만 본다
    logs = ""
    for record in caplog.records:
        if record.name != "httpx2":
            logs += record.getMessage() + "\n"
    assert "SECRET1" not in logs
    assert "SECRET2" not in logs
    assert "/search 200" in logs
    assert "/confirmations 200" in logs


# 예상 못한 에러가 나도 500과 요청 번호 남기고 로그에 에러 흐름 붙여서 원인 찾는다.
def test_logs_error(caplog):
    caplog.set_level(logging.INFO, logger="app.main")

    with patch("app.routers.pills.search_pills", side_effect=RuntimeError("검색 고장")):
        response = client.post("/search", json={"imprint": "A15"})

    assert response.status_code == 500
    request_id = response.headers["X-Request-ID"]
    errors = []
    for record in caplog.records:
        if record.name == "app.main" and record.levelno == logging.ERROR:
            errors.append(record)

    assert len(errors) == 1
    assert request_id in errors[0].getMessage()
    assert errors[0].exc_info is not None
    assert "POST /search 500" in caplog.text
