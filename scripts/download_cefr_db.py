"""Download and verify the Words-CEFR-Dataset SQLite database."""

import argparse
from pathlib import Path
import sqlite3
import sys

import httpx

CEFR_DB_URL = (
    "https://raw.githubusercontent.com/Maximax67/Words-CEFR-Dataset/"
    "main/word_cefr_minified.db"
)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TARGET_PATH = PROJECT_ROOT / "data" / "word_cefr_minified.db"
REQUIRED_TABLES = {"words", "pos_tags", "word_pos"}


def validate_sqlite_db(db_path: Path) -> dict[str, int]:
    """Verify required tables exist and return row counts for validation."""
    conn = sqlite3.connect(str(db_path))
    try:
        cursor = conn.cursor()
        tables = {
            row[0]
            for row in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = REQUIRED_TABLES - tables
        if missing:
            raise RuntimeError(
                f"Downloaded SQLite file is missing tables: {sorted(missing)}"
            )

        counts = {}
        for table in sorted(REQUIRED_TABLES):
            counts[table] = cursor.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

        if counts["words"] <= 1000:
            raise RuntimeError(
                f"Unexpectedly small 'words' table ({counts['words']} rows)"
            )
        return counts
    finally:
        conn.close()


def download_cefr_db(target_path: Path = DEFAULT_TARGET_PATH, force: bool = False) -> Path:
    """Download word_cefr_minified.db atomically and verify its SQLite schema."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists() and not force:
        counts = validate_sqlite_db(target_path)
        print(
            f"[skip] {target_path} already exists "
            f"({target_path.stat().st_size:,} bytes, counts={counts})"
        )
        return target_path

    temp_path = target_path.with_suffix(".db.part")
    print(f"[download] Fetching {CEFR_DB_URL} -> {target_path}")
    try:
        with httpx.stream(
            "GET", CEFR_DB_URL, follow_redirects=True, timeout=120.0
        ) as response:
            response.raise_for_status()
            with temp_path.open("wb") as fh:
                for chunk in response.iter_bytes(chunk_size=65536):
                    fh.write(chunk)

        counts = validate_sqlite_db(temp_path)
        temp_path.replace(target_path)
        print(
            f"[ok] Saved {target_path} "
            f"({target_path.stat().st_size:,} bytes, counts={counts})"
        )
        return target_path
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download Words-CEFR-Dataset SQLite database."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_TARGET_PATH,
        help="Destination path for word_cefr_minified.db",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing database file",
    )
    args = parser.parse_args()
    download_cefr_db(target_path=args.output, force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
