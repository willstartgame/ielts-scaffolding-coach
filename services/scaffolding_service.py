"""Delegation Fence, Layer 3 revision verification, and Socratic feedback (Phase 3C)."""

import re
from typing import Any

from models.schemas import (
    ChinglishInsight,
    DiagnosticEdit,
    SessionStateResponse,
    VerificationOutcome,
)
from services.grammar_service import extract_edits

_WORD_RE = re.compile(r"[a-zA-Z]+")


def apply_edits_to_text(original_essay: str, edits: list[dict[str, Any]]) -> str:
    """Reconstruct reference essay by applying non-overlapping edits right-to-left."""
    if not edits:
        return original_essay

    updated = original_essay
    ordered = sorted(
        edits,
        key=lambda e: (int(e["start_char"]), int(e["end_char"])),
        reverse=True,
    )
    for edit in ordered:
        start = int(edit["start_char"])
        end = int(edit["end_char"])
        replacement = edit.get("suggestion") or ""
        updated = updated[:start] + replacement + updated[end:]

    updated = re.sub(r"[ ]{2,}", " ", updated)
    updated = re.sub(r"\s+([,.!?;:])", r"\1", updated)
    return updated.strip()


def _splice_phrase_revision(
    original_essay: str,
    target_edit: dict[str, Any],
    revision: str,
) -> str:
    """Splice a phrase-level student revision into the target span."""
    start = int(target_edit["start_char"])
    end = int(target_edit["end_char"])
    updated = original_essay[:start] + revision + original_essay[end:]
    updated = re.sub(r"[ ]{2,}", " ", updated)
    updated = re.sub(r"\s+([,.!?;:])", r"\1", updated)
    return updated.strip()


