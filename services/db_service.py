"""SQLite persistence service for learner essay diagnostics, ERRANT distribution, and CEFR trends."""

from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Any

from models.schemas import (
    CEFR_LEVELS,
    CefrProfile,
    CefrTrendPoint,
    DashboardSummaryResponse,
    EssayHistoryItem,
    RadarAxisMetric,
)

DEFAULT_HISTORY_DB = (
    Path(__file__).resolve().parent.parent / "data" / "learning_history.sqlite"
)

RADAR_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("VERB_SVA", "動詞與主謂一致"),
    ("NOUN_DET", "名詞與冠詞"),
    ("CONJ_DISCOURSE", "連接詞與中式句構"),
    ("PREP_COLLOC", "介系詞與搭配"),
    ("ORTH_SPELL", "拼字與標點"),
    ("OTHER", "其他文法"),
)

_CATEGORY_MAP: dict[str, str] = {
    "VERB": "VERB_SVA",
    "NOUN": "NOUN_DET",
    "DET": "NOUN_DET",
    "PRON": "NOUN_DET",
    "POSS": "NOUN_DET",
    "CONJ": "CONJ_DISCOURSE",
    "ADV": "CONJ_DISCOURSE",
    "WO": "CONJ_DISCOURSE",
    "PREP": "PREP_COLLOC",
    "PART": "PREP_COLLOC",
    "ADJ": "PREP_COLLOC",
    "ORTH": "ORTH_SPELL",
    "SPELL": "ORTH_SPELL",
    "PUNCT": "ORTH_SPELL",
    "MORPH": "ORTH_SPELL",
    "CONTR": "ORTH_SPELL",
}

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS essay_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT UNIQUE,
    user_id TEXT NOT NULL DEFAULT 'default_learner',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    essay_excerpt TEXT NOT NULL,
    word_count INTEGER NOT NULL DEFAULT 0,
    total_edits INTEGER NOT NULL DEFAULT 0,
    resolved_count INTEGER NOT NULL DEFAULT 0,
    scaffolding_stage TEXT NOT NULL DEFAULT 'layer_1',
    b2_plus_ratio REAL NOT NULL DEFAULT 0.0,
    coverage_ratio REAL NOT NULL DEFAULT 0.0,
    cefr_counts_json TEXT NOT NULL,
    errant_counts_json TEXT NOT NULL,
    source_endpoint TEXT NOT NULL DEFAULT 'session'
);

