from unittest.mock import patch

import httpx
import pytest
from openai import APITimeoutError
from pydantic import ValidationError

from app.clients.llm import LLMUnavailableError, read_pill_photo
from app.schemas import PillFeatures


# OpenAI가 돌려준 답을 PillFeatures대로 빠뜨리지 않고 제대로 돌려주나?
def test_returns_features():
    features = PillFeatures(
        imprint_front="A15", imprint_back=None, color="하양", shape="원형"
    )

    with patch("app.clients.llm.client") as mock_client:
        fake_response = mock_client.responses.parse.return_value
        fake_response.output_parsed = features
        result = read_pill_photo(photo=b"fake photo", content_type="image/jpeg")

    assert result == features


# 크기가 작은 알약의 각인이 뭉개지지 않게 사진을 원본 해상도(original)로 보내는지 확인
def test_send_original():
    with patch("app.clients.llm.client") as mock_client:
        read_pill_photo(photo=b"fake photo", content_type="image/jpeg")

    sent = mock_client.responses.parse.call_args.kwargs
    image = sent["input"][0]["content"][0]
    assert image["detail"] == "original"


# 약 봉지를 찍으면 사진에 환자 이름이 찍혀 있을 수 있어서 OpenAI가 저장하지 않게 한다.
def test_not_stored():
    with patch("app.clients.llm.client") as mock_client:
        read_pill_photo(photo=b"fake photo", content_type="image/jpeg")

    sent = mock_client.responses.parse.call_args.kwargs
    assert sent["store"] is False


# OpenAI가 시간 초과로 실패하면 LLMUnavailableError로 에러 발생시키기
# 화면에서 사진 인식 실패! 직접 입력해 주세요로 서비스를 진행시킬 수 있다.
def test_timeout_error():
    timeout = APITimeoutError(
        request=httpx.Request("POST", "https://api.openai.com/v1/responses")
    )

    with (
        patch("app.clients.llm.client") as mock_client,
        pytest.raises(LLMUnavailableError),
    ):
        mock_client.responses.parse.side_effect = timeout
        read_pill_photo(photo=b"fake photo", content_type="image/jpeg")


# AI 답변이 왔는데 빈 답이 왔거나 끊기면 output_parsed가 None이 된다.
# None이 될 경우에 그냥 돌려주면 화면에서 이상해지므로, LLMUnavailableError로 바꿔서 던진다.
def test_no_answer():
    with (
        patch("app.clients.llm.client") as mock_client,
        pytest.raises(LLMUnavailableError),
    ):
        fake_response = mock_client.responses.parse.return_value
        fake_response.output_parsed = None
        read_pill_photo(photo=b"fake photo", content_type="image/jpeg")


# AI 답변이 양식(색 16개, 모양 11개)에 맞지 않으면 ValidationError 난다.
# 500으로 응답 오지않게 LLMUnavailableError로 바꿔야 503으로 띄운다.
def test_wrong_format_error():
    with pytest.raises(ValidationError) as caught:
        PillFeatures.model_validate(
            {
                "imprint_front": "A15",
                "imprint_back": None,
                "color": "형광",
                "shape": "원형",
            }
        )
    wrong_format = caught.value

    with (
        patch("app.clients.llm.client") as mock_client,
        pytest.raises(LLMUnavailableError),
    ):
        mock_client.responses.parse.side_effect = wrong_format
        read_pill_photo(photo=b"fake photo", content_type="image/jpeg")
