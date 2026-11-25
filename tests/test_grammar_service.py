"""Unit tests for the deterministic ERRANT grammar diagnostics service."""

from services.grammar_service import (
    analyze_grammar,
    analyze_grammar_detailed,
    extract_edits,
)


def test_empty_and_whitespace_inputs_return_empty():
    for sample in ("", "   \n\t "):
        assert analyze_grammar(sample) == []
        assert analyze_grammar_detailed(sample) == []
        assert extract_edits(sample, sample) == []


def test_clean_sentence_returns_no_edits():
    text = "Although he goes to school, there are many students."
    assert analyze_grammar_detailed(text) == []
    assert analyze_grammar(text) == []


def test_chinglish_correlative_although_but():
    text = "Although he goes to school, but he is tired."
    edits = analyze_grammar_detailed(text)
    assert len(edits) == 1
    edit = edits[0]
    assert edit.errant_code == "U:CONJ"
    assert edit.original_text == "but"
    assert edit.suggestion == ""
    assert text[edit.start_char : edit.end_char] == edit.original_text


def test_chinglish_correlative_because_so():
    text = "Because it rained heavily, so we stayed at home."
    edits = analyze_grammar_detailed(text)
    assert len(edits) == 1
    edit = edits[0]
    # spaCy en_core_web_sm POS-tags "so" here as ADV, so ERRANT classifies it as U:ADV.
    assert edit.errant_code == "U:ADV"
    assert edit.original_text == "so"
    assert edit.suggestion == ""
    assert text[edit.start_char : edit.end_char] == edit.original_text


def test_multi_error_sentence_structured_spans_and_codes():
    text = "Although he go to school, but there is many student."
    edits = analyze_grammar_detailed(text)

    assert len(edits) == 4
    assert [e.edit_id for e in edits] == ["edit_1", "edit_2", "edit_3", "edit_4"]
    assert [(e.errant_code, e.original_text, e.suggestion) for e in edits] == [
        ("R:VERB:SVA", "go", "goes"),
        ("U:CONJ", "but", ""),
        ("R:VERB:SVA", "is", "are"),
        ("R:NOUN:NUM", "student", "students"),
    ]
    for edit in edits:
        assert text[edit.start_char : edit.end_char] == edit.original_text
        assert "." not in edit.original_text


def test_case_preservation_and_plural_rules():
    sva_text = "They IS ready."
    sva_edits = analyze_grammar_detailed(sva_text)
    assert len(sva_edits) == 1
    assert sva_edits[0].original_text == "IS"
    assert sva_edits[0].suggestion == "ARE"
    assert sva_text[sva_edits[0].start_char : sva_edits[0].end_char] == "IS"

    plural_text = "There is many person."
    plural_edits = analyze_grammar_detailed(plural_text)
    assert [(e.original_text, e.suggestion) for e in plural_edits] == [
        ("is", "are"),
        ("person", "people"),
    ]
    for edit in plural_edits:
        assert plural_text[edit.start_char : edit.end_char] == edit.original_text


def test_extract_edits_mid_sentence_insertion():
    original = "He is good student."
    corrected = "He is a good student."
    edits = extract_edits(original, corrected)

    assert len(edits) == 1
    edit = edits[0]
    assert edit.errant_code == "M:DET"
    assert edit.start_char == edit.end_char
    assert edit.original_text == ""
    assert edit.suggestion == "a"
    assert original[edit.start_char :].startswith("good")


def test_extract_edits_end_of_sentence_insertion():
    original = "He goes home"
    corrected = "He goes home."
    edits = extract_edits(original, corrected)

    assert len(edits) == 1
    edit = edits[0]
    assert edit.errant_code == "M:PUNCT"
    assert edit.start_char == edit.end_char == len(original)
    assert edit.original_text == ""
    assert edit.suggestion == "."


def test_analyze_grammar_backward_compatible_with_detailed():
    text = "Although he go to school, but there is many student."
    assert analyze_grammar(text) == [
        edit.errant_code for edit in analyze_grammar_detailed(text)
    ]
