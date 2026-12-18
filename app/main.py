from fastapi import FastAPI

from app.routers import pills

app = FastAPI()
app.include_router(pills.router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
