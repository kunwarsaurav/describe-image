"""
NLP utilities: tokenisation, keyword extraction, entity extraction,
lexical richness, repetition detection, relationship detection.
"""
from __future__ import annotations

import logging
import re
import string
from collections import Counter
from functools import lru_cache

import nltk
import spacy
from nltk.corpus import stopwords

logger = logging.getLogger(__name__)

# ── Download NLTK data on first use ──────────────────────────────────────────
_NLTK_DOWNLOADED = False


def _ensure_nltk() -> None:
    global _NLTK_DOWNLOADED
    if _NLTK_DOWNLOADED:
        return
    for resource in ["stopwords", "punkt", "averaged_perceptron_tagger"]:
        try:
            nltk.data.find(f"tokenizers/{resource}")
        except LookupError:
            nltk.download(resource, quiet=True)
    _NLTK_DOWNLOADED = True


@lru_cache(maxsize=1)
def _get_nlp():
    """Load spaCy model once and cache."""
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        logger.warning("spaCy model 'en_core_web_sm' not found — running: python -m spacy download en_core_web_sm")
        import subprocess, sys
        subprocess.run([sys.executable, "-m", "spacy", "download", "en_core_web_sm"], check=True)
        return spacy.load("en_core_web_sm")


@lru_cache(maxsize=1)
def _get_stopwords() -> set[str]:
    _ensure_nltk()
    return set(stopwords.words("english"))


# ── Text cleaning ─────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    return text


def tokenize(text: str) -> list[str]:
    """Simple whitespace + punctuation tokeniser."""
    _ensure_nltk()
    tokens = nltk.word_tokenize(clean_text(text))
    return [t for t in tokens if t not in string.punctuation]


def content_words(tokens: list[str]) -> list[str]:
    sw = _get_stopwords()
    return [t for t in tokens if t not in sw]


# ── Keyword extraction ────────────────────────────────────────────────────────

def extract_keywords(text: str) -> list[str]:
    """
    Extract nouns and noun-phrases from text using spaCy.
    Returns a deduplicated, lowercased list.
    """
    nlp = _get_nlp()
    doc = nlp(text)
    keywords: set[str] = set()

    # Named entities
    for ent in doc.ents:
        keywords.add(ent.text.lower().strip())

    # Noun chunks
    for chunk in doc.noun_chunks:
        root = chunk.root.text.lower().strip()
        if len(root) > 2:
            keywords.add(root)

    # Stand-alone nouns
    for token in doc:
        if token.pos_ in {"NOUN", "PROPN"} and len(token.text) > 2:
            keywords.add(token.lemma_.lower())

    return sorted(keywords)


def keyword_coverage(reference_keywords: list[str], transcript: str) -> float:
    """
    What fraction of reference keywords appear in the transcript?
    Returns 0.0–1.0.
    """
    if not reference_keywords:
        return 0.0
    trans_tokens = set(tokenize(transcript))
    hits = sum(1 for kw in reference_keywords if kw in trans_tokens or kw in transcript.lower())
    return hits / len(reference_keywords)


# ── Entity coverage ───────────────────────────────────────────────────────────

def extract_entities(text: str) -> dict[str, list[str]]:
    """Returns {entity_label: [entity_text, …]}."""
    nlp = _get_nlp()
    doc = nlp(text)
    result: dict[str, list[str]] = {}
    for ent in doc.ents:
        result.setdefault(ent.label_, []).append(ent.text.lower())
    return result


def entity_coverage(ref_text: str, transcript: str) -> float:
    """
    Overlap of named entities between reference (BLIP caption) and transcript.
    """
    ref_ents = set(e for ents in extract_entities(ref_text).values() for e in ents)
    trans_ents = set(e for ents in extract_entities(transcript).values() for e in ents)
    if not ref_ents:
        return 0.5   # no reference entities → neutral
    return len(ref_ents & trans_ents) / len(ref_ents)


# ── Lexical richness ──────────────────────────────────────────────────────────

def type_token_ratio(text: str) -> float:
    """TTR = unique tokens / total tokens. Normalised to 0–1."""
    tokens = tokenize(text)
    if not tokens:
        return 0.0
    return min(len(set(tokens)) / len(tokens), 1.0)


# ── Repetition ────────────────────────────────────────────────────────────────

def repetition_ratio(text: str) -> float:
    """
    Fraction of tokens that are consecutive repeats.
    e.g. "the the bar bar chart" → 2/5 = 0.4
    """
    tokens = tokenize(text)
    if len(tokens) < 2:
        return 0.0
    reps = sum(1 for i in range(1, len(tokens)) if tokens[i] == tokens[i - 1])
    return reps / len(tokens)


# ── Relationship detection ────────────────────────────────────────────────────

def extract_relationships(text: str) -> list[str]:
    """
    Extract subject-verb-object triples from text using spaCy dependency parse.
    Returns human-readable strings like "revenue increases".
    """
    nlp = _get_nlp()
    doc = nlp(text)
    triples: list[str] = []

    for token in doc:
        if token.dep_ == "ROOT" and token.pos_ == "VERB":
            subj = [t.text for t in token.lefts if t.dep_ in {"nsubj", "nsubjpass"}]
            obj = [t.text for t in token.rights if t.dep_ in {"dobj", "attr", "prep"}]
            if subj:
                rel = f"{subj[0]} {token.lemma_}"
                if obj:
                    rel += f" {obj[0]}"
                triples.append(rel.lower())

    return triples


def has_relationships(text: str) -> bool:
    return len(extract_relationships(text)) > 0
