from fastapi import APIRouter, HTTPException, UploadFile

from app.clients.llm import LLMUnavailableError, read_pill_photo
from app.config import settings
from app.db import SessionDep
from app.models import Confirmation, Pill
from app.schemas import (
    ConfirmationCreate,
    IdentifyResponse,
    PillFeatures,
    SearchRequest,
)
from app.services.confirmations import (
    delete_confirmation,
    list_confirmations,
    save_confirmation,
)
from app.services.pill_search import search_pills

router = APIRouter()


# 사진 한장에는 한면만 보이기 때문에 AI가 두칸에 나눠 적은 글자는 이어 붙인다.
def join_face(features: PillFeatures) -> str:
    parts = []
    for imprint in [features.imprint_front, features.imprint_back]:
        if imprint:
            parts.append(imprint)
    return " ".join(parts)


# OpenAI 장애는 내 서버에러 500이 아니라서 503으로 에러 던지기
def read_photo(photo: UploadFile) -> PillFeatures:
    try:
        return read_pill_photo(photo=photo.file.read(), content_type=photo.content_type)
    except LLMUnavailableError as error:
        raise HTTPException(
            status_code=503,
            detail="사진 인식에 실패 했어요. 각인을 직접 입력 해 주세요",
        ) from error


@router.post("/identify")
def identify(
    photo: UploadFile,
    session: SessionDep,
    second_photo: UploadFile | None = None,
) -> IdentifyResponse:
    features = read_photo(photo=photo)

    # 두번 째 사진(다른 면 사진)이 있으면 그것도 읽기
    if second_photo:
        second = read_photo(photo=second_photo)

        # 사진마다 한 면만 찍혀 있으니 각 면의 각인도 사진마다 하나 씩 꺼낸다.
        imprint = join_face(features=features)
        second_imprint = join_face(features=second)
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


# AI가 잘못 읽은 각인을 약사가 수정해서 다시 찾는다. 사진을 다시 보내지않아서 비용 발생 없고, 식약처가 멈춰도 동작한다.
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


# 약사가 확정을 누르면 기록을 저장한다.
@router.post("/confirmations")
def confirm(body: ConfirmationCreate, session: SessionDep) -> Confirmation:
    confirmation = Confirmation.model_validate(
        body, update={"model_name": settings.openai_model}
    )
    return save_confirmation(session=session, confirmation=confirmation)


# 약 확정 내역 화면용, 최신순으로 보여준다.
@router.get("/confirmations")
def history(session: SessionDep, name: str | None = None) -> list[Confirmation]:
    return list_confirmations(session=session, name=name)


# 약사가 잘못 확정 누른 것은 삭제한다.
@router.delete("/confirmations/{confirmation_id}", status_code=204)
def remove(confirmation_id: int, session: SessionDep) -> None:
    is_deleted = delete_confirmation(session=session, confirmation_id=confirmation_id)
    if not is_deleted:
        raise HTTPException(status_code=404, detail="확정 기록이 없어요")
