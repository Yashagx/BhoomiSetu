"""Phase 6A.2 unit tests: single-researcher quality audit, dates, units, duplicates, intra-annotator."""

from __future__ import annotations

from core.contracts.annotation import (
    compute_intra_annotator_consistency,
    compute_release_checksum,
    validate_annotation_record,
)


def test_quality_audit_catches_invalid_date_missing_unit_and_duplicate():
    issues = validate_annotation_record(
        {
            "document_id": "DOC-T-001",
            "status": "FINALIZED",
            "source_sha256": "abc123",
            "classification_data": {},
            "measurements_data": [{"value": "2.40", "unit": ""}],
            "dates_data": [{"normalized_date": "2023-02-29"}],
            "fields_data": [
                {"field_name": "survey_number", "raw_value": "125/3"},
                {"field_name": "survey_number", "raw_value": "125/3"},
            ],
        }
    )
    codes = {i.code for i in issues}
    assert "MISSING_DOC_TYPE" in codes
    assert "MISSING_UNIT" in codes
    assert "INVALID_CALENDAR_DATE" in codes
    assert "DUPLICATE_FIELD" in codes


def test_intra_annotator_consistency_not_available_when_empty():
    empty = compute_intra_annotator_consistency([])
    assert empty.status == "NOT_AVAILABLE"
    assert empty.exact_agreement is None

    computed = compute_intra_annotator_consistency([({"raw_value": "125/3"}, {"raw_value": "125/3"}), ({"raw_value": "A"}, {"raw_value": "a"})])
    assert computed.status == "COMPUTED"
    assert computed.exact_agreement == 0.5
    assert computed.normalized_agreement == 1.0


def test_release_checksum_deterministic():
    s = {"version_tag": "GT-1.0.0", "records": [{"document_id": "DOC-1"}]}
    assert compute_release_checksum(s) == compute_release_checksum(s)
