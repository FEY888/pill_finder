from unittest.mock import patch

from app.clients.llm import read_pill_photo
from app.schemas import PillFeatures


# OpenAI가 PillFeature 양식대로 답하는지?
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
