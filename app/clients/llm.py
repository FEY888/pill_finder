import base64

from openai import OpenAI

from app.config import settings
from app.schemas import PillFeatures

LLM_TIMEOUT_SECONDS = 30
IMAGE_DETAIL = "original"
INSTRUCTIONS = (
    "사진 속 알약 하나의 겉모습만 글로 옮긴다. 약 이름은 추측하지 않는다."
    "각인은 보이는 글자를 대소문자까지 그대로 쓰고, 분할선은 각인으로 적지 않는다."
    "안 보이거나 확실하지 않은 칸은 null로 둔다."
)

client = OpenAI(api_key=settings.openai_api_key, timeout=LLM_TIMEOUT_SECONDS)


def read_pill_photo(photo: bytes, content_type: str) -> PillFeatures:
    encoded = base64.b64encode(photo).decode("utf-8")
    image = {
        "type": "input_image",
        "image_url": f"data:{content_type};base64,{encoded}",
        "detail": IMAGE_DETAIL,
    }
    response = client.responses.parse(
        model=settings.openai_model,
        instructions=INSTRUCTIONS,
        input=[{"role": "user", "content": [image]}],
        text_format=PillFeatures,
        store=False,
    )
    return response.output_parsed
