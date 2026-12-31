import base64

from openai import APIError, OpenAI
from pydantic import ValidationError

from app.config import settings
from app.schemas import PillFeatures

LLM_TIMEOUT_SECONDS = 30
# 작은 약의 각인이 사진에서 뭉개지지 않도록 원본 해상도로!
IMAGE_DETAIL = "original"
INSTRUCTIONS = (
    "사진 속 알약 하나의 겉모습만 글로 옮긴다. 약 이름은 추측하지 않는다. "
    "각인은 보이는 글자를 대소문자까지 그대로 쓰고, 분할선은 각인으로 적지 않는다. "
    "숫자 1은 짧은 줄이라 분할선과 헷갈리기 쉽다. "
    "약을 끝에서 끝까지 가로지르는 줄만 분할선이고, 가운데의 짧은 줄은 글자로 읽는다. "
    "안 보이거나 확실하지 않은 칸은 null로 둔다."
)


class LLMUnavailableError(Exception):
    """비전 AI를 호출할 수 없을 때(시간 초과, 키 오류, 서버 장애 등) 에러를 던진다."""


client = OpenAI(api_key=settings.openai_api_key, timeout=LLM_TIMEOUT_SECONDS)


def read_pill_photo(photo: bytes, content_type: str) -> PillFeatures:
    encoded = base64.b64encode(photo).decode("utf-8")
    image = {
        "type": "input_image",
        "image_url": f"data:{content_type};base64,{encoded}",
        "detail": IMAGE_DETAIL,
    }
    try:
        response = client.responses.parse(
            model=settings.openai_model,
            instructions=INSTRUCTIONS,
            input=[{"role": "user", "content": [image]}],
            text_format=PillFeatures,
            store=False,
        )
    except (APIError, ValidationError) as error:
        raise LLMUnavailableError from error
    if response.output_parsed is None:
        raise LLMUnavailableError("AI 답에 약 특징이 없어요.")
    return response.output_parsed
