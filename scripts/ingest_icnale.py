"""Ingest Taiwanese Chinglish seed patterns and optional ICNALE corpus into ChromaDB."""

import argparse
import hashlib
from pathlib import Path
import re
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.grammar_service import extract_edits
from services.rag_service import (
    DEFAULT_CHROMA_DIR,
    DEFAULT_SEED_PATH,
    ChinglishRAGService,
)


def ingest_icnale_directory(
    service: ChinglishRAGService,
    icnale_dir: Path,
    *,
    max_files: int = 200,
) -> int:
    """Ingest downloaded ICNALE Taiwan (.txt or .tsv) learner files into ChromaDB."""
    if not icnale_dir.exists() or not icnale_dir.is_dir():
        return 0

    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict[str, str]] = []

    txt_files = sorted(icnale_dir.rglob("*TWN*.txt"))[:max_files]
    for path in txt_files:
        content = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not content:
            continue
        sentences = [
            s.strip() for s in re.split(r"(?<=[.!?])\s+", content) if len(s.strip()) >= 20
        ]
        for idx, sent in enumerate(sentences[:8], start=1):
            digest = hashlib.sha1(f"{path.name}:{idx}:{sent}".encode("utf-8")).hexdigest()[:12]
            ids.append(f"icnale_txt_{digest}")
            documents.append(f"Learner: {sent}")
            metadatas.append(
                {
                    "pattern_id": f"icnale_{path.stem}_{idx}",
                    "errant_codes_csv": "",
                    "title_zh": f"ICNALE 台灣學習者語料例句 ({path.name})",
                    "l1_transfer_explanation": "來自 ICNALE 台灣大學生英語語料庫的真實寫作語境，請留意主詞動詞一致、冠詞與中式搭配表現。",
                    "scaffolding_hint": "檢視此句的主詞、動詞時態與名詞單複數是否符合英文學術語法習慣。",
                    "learner_example": sent,
                    "native_example": "",
                    "source": "ICNALE-TWN",
                }
            )

    tsv_files = sorted(icnale_dir.rglob("*TWN*.tsv"))[:max_files]
    for path in tsv_files:
        for line_no, raw_line in enumerate(
            path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1
        ):
            parts = [p.strip() for p in raw_line.split("\t") if p.strip()]
            if len(parts) < 2:
                continue
            learner_sent, edited_sent = parts[0], parts[1]
            edits = extract_edits(learner_sent, edited_sent)
            codes = sorted({e.errant_code for e in edits})
            digest = hashlib.sha1(
                f"{path.name}:{line_no}:{learner_sent}".encode("utf-8")
            ).hexdigest()[:12]
            ids.append(f"icnale_tsv_{digest}")
            documents.append(
                f"ERRANT: {' '.join(codes)}\nLearner: {learner_sent}\nNative: {edited_sent}"
            )
            metadatas.append(
                {
                    "pattern_id": f"icnale_edit_{digest}",
                    "errant_codes_csv": ",".join(codes),
                    "title_zh": f"ICNALE 台灣學習者對照語料 ({', '.join(codes) or 'General'})",
                    "l1_transfer_explanation": "比對 ICNALE 台灣學習者原句與母語編輯修正句，常見差異落在連接詞、單複數、冠詞或動詞形態。",
                    "scaffolding_hint": "對照語意不變的前提下，檢查標記處是否有多餘詞彙、漏掉冠詞或動詞形態不一致。",
                    "learner_example": learner_sent,
                    "native_example": edited_sent,
                    "source": "ICNALE-TWN-Edited",
                }
            )

    return service.ingest_documents(ids=ids, documents=documents, metadatas=metadatas)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build/update the ChromaDB vector index for ICNALE Chinglish RAG."
    )
    parser.add_argument("--seed-file", type=Path, default=DEFAULT_SEED_PATH)
    parser.add_argument("--icnale-dir", type=Path, default=None)
    parser.add_argument("--chroma-dir", type=Path, default=DEFAULT_CHROMA_DIR)
    parser.add_argument("--embedding-mode", type=str, default=None)
    args = parser.parse_args()

    service = ChinglishRAGService(
        persist_dir=args.chroma_dir,
        embedding_mode=args.embedding_mode,
    )
    seed_count = service.ingest_seed_patterns(seed_path=args.seed_file)
    print(
        f"[seed] Upserted {seed_count} patterns into '{service.collection_name}' "
        f"at {service.persist_dir}"
    )

    if args.icnale_dir is not None:
        corpus_count = ingest_icnale_directory(service, args.icnale_dir)
        if corpus_count == 0:
            print(
                f"[icnale] No *TWN*.txt or *TWN*.tsv files found in '{args.icnale_dir}'. "
                "You can download the official ICNALE corpus from "
                "http://language.sakura.ne.jp/icnale/ later."
            )
        else:
            print(f"[icnale] Ingested {corpus_count} ICNALE records.")

    print(f"[total] Collection count = {service.collection.count()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
