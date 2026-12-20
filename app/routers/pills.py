from fastapi import APIRouter, UploadFile

from app.clients.llm import read_pill_photo
from app.db import SessionDep
from app.schemas import IdentifyResponse
from app.services.pill_search import search_pills

router = APIRouter()


@router.post("/identify")
def identify(photo: UploadFile, session: SessionDep) -> IdentifyResponse:
    content = photo.file.read()
    features = read_pill_photo(photo=content, content_type=photo.content_type)
    candidates = search_pills(
        session=session,
        imprint=features.imprint_front or "",
        second_imprint=features.imprint_back,
        color=features.color,
        shape=features.shape,
    )
    return IdentifyResponse(features=features, candidates=candidates)
