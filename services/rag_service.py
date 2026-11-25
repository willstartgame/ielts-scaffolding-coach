"""ChromaDB-backed ICNALE Chinglish RAG retrieval service (Phase 3B)."""

import json
import logging
import os
from pathlib import Path
import re
import time
from typing import Any
import zlib

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
import numpy as np

from models.schemas import ChinglishInsight, DiagnosticEdit

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"
DEFAULT_SEED_PATH = PROJECT_ROOT / "data" / "chinglish_seed_patterns.json"

_TOKEN_RE = re.compile(r"[a-z0-9:_-]+")


class LocalHashEmbeddingFunction(EmbeddingFunction[Documents]):
    """Deterministic offline 256-dim hash embedding over words, bigrams, and char n-grams."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    @staticmethod
    def name() -> str:
        return "local_hash_v1"

    def get_config(self) -> dict[str, Any]:
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "LocalHashEmbeddingFunction":
        return LocalHashEmbeddingFunction(dim=int(config.get("dim", 256)))

    def _embed_one(self, text: str) -> list[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        lowered = text.lower()
        tokens = _TOKEN_RE.findall(lowered)

        for tok in tokens:
            idx = zlib.crc32(f"w:{tok}".encode("utf-8")) % self.dim
            vec[idx] += 2.0
            if len(tok) >= 4 and ":" not in tok:
                padded = f"#{tok}#"
                for n in (3, 4):
                    for i in range(len(padded) - n + 1):
                        gram = padded[i : i + n]
                        g_idx = zlib.crc32(f"c:{gram}".encode("utf-8")) % self.dim
                        vec[g_idx] += 0.5

        for a, b in zip(tokens, tokens[1:]):
            bi_idx = zlib.crc32(f"b:{a}_{b}".encode("utf-8")) % self.dim
            vec[bi_idx] += 1.5

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec.tolist()

    def __call__(self, input: Documents) -> Embeddings:
        return [self._embed_one(doc) for doc in input]


def _resolve_embedding_function(
    embedding_mode: str | None = None,
) -> tuple[str, EmbeddingFunction[Documents]]:
    """Resolve ChromaDB embedding backend with safe fallback to local_hash."""
    requested = (
        embedding_mode
        if embedding_mode is not None
        else os.environ.get("RAG_EMBEDDING_MODE", "onnx")
    ).strip().lower()

    if requested == "local_hash":
        return "local_hash", LocalHashEmbeddingFunction()

    if requested == "onnx":
        try:
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

            return "onnx", DefaultEmbeddingFunction()
        except Exception as exc:
            logger.warning(
                "Falling back from ONNX embedding to local_hash due to: %s", exc
            )
            return "local_hash", LocalHashEmbeddingFunction()

    raise ValueError(
        f"Unsupported RAG_EMBEDDING_MODE '{requested}'. Use 'onnx' or 'local_hash'."
    )


def _resolve_chroma_dir(persist_dir: Path | str | None = None) -> Path:
    if persist_dir is not None:
        return Path(persist_dir)
    if env_dir := os.environ.get("CHROMA_PERSIST_DIR"):
        return Path(env_dir)
    return DEFAULT_CHROMA_DIR


def _build_seed_document(item: dict[str, Any]) -> str:
    codes = " ".join(item.get("errant_codes", []))
    return (
        f"ERRANT: {codes}\n"
        f"Pattern: {item.get('title_zh', '')}\n"
        f"Learner: {item.get('learner_example', '')}\n"
        f"Native: {item.get('native_example', '')}\n"
        f"Explanation: {item.get('l1_transfer_explanation', '')}"
    )


class ChinglishRAGService:
    """Persistent ChromaDB retrieval service for Taiwanese EFL Chinglish patterns."""

    def __init__(
        self,
        persist_dir: Path | str | None = None,
        embedding_mode: str | None = None,
    ) -> None:
        self.persist_dir = _resolve_chroma_dir(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.embedding_mode, self._embedding_fn = _resolve_embedding_function(
            embedding_mode
        )
        self.collection_name = f"icnale_chinglish_{self.embedding_mode}"
        self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self._client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self._embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def ingest_seed_patterns(self, seed_path: Path | str = DEFAULT_SEED_PATH) -> int:
        """Load and upsert structured Taiwanese Chinglish seed patterns."""
        path = Path(seed_path)
        if not path.is_file():
            raise FileNotFoundError(f"Seed pattern file not found: {path}")

        records: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
        if not records:
            return 0

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for item in records:
            pattern_id = str(item["pattern_id"])
            errant_codes = [str(c) for c in item.get("errant_codes", [])]
            ids.append(pattern_id)
            documents.append(_build_seed_document(item))
            metadatas.append(
                {
                    "pattern_id": pattern_id,
                    "errant_codes_csv": ",".join(errant_codes),
                    "title_zh": str(item.get("title_zh", "")),
                    "l1_transfer_explanation": str(
                        item.get("l1_transfer_explanation", "")
                    ),
                    "scaffolding_hint": str(item.get("scaffolding_hint_layer2", "")),
                    "learner_example": str(item.get("learner_example", "")),
                    "native_example": str(item.get("native_example", "")),
                    "source": str(item.get("source", "ICNALE-TWN-Seed")),
                }
            )

        self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        logger.info(
            "Upserted %d Chinglish seed patterns into collection '%s'",
            len(ids),
            self.collection_name,
        )
        return len(ids)

    def ingest_documents(
        self,
        *,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> int:
        """Upsert additional ICNALE learner corpus records into ChromaDB."""
        if not ids:
            return 0
        self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return len(ids)

    def ensure_initialized(self, seed_path: Path | str = DEFAULT_SEED_PATH) -> int:
        """Populate the vector collection from seed patterns if currently empty."""
        count = self.collection.count()
        if count == 0:
            return self.ingest_seed_patterns(seed_path=seed_path)
        return count

    @staticmethod
    def _build_edit_query(original_essay: str, edit: DiagnosticEdit) -> str:
        ctx_start = max(0, edit.start_char - 24)
        ctx_end = min(len(original_essay), edit.end_char + 24)
        context = original_essay[ctx_start:ctx_end].strip()
        return (
            f"ERRANT: {edit.errant_code} {edit.errant_code} | "
            f"Original: {edit.original_text} -> Suggestion: {edit.suggestion} | "
            f"Context: {context}"
        )

    @staticmethod
    def _code_boost(edit_code: str, candidate_codes_csv: str) -> float:
        codes = [c.strip() for c in candidate_codes_csv.split(",") if c.strip()]
        if edit_code in codes:
            return 0.35
        edit_prefix = ":".join(edit_code.split(":")[:2])
        if edit_prefix and any(
            ":".join(c.split(":")[:2]) == edit_prefix for c in codes
        ):
            return 0.15
        return 0.0

    def retrieve_for_edits(
        self,
        original_essay: str,
        edits: list[DiagnosticEdit],
        *,
        top_k: int = 3,
    ) -> list[ChinglishInsight]:
        """Retrieve the best Chinglish L1-transfer insight for each diagnostic edit."""
        if not edits:
            return []

        total_docs = self.ensure_initialized()
        if total_docs == 0:
            return []

        n_results = max(1, min(max(top_k, 10), total_docs))
        insights: list[ChinglishInsight] = []

        for edit in edits:
            query_text = self._build_edit_query(original_essay, edit)
            raw = self.collection.query(
                query_texts=[query_text],
                n_results=n_results,
                include=["metadatas", "distances"],
            )
            metadatas = (raw.get("metadatas") or [[]])[0]
            distances = (raw.get("distances") or [[]])[0]

            best_meta: dict[str, Any] | None = None
            best_score = -1.0

            for meta, dist in zip(metadatas, distances):
                cosine_sim = max(0.0, min(1.0, 1.0 - float(dist)))
                boost = self._code_boost(
                    edit.errant_code, str(meta.get("errant_codes_csv", ""))
                )
                hybrid_score = min(1.0, round(cosine_sim + boost, 4))
                if hybrid_score > best_score:
                    best_score = hybrid_score
                    best_meta = meta

            if best_meta is None:
                continue

            insights.append(
                ChinglishInsight(
                    edit_id=edit.edit_id,
                    errant_code=edit.errant_code,
                    pattern_id=str(best_meta.get("pattern_id", "unknown")),
                    title_zh=str(best_meta.get("title_zh", "")),
                    l1_transfer_explanation=str(
                        best_meta.get("l1_transfer_explanation", "")
                    ),
                    scaffolding_hint=str(best_meta.get("scaffolding_hint", "")),
                    learner_example=str(best_meta.get("learner_example", "")),
                    native_example=str(best_meta.get("native_example", "")),
                    source=str(best_meta.get("source", "ICNALE-TWN-Seed")),
                    similarity_score=max(0.0, best_score),
                )
            )

        return insights


def analyze_chinglish_patterns(
    original_essay: str,
    edits: list[DiagnosticEdit],
    *,
    persist_dir: Path | str | None = None,
    embedding_mode: str | None = None,
) -> tuple[list[ChinglishInsight], float]:
    """Run ChromaDB Chinglish RAG over diagnostic edits and measure latency."""
    if not edits:
        return [], 0.0

    t0 = time.perf_counter()
    service = ChinglishRAGService(
        persist_dir=persist_dir,
        embedding_mode=embedding_mode,
    )
    insights = service.retrieve_for_edits(original_essay, edits)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    logger.info(
        "Chinglish RAG matched %d/%d edit(s) in %.2f ms (mode=%s)",
        len(insights),
        len(edits),
        latency_ms,
        service.embedding_mode,
    )
    return insights, latency_ms
