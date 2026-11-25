"""Rule-assisted ERRANT + spaCy grammar diagnostics service (Phase 2)."""

from functools import lru_cache
import logging
import re

import errant
import spacy

from models.schemas import DiagnosticEdit

logger = logging.getLogger(__name__)

_SVA_VERB_MAP: dict[str, str] = {
    "go": "goes",
    "have": "has",
    "do": "does",
    "like": "likes",
    "think": "thinks",
    "make": "makes",
    "want": "wants",
    "need": "needs",
    "play": "plays",
    "work": "works",
    "study": "studies",
}

_PLURAL_NOUN_MAP: dict[str, str] = {
    "student": "students",
    "book": "books",
    "problem": "problems",
    "reason": "reasons",
    "person": "people",
}


@lru_cache(maxsize=1)
def get_annotator():
    """Load and cache the spaCy English pipeline and ERRANT annotator."""
    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError as exc:
        raise RuntimeError(
            "spaCy model 'en_core_web_sm' is not installed. "
            "Run: python -m spacy download en_core_web_sm"
        ) from exc
    return errant.load("en", nlp=nlp)


def _match_case(replacement: str, original: str) -> str:
    """Preserve basic capitalization when replacing a single word."""
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement.capitalize()
    return replacement


def _apply_dummy_corrections(text: str) -> str:
    """Apply minimal regex-based dummy corrections prior to LLM integration."""
    corrected = text

    # Remove redundant coordinating conjunctions in Chinese-style correlative clauses.
    corrected = re.sub(
        r"\b(Although|Though)\b([^.!?]*?),\s*but\b\s*",
        r"\1\2, ",
        corrected,
        flags=re.IGNORECASE,
    )
    corrected = re.sub(
        r"\b(Because)\b([^.!?]*?),\s*so\b\s*",
        r"\1\2, ",
        corrected,
        flags=re.IGNORECASE,
    )

    # Fix simple third-person singular subject-verb agreement errors.
    sva_pattern = re.compile(
        rf"\b(he|she|it)\s+({'|'.join(_SVA_VERB_MAP)})\b",
        flags=re.IGNORECASE,
    )
    corrected = sva_pattern.sub(
        lambda m: f"{m.group(1)} {_match_case(_SVA_VERB_MAP[m.group(2).lower()], m.group(2))}",
        corrected,
    )

    # Fix simple plural subject + 'is' and existential 'There is many'.
    corrected = re.sub(
        r"\b(they|we)\s+(is)\b",
        lambda m: f"{m.group(1)} {_match_case('are', m.group(2))}",
        corrected,
        flags=re.IGNORECASE,
    )
    corrected = re.sub(
        r"\b(there)\s+(is)\s+(many)\b",
        lambda m: f"{m.group(1)} {_match_case('are', m.group(2))} {m.group(3)}",
        corrected,
        flags=re.IGNORECASE,
    )

    # Fix 'many' followed by common singular countable nouns.
    noun_pattern = re.compile(
        rf"\b(many)\s+({'|'.join(_PLURAL_NOUN_MAP)})\b",
        flags=re.IGNORECASE,
    )
    corrected = noun_pattern.sub(
        lambda m: f"{m.group(1)} {_match_case(_PLURAL_NOUN_MAP[m.group(2).lower()], m.group(2))}",
        corrected,
    )

    return corrected


def _resolve_char_span(
    orig_doc, original_text: str, o_start: int, o_end: int, o_toks
) -> tuple[int, int]:
    """Resolve character-level start/end offsets in original_text for an ERRANT edit."""
    if o_start < o_end:
        return o_toks.start_char, o_toks.end_char
    if o_start < len(orig_doc):
        idx = orig_doc[o_start].idx
        return idx, idx
    end_idx = len(original_text)
    return end_idx, end_idx


def extract_edits(original_text: str, corrected_text: str) -> list[DiagnosticEdit]:
    """Compare original and corrected text via ERRANT and return structured edits."""
    if not original_text or not original_text.strip():
        return []

    annotator = get_annotator()
    orig_doc = annotator.parse(original_text, tokenise=True)
    cor_doc = annotator.parse(corrected_text, tokenise=True)

    alignment = annotator.align(orig_doc, cor_doc)
    edits = annotator.merge(alignment)

    diagnostic_edits: list[DiagnosticEdit] = []
    for idx, edit in enumerate(edits, start=1):
        classified = annotator.classify(edit)
        target_edit = classified if classified is not None else edit
        start_char, end_char = _resolve_char_span(
            orig_doc,
            original_text,
            target_edit.o_start,
            target_edit.o_end,
            target_edit.o_toks,
        )
        diagnostic_edits.append(
            DiagnosticEdit(
                edit_id=f"edit_{idx}",
                start_char=start_char,
                end_char=end_char,
                token_start=target_edit.o_start,
                token_end=target_edit.o_end,
                original_text=original_text[start_char:end_char],
                suggestion=target_edit.c_str,
                errant_code=target_edit.type,
            )
        )

    return diagnostic_edits


def analyze_grammar_detailed(text: str) -> list[DiagnosticEdit]:
    """Run dummy corrections and extract structured ERRANT diagnostic edits."""
    if not text or not text.strip():
        return []

    corrected_text = _apply_dummy_corrections(text)
    diagnostic_edits = extract_edits(text, corrected_text)
    error_codes = [edit.errant_code for edit in diagnostic_edits]
    logger.info("ERRANT detected %d edit(s): %s", len(diagnostic_edits), error_codes)
    return diagnostic_edits


def analyze_grammar(text: str) -> list[str]:
    """Extract ERRANT grammar error codes by comparing text against dummy corrections."""
    return [edit.errant_code for edit in analyze_grammar_detailed(text)]
