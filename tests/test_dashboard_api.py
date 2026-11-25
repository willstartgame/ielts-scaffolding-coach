"""Integration tests for dashboard endpoints, SQLite persistence, and CORS."""

from fastapi.testclient import TestClient

from main import app as fastapi_app

client = TestClient(fastapi_app)


def test_dashboard_empty_state_endpoints():
    summary_res = client.get("/api/v1/dashboard/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["user_id"] == "default_learner"
    assert summary["total_essays"] == 0
    assert summary["total_errors"] == 0
    assert len(summary["radar_metrics"]) == 6
    assert summary["recent_essays"] == []

    history_res = client.get("/api/v1/dashboard/history")
    assert history_res.status_code == 200
    assert history_res.json() == []


def test_session_lifecycle_updates_dashboard_radar_cefr_and_progress():
    essay = "Although he go to school, but there is many student."
    start_res = client.post(
        "/api/v1/sessions",
        json={"original_essay": essay, "user_id": "cohort_twn"},
    )
    assert start_res.status_code == 200
    thread_id = start_res.json()["thread_id"]

    # Unlock hint for edit_1 (stage -> layer_2) and verify 2 edits.
    hint_res = client.post(
        f"/api/v1/sessions/{thread_id}/hint",
        json={"target_edit_id": "edit_1"},
    )
    assert hint_res.status_code == 200

    for edit_id, fix in [("edit_1", "goes"), ("edit_2", "")]:
        verify_res = client.post(
            f"/api/v1/sessions/{thread_id}/verify",
            json={"target_edit_id": edit_id, "student_revision": fix},
        )
        assert verify_res.status_code == 200
        assert verify_res.json()["last_verification"]["passed"] is True

    summary_res = client.get(
        "/api/v1/dashboard/summary",
        params={"user_id": "cohort_twn"},
    )
    assert summary_res.status_code == 200
    summary = summary_res.json()

    assert summary["user_id"] == "cohort_twn"
    assert summary["total_essays"] == 1
    assert summary["total_errors"] == 4
    assert summary["total_resolved"] == 2
    assert summary["resolution_rate"] == 0.5
    assert summary["errant_code_counts"] == {
        "R:VERB:SVA": 2,
        "R:NOUN:NUM": 1,
        "U:CONJ": 1,
    }

    radar_map = {axis["category"]: axis["count"] for axis in summary["radar_metrics"]}
    assert radar_map["VERB_SVA"] == 2
    assert radar_map["CONJ_DISCOURSE"] == 1
    assert radar_map["NOUN_DET"] == 1

    assert sum(summary["aggregate_cefr_counts"].values()) == 10
    assert len(summary["cefr_trend"]) == 1
    assert summary["cefr_trend"][0]["thread_id"] == thread_id
    assert summary["cefr_trend"][0]["resolved_count"] == 2

    history_res = client.get(
        "/api/v1/dashboard/history",
        params={"user_id": "cohort_twn"},
    )
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) == 1
    assert history[0]["thread_id"] == thread_id
    assert history[0]["resolved_count"] == 2
    assert history[0]["scaffolding_stage"] == "layer_2"


def test_submit_essay_persists_non_empty_and_skips_empty():
    empty_res = client.post(
        "/api/v1/submit_essay",
        json={"original_essay": "   ", "user_id": "single_turn_user"},
    )
    assert empty_res.status_code == 200
    assert (
        client.get(
            "/api/v1/dashboard/history",
            params={"user_id": "single_turn_user"},
        ).json()
        == []
    )

    non_empty_res = client.post(
        "/api/v1/submit_essay",
        json={
            "original_essay": "Because he studied hard, so he passed.",
            "user_id": "single_turn_user",
        },
    )
    assert non_empty_res.status_code == 200
    history = client.get(
        "/api/v1/dashboard/history",
        params={"user_id": "single_turn_user"},
    ).json()
    assert len(history) == 1
    assert history[0]["thread_id"] is None
    assert "U:ADV" in history[0]["errant_codes"]


def test_cors_preflight_allows_vite_dev_origin():
    preflight = client.options(
        "/api/v1/sessions",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"
