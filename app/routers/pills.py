from fastapi import APIRouter, UploadFile

from app.clients.llm import read_pill_photo
from app.db import SessionDep
from app.models import Pill
from app.schemas import IdentifyResponse, SearchRequest
from app.services.pill_search import search_pills

router = APIRouter()


@router.post("/identify")
def identify(
    photo: UploadFile,
    session: SessionDep,
    second_photo: UploadFile | None = None,
) -> IdentifyResponse:
    content = photo.file.read()
    features = read_pill_photo(photo=content, content_type=photo.content_type)

    # 두번 째 사진(다른 면 사진)이 있으면 그것도 읽기
    if second_photo:
        second_content = second_photo.file.read()
        second = read_pill_photo(
            photo=second_content, content_type=second_photo.content_type
        )

        # 사진마다 한 면만 찍혀 있으니 각 면의 각인도 사진마다 하나 씩 꺼낸다.
        imprint = features.imprint_front or features.imprint_back or ""
        second_imprint = second.imprint_front or second.imprint_back
        second_color = second.color
        second_shape = second.shape

    # 사진이 한장 일 때
    else:
        second = None
        imprint = features.imprint_front or ""
        second_imprint = features.imprint_back
        second_color = None
        second_shape = None

    candidates = search_pills(
        session=session,
        imprint=imprint,
        second_imprint=second_imprint,
        color=features.color,
        second_color=second_color,
        shape=features.shape,
        second_shape=second_shape,
    )
    return IdentifyResponse(
        features=features, second_features=second, candidates=candidates
    )


@router.post("/search")
def search(body: SearchRequest, session: SessionDep) -> list[Pill]:
    return search_pills(
        session=session,
        imprint=body.imprint,
        second_imprint=body.second_imprint,
        color=body.color,
        second_color=body.second_color,
        shape=body.shape,
        second_shape=body.second_shape,
    )
