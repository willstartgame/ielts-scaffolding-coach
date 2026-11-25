"""Rule-assisted ERRANT + spaCy grammar diagnostics service (Phase 2)."""

from functools import lru_cache
import logging
import re

import errant
import spacy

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


def analyze_grammar(text: str) -> list[str]:
    """Extract ERRANT grammar error codes by comparing text against dummy corrections."""
    if not text or not text.strip():
        return []

    corrected_text = _apply_dummy_corrections(text)
    annotator = get_annotator()

    orig_doc = annotator.parse(text)
    cor_doc = annotator.parse(corrected_text)

    alignment = annotator.align(orig_doc, cor_doc)
    edits = annotator.merge(alignment)

    error_codes: list[str] = []
    for edit in edits:
        classified = annotator.classify(edit)
        target_edit = classified if classified is not None else edit
        error_codes.append(target_edit.type)

    logger.info("ERRANT detected %d edit(s): %s", len(error_codes), error_codes)
    return error_codes
