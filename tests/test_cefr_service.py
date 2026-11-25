"""Unit and performance tests for the deterministic Words-CEFR SQLite service."""

import pytest

from models.schemas import CEFR_LEVELS
from services.cefr_service import analyze_cefr


def test_empty_and_punctuation_only_inputs():
    for sample in ("", "   \n\t ", "... !!! 12345"):
        profile = analyze_cefr(sample)
        assert profile.total_tokens == 0
        assert profile.matched_tokens == 0
        assert profile.coverage_ratio == 0.0
        assert profile.b2_plus_ratio == 0.0
        assert profile.advanced_words == []
        assert profile.unknown_words == []
        assert set(profile.level_counts.keys()) == set(CEFR_LEVELS)


def test_basic_a1_a2_sentence_profile():
    text = "I go to school every day with my friend."
    profile = analyze_cefr(text)

    assert profile.total_tokens == 9
    assert profile.matched_tokens == 9
    assert profile.coverage_ratio == 1.0
    assert profile.level_counts["A1"] + profile.level_counts["A2"] >= 6
    assert profile.b2_plus_ratio == 0.0
    assert profile.advanced_words == []
    assert profile.unknown_words == []


def test_academic_ielts_paragraph_detects_b2_plus_vocabulary():
    text = (
        "Urban congestion has become a ubiquitous phenomenon that exacerbates "
        "environmental degradation. Governments must implement sustainable "
        "infrastructure to mitigate these unprecedented challenges and improve "
        "public longevity."
    )
    profile = analyze_cefr(text)

    assert profile.total_tokens > 20
    assert sum(profile.level_counts.values()) == profile.matched_tokens
    assert profile.b2_plus_ratio > 0.2
    expected_advanced = {
        "congestion",
        "degradation",
        "exacerbates",
        "implement",
        "longevity",
        "mitigate",
        "sustainable",
        "ubiquitous",
        "unprecedented",
    }
    assert expected_advanced.issubset(set(profile.advanced_words))


def test_contractions_do_not_leak_into_unknown_words():
    text = "It's not what they've done; he'll go and won't stop."
    profile = analyze_cefr(text)

    for fragment in ("'s", "'ve", "'ll", "n't"):
        assert fragment not in profile.unknown_words
    assert profile.unknown_words == []


def test_unknown_words_are_reported_and_reduce_coverage():
    text = "The xqzplm zqxjkv walked quickly."
    profile = analyze_cefr(text)

    assert "xqzplm" in profile.unknown_words
    assert "zqxjkv" in profile.unknown_words
    assert profile.coverage_ratio < 1.0
    assert profile.matched_tokens < profile.total_tokens


def test_missing_database_raises_helpful_error(tmp_path):
    missing_db = tmp_path / "missing_cefr.db"
    with pytest.raises(FileNotFoundError, match="download_cefr_db.py"):
        analyze_cefr("This is a test sentence.", db_path=missing_db)


def test_cefr_lookup_latency_on_250_word_ielts_essay():
    paragraph = (
        "In contemporary society, technological innovation plays a pivotal role in "
        "transforming educational methodologies and economic productivity. Although "
        "digital platforms facilitate unprecedented access to global knowledge, "
        "excessive reliance on automated tools may inadvertently diminish critical "
        "thinking and independent analytical skills among university students. "
        "Consequently, educators should cultivate balanced pedagogical frameworks "
        "that encourage active inquiry rather than passive consumption."
    )
    essay = " ".join([paragraph] * 5)  # ~285 words
    profile = analyze_cefr(essay)
    print(
        f"\n[CEFR Benchmark] words={profile.total_tokens} "
        f"matched={profile.matched_tokens} latency={profile.lookup_latency_ms:.2f} ms"
    )

    assert profile.total_tokens >= 250
    assert profile.lookup_latency_ms < 50.0
