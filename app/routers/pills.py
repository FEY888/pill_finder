from fastapi import APIRouter, UploadFile

from app.clients.llm import read_pill_photo
from app.schemas import IdentifyResponse

router = APIRouter()


@router.post("/identify")
def identify(photo: UploadFile) -> IdentifyResponse:
    content = photo.file.read()
    features = read_pill_photo(photo=content, content_type=photo.content_type)
    return IdentifyResponse(features=features, candidates=[])
