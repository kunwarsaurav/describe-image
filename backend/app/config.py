"""
Application configuration — reads from .env via pydantic-settings.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Azure Speech (pronunciation) ──────────────────────────────────────────
    azure_speech_key: str = ""
    azure_speech_region: str = "eastus"
    use_azure_pronunciation: bool = False   # set True when key is provided

    # ── Whisper STT ───────────────────────────────────────────────────────────
    whisper_model_size: str = "base"        # tiny | base | small | medium | large
    whisper_device: str = "cpu"             # cpu | cuda
    whisper_compute_type: str = "int8"      # int8 | float16 | float32

    # ── BLIP ──────────────────────────────────────────────────────────────────
    blip_model_name: str = "Salesforce/blip-image-captioning-large"
    blip_device: str = "cpu"

    # ── Sentence-Transformers ─────────────────────────────────────────────────
    embedding_model_name: str = "all-MiniLM-L6-v2"

    # ── Data / Storage ────────────────────────────────────────────────────────
    base_dir: Path = Path(__file__).resolve().parents[1]   # = backend/
    data_dir: Path = base_dir / "data"
    images_dir: Path = data_dir / "images"
    submissions_dir: Path = data_dir / "submissions"
    save_submissions: bool = True

    # ── Server ────────────────────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # ── Fluency thresholds ────────────────────────────────────────────────────
    short_pause_threshold_s: float = 0.25   # pause > this → counted
    long_pause_threshold_s: float = 1.0     # pause > this → long pause
    false_start_max_duration_s: float = 0.20

    def model_post_init(self, __context) -> None:
        """Ensure storage directories exist after settings are loaded."""
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.submissions_dir.mkdir(parents=True, exist_ok=True)

        # Auto-enable Azure if key looks non-empty
        if self.azure_speech_key and not self.use_azure_pronunciation:
            object.__setattr__(self, "use_azure_pronunciation", True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
