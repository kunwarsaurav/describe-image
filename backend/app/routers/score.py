"""
Main scoring router.
POST /api/score  →  multipart (audio file + image_id)  →  ScoreResponse
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.models.schemas import ScoreResponse, SubmissionRecord
from app.services import (
    content_scorer,
    fluency_scorer,
    image_service,
    pronunciation_scorer,
    stt_service,
)
from app.utils.audio_utils import save_upload_as_wav

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


@router.post("/score", response_model=ScoreResponse)
async def score_response(
    audio: UploadFile = File(..., description="WebM/WAV audio recording"),
    image_id: str = Form(..., description="Image ID from /api/images"),
) -> ScoreResponse:
    """
    Full PTE Describe Image scoring pipeline:
    1. Convert audio → WAV
    2. STT (faster-whisper)
    3. Image captioning (BLIP)
    4. Content scoring (0-6)
    5. If content == 0 → return final_score = 0
    6. Pronunciation scoring (0-5)
    7. Fluency scoring (0-5)
    8. Aggregate & persist
    """
    t_start = time.perf_counter()
    submission_id = str(uuid.uuid4())

    # ── 1. Save & convert audio ───────────────────────────────────────────────
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file received.")

    wav_path: Path = settings.submissions_dir / f"{submission_id}.wav"
    try:
        save_upload_as_wav(audio_bytes, wav_path)
    except Exception as exc:
        logger.error(f"Audio conversion failed: {exc}")
        raise HTTPException(status_code=422, detail=f"Audio processing error: {exc}")

    # ── 2. Speech-to-text ─────────────────────────────────────────────────────
    logger.info(f"[{submission_id}] Running STT …")
    stt_result = stt_service.transcribe(wav_path)
    transcript: str = stt_result["transcript"].strip()
    detected_language: str = stt_result.get("language", "en")
    word_segments = stt_result.get("segments", [])

    logger.info(f"[{submission_id}] Transcript ({len(transcript)} chars): {transcript[:80]}…")

    # ── 3. Image understanding ────────────────────────────────────────────────
    logger.info(f"[{submission_id}] Running BLIP captioning for image_id={image_id} …")
    image_path = _resolve_image(image_id)
    if image_path is None:
        raise HTTPException(status_code=404, detail=f"Image '{image_id}' not found.")

    image_result = image_service.describe_image(image_path)
    image_description: str = image_result["caption"]
    content_features = image_result["features"]

    # ── 4. Content scoring ────────────────────────────────────────────────────
    logger.info(f"[{submission_id}] Scoring content …")
    content_result = content_scorer.score(
        transcript=transcript,
        image_description=image_description,
        features=content_features,
    )
    c_score: int = content_result.content_score

    # ── 5. Early exit if content == 0 ─────────────────────────────────────────
    if c_score == 0:
        logger.info(f"[{submission_id}] Content=0 → final_score=0")
        elapsed = time.perf_counter() - t_start
        _maybe_persist(
            submission_id, image_id, wav_path, transcript,
            c_score, 0, 0, 0,
        )
        from app.models.schemas import FluencyResult, PronunciationResult
        return ScoreResponse(
            image_id=image_id,
            submission_id=submission_id,
            transcript=transcript,
            detected_language=detected_language,
            content_score=0,
            content_features=content_result.content_features,
            pronunciation=PronunciationResult(
                pronunciation_score=0,
                accuracy=0.0,
                stress_quality=0.0,
                intelligibility=0.0,
            ),
            fluency=FluencyResult(
                fluency_score=0,
                wpm=0.0,
                pause_count=0,
                long_pause_count=0,
                repetitions=0,
                false_starts=0,
            ),
            final_score=0,
            final_score_breakdown="Content=0 → Final=0",
            image_description=image_description,
            semantic_similarity=content_result.semantic_similarity,
            keyword_coverage=content_result.keyword_coverage,
            entity_coverage=content_result.entity_coverage,
            lexical_richness=content_result.lexical_richness,
            repetition_ratio=content_result.repetition_ratio,
            processing_time_s=elapsed,
        )

    # ── 6. Pronunciation scoring ──────────────────────────────────────────────
    logger.info(f"[{submission_id}] Scoring pronunciation …")
    pron_result = pronunciation_scorer.score(wav_path, transcript)

    # ── 7. Fluency scoring ────────────────────────────────────────────────────
    logger.info(f"[{submission_id}] Scoring fluency …")
    flu_result = fluency_scorer.score(wav_path, word_segments)

    # ── 8. Aggregate ──────────────────────────────────────────────────────────
    final_score = c_score + pron_result.pronunciation_score + flu_result.fluency_score
    final_score = min(final_score, 16)
    breakdown = (
        f"{c_score} (content) + "
        f"{pron_result.pronunciation_score} (pronunciation) + "
        f"{flu_result.fluency_score} (fluency) = {final_score}"
    )

    elapsed = time.perf_counter() - t_start
    logger.info(f"[{submission_id}] Final score={final_score} in {elapsed:.2f}s")

    # ── 9. Persist ────────────────────────────────────────────────────────────
    _maybe_persist(
        submission_id, image_id, wav_path, transcript,
        c_score, pron_result.pronunciation_score, flu_result.fluency_score, final_score,
    )

    return ScoreResponse(
        image_id=image_id,
        submission_id=submission_id,
        transcript=transcript,
        detected_language=detected_language,
        content_score=c_score,
        content_features=content_result.content_features,
        pronunciation=pron_result,
        fluency=flu_result,
        final_score=final_score,
        final_score_breakdown=breakdown,
        image_description=image_description,
        semantic_similarity=content_result.semantic_similarity,
        keyword_coverage=content_result.keyword_coverage,
        entity_coverage=content_result.entity_coverage,
        lexical_richness=content_result.lexical_richness,
        repetition_ratio=content_result.repetition_ratio,
        processing_time_s=elapsed,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _resolve_image(image_id: str) -> Path | None:
    """
    Find the actual image file corresponding to image_id (e.g. 'img_001').
    Falls back to scanning the images directory for a numbered match.
    """
    images_dir = settings.images_dir
    valid_suffixes = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

    # Try direct filename first (image_id IS the filename without extension)
    for ext in valid_suffixes:
        candidate = images_dir / f"{image_id}{ext}"
        if candidate.exists():
            return candidate

    # Try numbered lookup
    try:
        idx = int(image_id.replace("img_", "")) - 1
        paths = sorted(
            p for p in images_dir.iterdir() if p.suffix.lower() in valid_suffixes
        )
        if 0 <= idx < len(paths):
            return paths[idx]
    except (ValueError, OSError):
        pass

    return None


def _maybe_persist(
    submission_id: str,
    image_id: str,
    wav_path: Path,
    transcript: str,
    content_score: int,
    pronunciation_score: int,
    fluency_score: int,
    final_score: int,
) -> None:
    if not settings.save_submissions:
        return
    try:
        record = SubmissionRecord(
            submission_id=submission_id,
            image_id=image_id,
            image_type="general",
            audio_path=str(wav_path) if wav_path.exists() else None,
            transcript=transcript,
            content_score=content_score,
            pronunciation_score=pronunciation_score,
            fluency_score=fluency_score,
            final_score=final_score,
        )
        json_path = settings.submissions_dir / f"{submission_id}.json"
        json_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning(f"Failed to persist submission: {exc}")
