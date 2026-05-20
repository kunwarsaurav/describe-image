"""
Images router.
GET /api/images  →  list of available test images with metadata.
"""
from __future__ import annotations

import mimetypes
from pathlib import Path

from fastapi import APIRouter

from app.config import get_settings
from app.models.schemas import ImageInfo, ImageListResponse

router = APIRouter()
settings = get_settings()

# Heuristic type labels based on filename keywords
_TYPE_HINTS: dict[str, str] = {
    "bar": "bar_chart",
    "line": "line_chart",
    "pie": "pie_chart",
    "table": "table",
    "map": "map",
    "process": "process_diagram",
    "flow": "flow_diagram",
    "graph": "graph",
}


def _infer_type(filename: str) -> str:
    lower = filename.lower()
    for keyword, label in _TYPE_HINTS.items():
        if keyword in lower:
            return label
    return "general"


@router.get("/images", response_model=ImageListResponse)
async def list_images() -> ImageListResponse:
    images_dir: Path = settings.images_dir
    valid_suffixes = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

    items: list[ImageInfo] = []
    for idx, path in enumerate(sorted(images_dir.iterdir()), start=1):
        if path.suffix.lower() not in valid_suffixes:
            continue
        items.append(
            ImageInfo(
                image_id=f"img_{idx:03d}",
                filename=path.name,
                url=f"/images/{path.name}",
                image_type=_infer_type(path.name),
            )
        )

    return ImageListResponse(images=items)
