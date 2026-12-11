FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY services/replay-engine/pyproject.toml services/replay-engine/uv.lock ./
COPY services/replay-engine/src ./src
RUN uv sync --frozen --no-dev
EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "gridflex.api:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
