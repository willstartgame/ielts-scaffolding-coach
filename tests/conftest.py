"""Pytest configuration safeguarding external LLM quotas and isolating ChromaDB/SQLite."""

from pathlib import Path
import pytest


@pytest.fixture(scope="session")
def _test_chroma_dir(tmp_path_factory: pytest.TempPathFactory) -> str:
    return str(tmp_path_factory.mktemp("chroma_test"))


@pytest.fixture(scope="session")
def _test_checkpoint_db(tmp_path_factory: pytest.TempPathFactory) -> str:
    return str(tmp_path_factory.mktemp("checkpoint_test") / "checkpoints.sqlite")


@pytest.fixture(autouse=True)
def _isolate_test_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    _test_chroma_dir: str,
    _test_checkpoint_db: str,
) -> None:
    """Force offline mock LLM, isolated ChromaDB, and temp SQLite DBs for tests."""
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("LLM_FALLBACK_PROVIDER", raising=False)
    monkeypatch.setenv("RAG_EMBEDDING_MODE", "local_hash")
    monkeypatch.setenv("CHROMA_PERSIST_DIR", _test_chroma_dir)
    monkeypatch.setenv("LANGGRAPH_CHECKPOINT_DB", _test_checkpoint_db)
    monkeypatch.setenv(
        "LEARNING_HISTORY_DB", str(tmp_path / "learning_history.sqlite")
    )
