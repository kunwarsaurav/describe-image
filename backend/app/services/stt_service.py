"""
Speech-to-Text service.

Primary:  openai-whisper  (pure PyTorch — works on Python 3.14, no ctranslate2 DLL)
Fallback: faster-whisper  (needs ctranslate2, blocked on some Windows policies)

Singleton pattern: model loaded once at import and reused across requests.
"""
from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings
from app.routers.health import register_model

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Singleton state ───────────────────────────────────────────────────────────
_whisper_model = None
_backend: str = "none"   # "openai" | "faster" | "none"


def _load_openai_whisper():
    """Load openai-whisper (pure PyTorch, no ctranslate2)."""
    import whisper
    model_size = settings.whisper_model_size   # tiny|base|small|medium|large
    logger.info(f"Loading openai-whisper '{model_size}' …")
    model = whisper.load_model(model_size)
    logger.info("openai-whisper ready.")
    return model, "openai"


def _load_faster_whisper():
    """Load faster-whisper (requires ctranslate2 DLL)."""
    from faster_whisper import WhisperModel
    logger.info(f"Loading faster-whisper '{settings.whisper_model_size}' …")
    model = WhisperModel(
        settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )
    logger.info("faster-whisper ready.")
    return model, "faster"


def _get_model():
    global _whisper_model, _backend
    if _whisper_model is not None:
        return _whisper_model, _backend

    # Try openai-whisper first (no native DLL required)
    try:
        _whisper_model, _backend = _load_openai_whisper()
        register_model("whisper_openai", True)
        return _whisper_model, _backend
    except Exception as exc:
        logger.warning(f"openai-whisper failed to load: {exc}")

    # Try faster-whisper
    try:
        _whisper_model, _backend = _load_faster_whisper()
        register_model("whisper_faster", True)
        return _whisper_model, _backend
    except Exception as exc:
        logger.error(f"faster-whisper failed to load: {exc}")
        register_model("whisper_openai", False)
        register_model("whisper_faster", False)
        _backend = "none"
        return None, "none"


# Pre-load at import (called from main.py lifespan)
_get_model()


# ── Transcription helpers ─────────────────────────────────────────────────────

def _transcribe_openai(model, wav_path: Path) -> dict:
    """Transcribe with openai-whisper and extract word-level segments."""
    result = model.transcribe(
        str(wav_path),
        language=None,          # auto-detect
        word_timestamps=True,
        verbose=False,
    )

    word_segments: list[dict] = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            word_segments.append({
                "word":        w["word"].strip(),
                "start":       round(w["start"], 3),
                "end":         round(w["end"], 3),
                "probability": round(w.get("probability", 1.0), 4),
            })

    transcript = result.get("text", "").strip()
    language   = result.get("language", "en")

    # Estimate duration from last segment
    segs = result.get("segments", [])
    duration = segs[-1]["end"] if segs else 0.0

    return {
        "transcript":         transcript,
        "language":           language,
        "language_probability": 1.0,
        "segments":           word_segments,
        "duration_s":         round(duration, 2),
    }


def _transcribe_faster(model, wav_path: Path) -> dict:
    """Transcribe with faster-whisper."""
    segments_gen, info = model.transcribe(
        str(wav_path),
        beam_size=5,
        word_timestamps=True,
        language=None,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
    )

    word_segments: list[dict] = []
    full_text_parts: list[str] = []

    for seg in segments_gen:
        full_text_parts.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                word_segments.append({
                    "word":        w.word.strip(),
                    "start":       round(w.start, 3),
                    "end":         round(w.end, 3),
                    "probability": round(w.probability, 4),
                })

    return {
        "transcript":          " ".join(full_text_parts),
        "language":            info.language,
        "language_probability": round(info.language_probability, 4),
        "segments":            word_segments,
        "duration_s":          round(info.duration, 2),
    }


def _transcribe_fallback(wav_path: Path) -> dict:
    """Last-resort: return empty transcript so pipeline doesn't crash."""
    logger.error("No STT model available — returning empty transcript.")
    return {
        "transcript": "",
        "language": "en",
        "language_probability": 0.0,
        "segments": [],
        "duration_s": 0.0,
    }


# ── Public API ────────────────────────────────────────────────────────────────

def transcribe(wav_path: Path) -> dict:
    """
    Transcribe a WAV file.

    Returns:
        {
            "transcript": str,
            "language":   str,
            "segments":   [{"word": str, "start": float, "end": float, "probability": float}]
            "duration_s": float,
        }
    """
    model, backend = _get_model()

    if backend == "none" or model is None:
        return _transcribe_fallback(wav_path)

    try:
        if backend == "openai":
            result = _transcribe_openai(model, wav_path)
        else:
            result = _transcribe_faster(model, wav_path)

        logger.info(
            f"[{backend}] Transcribed '{wav_path.name}': "
            f"lang={result['language']}, {len(result['segments'])} words, "
            f"text='{result['transcript'][:60]}…'"
        )
        return result

    except Exception as exc:
        logger.error(f"Transcription failed: {exc}")
        return _transcribe_fallback(wav_path)
