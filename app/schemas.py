from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import ConfirmationBase, Pill
from app.services.pill_search import MAX_CANDIDATES

# 식약처 낱알 식별 데이터에 나오는 기본 색 16가지, 모양 11가지
Color = Literal[
    "하양",
    "노랑",
    "분홍",
    "주황",
    "파랑",
    "갈색",
    "연두",
    "초록",
    "투명",
    "빨강",
    "회색",
    "보라",
    "청록",
    "자주",
    "검정",
    "남색",
]
Shape = Literal[
    "원형",
    "타원형",
    "장방형",
    "기타",
    "팔각형",
    "사각형",
    "삼각형",
    "마름모형",
    "육각형",
    "오각형",
    "반원형",
]


# 비전 AI가 사진에서 읽어서 알려주는 알약 특징(각인, 색, 모양), 사진에 안 찍혔거나 흐려서 읽지 못한 특징은 None으로 둔다
class PillFeatures(BaseModel):
    imprint_front: str | None
    imprint_back: str | None
    color: Color | None
    shape: Shape | None


# /identify 응답 => features는 화면 입력 칸을 미리 채울때, candidates는 후보 약 목록을 보여 줄 때
class IdentifyResponse(BaseModel):
    features: PillFeatures
    second_features: PillFeatures | None = None
    candidates: list[Pill]


# /search 요청 -> 약사가 고친 특징(search_pills)가 받는 것과 똑같음!
class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    imprint: str
    second_imprint: str | None = None
    color: Color | None = None
    second_color: Color | None = None
    shape: Shape | None = None
    second_shape: Shape | None = None


# 화면이 서버로 보내는 항목만 읽고 모르는(model_name) 항목이 오면 422
class ConfirmationCreate(ConfirmationBase):
    model_config = ConfigDict(extra="forbid")

    first_rank: int | None = Field(default=None, ge=1, le=MAX_CANDIDATES)
    final_rank: int = Field(ge=1, le=MAX_CANDIDATES)
    photo_count: Literal[1, 2]
    read_color: Color | None = None
    read_second_color: Color | None = None
    read_shape: Shape | None = None
    read_second_shape: Shape | None = None
    searched_color: Color | None = None
    searched_second_color: Color | None = None
    searched_shape: Shape | None = None
    searched_second_shape: Shape | None = None
