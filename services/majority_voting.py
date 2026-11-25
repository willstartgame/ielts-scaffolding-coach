"""Decoupled Edit-level Majority Voting over LLM GEC samples + ERRANT (Phase 3A)."""

from collections import Counter
import logging
import math
import os
import re

from pydantic import BaseModel, Field

from models.schemas import DiagnosticEdit
from services.grammar_service import extract_edits
from services.llm_service import LLMGateway, get_llm_gateway

logger = logging.getLogger(__name__)

# Fixed system prompt prefix optimized for Prompt Caching across repeated samples.
GEC_SYSTEM_PROMPT = (
    "You are a minimal Grammatical Error Correction (GEC) engine for IELTS academic "
    "essays. Fix ONLY clear grammatical, spelling, punctuation, subject-verb "
    "agreement, article, preposition, and Chinglish correlative conjunction errors. "
    "Preserve the author's original meaning, tone, vocabulary choices, and stance "
    "markers (e.g., hedges and boosters). Do NOT paraphrase or rewrite stylistic "
    "expressions that are already grammatical. Return ONLY the corrected English text "
    "with no explanations, quotes, or markdown code blocks."
)

_CODE_FENCE_RE = re.compile(
    r"^\s*```(?:[a-zA-Z0-9_-]+)?\s*\n?(.*?)\n?\s*```\s*$",
    flags=re.DOTALL,
)


class MajorityVotingResult(BaseModel):
    """Consensus ERRANT diagnostic edits and sampling telemetry."""

    consensus_edits: list[DiagnosticEdit] = Field(default_factory=list)
    total_samples: int = Field(0, ge=0)
    raw_candidate_edits: int = Field(0, ge=0)
    filtered_out_edits: int = Field(0, ge=0)
    provider: str = "mock"
    model: str = "mock-gec-v1"
    used_fallback: bool = False
    total_latency_ms: float = Field(0.0, ge=0.0)
    token_usage: dict[str, int] = Field(
        default_factory=lambda: {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
    )


def _strip_code_fences(text: str) -> str:
    """Remove accidental markdown code fences from LLM output."""
    cleaned = text.strip()
    match = _CODE_FENCE_RE.match(cleaned)
    if match:
        return match.group(1).strip()
    return cleaned


def _min_votes_required(k: int, threshold: float) -> int:
    """Compute minimum votes required for consensus (strict majority when threshold<=0.5)."""
    if k <= 1:
        return 1
    if threshold <= 0.5:
        return (k // 2) + 1
    return max(1, min(k, math.ceil(k * threshold)))


def _spans_overlap(a: DiagnosticEdit, b: DiagnosticEdit) -> bool:
    """Check whether two character spans conflict in the original text."""
    if a.start_char == a.end_char and b.start_char == b.end_char:
        return a.start_char == b.start_char
    if a.start_char == a.end_char:
        return b.start_char <= a.start_char < b.end_char
    if b.start_char == b.end_char:
        return a.start_char <= b.start_char < a.end_char
    return a.start_char < b.end_char and b.start_char < a.end_char


def run_majority_voting_diagnostics(
    original_essay: str,
    *,
    gateway: LLMGateway | None = None,
    num_samples: int | None = None,
    vote_threshold: float | None = None,
    temperature: float | None = None,
) -> MajorityVotingResult:
    """Run k LLM correction samples, align via ERRANT, and retain consensus edits."""
    if not original_essay or not original_essay.strip():
        return MajorityVotingResult()

    active_gateway = gateway or get_llm_gateway()
    k = num_samples if num_samples is not None else int(
        os.environ.get("MAJORITY_VOTING_SAMPLES", "3")
    )
    k = max(1, min(5, k))

    threshold = (
        vote_threshold
        if vote_threshold is not None
        else float(os.environ.get("MAJORITY_VOTING_THRESHOLD", "0.5"))
    )
    temp = (
        temperature
        if temperature is not None
        else float(os.environ.get("MAJORITY_VOTING_TEMPERATURE", "0.4"))
    )

    EditKey = tuple[int, int, str, str]
    vote_counts: Counter[EditKey] = Counter()
    exemplars: dict[EditKey, DiagnosticEdit] = {}

    total_latency_ms = 0.0
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    used_fallback = False
    provider = active_gateway.primary.provider_name
    model = active_gateway.primary.model_name

    for _ in range(k):
        response = active_gateway.generate(
            GEC_SYSTEM_PROMPT,
            original_essay,
            temperature=temp,
        )
        total_latency_ms += response.latency_ms
        prompt_tokens += response.usage.prompt_tokens
        completion_tokens += response.usage.completion_tokens
        total_tokens += response.usage.total_tokens
        used_fallback = used_fallback or response.used_fallback
        provider = response.provider
        model = response.model

        cleaned_text = _strip_code_fences(response.text)
        if not cleaned_text:
            continue

        sample_edits = extract_edits(original_essay, cleaned_text)
        seen_in_sample: set[EditKey] = set()
        for edit in sample_edits:
            key: EditKey = (
                edit.start_char,
                edit.end_char,
                edit.suggestion.strip(),
                edit.errant_code,
            )
            if key in seen_in_sample:
                continue
            seen_in_sample.add(key)
            vote_counts[key] += 1
            exemplars.setdefault(key, edit)

    min_votes = _min_votes_required(k, threshold)
    survivors: list[tuple[int, DiagnosticEdit]] = [
        (votes, exemplars[key])
        for key, votes in vote_counts.items()
        if votes >= min_votes
    ]

    # Resolve overlapping spans by favoring higher-vote edits first.
    survivors.sort(
        key=lambda item: (
            -item[0],
            item[1].start_char,
            item[1].end_char,
            item[1].errant_code,
        )
    )
    accepted: list[tuple[int, DiagnosticEdit]] = []
    for votes, candidate in survivors:
        if any(_spans_overlap(candidate, existing) for _, existing in accepted):
            continue
        accepted.append((votes, candidate))

    accepted.sort(key=lambda item: (item[1].start_char, item[1].end_char))

    consensus_edits: list[DiagnosticEdit] = []
    for idx, (votes, edit) in enumerate(accepted, start=1):
        consensus_edits.append(
            edit.model_copy(
                update={
                    "edit_id": f"edit_{idx}",
                    "vote_ratio": f"{votes}/{k}",
                }
            )
        )

    raw_candidate_edits = len(vote_counts)
    filtered_out_edits = raw_candidate_edits - len(consensus_edits)
    logger.info(
        "Majority voting complete: k=%d min_votes=%d raw=%d consensus=%d filtered=%d",
        k,
        min_votes,
        raw_candidate_edits,
        len(consensus_edits),
        filtered_out_edits,
    )

    return MajorityVotingResult(
        consensus_edits=consensus_edits,
        total_samples=k,
        raw_candidate_edits=raw_candidate_edits,
        filtered_out_edits=filtered_out_edits,
        provider=provider,
        model=model,
        used_fallback=used_fallback,
        total_latency_ms=round(total_latency_ms, 2),
        token_usage={
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
    )
