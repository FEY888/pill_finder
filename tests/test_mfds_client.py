from unittest.mock import patch

import httpx
import pytest

from app.clients.mfds import (
    MFDS_TIMEOUT_SECONDS,
    PILL_LIST_URL,
    MfdsUnavailableError,
    fetch_pill_page,
)


# 요청을 제대로 보냈는지?
def fake_response(status_code: int, **kwargs) -> httpx.Response:
    request = httpx.Request("GET", PILL_LIST_URL)
    return httpx.Response(status_code, request=request, **kwargs)


# 받은 걸 제대로 돌려주는지?
def test_returns_body():
    payload = {
        "header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE"},
        "body": {"totalCount": 1, "items": [{"ITEM_SEQ": "202200407"}]},
    }
    response = fake_response(200, json=payload)

    with patch("app.clients.mfds.httpx.get", return_value=response) as mock_get:
        body = fetch_pill_page(page_no=1, rows=1)

    assert body == payload["body"]
    assert mock_get.call_args.args[0] == PILL_LIST_URL
    assert mock_get.call_args.kwargs["timeout"] == MFDS_TIMEOUT_SECONDS
    assert "serviceKey" in mock_get.call_args.kwargs["params"]


# resultCode가 "00"이 아닐 때
def test_result_code_error():
    payload = {
        "header": {"resultCode": "11", "resultMsg": "maximum is 500"},
        "body": {},
    }
    response = fake_response(200, json=payload)

    with (
        patch("app.clients.mfds.httpx.get", return_value=response),
        pytest.raises(MfdsUnavailableError, match="resultCode=11"),
    ):
        fetch_pill_page(page_no=1, rows=1)


# header가 없을 때
def test_missing_header():
    payload = {
        "OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "SERVICE_KEY_IS_NULL"}}
    }
    response = fake_response(200, json=payload)

    with (
        patch("app.clients.mfds.httpx.get", return_value=response),
        pytest.raises(MfdsUnavailableError, match="header"),
    ):
        fetch_pill_page(page_no=1, rows=1)


# HTTP 4xx, 5xx 일 때
def test_http_error():
    response = fake_response(401, json={})

    with (
        patch("app.clients.mfds.httpx.get", return_value=response),
        pytest.raises(MfdsUnavailableError, match="호출 실패"),
    ):
        fetch_pill_page(page_no=1, rows=1)


# 응답 타임 아웃일 때
def test_timeout():
    with (
        patch(
            "app.clients.mfds.httpx.get",
            side_effect=httpx.ConnectTimeout("timed out"),
        ),
        pytest.raises(MfdsUnavailableError, match="호출 실패"),
    ):
        fetch_pill_page(page_no=1, rows=1)


# JSON 응답이 아닐 때 (혹은 서버 점검)
def test_not_json():
    response = fake_response(200, text="<html>점검 중</html>")

    with (
        patch("app.clients.mfds.httpx.get", return_value=response),
        pytest.raises(MfdsUnavailableError, match="JSON"),
    ):
        fetch_pill_page(page_no=1, rows=1)
