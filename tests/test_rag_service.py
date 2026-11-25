"""Unit and integration tests for the ChromaDB ICNALE Chinglish RAG service."""

from models.schemas import DiagnosticEdit
from scripts.ingest_icnale import ingest_icnale_directory
from services.grammar_service import analyze_grammar_detailed
from services.rag_service import ChinglishRAGService, analyze_chinglish_patterns


def test_seed_ingestion_is_idempotent(tmp_path):
    service = ChinglishRAGService(persist_dir=tmp_path, embedding_mode="local_hash")
    first_count = service.ingest_seed_patterns()
    second_count = service.ingest_seed_patterns()

    assert first_count == 16
    assert second_count == 16
    assert service.collection.count() == 16


def test_retrieve_for_multi_error_chinglish_sentence(tmp_path):
    essay = "Although he go to school, but there is many student."
    edits = analyze_grammar_detailed(essay)
    insights, latency_ms = analyze_chinglish_patterns(
        essay,
        edits,
        persist_dir=tmp_path,
        embedding_mode="local_hash",
    )

    assert len(insights) == 4
    assert latency_ms >= 0.0
    by_id = {insight.edit_id: insight for insight in insights}

    assert by_id["edit_2"].pattern_id == "twn_although_but"
    assert by_id["edit_4"].pattern_id == "twn_plural_after_many"
    assert by_id["edit_1"].pattern_id in {
        "twn_sva_third_person",
        "twn_existential_there_is_many",
    }
    assert by_id["edit_3"].pattern_id in {
        "twn_sva_third_person",
        "twn_existential_there_is_many",
    }

    for insight in insights:
        assert 0.0 <= insight.similarity_score <= 1.0
        assert insight.l1_transfer_explanation
        assert insight.scaffolding_hint


def test_retrieve_because_so_u_adv_pattern(tmp_path):
    essay = "Because it rained heavily, so we stayed at home."
    edits = analyze_grammar_detailed(essay)
    insights, _ = analyze_chinglish_patterns(
        essay,
        edits,
        persist_dir=tmp_path,
        embedding_mode="local_hash",
    )

    assert len(insights) == 1
    assert insights[0].errant_code == "U:ADV"
    assert insights[0].pattern_id == "twn_because_so"


def test_retrieve_for_empty_edits_returns_empty(tmp_path):
    insights, latency_ms = analyze_chinglish_patterns(
        "He goes to school.",
        [],
        persist_dir=tmp_path,
        embedding_mode="local_hash",
    )
    assert insights == []
    assert latency_ms == 0.0


def test_icnale_directory_ingestion_adds_twn_records(tmp_path):
    icnale_dir = tmp_path / "icnale_raw"
    icnale_dir.mkdir()
    (icnale_dir / "W_TWN_001.txt").write_text(
        "Although part-time job is popular, but students should focus on study.",
        encoding="utf-8",
    )
    (icnale_dir / "W_TWN_edited.tsv").write_text(
        "I very enjoy playing basketball.\tI really enjoy playing basketball.\n",
        encoding="utf-8",
    )

    service = ChinglishRAGService(
        persist_dir=tmp_path / "chroma",
        embedding_mode="local_hash",
    )
    seed_count = service.ingest_seed_patterns()
    added = ingest_icnale_directory(service, icnale_dir)

    assert added == 2
    assert service.collection.count() == seed_count + 2
