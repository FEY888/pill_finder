from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.routers import pills

INDEX_PAGE = Path(__file__).parent / "static" / "index.html"

app = FastAPI()
app.include_router(pills.router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def show_page() -> FileResponse:
    return FileResponse(INDEX_PAGE)
