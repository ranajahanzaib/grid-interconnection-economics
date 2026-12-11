"""Versioned API for deterministic replay requests."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .models import Scenario
from .simulator import replay

app = FastAPI(title="GridFlex Replay API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:3004",
        "http://127.0.0.1:3004",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["content-type"],
)


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/replays")
def create_replay(scenario: Scenario) -> dict[str, object]:
    try:
        result = replay(scenario)
        return result.model_dump(mode="json")
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
