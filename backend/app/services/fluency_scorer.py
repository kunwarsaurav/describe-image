"""
Oral Fluency Scoring Service (0–5).

Measures:
  - WPM (words per minute)
  - Pause count / long pause count (via webrtcvad)
  - Repetitions (consecutive duplicate words)
  - False starts (short word + silence)
  - Speech ratio (speech time / total time)
  - Phrase continuity (inter-word gaps from whisper word timestamps)

Rubric:
  5 → smooth, no hesitation, 120-160 WPM
  4 → one hesitation max, 100-170 WPM
  3 → acceptable, few interruptions, 80-180 WPM
  2 → uneven/staccato, some interruptions
  1 → many hesitations, fragmented
  0 → highly broken / incoherent
"""
from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings
from app.models.schemas import FluencyResult
from app.routers.health import register_model
from app.utils.audio_utils import get_pauses

logger = logging.getLogger(__name__)
settings = get_settings()

register_model("fluency_scorer", True)   # rule-based, always available

# ── Rubric thresholds ─────────────────────────────────────────────────────────
# (wpm_min, wpm_max, max_pauses, max_long_pauses, max_reps, max_false_starts)
_RUBRIC = [
    # score 5
    dict(wpm_min=115, wpm_max=165, max_pauses=1, max_long_pauses=0, max_reps=0, max_fs=1),
    # score 4
    dict(wpm_min=95, wpm_max=175, max_pauses=3, max_long_pauses=0, max_reps=1, max_fs=2),
    # score 3
    dict(wpm_min=75, wpm_max=190, max_pauses=5, max_long_pauses=1, max_reps=2, max_fs=3),
    # score 2
    dict(wpm_min=55, wpm_max=210, max_pauses=8, max_long_pauses=2, max_reps=4, max_fs=5),
    # score 1
    dict(wpm_min=30, wpm_max=240, max_pauses=99, max_long_pauses=4, max_reps=99, max_fs=99),
]


# ── Repetition / false-start detection from word timestamps ──────────────────

def _count_repetitions(word_segments: list[dict]) -> int:
    """Count consecutive duplicate words from whisper timestamps."""
    if not word_segments:
        return 0
    reps = 0
    for i in range(1, len(word_segments)):
        w1 = word_segments[i - 1]["word"].lower().strip(".,!?")
        w2 = word_segments[i]["word"].lower().strip(".,!?")
        if w1 == w2:
            reps += 1
    return reps


def _count_false_starts(
    word_segments: list[dict],
    max_word_duration_s: float = 0.20,
    min_gap_after_s: float = 0.30,
) -> int:
    """
    A false start = word spoken very quickly (< 0.2s) followed by a gap (> 0.3s).
    This approximates "uh-" type false starts.
    """
    if not word_segments:
        return 0
    count = 0
    for i in range(len(word_segments) - 1):
        w = word_segments[i]
        w_next = word_segments[i + 1]
        duration = w["end"] - w["start"]
        gap = w_next["start"] - w["end"]
        if duration < max_word_duration_s and gap > min_gap_after_s:
            count += 1
    return count


def _compute_wpm(word_segments: list[dict], audio_duration_s: float) -> float:
    """Compute WPM from word count and audio duration."""
    word_count = len(word_segments)
    if audio_duration_s <= 0 or word_count == 0:
        return 0.0
    return round(word_count / (audio_duration_s / 60.0), 1)


def _compute_phrase_continuity(word_segments: list[dict]) -> float:
    """
    Average inter-word gap (seconds).
    Lower is more fluent (more continuous speech).
    """
    if len(word_segments) < 2:
        return 0.0
    gaps = [
        word_segments[i + 1]["start"] - word_segments[i]["end"]
        for i in range(len(word_segments) - 1)
    ]
    return round(sum(gaps) / len(gaps), 3)


# ── Rubric matcher ─────────────────────────────────────────────────────────────

def _apply_rubric(
    wpm: float,
    pause_count: int,
    long_pause_count: int,
    repetitions: int,
    false_starts: int,
    speech_ratio: float,
) -> int:
    """
    Check rubric rows top-down (score 5 → 1).
    Return the highest score all conditions are satisfied for.
    """
    if speech_ratio < 0.3:
        return 0   # predominantly silence → broken speech

    for score, criteria in enumerate(reversed(_RUBRIC), start=1):
        score = 5 - (len(_RUBRIC) - score)   # 5, 4, 3, 2, 1
        score = 5 - list(reversed(_RUBRIC)).index(criteria)

    for target_score in range(5, 0, -1):
        c = _RUBRIC[5 - target_score]
        if (
            c["wpm_min"] <= wpm <= c["wpm_max"]
            and pause_count     <= c["max_pauses"]
            and long_pause_count <= c["max_long_pauses"]
            and repetitions     <= c["max_reps"]
            and false_starts    <= c["max_false_starts"]
        ):
            return target_score

    # Still speaking but very poor quality
    return 1 if speech_ratio > 0.3 else 0


# Patch: _RUBRIC dicts need max_false_starts key
for r in _RUBRIC:
    if "max_false_starts" not in r:
        r["max_false_starts"] = r.pop("max_fs", 99)


# ── Public API ────────────────────────────────────────────────────────────────

def score(wav_path: Path, word_segments: list[dict]) -> FluencyResult:
    """
    Compute oral fluency score (0-5).

    Args:
        wav_path:       Path to 16 kHz mono WAV file
        word_segments:  Whisper word-level timestamps
                        [{"word": str, "start": float, "end": float}, …]
    """
    # ── Pause stats via VAD ───────────────────────────────────────────────────
    try:
        pause_stats = get_pauses(
            wav_path,
            short_threshold_s=settings.short_pause_threshold_s,
            long_threshold_s=settings.long_pause_threshold_s,
        )
    except Exception as exc:
        logger.warning(f"VAD pause detection failed: {exc}")
        pause_stats = {
            "pause_count": 0,
            "long_pause_count": 0,
            "avg_pause_duration_s": 0.0,
            "total_duration_s": 0.0,
            "speech_time_s": 0.0,
            "speech_ratio": 1.0,
        }

    total_duration_s = pause_stats["total_duration_s"]
    speech_ratio     = pause_stats["speech_ratio"]

    # ── Word-level metrics ────────────────────────────────────────────────────
    wpm         = _compute_wpm(word_segments, total_duration_s)
    repetitions = _count_repetitions(word_segments)
    false_starts = _count_false_starts(
        word_segments,
        max_word_duration_s=settings.false_start_max_duration_s,
    )

    # ── Apply rubric ──────────────────────────────────────────────────────────
    fluency_score = _apply_rubric(
        wpm=wpm,
        pause_count=pause_stats["pause_count"],
        long_pause_count=pause_stats["long_pause_count"],
        repetitions=repetitions,
        false_starts=false_starts,
        speech_ratio=speech_ratio,
    )

    logger.info(
        f"Fluency: wpm={wpm}, pauses={pause_stats['pause_count']}, "
        f"long_pauses={pause_stats['long_pause_count']}, "
        f"reps={repetitions}, false_starts={false_starts}, "
        f"speech_ratio={speech_ratio:.2f} → score={fluency_score}"
    )

    return FluencyResult(
        fluency_score=fluency_score,
        wpm=wpm,
        pause_count=pause_stats["pause_count"],
        long_pause_count=pause_stats["long_pause_count"],
        repetitions=repetitions,
        false_starts=false_starts,
        avg_pause_duration_s=pause_stats["avg_pause_duration_s"],
        speech_ratio=round(speech_ratio, 4),
    )
