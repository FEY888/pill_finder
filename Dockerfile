FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

WORKDIR /app

ENV UV_NO_DEV=1
ENV UV_COMPILE_BYTECODE=1

COPY . /app
RUN uv sync --locked

ENV PATH="/app/.venv/bin:$PATH"

# 접속 로그(access log)는 주소 뒤 ?검색어까지 찍어서 끈다. 요청 로그는 app/main.py가 남긴다.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
