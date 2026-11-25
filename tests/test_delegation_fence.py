"""Tests for 3-layer Delegation Fence, SQLite Checkpointer, and session endpoints."""

from fastapi.testclient import TestClient

from main import app as fastapi_app

client = TestClient(fastapi_app)


def test_full_three_layer_delegation_fence_lifecycle():
    essay = "Although he go to school, but there is many student."

    # Layer 1: Initial diagnosis hides answers, hints, explanations, and reference essay.
    start_res = client.post("/api/v1/sessions", json={"original_essay": essay})
    assert start_res.status_code == 200
    s1 = start_res.json()
    thread_id = s1["thread_id"]

    assert s1["scaffolding_stage"] == "layer_1"
    assert s1["total_edits"] == 4
    assert s1["resolved_count"] == 0
    assert s1["reference_essay"] is None
    for edit in s1["diagnostic_edits"]:
        assert edit["hint_tier"] == 1
        assert edit["resolved"] is False
        assert edit["suggestion"] is None
        assert edit["scaffolding_hint"] is None
        assert edit["chinglish_explanation"] is None
    for insight in s1["chinglish_insights"]:
        assert insight["native_example"] == ""

    # Layer 2: Unlock hint for edit_1 -> reveals clue/explanation, still hides answer.
    hint_res = client.post(
        f"/api/v1/sessions/{thread_id}/hint",
        json={"target_edit_id": "edit_1"},
    )
    assert hint_res.status_code == 200
    s2 = hint_res.json()
    assert s2["scaffolding_stage"] == "layer_2"
    assert s2["reference_essay"] is None
    edit1_l2 = next(e for e in s2["diagnostic_edits"] if e["edit_id"] == "edit_1")
    assert edit1_l2["hint_tier"] == 2
    assert edit1_l2["resolved"] is False
    assert edit1_l2["suggestion"] is None
    assert edit1_l2["scaffolding_hint"]
    assert edit1_l2["chinglish_explanation"]

    # Layer 3 (Failed attempt): wrong revision keeps edit_1 locked.
    wrong_res = client.post(
        f"/api/v1/sessions/{thread_id}/verify",
        json={"target_edit_id": "edit_1", "student_revision": "going"},
    )
    assert wrong_res.status_code == 200
    s_wrong = wrong_res.json()
    assert s_wrong["last_verification"]["passed"] is False
    edit1_wrong = next(e for e in s_wrong["diagnostic_edits"] if e["edit_id"] == "edit_1")
    assert edit1_wrong["resolved"] is False
    assert edit1_wrong["suggestion"] is None

    # Layer 3 (Pass edit_1): unlocks edit_1 answer & native_example, reference_essay still locked.
    ok1_res = client.post(
        f"/api/v1/sessions/{thread_id}/verify",
        json={"target_edit_id": "edit_1", "student_revision": "goes"},
    )
    assert ok1_res.status_code == 200
    s_ok1 = ok1_res.json()
    assert s_ok1["last_verification"]["passed"] is True
    assert s_ok1["resolved_count"] == 1
    assert s_ok1["reference_essay"] is None
    edit1_ok = next(e for e in s_ok1["diagnostic_edits"] if e["edit_id"] == "edit_1")
    assert edit1_ok["resolved"] is True
    assert edit1_ok["hint_tier"] == 3
    assert edit1_ok["suggestion"] == "goes"
    insight1_ok = next(i for i in s_ok1["chinglish_insights"] if i["edit_id"] == "edit_1")
    assert insight1_ok["native_example"] != ""

    # Resolve remaining edits (edit_2 deletion, edit_3 SVA, edit_4 plural) -> unlock reference_essay.
    for edit_id, fix in [("edit_2", ""), ("edit_3", "are"), ("edit_4", "students")]:
        res = client.post(
            f"/api/v1/sessions/{thread_id}/verify",
            json={"target_edit_id": edit_id, "student_revision": fix},
        )
        assert res.status_code == 200
        assert res.json()["last_verification"]["passed"] is True

    final_res = client.get(f"/api/v1/sessions/{thread_id}")
    assert final_res.status_code == 200
    s_final = final_res.json()
    assert s_final["resolved_count"] == 4
    assert s_final["scaffolding_stage"] == "layer_3_complete"
    assert (
        s_final["reference_essay"]
        == "Although he goes to school, there are many students."
    )


def test_full_sentence_rewrite_verification_passes():
    essay = "Although he go to school, but there is many student."
    start_res = client.post("/api/v1/sessions", json={"original_essay": essay})
    thread_id = start_res.json()["thread_id"]

    # Student rewrites the full sentence fixing "go" -> "goes".
    verify_res = client.post(
        f"/api/v1/sessions/{thread_id}/verify",
        json={
            "target_edit_id": "edit_1",
            "student_revision": "Although he goes to school, but there is many student.",
        },
    )
    assert verify_res.status_code == 200
    payload = verify_res.json()
    assert payload["last_verification"]["passed"] is True
    assert payload["resolved_count"] == 1


def test_session_error_handling_404_and_400():
    missing_res = client.get("/api/v1/sessions/nonexistent123")
    assert missing_res.status_code == 404

    start_res = client.post(
        "/api/v1/sessions",
        json={"original_essay": "He go home."},
    )
    thread_id = start_res.json()["thread_id"]

    bad_edit_hint = client.post(
        f"/api/v1/sessions/{thread_id}/hint",
        json={"target_edit_id": "edit_999"},
    )
    assert bad_edit_hint.status_code == 400

    bad_edit_verify = client.post(
        f"/api/v1/sessions/{thread_id}/verify",
        json={"target_edit_id": "edit_999", "student_revision": "goes"},
    )
    assert bad_edit_verify.status_code == 400


def test_clean_essay_starts_in_layer_3_complete():
    essay = "Although he goes to school, there are many students."
    start_res = client.post("/api/v1/sessions", json={"original_essay": essay})
    assert start_res.status_code == 200
    payload = start_res.json()
    assert payload["total_edits"] == 0
    assert payload["scaffolding_stage"] == "layer_3_complete"
    assert payload["reference_essay"] == essay
