"""Unit tests for SQLite learning history persistence and ERRANT/CEFR aggregation."""

from pathlib import Path

from models.schemas import CefrProfile
from services.db_service import (
    RADAR_CATEGORIES,
    classify_errant_category,
    get_dashboard_summary,
    list_essay_history,
    record_essay_diagnosis,
    update_session_progress,
)


def test_classify_errant_category_maps_all_buckets():
    assert classify_errant_category("R:VERB:SVA") == "VERB_SVA"
    assert classify_errant_category("M:VERB:TENSE") == "VERB_SVA"
    assert classify_errant_category("R:NOUN:NUM") == "NOUN_DET"
    assert classify_errant_category("M:DET") == "NOUN_DET"
    assert classify_errant_category("U:CONJ") == "CONJ_DISCOURSE"
    assert classify_errant_category("U:ADV") == "CONJ_DISCOURSE"
    assert classify_errant_category("R:WO") == "CONJ_DISCOURSE"
    assert classify_errant_category("R:PREP") == "PREP_COLLOC"
    assert classify_errant_category("R:ADJ:FORM") == "PREP_COLLOC"
    assert classify_errant_category("R:ORTH") == "ORTH_SPELL"
    assert classify_errant_category("M:PUNCT") == "ORTH_SPELL"
    assert classify_errant_category("R:OTHER") == "OTHER"
    assert classify_errant_category("") == "OTHER"


def test_empty_dashboard_summary_returns_six_zero_radar_axes(tmp_path: Path):
    db_file = tmp_path / "history.sqlite"
    summary = get_dashboard_summary(user_id="learner_empty", db_path=db_file)

    assert summary.user_id == "learner_empty"
    assert summary.total_essays == 0
    assert summary.total_errors == 0
    assert summary.total_resolved == 0
    assert summary.resolution_rate == 0.0
    assert summary.average_b2_plus_ratio == 0.0
    assert summary.errant_code_counts == {}
    assert [axis.category for axis in summary.radar_metrics] == [
        cat for cat, _ in RADAR_CATEGORIES
    ]
    assert all(axis.count == 0 and axis.ratio == 0.0 for axis in summary.radar_metrics)
    assert summary.cefr_trend == []
    assert summary.recent_essays == []


def test_record_and_aggregate_multiple_essays_and_cefr_trend(tmp_path: Path):
    db_file = tmp_path / "history.sqlite"

    profile_1 = CefrProfile(
        total_tokens=10,
        matched_tokens=10,
        coverage_ratio=1.0,
        level_counts={"A1": 5, "A2": 2, "B1": 2, "B2": 1, "C1": 0, "C2": 0},
        b2_plus_ratio=0.1,
    )
    profile_2 = CefrProfile(
        total_tokens=20,
        matched_tokens=20,
        coverage_ratio=1.0,
        level_counts={"A1": 4, "A2": 4, "B1": 4, "B2": 5, "C1": 3, "C2": 0},
        b2_plus_ratio=0.4,
    )

    record_essay_diagnosis(
        original_essay="Although he go to school, but there is many student.",
        errant_codes=["R:VERB:SVA", "U:CONJ", "R:VERB:SVA", "R:NOUN:NUM"],
        cefr_profile=profile_1,
        thread_id="thread_a",
        user_id="alice",
        resolved_count=2,
        scaffolding_stage="layer_2",
        db_path=db_file,
    )
    record_essay_diagnosis(
        original_essay="Because global warming intensifies, so governments must allocate substantial resources.",
        errant_codes=["U:ADV", "R:PREP"],
        cefr_profile=profile_2,
        thread_id="thread_b",
        user_id="alice",
        resolved_count=2,
        scaffolding_stage="layer_3_complete",
        db_path=db_file,
    )

    summary = get_dashboard_summary(user_id="alice", db_path=db_file)
    assert summary.total_essays == 2
    assert summary.total_errors == 6
    assert summary.total_resolved == 4
    assert summary.resolution_rate == round(4 / 6, 4)
    assert summary.average_b2_plus_ratio == 0.25

    assert summary.errant_code_counts == {
        "R:VERB:SVA": 2,
        "R:NOUN:NUM": 1,
        "R:PREP": 1,
        "U:ADV": 1,
        "U:CONJ": 1,
    }
    radar_by_cat = {axis.category: axis for axis in summary.radar_metrics}
    assert radar_by_cat["VERB_SVA"].count == 2
    assert radar_by_cat["CONJ_DISCOURSE"].count == 2
    assert radar_by_cat["NOUN_DET"].count == 1
    assert radar_by_cat["PREP_COLLOC"].count == 1
    assert radar_by_cat["ORTH_SPELL"].count == 0

    assert summary.aggregate_cefr_counts == {
        "A1": 9,
        "A2": 6,
        "B1": 6,
        "B2": 6,
        "C1": 3,
        "C2": 0,
    }
    assert [point.label for point in summary.cefr_trend] == ["#1", "#2"]
    assert summary.cefr_trend[0].b2_plus_ratio == 0.1
    assert summary.cefr_trend[1].b2_plus_ratio == 0.4

    # recent_essays should be newest-first
    assert [item.thread_id for item in summary.recent_essays] == ["thread_b", "thread_a"]


def test_thread_id_upsert_and_update_session_progress(tmp_path: Path):
    db_file = tmp_path / "history.sqlite"

    first_id = record_essay_diagnosis(
        original_essay="He go home.",
        errant_codes=["R:VERB:SVA"],
        cefr_profile=None,
        thread_id="sess_123",
        user_id="bob",
        resolved_count=0,
        scaffolding_stage="layer_1",
        db_path=db_file,
    )
    second_id = record_essay_diagnosis(
        original_essay="He go home today.",
        errant_codes=["R:VERB:SVA", "M:PUNCT"],
        cefr_profile=None,
        thread_id="sess_123",
        user_id="bob",
        resolved_count=1,
        scaffolding_stage="layer_2",
        db_path=db_file,
    )
    assert first_id == second_id

    updated = update_session_progress(
        "sess_123",
        resolved_count=2,
        scaffolding_stage="layer_3_complete",
        db_path=db_file,
    )
    assert updated is True
    assert (
        update_session_progress(
            "missing_thread",
            resolved_count=1,
            scaffolding_stage="layer_2",
            db_path=db_file,
        )
        is False
    )

    history = list_essay_history(user_id="bob", db_path=db_file)
    assert len(history) == 1
    assert history[0].resolved_count == 2
    assert history[0].scaffolding_stage == "layer_3_complete"
    assert history[0].errant_codes == ["M:PUNCT", "R:VERB:SVA"]


def test_user_id_isolation_in_dashboard_summary(tmp_path: Path):
    db_file = tmp_path / "history.sqlite"

    record_essay_diagnosis(
        original_essay="He go to school.",
        errant_codes=["R:VERB:SVA"],
        cefr_profile=None,
        user_id="user_a",
        db_path=db_file,
    )
    record_essay_diagnosis(
        original_essay="She have many book.",
        errant_codes=["R:VERB:SVA", "R:NOUN:NUM"],
        cefr_profile=None,
        user_id="user_b",
        db_path=db_file,
    )

    summary_a = get_dashboard_summary(user_id="user_a", db_path=db_file)
    summary_b = get_dashboard_summary(user_id="user_b", db_path=db_file)

    assert summary_a.total_essays == 1
    assert summary_a.total_errors == 1
    assert summary_b.total_essays == 1
    assert summary_b.total_errors == 2
