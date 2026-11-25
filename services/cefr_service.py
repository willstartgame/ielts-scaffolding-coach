"""Deterministic Words-CEFR SQLite vocabulary profiling service (Phase 2)."""

from functools import lru_cache
import logging
import os
from pathlib import Path
import sqlite3
import time

import spacy

from models.schemas import CEFR_LEVELS, CefrProfile

logger = logging.getLogger(__name__)

DEFAULT_CEFR_DB_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "word_cefr_minified.db"
)
CEFR_LEVEL_MAP: dict[int, str] = {
    1: "A1",
    2: "A2",
    3: "B1",
    4: "B2",
    5: "C1",
    6: "C2",
}
_CONTRACTION_MAP: dict[str, str] = {
    "'m": "am",
    "'s": "is",
    "'re": "are",
    "'ve": "have",
    "'d": "had",
    "n't": "not",
    "'ll": "will",
}
_SQL_BATCH_SIZE = 400


@lru_cache(maxsize=1)
def _get_nlp():
    """Load and cache a lightweight spaCy pipeline for CEFR tokenization and POS tagging."""
    try:
        return spacy.load("en_core_web_sm", exclude=["parser", "ner"])
    except OSError as exc:
        raise RuntimeError(
            "spaCy model 'en_core_web_sm' is not installed. "
            "Run: python -m spacy download en_core_web_sm"
        ) from exc


def resolve_cefr_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve the Words-CEFR SQLite path and verify that it exists."""
    if db_path is not None:
        candidate = Path(db_path)
    elif env_path := os.environ.get("CEFR_DB_PATH"):
        candidate = Path(env_path)
    else:
        candidate = DEFAULT_CEFR_DB_PATH

    if not candidate.is_file():
        raise FileNotFoundError(
            f"Words-CEFR SQLite database not found at '{candidate}'. "
            "Run: .\\.venv\\Scripts\\python.exe scripts\\download_cefr_db.py"
        )
    return candidate


def _tokenize_for_cefr(text: str) -> list[tuple[str, str, str]]:
    """Tokenize text into (word, lemma, Penn Treebank tag) tuples."""
    normalized = text.replace("’", "'")
    doc = _get_nlp()(normalized)
    tokens: list[tuple[str, str, str]] = []

    for token in doc:
        if token.is_space or token.is_punct:
            continue

        raw_word = token.text.lower().strip()
        if raw_word in _CONTRACTION_MAP:
            word = _CONTRACTION_MAP[raw_word]
            lemma = word
        else:
            word = raw_word
            lemma = token.lemma_.lower().strip() or raw_word

        if not word or not any(ch.isalpha() for ch in word):
            continue

        tokens.append((word, lemma, token.tag_))

    return tokens


def _fetch_word_pos_levels(
    db_path: Path, word_pos_pairs: set[tuple[str, str]]
) -> dict[tuple[str, str], float]:
    """Query Words-CEFR SQLite in batches using a thread-safe read-only connection."""
    if not word_pos_pairs:
        return {}

    pairs_list = list(word_pos_pairs)
    db_uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    results: dict[tuple[str, str], float] = {}

    conn = sqlite3.connect(db_uri, uri=True)
    try:
        cursor = conn.cursor()
        for idx in range(0, len(pairs_list), _SQL_BATCH_SIZE):
            chunk = pairs_list[idx : idx + _SQL_BATCH_SIZE]
            placeholders = ",".join(["(?, ?)"] * len(chunk))
            params = [item for pair in chunk for item in pair]
            query = f"""
                WITH word_pos_tags(word, pos_tag) AS (
                    VALUES {placeholders}
                )
                SELECT
                    word_pos_tags.word,
                    word_pos_tags.pos_tag,
                    COALESCE(
                        AVG(CASE WHEN pt.tag = word_pos_tags.pos_tag THEN wp.level END),
                        AVG(wp.level)
                    ) AS avg_level
                FROM word_pos_tags
                JOIN words w ON word_pos_tags.word = w.word
                JOIN word_pos wp ON w.word_id = wp.word_id
                JOIN pos_tags pt ON wp.pos_tag_id = pt.tag_id
                GROUP BY word_pos_tags.word, word_pos_tags.pos_tag
            """
            for word, pos_tag, avg_level in cursor.execute(query, params).fetchall():
                if avg_level is not None:
                    results[(word, pos_tag)] = float(avg_level)
    finally:
        conn.close()

    return results


def analyze_cefr(text: str, db_path: Path | str | None = None) -> CefrProfile:
    """Compute CEFR A1-C2 vocabulary distribution and coverage for an English essay."""
    if not text or not text.strip():
        return CefrProfile()

    resolved_db = resolve_cefr_db_path(db_path)
    tokens = _tokenize_for_cefr(text)
    if not tokens:
        return CefrProfile()

    t0 = time.perf_counter()
    primary_pairs = {(word, tag) for word, _, tag in tokens}
    primary_levels = _fetch_word_pos_levels(resolved_db, primary_pairs)

    fallback_pairs = {
        (lemma, tag)
        for word, lemma, tag in tokens
        if (word, tag) not in primary_levels and lemma != word
    }
    fallback_levels = _fetch_word_pos_levels(resolved_db, fallback_pairs)
    lookup_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    level_counts: dict[str, int] = {level: 0 for level in CEFR_LEVELS}
    unique_level_counts: dict[str, int] = {level: 0 for level in CEFR_LEVELS}
    seen_unique: set[tuple[str, str]] = set()
    advanced_words: set[str] = set()
    unknown_words: set[str] = set()

    for word, lemma, tag in tokens:
        raw_level = primary_levels.get((word, tag))
        if raw_level is None and lemma != word:
            raw_level = fallback_levels.get((lemma, tag))

        if raw_level is None:
            if all(ch.isalpha() for ch in word):
                unknown_words.add(word)
            continue

        level_int = max(1, min(6, int(round(raw_level))))
        cefr_label = CEFR_LEVEL_MAP[level_int]
        level_counts[cefr_label] += 1

        unique_key = (word, tag)
        if unique_key not in seen_unique:
            seen_unique.add(unique_key)
            unique_level_counts[cefr_label] += 1

        if level_int >= 4:
            advanced_words.add(word)

    total_tokens = len(tokens)
    matched_tokens = sum(level_counts.values())
    coverage_ratio = round(matched_tokens / total_tokens, 4)
    b2_plus_count = level_counts["B2"] + level_counts["C1"] + level_counts["C2"]
    b2_plus_ratio = round(b2_plus_count / matched_tokens, 4) if matched_tokens else 0.0

    profile = CefrProfile(
        total_tokens=total_tokens,
        matched_tokens=matched_tokens,
        coverage_ratio=coverage_ratio,
        level_counts=level_counts,
        unique_level_counts=unique_level_counts,
        b2_plus_ratio=b2_plus_ratio,
        advanced_words=sorted(advanced_words),
        unknown_words=sorted(unknown_words),
        lookup_latency_ms=lookup_latency_ms,
    )
    logger.info(
        "CEFR analysis completed: tokens=%d matched=%d b2_plus=%.2f%% latency=%.2f ms",
        total_tokens,
        matched_tokens,
        b2_plus_ratio * 100,
        lookup_latency_ms,
    )
    return profile
