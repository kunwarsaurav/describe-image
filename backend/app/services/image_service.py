"""
Image understanding service using BLIP image captioning.

Generates:
  - A primary natural-language caption (BLIP)
  - Structured feature extraction (spaCy NLP on caption)
  - Optional OCR (pytesseract) for text in charts/slides
"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

import torch
from PIL import Image
from transformers import BlipForConditionalGeneration, BlipProcessor

from app.config import get_settings
from app.routers.health import register_model
from app.utils.nlp_utils import (
    extract_entities,
    extract_keywords,
    extract_relationships,
)

logger = logging.getLogger(__name__)
settings = get_settings()

# ── BLIP singleton ────────────────────────────────────────────────────────────
_processor: BlipProcessor | None = None
_model: BlipForConditionalGeneration | None = None


def _get_blip():
    global _processor, _model
    if _model is None:
        logger.info(f"Loading BLIP model: {settings.blip_model_name} …")
        _processor = BlipProcessor.from_pretrained(settings.blip_model_name)
        _model = BlipForConditionalGeneration.from_pretrained(
            settings.blip_model_name,
            torch_dtype=torch.float32,
        )
        _model.eval()
        if settings.blip_device != "cpu":
            _model = _model.to(settings.blip_device)
        register_model("blip", True)
        logger.info("BLIP model ready.")
    return _processor, _model


# Pre-load at import
try:
    _get_blip()
except Exception as exc:
    logger.error(f"Failed to load BLIP model: {exc}")
    register_model("blip", False)


# ── OCR (optional) ────────────────────────────────────────────────────────────

def _try_ocr(image: Image.Image) -> str:
    """Attempt OCR via pytesseract; return '' on failure."""
    try:
        import pytesseract
        text = pytesseract.image_to_string(image, lang="eng")
        return text.strip()
    except Exception:
        return ""


# ── Caption generation ────────────────────────────────────────────────────────

def _generate_caption(image: Image.Image) -> str:
    processor, model = _get_blip()
    device = settings.blip_device

    inputs = processor(images=image, return_tensors="pt")
    if device != "cpu":
        inputs = {k: v.to(device) for k, v in inputs.items()}

    with torch.no_grad():
        output = model.generate(
            **inputs,
            max_new_tokens=150,
            num_beams=5,
            early_stopping=True,
        )

    caption = processor.decode(output[0], skip_special_tokens=True)
    return caption.strip()


def _generate_conditional_caption(image: Image.Image, prompt: str) -> str:
    """Generate a caption conditioned on a descriptive prompt."""
    processor, model = _get_blip()
    device = settings.blip_device

    inputs = processor(images=image, text=prompt, return_tensors="pt")
    if device != "cpu":
        inputs = {k: v.to(device) for k, v in inputs.items()}

    with torch.no_grad():
        output = model.generate(**inputs, max_new_tokens=80, num_beams=3)

    return processor.decode(output[0], skip_special_tokens=True).strip()


# ── Feature extraction ────────────────────────────────────────────────────────

def _build_features(caption: str, ocr_text: str) -> dict:
    """
    Structured feature dict from NLP analysis of the BLIP caption + OCR text.
    """
    combined = caption
    if ocr_text:
        combined = f"{caption}. Text visible in image: {ocr_text}"

    keywords = extract_keywords(combined)
    relationships = extract_relationships(combined)
    entities = extract_entities(combined)

    # Separate into main_features / relationships / details heuristically
    main_features: list[str] = keywords[:8]
    detail_items: list[str] = []

    if ocr_text:
        # OCR text items → details
        for line in ocr_text.splitlines():
            line = line.strip()
            if len(line) > 2:
                detail_items.append(line)

    # Add entity strings as details
    for label, ents in entities.items():
        for ent in ents:
            if ent not in main_features:
                detail_items.append(f"{label}: {ent}")

    return {
        "main_features": main_features,
        "relationships": relationships[:5],
        "details": detail_items[:8],
    }


# ── Public API ────────────────────────────────────────────────────────────────

def describe_image(image_path: Path) -> dict:
    """
    Full image understanding pipeline.

    Returns:
        {
            "caption":  str,           # primary BLIP caption
            "features": {
                "main_features":  [str],
                "relationships":  [str],
                "details":        [str],
            },
            "ocr_text": str,           # may be empty
        }
    """
    image = Image.open(image_path).convert("RGB")

    # Primary unconditional caption
    caption = _generate_caption(image)
    logger.info(f"BLIP caption: {caption}")

    # Conditional captions for richer detail
    trend_cap = _generate_conditional_caption(image, "The main trend or relationship shown is")
    label_cap = _generate_conditional_caption(image, "The labels and values shown include")

    # Combine for feature extraction
    extended = f"{caption}. {trend_cap}. {label_cap}"

    # OCR
    ocr_text = _try_ocr(image)
    if ocr_text:
        logger.info(f"OCR text ({len(ocr_text)} chars): {ocr_text[:60]}…")

    features = _build_features(extended, ocr_text)

    return {
        "caption": caption,
        "extended_description": extended,
        "features": features,
        "ocr_text": ocr_text,
    }
