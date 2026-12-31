import logging
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.routers import pills

STATIC_DIR = Path(__file__).parent / "static"
INDEX_PAGE = STATIC_DIR / "index.html"
# 서버에서 INFO 로그 보이게
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI()
app.include_router(pills.router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def show_page() -> FileResponse:
    return FileResponse(INDEX_PAGE)


@app.middleware("http")
async def log_request(request: Request, call_next):
    # 요청마다 짧은 번호로 여러 약을 동시에 보내도 어느 요청인지 따라갈 수 있음.
    request_id = uuid.uuid4().hex[:8]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # 예상 못한 에러 : 에러 흐름은 로그에만 남기고, 화면에는 내용없이 500만 준다.
        logger.exception("request id=%s error", request_id)
        response = JSONResponse(
            status_code=500, content={"detail": "서버 오류가 났어요"}
        )

    took_ms = round((time.perf_counter() - started) * 1000)
    # 주소 (path)만 남긴다. 사용자 입력과 요청 본문(사진, 각인) 넘기지 않음.
    logger.info(
        "request id=%s %s %s %s %dms",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        took_ms,
    )
    response.headers["X-Request-ID"] = request_id
    return response
