"""Unit tests for Phase 1B dataset discovery, integrity, normalization, annotations & splits."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.contracts.annotations.models import FieldAnnotation
from core.contracts.dataset.models import CanonicalDatasetManifest, CaseRegistry
from core.contracts.evidence.models import EvidenceReference, NormalizedBoundingBox
from eval.datasets.splits import build_split_manifest
from pipelines.dataset.discovery import discover_dataset_files
from pipelines.dataset.integrity import validate_dataset
from pipelines.dataset.normalization import (
    normalize_date_string,
    normalize_indic_digits,
    normalize_land_area,
    normalize_survey_identifier,
    normalize_unicode_text,
    parse_indian_number,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_discovery_handles_wb_flat_and_nested_states():
    found = discover_dataset_files(REPO_ROOT, "BS/DATASET")
    assert len(found) == 25
    depths = {a.state_folder: a.depth for a in found}
    assert depths["WB"] == 2
    assert depths["TN"] == 3
    assert depths["MH"] == 3


def test_manifest_registry_and_integrity_clean():
    manifest = CanonicalDatasetManifest.model_validate(
        json.loads((REPO_ROOT / "datasets/manifests/dataset_manifest_v1.0.0.json").read_text(encoding="utf-8"))
    )
    registry = CaseRegistry.model_validate(
        json.loads((REPO_ROOT / "datasets/manifests/case_registry_v1.0.0.json").read_text(encoding="utf-8"))
    )
    splits = json.loads((REPO_ROOT / "datasets/splits/evaluation_splits_v1.0.0.json").read_text(encoding="utf-8"))
    assert manifest.total_documents == 25
    assert registry.total_cases == 5
    assert len(registry.states_represented) == 5

    report = validate_dataset(REPO_ROOT, manifest, registry, split_manifest=splits)
    assert report.status == "valid"
    assert report.verified_files == 25
    assert report.error_count == 0
    assert report.cross_split_duplicates == 0


def test_integrity_detects_missing_and_corrupted_on_temp_copy(tmp_path: Path):
    src = REPO_ROOT / "BS/DATASET/TN/1/Patta Chitta  Land Ownership Record.png"
    fake_root = tmp_path / "repo"
    target = fake_root / "BS/DATASET/TN/1/corrupt.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"not-a-valid-png")

    manifest_raw = json.loads((REPO_ROOT / "datasets/manifests/dataset_manifest_v1.0.0.json").read_text(encoding="utf-8"))
    one = manifest_raw["documents"][0]
    one["relative_path"] = "BS/DATASET/TN/1/corrupt.png"
    # wrong hash case
    manifest_raw["documents"] = [one]
    manifest_raw["total_documents"] = 1
    m = CanonicalDatasetManifest.model_validate(manifest_raw)
    r = validate_dataset(fake_root, m)
    assert r.hash_mismatches == 1
    assert r.status == "failed"

    # matching hash but corrupted PNG bytes
    import hashlib
    one["checksum_sha256"] = hashlib.sha256(b"not-a-valid-png").hexdigest()
    m2 = CanonicalDatasetManifest.model_validate(manifest_raw)
    r2 = validate_dataset(fake_root, m2)
    assert r2.corrupted_images == 1

    # missing file
    target.unlink()
    r3 = validate_dataset(fake_root, m2)
    assert r3.missing_files == 1
    assert src.is_file()  # original untouched!


def test_normalization_unicode_numbers_dates_surveys():
    assert normalize_unicode_text("  महाराष्ट्र   नोंद  ") == "महाराष्ट्र नोंद"
    assert normalize_indic_digits("१२३ ४५६") == "123 456"
    assert parse_indian_number("Rs. 1,80,00,000") == Decimal(18000000)
    assert parse_indian_number("₹ 120.50") == Decimal("120.50")
    assert normalize_survey_identifier(" 57 / 2AA - 1 ") == "57/2AA-1"

    d_ok = normalize_date_string("28.10.2026")
    assert d_ok.status == "normalized" and d_ok.normalized_iso == "2026-10-28"
    d_amb = normalize_date_string("12.06.2026")
    assert d_amb.status == "ambiguous" and d_amb.normalized_iso == "2026-06-12"
    d_bad = normalize_date_string("not-a-date")
    assert d_bad.status == "invalid"


def test_land_area_conversions_and_guards():
    ac = normalize_land_area("2.40", "Acres")
    assert ac.status == "converted"
    assert ac.normalized_value == "9712.4554"

    ha = normalize_land_area("0.8200", "Ha")
    assert ha.status == "converted" and ha.normalized_value == "8200.0000"

    assert normalize_land_area("5", "bigha").status == "ambiguous_regional_unit"
    assert normalize_land_area("5", "guntha").status == "ambiguous_regional_unit"
    assert normalize_land_area("5", "bigha", regional_overrides={"bigha": (Decimal("1337.8"), "WB-BIGHA", "Example")}).status == "converted"
    assert normalize_land_area("5", "foobar").status == "unknown_unit"
    assert normalize_land_area("5", None).status == "missing_unit"
    assert normalize_land_area("-1", "Acres").status == "invalid_value"


def test_annotation_and_evidence_guards():
    with pytest.raises(ValidationError):
        NormalizedBoundingBox(x=0.8, y=0.5, width=0.5, height=0.2)

    with pytest.raises(ValidationError):
        EvidenceReference(
            evidence_id="EV-BAD", case_id="CASE-TN-001", document_id="DOC-TN-001",
            source_image_checksum="a" * 64, bounding_box=None, coordinate_system="normalized_top_left_0_1",
        )

    with pytest.raises(ValidationError):
        FieldAnnotation(
            field_id="F-1", document_id="DOC-TN-001", field_name="owner",
            annotation_source="machine_proposed", verification_status="HUMAN_VERIFIED",
        )


def test_split_manifest_case_isolation_and_equivalence():
    registry = CaseRegistry.model_validate(
        json.loads((REPO_ROOT / "datasets/manifests/case_registry_v1.0.0.json").read_text(encoding="utf-8"))
    )
    splits = build_split_manifest(registry)
    assert splits["blind_evaluation_status"] == "NOT_BLIND_PREVIOUSLY_INSPECTED"
    assert splits["strategies"]["leave_one_state_out"]["equivalent_to"] == "leave_one_case_out"
    for fold in splits["strategies"]["leave_one_case_out"]["folds"]:
        assert not (set(fold["train_document_ids"]) & set(fold["eval_document_ids"]))
        assert len(fold["eval_document_ids"]) == 5
