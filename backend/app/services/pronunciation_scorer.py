"""
Pronunciation Scoring Service (0–5).

Primary:  Azure Cognitive Services Speech SDK (phoneme-level assessment)
Fallback: wav2vec2 forced-alignment + phoneme error rate

Rubric:
  5 → highly proficient — clear vowels/consonants, correct stress, native-like
  4 → advanced — minor distortion only
  3 → good — understandable, some errors
  2 → intermediate — several errors, accent adaptation needed
  1 → intrusive — strong pronunciation problems
  0 → non-English / unintelligible
"""
from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings
from app.models.schemas import PronunciationResult
from app.routers.health import register_model

logger = logging.getLogger(__name__)
settings = get_settings()


# ── Azure scorer ──────────────────────────────────────────────────────────────

def _score_azure(wav_path: Path, transcript: str) -> PronunciationResult:
    """
    Use Azure Speech SDK PronunciationAssessment.
    Returns accuracy, fluency, completeness, prosody scores (all 0–100).
    Maps to 0–5.
    """
    import azure.cognitiveservices.speech as speechsdk

    audio_config = speechsdk.AudioConfig(filename=str(wav_path))
    speech_config = speechsdk.SpeechConfig(
        subscription=settings.azure_speech_key,
        region=settings.azure_speech_region,
    )
    speech_config.speech_recognition_language = "en-US"

    pron_config = speechsdk.PronunciationAssessmentConfig(
        reference_text=transcript,
        grading_system=speechsdk.PronunciationAssessmentGradingSystem.HundredMark,
        granularity=speechsdk.PronunciationAssessmentGranularity.Phoneme,
    )

    recognizer = speechsdk.SpeechRecognizer(
        speech_config=speech_config, audio_config=audio_config
    )
    pron_config.apply_to(recognizer)

    result = recognizer.recognize_once()

    if result.reason != speechsdk.ResultReason.RecognizedSpeech:
        logger.warning(f"Azure recognition failed: {result.reason}")
        return _score_fallback(wav_path, transcript)

    pron_result = speechsdk.PronunciationAssessmentResult(result)

    accuracy      = pron_result.accuracy_score / 100.0
    fluency       = pron_result.fluency_score / 100.0
    completeness  = pron_result.completeness_score / 100.0

    # Stress quality approximated from prosody if available, else fluency proxy
    try:
        prosody = pron_result.prosody_score / 100.0
    except AttributeError:
        prosody = fluency

    intelligibility = (accuracy * 0.5 + completeness * 0.3 + fluency * 0.2)

    # Map to 0-5 based on strict rubric
    pron_score = _apply_rubric(accuracy, prosody, intelligibility)

    logger.info(f"Azure pronunciation: acc={accuracy:.2f}, prosody={prosody:.2f}, intell={intelligibility:.2f} → {pron_score}")

    return PronunciationResult(
        pronunciation_score=pron_score,
        accuracy=round(accuracy, 4),
        stress_quality=round(prosody, 4),
        intelligibility=round(intelligibility, 4),
        provider="azure",
    )


# ── wav2vec2 fallback scorer ──────────────────────────────────────────────────

_wav2vec_processor = None
_wav2vec_model = None


def _get_wav2vec():
    global _wav2vec_processor, _wav2vec_model
    if _wav2vec_model is None:
        from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
        import torch

        model_name = "facebook/wav2vec2-base-960h"
        logger.info(f"Loading wav2vec2 model: {model_name} …")
        _wav2vec_processor = Wav2Vec2Processor.from_pretrained(model_name)
        _wav2vec_model = Wav2Vec2ForCTC.from_pretrained(model_name)
        _wav2vec_model.eval()
        register_model("wav2vec2", True)
        logger.info("wav2vec2 model ready.")
    return _wav2vec_processor, _wav2vec_model


