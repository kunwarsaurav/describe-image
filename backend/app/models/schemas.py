"""
Pydantic request / response schemas for the scoring API.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Image list ─────────────────────────────────────────────────────────────────

class ImageInfo(BaseModel):
    image_id: str
    filename: str
    url: str
    image_type: str = "general"


class ImageListResponse(BaseModel):
    images: list[ImageInfo]


# ── Score request (multipart — parsed by FastAPI directly, not Pydantic) ──────
# No schema needed for multipart; defined inline in the router.


# ── Sub-component results ──────────────────────────────────────────────────────

class ContentFeatures(BaseModel):
    main_features: list[str] = Field(default_factory=list)
    relationships: list[str] = Field(default_factory=list)
    details: list[str] = Field(default_factory=list)


class ContentResult(BaseModel):
    content_score: int = Field(ge=0, le=6)
    content_features: ContentFeatures
    semantic_similarity: float
    keyword_coverage: float
    entity_coverage: float
    lexical_richness: float
    repetition_ratio: float
    image_description: str


class PronunciationResult(BaseModel):
    pronunciation_score: int = Field(ge=0, le=5)
    accuracy: float = Field(ge=0.0, le=1.0)
    stress_quality: float = Field(ge=0.0, le=1.0)
    intelligibility: float = Field(ge=0.0, le=1.0)
    provider: str = "wav2vec2"   # "azure" | "wav2vec2"


class FluencyResult(BaseModel):
    fluency_score: int = Field(ge=0, le=5)
    wpm: float
    pause_count: int
    long_pause_count: int
    repetitions: int
    false_starts: int
    avg_pause_duration_s: float = 0.0
    speech_ratio: float = 1.0   # speech_time / total_time


# ── Main score response ────────────────────────────────────────────────────────

class ScoreResponse(BaseModel):
    # identification
    image_id: str
    submission_id: str

    # transcript
    transcript: str
    detected_language: str = "en"

    # component scores
    content_score: int = Field(ge=0, le=6)
    content_features: ContentFeatures
    pronunciation: PronunciationResult
    fluency: FluencyResult

    # final
    final_score: int = Field(ge=0, le=16)
    final_score_breakdown: str   # e.g. "5 + 4 + 4 = 13"

    # image understanding
    image_description: str
    semantic_similarity: float
    keyword_coverage: float
    entity_coverage: float
    lexical_richness: float
    repetition_ratio: float

    # meta
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    processing_time_s: float = 0.0


# ── Dataset record (persisted to disk) ─────────────────────────────────────────

class SubmissionRecord(BaseModel):
    submission_id: str
    image_id: str
    image_type: str
    audio_path: Optional[str] = None
    transcript: str
    content_score: int
    pronunciation_score: int
    fluency_score: int
    final_score: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── Health ─────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "ok"
    models_loaded: dict[str, bool] = Field(default_factory=dict)
    version: str = "1.0.0"