CREATE TABLE IF NOT EXISTS errant_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER NOT NULL REFERENCES essay_records(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    errant_code TEXT NOT NULL,
    category TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_essay_records_user_created
    ON essay_records(user_id, created_at);

CREATE INDEX IF NOT EXISTS idx_errant_events_user_category
    ON errant_events(user_id, category);
"""


def resolve_history_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve SQLite learning-history database path."""
    if db_path is not None:
        return Path(db_path)
    if env_db := os.environ.get("LEARNING_HISTORY_DB"):
        return Path(env_db)
    return DEFAULT_HISTORY_DB


@contextmanager
def _connect(db_path: Path | str | None = None):
    """Open a SQLite connection with foreign keys enabled and close safely on exit."""
    resolved = resolve_history_db_path(db_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    finally:
        conn.close()


def init_history_db(db_path: Path | str | None = None) -> Path:
    """Initialize SQLite learning-history tables and indexes if they do not exist."""
    resolved = resolve_history_db_path(db_path)
    with _connect(resolved) as conn:
        conn.executescript(_SCHEMA_SQL)
        conn.commit()
    return resolved


def classify_errant_category(errant_code: str) -> str:
    """Map an ERRANT code (e.g. R:VERB:SVA, U:CONJ) to one of the 6 radar axes."""
    normalized = (errant_code or "").strip().upper()
    if not normalized:
        return "OTHER"
    parts = [part for part in normalized.split(":") if part]
    candidates = parts[1:] if len(parts) > 1 and parts[0] in {"R", "M", "U"} else parts
    for token in candidates:
        if token in _CATEGORY_MAP:
            return _CATEGORY_MAP[token]
    return "OTHER"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _make_excerpt(text: str, max_len: int = 160) -> str:
    collapsed = " ".join((text or "").split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def _normalize_cefr_profile(
    cefr_profile: CefrProfile | dict[str, Any] | None,
) -> tuple[int, float, float, dict[str, int]]:
    if cefr_profile is None:
        return 0, 0.0, 0.0, {level: 0 for level in CEFR_LEVELS}

    if isinstance(cefr_profile, CefrProfile):
        data = cefr_profile.model_dump()
    else:
        data = dict(cefr_profile)

    raw_counts = data.get("level_counts") or {}
    normalized_counts = {
        level: int(raw_counts.get(level, 0) or 0) for level in CEFR_LEVELS
    }
    return (
        int(data.get("total_tokens", 0) or 0),
        float(data.get("b2_plus_ratio", 0.0) or 0.0),
        float(data.get("coverage_ratio", 0.0) or 0.0),
        normalized_counts,
    )


def _expand_errant_codes(errant_counts: dict[str, int]) -> list[str]:
    codes: list[str] = []
    for code, count in sorted(errant_counts.items()):
        codes.extend([code] * max(0, int(count)))
    return codes


def _row_to_history_item(row: sqlite3.Row) -> EssayHistoryItem:
    errant_counts = json.loads(row["errant_counts_json"] or "{}")
    return EssayHistoryItem(
        id=int(row["id"]),
        thread_id=row["thread_id"],
        created_at=str(row["created_at"]),
        essay_excerpt=str(row["essay_excerpt"]),
        word_count=int(row["word_count"]),
        total_edits=int(row["total_edits"]),
        resolved_count=int(row["resolved_count"]),
        scaffolding_stage=str(row["scaffolding_stage"]),
        b2_plus_ratio=float(row["b2_plus_ratio"]),
        errant_codes=_expand_errant_codes(errant_counts),
    )


def record_essay_diagnosis(
    *,
    original_essay: str,
    errant_codes: list[str],
    cefr_profile: CefrProfile | dict[str, Any] | None,
    thread_id: str | None = None,
    user_id: str = "default_learner",
    resolved_count: int = 0,
    scaffolding_stage: str = "layer_1",
    source_endpoint: str = "session",
    db_path: Path | str | None = None,
) -> int:
    """Persist or upsert an essay diagnosis snapshot and its ERRANT events."""
    resolved = init_history_db(db_path)
    now_iso = _utc_now_iso()
    clean_user = (user_id or "default_learner").strip() or "default_learner"
    excerpt = _make_excerpt(original_essay)
    word_count, b2_plus_ratio, coverage_ratio, level_counts = _normalize_cefr_profile(
        cefr_profile
    )

    code_counts = dict(Counter(str(code) for code in errant_codes if str(code).strip()))
    total_edits = sum(code_counts.values())
    cefr_json = json.dumps(level_counts, ensure_ascii=False)
    errant_json = json.dumps(code_counts, ensure_ascii=False)

    with _connect(resolved) as conn:
        existing_id: int | None = None
        if thread_id:
            row = conn.execute(
                "SELECT id FROM essay_records WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
            if row is not None:
                existing_id = int(row["id"])

        if existing_id is not None:
            conn.execute(
                """
                UPDATE essay_records
                SET user_id = ?,
                    updated_at = ?,
                    essay_excerpt = ?,
                    word_count = ?,
                    total_edits = ?,
                    resolved_count = ?,
                    scaffolding_stage = ?,
                    b2_plus_ratio = ?,
                    coverage_ratio = ?,
                    cefr_counts_json = ?,
                    errant_counts_json = ?,
                    source_endpoint = ?
                WHERE id = ?
                """,
                (
                    clean_user,
                    now_iso,
                    excerpt,
                    word_count,
                    total_edits,
                    resolved_count,
                    scaffolding_stage,
                    b2_plus_ratio,
                    coverage_ratio,
                    cefr_json,
                    errant_json,
                    source_endpoint,
                    existing_id,
                ),
            )
            conn.execute(
                "DELETE FROM errant_events WHERE record_id = ?",
                (existing_id,),
            )
            record_id = existing_id
        else:
            cursor = conn.execute(
                """
                INSERT INTO essay_records (
                    thread_id,
                    user_id,
                    created_at,
                    updated_at,
                    essay_excerpt,
                    word_count,
                    total_edits,
                    resolved_count,
                    scaffolding_stage,
                    b2_plus_ratio,
                    coverage_ratio,
                    cefr_counts_json,
                    errant_counts_json,
                    source_endpoint
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    thread_id,
                    clean_user,
                    now_iso,
                    now_iso,
                    excerpt,
                    word_count,
                    total_edits,
                    resolved_count,
                    scaffolding_stage,
                    b2_plus_ratio,
                    coverage_ratio,
                    cefr_json,
                    errant_json,
                    source_endpoint,
                ),
            )
            record_id = int(cursor.lastrowid)

        if code_counts:
            conn.executemany(
                """
                INSERT INTO errant_events (
                    record_id, user_id, errant_code, category, count, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        record_id,
                        clean_user,
                        code,
                        classify_errant_category(code),
                        count,
                        now_iso,
                    )
                    for code, count in sorted(code_counts.items())
                ],
            )
        conn.commit()

    return record_id


def update_session_progress(
    thread_id: str,
    *,
    resolved_count: int,
    scaffolding_stage: str,
    db_path: Path | str | None = None,
) -> bool:
    """Update Delegation Fence progress for an existing checkpointed session."""
    if not thread_id:
        return False
    resolved = init_history_db(db_path)
    with _connect(resolved) as conn:
        cursor = conn.execute(
            """
            UPDATE essay_records
            SET resolved_count = ?,
                scaffolding_stage = ?,
                updated_at = ?
            WHERE thread_id = ?
            """,
            (resolved_count, scaffolding_stage, _utc_now_iso(), thread_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def list_essay_history(
    user_id: str = "default_learner",
    limit: int = 20,
    db_path: Path | str | None = None,
) -> list[EssayHistoryItem]:
    """List the learner's most recent essay diagnosis records (newest first)."""
    resolved = init_history_db(db_path)
    clean_user = (user_id or "default_learner").strip() or "default_learner"
    safe_limit = max(1, min(100, int(limit)))
    with _connect(resolved) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM essay_records
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (clean_user, safe_limit),
        ).fetchall()
    return [_row_to_history_item(row) for row in rows]


def get_dashboard_summary(
    user_id: str = "default_learner",
    limit: int = 20,
    db_path: Path | str | None = None,
) -> DashboardSummaryResponse:
    """Aggregate ERRANT radar metrics, CEFR totals/trends, and recent history."""
    resolved = init_history_db(db_path)
    clean_user = (user_id or "default_learner").strip() or "default_learner"
    safe_limit = max(1, min(100, int(limit)))

    with _connect(resolved) as conn:
        record_rows = conn.execute(
            """
            SELECT *
            FROM essay_records
            WHERE user_id = ?
            ORDER BY id ASC
            """,
            (clean_user,),
        ).fetchall()
        event_rows = conn.execute(
            """
            SELECT errant_code, category, SUM(count) AS total_count
            FROM errant_events
            WHERE user_id = ?
            GROUP BY errant_code, category
            """,
            (clean_user,),
        ).fetchall()

    total_essays = len(record_rows)
    total_errors = 0
    total_resolved = 0
    b2_sum = 0.0
    aggregate_cefr = {level: 0 for level in CEFR_LEVELS}

    for row in record_rows:
        total_errors += int(row["total_edits"])
        total_resolved += int(row["resolved_count"])
        b2_sum += float(row["b2_plus_ratio"])
        row_cefr = json.loads(row["cefr_counts_json"] or "{}")
        for level in CEFR_LEVELS:
            aggregate_cefr[level] += int(row_cefr.get(level, 0) or 0)

    if total_errors > 0:
        resolution_rate = round(min(1.0, total_resolved / total_errors), 4)
    elif total_essays > 0:
        resolution_rate = 1.0
    else:
        resolution_rate = 0.0

    average_b2_plus_ratio = (
        round(b2_sum / total_essays, 4) if total_essays > 0 else 0.0
    )

    code_counts: dict[str, int] = {}
    category_counts: dict[str, int] = {cat: 0 for cat, _ in RADAR_CATEGORIES}
    for ev in event_rows:
        code = str(ev["errant_code"])
        category = str(ev["category"])
        cnt = int(ev["total_count"] or 0)
        code_counts[code] = code_counts.get(code, 0) + cnt
        if category in category_counts:
            category_counts[category] += cnt
        else:
            category_counts["OTHER"] += cnt

    sorted_code_counts = dict(
        sorted(code_counts.items(), key=lambda item: (-item[1], item[0]))
    )

    radar_metrics = [
        RadarAxisMetric(
            category=cat,
            label=label,
            count=category_counts[cat],
            ratio=round(category_counts[cat] / total_errors, 4)
            if total_errors > 0
            else 0.0,
        )
        for cat, label in RADAR_CATEGORIES
    ]

    trend_slice_offset = max(0, len(record_rows) - safe_limit)
    trend_rows = record_rows[trend_slice_offset:]
    cefr_trend: list[CefrTrendPoint] = []
    for idx, row in enumerate(trend_rows, start=trend_slice_offset + 1):
        row_cefr = json.loads(row["cefr_counts_json"] or "{}")
        normalized_row_cefr = {
            level: int(row_cefr.get(level, 0) or 0) for level in CEFR_LEVELS
        }
        cefr_trend.append(
            CefrTrendPoint(
                record_id=int(row["id"]),
                thread_id=row["thread_id"],
                created_at=str(row["created_at"]),
                label=f"#{idx}",
                word_count=int(row["word_count"]),
                b2_plus_ratio=float(row["b2_plus_ratio"]),
                total_edits=int(row["total_edits"]),
                resolved_count=int(row["resolved_count"]),
                level_counts=normalized_row_cefr,
            )
        )

    recent_essays = [
        _row_to_history_item(row)
        for row in reversed(record_rows[max(0, len(record_rows) - safe_limit) :])
    ]

    return DashboardSummaryResponse(
        user_id=clean_user,
        total_essays=total_essays,
        total_errors=total_errors,
        total_resolved=total_resolved,
        resolution_rate=resolution_rate,
        average_b2_plus_ratio=average_b2_plus_ratio,
        errant_code_counts=sorted_code_counts,
        radar_metrics=radar_metrics,
        aggregate_cefr_counts=aggregate_cefr,
        cefr_trend=cefr_trend,
        recent_essays=recent_essays,
    )
