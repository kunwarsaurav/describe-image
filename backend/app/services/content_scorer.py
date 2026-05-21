"""
Content Scoring Service (0–6).

Algorithm:
  1. Embed transcript + image description via sentence-transformers (all-MiniLM-L6-v2)
  2. Compute cosine similarity
  3. Extract feature scores: keyword coverage, entity coverage, relationship bonus,
     lexical richness, repetition penalty
  4. Weighted sum → clamp to [0, 6]

Rubric:
  6 → fully accurate, rich vocabulary, relationships explained
  5 → main features correct, minor gaps
  4 → basic description, partial coverage
  3 → superficial, minor inaccuracies
  2 → minimal detail, some inaccuracies
  1 → disconnected points, no elaboration
  0 → irrelevant or blank
"""
from __future__ import annotations

import logging
from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import get_settings
from app.models.schemas import ContentFeatures, ContentResult
from app.routers.health import register_model
from app.utils.nlp_utils import (
    entity_coverage as compute_entity_coverage,
    extract_keywords,
    keyword_coverage as compute_keyword_coverage,
    repetition_ratio as compute_repetition_ratio,
    type_token_ratio,
    extract_relationships,
    clean_text,
)

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Scoring weights ───────────────────────────────────────────────────────────
_WEIGHTS = {
    "semantic_sim": 2.8,
    "keyword_cov":  1.6,
    "entity_cov":   0.6,
    "relationship": 0.8,
    "lexical_rich": 0.4,
    "no_repetition": 0.3,
}
_MAX_RAW = sum(_WEIGHTS.values())   # 7.1  →  normalise to 6


# ── Model singleton ───────────────────────────────────────────────────────────
_embedder: SentenceTransformer | None = None


def _get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        logger.info(f"Loading sentence-transformer: {settings.embedding_model_name} …")
        _embedder = SentenceTransformer(settings.embedding_model_name)
        register_model("sentence_transformer", True)
        logger.info("Sentence-transformer ready.")
    return _embedder


try:
    _get_embedder()
except Exception as exc:
    logger.error(f"Failed to load sentence-transformer: {exc}")
    register_model("sentence_transformer", False)


# ── Embedding helpers ─────────────────────────────────────────────────────────

def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def _embed(text: str) -> np.ndarray:
    model = _get_embedder()
    return model.encode(text, convert_to_numpy=True, normalize_embeddings=False)


# ── Blank / irrelevant detection ──────────────────────────────────────────────

def _is_blank_or_irrelevant(transcript: str, sim: float) -> bool:
    """Return True → score 0."""
    cleaned = clean_text(transcript)
    if len(cleaned.split()) < 5:
        return True
    if sim < 0.10:
        return True
    return False


# ── Score 0-6 mapper ──────────────────────────────────────────────────────────

def _apply_rubric(
    sem_sim: float,
    kw_cov: float,
    ent_cov: float,
    rels_count: int,
    lex_rich: float,
    rep_ratio: float,
) -> int:
    """
    Apply PTE Describe Image strict rules cascade.
    """
    no_rep = 1.0 - rep_ratio

    # Score 6: fully accurate, nuanced relationships, ease & precision of vocab
    if sem_sim >= 0.50 and kw_cov >= 0.40 and rels_count >= 2 and lex_rich >= 0.30 and no_rep >= 0.75:
        return 6
    # Score 5: main features accurate, some relationships, variety of expressions
    if sem_sim >= 0.40 and kw_cov >= 0.30 and rels_count >= 1 and lex_rich >= 0.25 and no_rep >= 0.65:
        return 5
    # Score 4: some accurate descriptions, basic relationships, sufficient vocab with some repetition
    if sem_sim >= 0.30 and kw_cov >= 0.20 and lex_rich >= 0.20 and no_rep >= 0.50:
        return 4
    # Score 3: superficial, narrow vocab, repeated simple expressions
    if sem_sim >= 0.20 and kw_cov >= 0.15 and lex_rich >= 0.15:
        return 3
    # Score 2: minimal, some inaccuracies, limited vocab
    if sem_sim >= 0.10 and (kw_cov >= 0.10 or ent_cov >= 0.10):
        return 2
    # Score 1: disconnected elements, restricted vocab
    if sem_sim >= 0.05 or ent_cov >= 0.05:
        return 1
    # Score 0: completely irrelevant
    return 0


# ── Public API ────────────────────────────────────────────────────────────────

def score(
    transcript: str,
    image_description: str,
    features: dict,
) -> ContentResult:
    """
    Compute content score (0-6).

    Args:
        transcript:        STT output
        image_description: BLIP caption (reference)
        features:          {main_features, relationships, details} from image_service

    Returns:
        ContentResult with score and all sub-metrics.
    """
    # ── Feature 1: Semantic similarity ────────────────────────────────────────
    emb_trans = _embed(transcript)
    emb_ref   = _embed(image_description)
    sem_sim   = _cosine(emb_trans, emb_ref)
    sem_sim   = max(0.0, sem_sim)   # clamp negatives

    # ── Feature 2: Keyword coverage ───────────────────────────────────────────
    ref_keywords = extract_keywords(image_description)
    # Include only main features to avoid unfairly penalizing the score for missing minute details
    for item in features.get("main_features", []):
        ref_keywords += extract_keywords(item)
    ref_keywords = list(set(ref_keywords))

    kw_cov = compute_keyword_coverage(ref_keywords, transcript)

    # ── Feature 3: Entity coverage ────────────────────────────────────────────
    ent_cov = compute_entity_coverage(image_description, transcript)

    # ── Feature 4: Relationship detection bonus ───────────────────────────────
    rels_in_transcript = extract_relationships(transcript)
    rels_count = len(rels_in_transcript)

    # ── Feature 5: Lexical richness ───────────────────────────────────────────
    lex_rich = type_token_ratio(transcript)

    # ── Feature 6: Repetition penalty ────────────────────────────────────────
    rep_ratio = compute_repetition_ratio(transcript)

    logger.debug(
        f"Content features: sim={sem_sim:.3f}, kw_cov={kw_cov:.3f}, "
        f"ent_cov={ent_cov:.3f}, rels_count={rels_count}, "
        f"lex={lex_rich:.3f}, rep={rep_ratio:.3f}"
    )

    # ── Check for blank / irrelevant response ─────────────────────────────────
    if _is_blank_or_irrelevant(transcript, sem_sim):
        content_score = 0
    else:
        content_score = _apply_rubric(
            sem_sim=sem_sim,
            kw_cov=kw_cov,
            ent_cov=ent_cov,
            rels_count=rels_count,
            lex_rich=lex_rich,
            rep_ratio=rep_ratio
        )

    return ContentResult(
        content_score=content_score,
        content_features=ContentFeatures(
            main_features=features.get("main_features", []),
            relationships=features.get("relationships", []),
            details=features.get("details", []),
        ),
        semantic_similarity=round(sem_sim, 4),
        keyword_coverage=round(kw_cov, 4),
        entity_coverage=round(ent_cov, 4),
        lexical_richness=round(lex_rich, 4),
        repetition_ratio=round(rep_ratio, 4),
        image_description=image_description,
    )
