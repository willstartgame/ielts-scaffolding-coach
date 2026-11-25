"""Integration tests for the LangGraph workflow and FastAPI endpoints."""

from fastapi.testclient import TestClient

from core.graph import app as workflow_app
from main import app as fastapi_app

client = TestClient(fastapi_app)


def test_langgraph_invoke_backward_compatible_input():
    essay = "Although he go to school, but there is many student."
    result = workflow_app.invoke(
        {
            "original_essay": essay,
            "grammar_errors": [],
            "ielts_feedback": "",
        }
    )
    assert result["grammar_errors"] == [
        "R:VERB:SVA",
        "U:CONJ",
        "R:VERB:SVA",
        "R:NOUN:NUM",
    ]
    assert len(result["diagnostic_edits"]) == 4
    assert result["diagnostic_edits"][0]["errant_code"] == "R:VERB:SVA"
    assert result["diagnostic_edits"][0]["vote_ratio"] == "3/3"
    assert result["diagnostic_edits"][0]["chinglish_explanation"]
    assert result["diagnostic_edits"][0]["scaffolding_hint"]
    assert len(result["chinglish_insights"]) == 4
    assert result["cefr_profile"]["total_tokens"] == 10
    assert result["cefr_profile"]["matched_tokens"] == 10
    assert [e["step_name"] for e in result["agent_trace"]] == [
        "majority_voting_errant",
        "cefr_analysis",
        "icnale_chinglish_rag",
        "socratic_supervisor",
    ]
    assert result["ielts_feedback"]
    assert "測試用的鷹架引導回饋" not in result["ielts_feedback"]


def test_health_check_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"


def test_submit_essay_endpoint_returns_structured_edits():
    essay = "Although he go to school, but there is many student."
    response = client.post(
        "/api/v1/submit_essay",
        json={"original_essay": essay},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["errors_found"] == [
        "R:VERB:SVA",
        "U:CONJ",
        "R:VERB:SVA",
        "R:NOUN:NUM",
    ]
    assert len(payload["diagnostic_edits"]) == 4
    for edit in payload["diagnostic_edits"]:
        assert essay[edit["start_char"] : edit["end_char"]] == edit["original_text"]
        assert edit["vote_ratio"] == "3/3"
        assert edit["chinglish_explanation"]
        assert edit["scaffolding_hint"]
    assert len(payload["chinglish_insights"]) == 4
    assert payload["cefr_profile"] is not None
    assert payload["cefr_profile"]["total_tokens"] == 10
    assert payload["cefr_profile"]["coverage_ratio"] == 1.0
    assert [event["step_name"] for event in payload["agent_trace"]] == [
        "majority_voting_errant",
        "cefr_analysis",
        "icnale_chinglish_rag",
        "socratic_supervisor",
    ]
    assert payload["agent_trace"][0]["token_usage"]["total_tokens"] > 0
    assert payload["agent_trace"][1]["token_usage"] is None
    assert payload["agent_trace"][2]["token_usage"] is None
    assert payload["agent_trace"][3]["token_usage"] is None
    assert payload["feedback_message"]
    assert "測試用的鷹架引導回饋" not in payload["feedback_message"]


def test_submit_essay_endpoint_empty_input():
    response = client.post(
        "/api/v1/submit_essay",
        json={"original_essay": ""},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["errors_found"] == []
    assert payload["diagnostic_edits"] == []
    assert payload["cefr_profile"] is not None
    assert payload["cefr_profile"]["total_tokens"] == 0
