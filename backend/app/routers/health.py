"""
Health-check router.
GET /api/health  →  200 { status, models_loaded, version }
"""
from __future__ import annotations

from fastapi import APIRouter

from app.models.schemas import HealthResponse

router = APIRouter()

_MODEL_FLAGS: dict[str, bool] = {}


def register_model(name: str, loaded: bool = True) -> None:
    """Called by each service module after its model is ready."""
    _MODEL_FLAGS[name] = loaded


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        models_loaded=_MODEL_FLAGS,
        version="1.0.0",
    )