def _score_fallback(wav_path: Path, reference_transcript: str) -> PronunciationResult:
    """
    Use wav2vec2 to decode audio, then compare to reference transcript
    to estimate phoneme/word accuracy.

    Steps:
      1. Decode audio → hypothesis text via wav2vec2
      2. Compute word error rate (WER) vs reference
      3. Map WER → accuracy score
      4. Estimate stress_quality from pitch analysis
      5. Map composite → 0-5
    """
    import torch
    import numpy as np
    from app.utils.audio_utils import load_audio, get_prosody_features

    try:
        processor, model = _get_wav2vec()
    except Exception as exc:
        logger.error(f"wav2vec2 load error: {exc}")
        return _default_result()

    # Load audio
    y, sr = load_audio(wav_path)

    # wav2vec2 inference
    try:
        inputs = processor(y, sampling_rate=sr, return_tensors="pt", padding=True)
        with torch.no_grad():
            logits = model(**inputs).logits
        predicted_ids = torch.argmax(logits, dim=-1)
        hypothesis = processor.batch_decode(predicted_ids)[0].lower().strip()
    except Exception as exc:
        logger.warning(f"wav2vec2 inference failed: {exc}")
        return _default_result()

    # Word Error Rate
    wer = _word_error_rate(reference_transcript.lower(), hypothesis)
    accuracy = max(0.0, 1.0 - wer)

    # Prosody for stress_quality
    try:
        prosody = get_prosody_features(wav_path)
        # Pitch variability as a proxy for stress quality
        pitch_std = prosody["pitch_std_hz"]
        # Native-like English speech: pitch std > 25 Hz is usually sufficient
        stress_quality = min(pitch_std / 25.0, 1.0) if pitch_std > 0 else 0.5
    except Exception:
        stress_quality = 0.5

    intelligibility = min(accuracy * 1.1, 1.0)
    pron_score = _apply_rubric(accuracy, stress_quality, intelligibility)

    logger.info(
        f"wav2vec2 pronunciation: WER={wer:.3f}, acc={accuracy:.3f}, "
        f"stress={stress_quality:.3f}, intell={intelligibility:.3f} → {pron_score}"
    )

    return PronunciationResult(
        pronunciation_score=pron_score,
        accuracy=round(accuracy, 4),
        stress_quality=round(stress_quality, 4),
        intelligibility=round(intelligibility, 4),
        provider="wav2vec2",
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

import re

def _word_error_rate(reference: str, hypothesis: str) -> float:
    """Compute WER using dynamic programming."""
    reference = re.sub(r'[^\w\s]', '', reference).lower()
    hypothesis = re.sub(r'[^\w\s]', '', hypothesis).lower()
    ref_words = reference.split()
    hyp_words = hypothesis.split()
    if not ref_words:
        return 1.0

    # DP table
    d = [[0] * (len(hyp_words) + 1) for _ in range(len(ref_words) + 1)]
    for i in range(len(ref_words) + 1):
        d[i][0] = i
    for j in range(len(hyp_words) + 1):
        d[0][j] = j

    for i in range(1, len(ref_words) + 1):
        for j in range(1, len(hyp_words) + 1):
            cost = 0 if ref_words[i - 1] == hyp_words[j - 1] else 1
            d[i][j] = min(
                d[i - 1][j] + 1,
                d[i][j - 1] + 1,
                d[i - 1][j - 1] + cost,
            )

    return d[len(ref_words)][len(hyp_words)] / len(ref_words)


def _apply_rubric(accuracy: float, stress_quality: float, intelligibility: float) -> int:
    """Map metrics to integer [0–5] based on PTE rubric."""
    if intelligibility >= 0.75 and accuracy >= 0.75 and stress_quality >= 0.75:
        return 5
    if intelligibility >= 0.60 and accuracy >= 0.60 and stress_quality >= 0.60:
        return 4
    if intelligibility >= 0.45 and accuracy >= 0.45:
        return 3
    if intelligibility >= 0.30 and accuracy >= 0.30:
        return 2
    if intelligibility >= 0.15 and accuracy >= 0.15:
        return 1
    return 0


def _default_result() -> PronunciationResult:
    return PronunciationResult(
        pronunciation_score=2,
        accuracy=0.5,
        stress_quality=0.5,
        intelligibility=0.5,
        provider="default",
    )


# ── Pre-load fallback model ───────────────────────────────────────────────────
if not settings.use_azure_pronunciation:
    try:
        _get_wav2vec()
    except Exception as exc:
        logger.error(f"Failed to pre-load wav2vec2: {exc}")
        register_model("wav2vec2", False)


# ── Public API ────────────────────────────────────────────────────────────────

def score(wav_path: Path, transcript: str) -> PronunciationResult:
    """
    Score pronunciation (0-5).
    Uses Azure if configured, otherwise wav2vec2 fallback.
    """
    if settings.use_azure_pronunciation and settings.azure_speech_key:
        try:
            return _score_azure(wav_path, transcript)
        except Exception as exc:
            logger.warning(f"Azure scorer error, falling back to wav2vec2: {exc}")

    return _score_fallback(wav_path, transcript)
