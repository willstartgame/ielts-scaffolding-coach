"""Pytest configuration safeguarding external LLM quotas and isolating ChromaDB."""

import pytest


@pytest.fixture(scope="session")
def _test_chroma_dir(tmp_path_factory: pytest.TempPathFactory) -> str:
    return str(tmp_path_factory.mktemp("chroma_test"))


@pytest.fixture(autouse=True)
def _isolate_test_environment(
    monkeypatch: pytest.MonkeyPatch,
    _test_chroma_dir: str,
) -> None:
    """Force offline mock LLM and isolated local_hash ChromaDB for all tests."""
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("LLM_FALLBACK_PROVIDER", raising=False)
    monkeypatch.setenv("RAG_EMBEDDING_MODE", "local_hash")
    monkeypatch.setenv("CHROMA_PERSIST_DIR", _test_chroma_dir)