def _looks_like_full_rewrite(original_essay: str, revision: str) -> bool:
    """Distinguish a full sentence/essay rewrite from a targeted phrase edit."""
    stripped = revision.strip()
    if not stripped:
        return False
    orig_words = set(_WORD_RE.findall(original_essay.lower()))
    rev_words = set(_WORD_RE.findall(stripped.lower()))
    if len(stripped) >= max(12, len(original_essay) // 2):
        return True
    if orig_words and len(rev_words) >= 4:
        overlap = len(orig_words & rev_words) / len(orig_words)
        if overlap >= 0.5:
            return True
    return False


def verify_student_revision(
    original_essay: str,
    all_edits: list[dict[str, Any]],
    target_edit_id: str,
    student_revision: str,
) -> VerificationOutcome:
    """Verify whether the student's manual revision resolves the target ERRANT error."""
    target_edit = next(
        (e for e in all_edits if e.get("edit_id") == target_edit_id),
        None,
    )
    if target_edit is None:
        raise KeyError(f"Unknown target_edit_id: '{target_edit_id}'")

    expected_sugg = (target_edit.get("suggestion") or "").strip()
    cleaned_revision = student_revision.strip()
    errant_code = str(target_edit["errant_code"])

    expected_full = apply_edits_to_text(original_essay, all_edits)
    baseline_remaining = extract_edits(original_essay, expected_full)

    # Fast exact normalized match (covers deletions "" -> "" and exact phrase fixes).
    if cleaned_revision.lower() == expected_sugg.lower():
        remaining_codes = [
            str(e["errant_code"])
            for e in all_edits
            if e.get("edit_id") != target_edit_id
        ]
        return VerificationOutcome(
            target_edit_id=target_edit_id,
            passed=True,
            remaining_error_codes=remaining_codes,
            message=f"太棒了！你已成功修正 {errant_code}（{target_edit_id}），已解鎖該處解析與參考寫法。",
        )

    if _looks_like_full_rewrite(original_essay, cleaned_revision):
        candidate_essay = cleaned_revision
    else:
        candidate_essay = _splice_phrase_revision(
            original_essay, target_edit, cleaned_revision
        )

    if candidate_essay.strip() == original_essay.strip():
        return VerificationOutcome(
            target_edit_id=target_edit_id,
            passed=False,
            remaining_error_codes=[e.errant_code for e in baseline_remaining],
            message="送出的內容與原本寫法相同，請依照線索嘗試修改後再送出驗證。",
        )

    remaining_edits = extract_edits(candidate_essay, expected_full)
    target_orig = str(target_edit.get("original_text", "")).strip().lower()

    target_still_present = any(
        e.errant_code == errant_code
        and (
            (target_orig and e.original_text.strip().lower() == target_orig)
            or (not target_orig and e.suggestion.strip().lower() == expected_sugg.lower())
        )
        for e in remaining_edits
    )

    baseline_count = max(len(baseline_remaining), 1)
    passed = (not target_still_present) and (len(remaining_edits) < baseline_count)

    if passed:
        message = (
            f"太棒了！你已成功修正 {errant_code}（{target_edit_id}），"
            "已解鎖該處解析與參考寫法。"
        )
    else:
        message = (
            f"這處改寫尚未完全消除 {errant_code} 問題（目前仍偵測到 "
            f"{len(remaining_edits)} 處待調整），請參考提示再試一次。"
        )

    return VerificationOutcome(
        target_edit_id=target_edit_id,
        passed=passed,
        remaining_error_codes=[e.errant_code for e in remaining_edits],
        message=message,
    )


def build_socratic_feedback(
    *,
    action: str,
    edits: list[dict[str, Any]],
    cefr_profile: dict[str, Any],
    insights: list[dict[str, Any]],
    target_edit_id: str | None = None,
    last_verification: dict[str, Any] | None = None,
) -> str:
    """Compose Socratic scaffolding feedback without leaking unresolved answers."""
    total = len(edits)
    resolved_count = sum(1 for e in edits if e.get("resolved"))
    b2_plus_pct = float(cefr_profile.get("b2_plus_ratio", 0.0) or 0.0) * 100.0

    if total == 0:
        return (
            f"這段草稿目前未偵測到明顯的共識文法錯誤（B2+ 詞彙比例約 {b2_plus_pct:.1f}%）。"
            "你可以進一步檢查論點深度與學術語氣是否自然。"
        )

    if action == "request_hint" and target_edit_id:
        insight = next(
            (i for i in insights if i.get("edit_id") == target_edit_id), None
        )
        target = next((e for e in edits if e.get("edit_id") == target_edit_id), None)
        if insight and insight.get("scaffolding_hint"):
            return (
                f"【Layer 2 思維線索｜{target_edit_id}（{insight.get('errant_code')}）】"
                f"{insight['scaffolding_hint']} 請依線索親手改寫此處並送出驗證。"
            )
        code = target.get("errant_code", "") if target else ""
        return f"【Layer 2 線索｜{target_edit_id}（{code}）】請檢查主詞單複數、時態或連接詞結構後再嘗試修改。"

    if action == "verify_revision" and last_verification:
        msg = str(last_verification.get("message", ""))
        if resolved_count == total:
            return f"{msg} 全部 {total} 處重點問題皆已完成自主修正，完整參考改寫已解鎖！"
        remaining = total - resolved_count
        return f"{msg} 目前進度：{resolved_count}/{total}，還有 {remaining} 處等你完成。"

    codes_summary = "、".join(dict.fromkeys(str(e["errant_code"]) for e in edits))
    return (
        f"已完成診斷，共標記出 {total} 處可優先調整的區間（錯誤類別：{codes_summary}；"
        f"B2+ 詞彙比例 {b2_plus_pct:.1f}%）。為避免直接代寫影響學習留存，完整修正已預設隱藏；"
        "請先點擊任意高亮區間查看 Layer 2 線索，或直接嘗試親手修正！"
    )


def apply_delegation_fence(state: dict[str, Any], thread_id: str) -> SessionStateResponse:
    """Enforce 3-layer Delegation Fence masking on outbound session responses."""
    raw_edits = state.get("diagnostic_edits", [])
    resolved_by_id = {
        str(e.get("edit_id", "")): bool(e.get("resolved", False))
        for e in raw_edits
    }

    fenced_edits: list[DiagnosticEdit] = []
    any_layer_2 = False
    resolved_count = 0

    for item in raw_edits:
        resolved = bool(item.get("resolved", False))
        tier = 3 if resolved else int(item.get("hint_tier", 1))
        if tier >= 2:
            any_layer_2 = True
        if resolved:
            resolved_count += 1

        fenced_data = dict(item)
        fenced_data["hint_tier"] = 3 if resolved else (2 if tier == 2 else 1)
        fenced_data["resolved"] = resolved

        if resolved:
            # Layer 3 unlocked: reveal answer and cross-lingual details.
            pass
        elif tier == 2:
            # Layer 2: reveal clue & explanation, keep answer hidden.
            fenced_data["suggestion"] = None
        else:
            # Layer 1: highlight + ERRANT code only.
            fenced_data["suggestion"] = None
            fenced_data["scaffolding_hint"] = None
            fenced_data["chinglish_explanation"] = None

        fenced_edits.append(DiagnosticEdit.model_validate(fenced_data))

    fenced_insights: list[ChinglishInsight] = []
    for raw_insight in state.get("chinglish_insights", []):
        insight_data = dict(raw_insight)
        edit_id = str(insight_data.get("edit_id", ""))
        if not resolved_by_id.get(edit_id, False):
            insight_data["native_example"] = ""
        fenced_insights.append(ChinglishInsight.model_validate(insight_data))

    total_edits = len(fenced_edits)
    all_resolved = total_edits == 0 or resolved_count == total_edits

    if all_resolved:
        stage = "layer_3_complete"
        unlocked_reference = state.get("reference_essay") or state.get("original_essay")
    elif any_layer_2 or resolved_count > 0:
        stage = "layer_2"
        unlocked_reference = None
    else:
        stage = "layer_1"
        unlocked_reference = None

    last_verif_raw = state.get("last_verification")
    last_verif = (
        VerificationOutcome.model_validate(last_verif_raw)
        if last_verif_raw
        else None
    )

    return SessionStateResponse(
        thread_id=thread_id,
        original_essay=state.get("original_essay", ""),
        scaffolding_stage=stage,
        feedback_message=state.get("ielts_feedback", ""),
        errors_found=state.get("grammar_errors", []),
        diagnostic_edits=fenced_edits,
        cefr_profile=state.get("cefr_profile") or None,
        chinglish_insights=fenced_insights,
        agent_trace=state.get("agent_trace", []),
        resolved_count=resolved_count,
        total_edits=total_edits,
        reference_essay=unlocked_reference,
        last_verification=last_verif,
    )
