"""Phase 3B.2 targeted regression tests for strict source-span verification, deterministic extraction, reconciliation, and token-aware chunking."""

from __future__ import annotations

from core.contracts.evidence_extraction import (
    build_token_aware_chunks,
    estimate_multilingual_tokens,
    extract_deterministic_candidates,
    reconcile_candidates,
    verify_and_resolve_candidate,
)
from core.contracts.llm_inference import (
    PROMPT_VERSION_POC,
    SCHEMA_VERSION_POC,
    compute_model_cache_key,
    extract_json_object,
)


def _make_words(tokens: list[str], page: int = 1, conf: float = 92.0) -> list[dict]:
    return [
        {
            "word_identifier": f"p{page}-w{i + 1}",
            "text": t,
            "confidence": conf,
            "block_number": 1,
            "paragraph_number": 1,
            "line_number": (i // 5) + 1,
        }
        for i, t in enumerate(tokens)
    ]


def test_wrong_citation_heading_rejected_and_corrected_unambiguously() -> None:
    tokens = ["SYNTHETIC", "RECORD", "Survey", "No.", "57/2AA", "Village", "Thanjavur"]
    pages_by_num = {1: {"page_number": 1, "raw_text": " ".join(tokens), "words": _make_words(tokens)}}

    res = verify_and_resolve_candidate(
        field_name="survey_number",
        raw_value="57/2AA",
        page_number=1,
        source_word_ids=["p1-w1"],  # WRONG: points to 'SYNTHETIC'
        pages_by_num=pages_by_num,
        extraction_method="LOCAL_LLM",
    )
    assert res["original_model_citation"] == ["p1-w1"]
    assert res["verified_word_ids"] == ["p1-w5"]  # Corrected to actual span!
    assert res["supporting_text"] == "57/2AA"
    assert res["resolution_method"] == "deterministic_resolved_unambiguous"
    assert res["evidence_status"] == "EXACT_MATCH"
    assert res["review_required"] is True  # Because original model citation was wrong
    assert "SYNTHETIC" in res["verification_notes"]


def test_wrong_page_and_missing_value_rejected() -> None:
    tokens = ["Survey", "No", "125/3"]
    pages_by_num = {1: {"page_number": 1, "raw_text": " ".join(tokens), "words": _make_words(tokens)}}

    r_page = verify_and_resolve_candidate(
        field_name="survey_number",
        raw_value="125/3",
        page_number=2,
        source_word_ids=["p2-w1"],
        pages_by_num=pages_by_num,
    )
    assert r_page["evidence_status"] == "UNSUPPORTED"
    assert r_page["verified_word_ids"] == []

    r_miss = verify_and_resolve_candidate(
        field_name="survey_number",
        raw_value="999/Z",
        page_number=1,
        source_word_ids=[],
        pages_by_num=pages_by_num,
    )
    assert r_miss["evidence_status"] == "UNSUPPORTED"


def test_multiword_span_and_ambiguous_occurrences_preserved() -> None:
    tokens = ["Extent", "1.25", "acres", "Plot", "10", "and", "other", "10"]
    pages_by_num = {1: {"page_number": 1, "raw_text": " ".join(tokens), "words": _make_words(tokens)}}

    mw = verify_and_resolve_candidate(
        field_name="land_extent",
        raw_value="1.25 acres",
        page_number=1,
        source_word_ids=[],
        pages_by_num=pages_by_num,
        extraction_method="DETERMINISTIC",
    )
    assert mw["evidence_status"] == "EXACT_MATCH"
    assert mw["verified_word_ids"] == ["p1-w2", "p1-w3"]
    assert mw["supporting_text"] == "1.25 acres"

    amb = verify_and_resolve_candidate(
        field_name="plot_number",
        raw_value="10",
        page_number=1,
        source_word_ids=[],
        pages_by_num=pages_by_num,
        extraction_method="LOCAL_LLM",
    )
    assert amb["evidence_status"] == "AMBIGUOUS_MATCH"
    assert amb["verified_word_ids"] == []
    assert len(amb["candidate_spans"]) == 2


def test_deterministic_extractor_multitoken_leading_zero_indic_and_decimal() -> None:
    text = (
        "Survey No. 0125 / 3 A Patta No. 456 Reg. No. 987/2023 "
        "Extent: 2.50 acres Issue Date: 25-03-2024 PIN: 600001 "
        "स.नं. 42/1B"
    )
    pages = [{"page_number": 1, "raw_text": text, "words": _make_words(text.split())}]
    cands, cov = extract_deterministic_candidates(
        pages,
        document_id="doc-1",
        document_version_id="ver-1",
        ocr_run_id="ocr-1",
        investigation_case_id="case-1",
    )
    assert cov["deterministic_coverage_ratio"] == 1.0
    by_type = {}
    for c in cands:
        by_type.setdefault(c["field_name"], []).append(c)

    assert any("0125" in c["normalized_value"] for c in by_type["survey_number"])
    assert any(c["normalized_value"] == "987/2023" for c in by_type["registration_number"])
    assert any(c["normalized_value"] == "456" for c in by_type["patta_number"])
    assert any(c["normalized_value"] == "2.5 acres" and c["unit"].lower() == "acres" for c in by_type["land_extent"])
    assert any(c["normalized_value"] == "2024-03-25" and c["semantic_role"] == "issue_date" for c in by_type["document_date"])
    assert any(c["raw_value"] == "600001" for c in by_type["pin_code"])
    assert all(c["extraction_method"] == "DETERMINISTIC" for c in cands)
    assert all(c["investigation_case_id"] == "case-1" for c in cands)


def test_person_authority_guard_and_reconciliation_preserves_conflicts() -> None:
    tokens = ["Issued", "by", "Tahsildar", "R.", "Shankar"]
    pages_by_num = {1: {"page_number": 1, "raw_text": " ".join(tokens), "words": _make_words(tokens)}}
    auth = verify_and_resolve_candidate(
        field_name="person_name",
        raw_value="R. Shankar",
        page_number=1,
        source_word_ids=["p1-w4", "p1-w5"],
        pages_by_num=pages_by_num,
    )
    assert auth["evidence_status"] == "REQUIRES_REVIEW"
    assert "authority" in auth["verification_notes"].lower()

    c_det = {
        "field_name": "survey_number",
        "raw_value": "57/2AA",
        "normalized_value": "57/2AA",
        "page_number": 1,
        "verified_word_ids": ["p1-w3"],
        "extraction_method": "DETERMINISTIC",
        "extraction_methods": ["DETERMINISTIC"],
        "evidence_status": "EXACT_MATCH",
    }
    c_llm = {**c_det, "extraction_method": "LOCAL_LLM", "extraction_methods": ["LOCAL_LLM"]}
    c_conflict = {
        **c_det,
        "raw_value": "57/2AB",
        "normalized_value": "57/2AB",
        "verified_word_ids": ["p1-w9"],
    }
    deduped, recon = reconcile_candidates([c_det, c_llm, c_conflict])
    assert recon["original_candidate_count"] == 3
    assert recon["deduplicated_candidate_count"] == 2
    assert recon["duplicate_count"] == 1
    assert recon["conflicting_candidate_count"] == 1
    merged_57 = next(c for c in deduped if c["raw_value"] == "57/2AA")
    assert merged_57["extraction_method"] == "HYBRID"


def test_multilingual_token_aware_chunking_and_coverage() -> None:
    indic_text = "தமிழ் பட்டா எண் 123 சர்வே எண் 45/2 நிலம் 2.5 ஏக்கர்\n" * 12
    assert estimate_multilingual_tokens(indic_text) > estimate_multilingual_tokens("a" * len(indic_text))
    pages = [{"page_number": 1, "raw_text": indic_text, "words": _make_words(indic_text.split())}]
    chunks, cov, warns = build_token_aware_chunks(
        pages,
        context_limit_tokens=1024,
        system_reserve_tokens=160,
        output_reserve_tokens=280,
        overlap_lines=1,
        max_chunks=2,
    )
    assert len(chunks) >= 1
    assert cov["total_words"] > 0
    assert cov["unique_model_words"] <= cov["total_words"]
    if cov["model_coverage_ratio"] < 1.0:
        assert len(warns) >= 1


def test_invalid_truncated_json_and_cache_version_bump() -> None:
    try:
        extract_json_object('{"fields":[{"type":"survey_number","value":"125')
        raise AssertionError("Expected JSON error")
    except ValueError:
        pass

    assert "v2" in PROMPT_VERSION_POC
    assert "v2" in SCHEMA_VERSION_POC
    k_old = compute_model_cache_key(
        document_version_id="v1",
        source_checksum="abc",
        ocr_run_id="r1",
        text_source="raw_ocr",
        prompt_version="doc_understanding_poc_v1.0",
        schema_version="doc_understanding_schema_v1.0",
        provider="llamacpp",
        model_identifier="qwen3-0.6b",
        temperature=0.0,
        max_output_tokens=280,
    )
    k_new = compute_model_cache_key(
        document_version_id="v1",
        source_checksum="abc",
        ocr_run_id="r1",
        text_source="raw_ocr",
        prompt_version=PROMPT_VERSION_POC,
        schema_version=SCHEMA_VERSION_POC,
        provider="llamacpp",
        model_identifier="qwen3-0.6b",
        temperature=0.0,
        max_output_tokens=280,
    )
    assert k_old != k_new
