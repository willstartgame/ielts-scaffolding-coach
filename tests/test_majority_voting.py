"""Unit tests for Edit-level Majority Voting + ERRANT alignment."""

from services.llm_service import BaseLLMProvider, LLMGateway, LLMResponse, LLMUsage
from services.majority_voting import run_majority_voting_diagnostics


class _SequenceProvider(BaseLLMProvider):
    """Test provider yielding predetermined sample completions in sequence."""

    def __init__(self, outputs: list[str]) -> None:
        self.provider_name = "sequence"
        self.model_name = "seq-test"
        self._outputs = outputs
        self.calls = 0

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        _ = (system_prompt, user_prompt, temperature, max_output_tokens)
        text = self._outputs[self.calls]
        self.calls += 1
        return LLMResponse(
            text=text,
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=5.0,
            usage=LLMUsage(prompt_tokens=20, completion_tokens=10, total_tokens=30),
        )


def test_majority_voting_k3_filters_minority_overcorrection():
    essay = "Although he go to school, he likes books."
    # Sample 1: fixes go->goes AND adds unrequested stylistic change books->textbooks
    # Sample 2: fixes go->goes only
    # Sample 3: fixes go->goes AND rewrites school->college
    provider = _SequenceProvider(
        [
            "Although he goes to school, he likes textbooks.",
            "Although he goes to school, he likes books.",
            "Although he goes to college, he likes books.",
        ]
    )
    gateway = LLMGateway(primary=provider)

    result = run_majority_voting_diagnostics(essay, gateway=gateway, num_samples=3)
    assert result.total_samples == 3
    assert len(result.consensus_edits) == 1
    assert result.filtered_out_edits == 2
    edit = result.consensus_edits[0]
    assert edit.edit_id == "edit_1"
    assert edit.errant_code == "R:VERB:SVA"
    assert edit.original_text == "go"
    assert edit.suggestion == "goes"
    assert edit.vote_ratio == "3/3"
    assert result.token_usage["total_tokens"] == 90


def test_majority_voting_k5_requires_three_votes():
    essay = "He go to school and have many book."
    provider = _SequenceProvider(
        [
            "He goes to school and has many books.",
            "He goes to school and has many books.",
            "He goes to school and has many books.",
            "He go to school and has many book.",
            "He go to university and have many book.",
        ]
    )
    gateway = LLMGateway(primary=provider)

    result = run_majority_voting_diagnostics(essay, gateway=gateway, num_samples=5)
    assert result.total_samples == 5
    # go->goes (3/5), have->has (4/5), book->books (3/5) survive; school->university (1/5) filtered
    assert [(e.original_text, e.suggestion, e.vote_ratio) for e in result.consensus_edits] == [
        ("go", "goes", "3/5"),
        ("have", "has", "4/5"),
        ("book", "books", "3/5"),
    ]
    assert result.filtered_out_edits == 1


def test_majority_voting_strips_markdown_fences_and_resolves_overlaps():
    essay = "He go home."
    provider = _SequenceProvider(
        [
            "```\nHe goes home.\n```",
            "```text\nHe goes home.\n```",
            "He went home.",
        ]
    )
    gateway = LLMGateway(primary=provider)

    result = run_majority_voting_diagnostics(essay, gateway=gateway, num_samples=3)
    assert len(result.consensus_edits) == 1
    assert result.consensus_edits[0].suggestion == "goes"
    assert result.consensus_edits[0].vote_ratio == "2/3"


def test_majority_voting_empty_input_makes_zero_llm_calls():
    provider = _SequenceProvider([])
    gateway = LLMGateway(primary=provider)

    result = run_majority_voting_diagnostics("   ", gateway=gateway, num_samples=3)
    assert provider.calls == 0
    assert result.consensus_edits == []
    assert result.total_samples == 0
