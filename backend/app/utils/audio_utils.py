"""
Audio utilities: format conversion, silence detection, VAD helpers.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

try:
    import webrtcvad
except ImportError:
    try:
        import webrtcvad_wheels as webrtcvad  # Python 3.12+ wheels package
    except ImportError:
        webrtcvad = None  # VAD will be skipped gracefully

from pydub import AudioSegment

logger = logging.getLogger(__name__)

# ── Public constants ──────────────────────────────────────────────────────────
TARGET_SR = 16_000      # 16 kHz — required by whisper & wav2vec2
VAD_FRAME_MS = 30       # ms — webrtcvad supports 10/20/30
VAD_AGGRESSIVENESS = 2  # 0 (least aggressive) to 3 (most aggressive)


# ── Format conversion ─────────────────────────────────────────────────────────

def save_upload_as_wav(audio_bytes: bytes, output_path: Path) -> None:
    """
    Convert any browser-recorded audio (WebM/Opus, MP4, WAV, OGG …)
    to a 16 kHz mono WAV file suitable for all downstream models.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # pydub detects format automatically from magic bytes
    try:
        seg = AudioSegment.from_file(io.BytesIO(audio_bytes))
    except Exception as exc:
        # Try forcing WebM if auto-detect fails
        try:
            seg = AudioSegment.from_file(io.BytesIO(audio_bytes), format="webm")
        except Exception:
            raise RuntimeError(f"Cannot decode audio: {exc}") from exc

    seg = seg.set_channels(1).set_frame_rate(TARGET_SR).set_sample_width(2)
    seg.export(str(output_path), format="wav")
    logger.debug(f"Saved WAV: {output_path} ({len(seg)}ms)")


def load_audio(wav_path: Path) -> tuple[np.ndarray, int]:
    """Return (waveform float32, sample_rate) normalised to TARGET_SR."""
    y, sr = librosa.load(str(wav_path), sr=TARGET_SR, mono=True)
    return y, sr


# ── VAD / Pause detection ─────────────────────────────────────────────────────

def get_speech_segments(
    wav_path: Path,
    aggressiveness: int = VAD_AGGRESSIVENESS,
    frame_ms: int = VAD_FRAME_MS,
) -> list[dict]:
    """
    Use webrtcvad to detect voiced / unvoiced frames.
    Falls back to librosa energy-threshold if webrtcvad is unavailable.

    Returns a list of dicts:
      { "start_s": float, "end_s": float, "is_speech": bool }
    """
    y, sr = load_audio(wav_path)

    # ── Fallback: librosa energy-based VAD ────────────────────────────────────
    if webrtcvad is None:
        logger.warning("webrtcvad not available — using librosa energy fallback")
        frame_len = int(sr * frame_ms / 1000)
        rms = librosa.feature.rms(y=y, frame_length=frame_len, hop_length=frame_len)[0]
        threshold = rms.mean() * 0.5
        segments = []
        for i, r in enumerate(rms):
            start_s = i * frame_ms / 1000.0
            segments.append({
                "start_s": start_s,
                "end_s": start_s + frame_ms / 1000.0,
                "is_speech": bool(r > threshold),
            })
        return segments

    # ── Primary: webrtcvad ────────────────────────────────────────────────────
    pcm = (y * 32767).astype(np.int16).tobytes()
    frame_bytes = int(sr * frame_ms / 1000) * 2   # 2 bytes per int16 sample
    vad = webrtcvad.Vad(aggressiveness)

    segments: list[dict] = []
    offset = 0
    frame_duration_s = frame_ms / 1000.0

    while offset + frame_bytes <= len(pcm):
        frame = pcm[offset : offset + frame_bytes]
        try:
            is_speech = vad.is_speech(frame, sr)
        except Exception:
            is_speech = False

        start_s = (offset // 2) / sr
        segments.append(
            {
                "start_s": start_s,
                "end_s": start_s + frame_duration_s,
                "is_speech": is_speech,
            }
        )
        offset += frame_bytes

    return segments


def get_pauses(
    wav_path: Path,
    short_threshold_s: float = 0.25,
    long_threshold_s: float = 1.0,
) -> dict:
    """
    Returns pause statistics from VAD output.
    """
    segs = get_speech_segments(wav_path)

    pauses: list[float] = []
    silence_start: float | None = None

    for seg in segs:
        if not seg["is_speech"]:
            if silence_start is None:
                silence_start = seg["start_s"]
        else:
            if silence_start is not None:
                duration = seg["start_s"] - silence_start
                if duration >= short_threshold_s:
                    pauses.append(duration)
                silence_start = None

    # Close any trailing silence
    if silence_start is not None and segs:
        duration = segs[-1]["end_s"] - silence_start
        if duration >= short_threshold_s:
            pauses.append(duration)

    total_duration = segs[-1]["end_s"] if segs else 0.0
    speech_time = sum(
        seg["end_s"] - seg["start_s"] for seg in segs if seg["is_speech"]
    )

    return {
        "pauses": pauses,
        "pause_count": len(pauses),
        "long_pause_count": sum(1 for p in pauses if p >= long_threshold_s),
        "avg_pause_duration_s": float(np.mean(pauses)) if pauses else 0.0,
        "total_duration_s": total_duration,
        "speech_time_s": speech_time,
        "speech_ratio": speech_time / total_duration if total_duration > 0 else 1.0,
    }


# ── Pitch / prosody ───────────────────────────────────────────────────────────

def get_prosody_features(wav_path: Path) -> dict:
    """
    Extract basic prosody features using librosa:
    - pitch (F0) mean & std
    - energy mean & std
    - tempo (BPM estimate)
    """
    y, sr = load_audio(wav_path)

    # Pitch via pyin
    f0, voiced_flag, _ = librosa.pyin(
        y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7")
    )
    voiced_f0 = f0[voiced_flag] if voiced_flag is not None else np.array([])

    # Energy (RMS)
    rms = librosa.feature.rms(y=y)[0]

    # Tempo
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)

    return {
        "pitch_mean_hz": float(np.mean(voiced_f0)) if len(voiced_f0) > 0 else 0.0,
        "pitch_std_hz": float(np.std(voiced_f0)) if len(voiced_f0) > 0 else 0.0,
        "energy_mean": float(np.mean(rms)),
        "energy_std": float(np.std(rms)),
        "tempo_bpm": float(tempo) if np.isscalar(tempo) else float(tempo[0]),
        "voiced_ratio": float(np.sum(voiced_flag) / len(voiced_flag))
        if voiced_flag is not None and len(voiced_flag) > 0
        else 0.0,
    }
