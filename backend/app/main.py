"""
FastAPI application entry-point.

Startup lifecycle:
  1. Load all heavy ML models into module-level singletons.
  2. Mount static files for serving sample images.
  3. Register routers.
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routers import health, images, score

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Pre-load all models at startup to avoid cold-start latency per request."""
    logger.info("=== PTE Scoring Backend — Starting Up ===")
    t0 = time.perf_counter()

    # Import services (each module has a module-level singleton loader)
    from app.services import stt_service, image_service, content_scorer  # noqa: F401
    from app.services import pronunciation_scorer, fluency_scorer  # noqa: F401

    elapsed = time.perf_counter() - t0
    logger.info(f"=== All models loaded in {elapsed:.1f}s ===")

    yield  # ── application runs ────────────────────────────────────────────

    logger.info("=== PTE Scoring Backend — Shutting Down ===")


app = FastAPI(
    title="PTE Describe Image — Scoring API",
    version="1.0.0",
    description=(
        "Automated scoring for PTE Academic 'Describe Image' speaking task. "
        "Returns Content (0-6), Pronunciation (0-5), Oral Fluency (0-5)."
    ),
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static files (sample images) ──────────────────────────────────────────────
app.mount(
    "/images",
    StaticFiles(directory=str(settings.images_dir)),
    name="images",
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(health.router, prefix="/api", tags=["Health"])
app.include_router(images.router, prefix="/api", tags=["Images"])
app.include_router(score.router, prefix="/api", tags=["Scoring"])


@app.get("/", include_in_schema=False)
async def root():
    return {"message": "PTE Describe Image Scoring API", "docs": "/docs"}
