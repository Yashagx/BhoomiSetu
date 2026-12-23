"""Build Phase 1B versioned dataset manifests, case registry, annotations, splits, thumbnails & reports.

Preserves BS/DATASET/ originals and datasets/manifests/dataset_manifest.json (v0.1.0) untouched.
Never fabricates HUMAN_VERIFIED labels, reviewer names, bounding boxes, or unverified dates.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.contracts.annotations.models import (
    DISCREPANCY_TAXONOMY,
    CaseGroundTruth,
    DiscrepancyAnnotation,
    DocumentAnnotation,
    EntityAnnotation,
    FieldAnnotation,
)
from core.contracts.dataset.models import (
    CanonicalDatasetManifest,
    CanonicalDocumentRecord,
    CaseRecord,
    CaseRegistry,
)
from core.contracts.evidence.models import EvidenceReference
from eval.datasets.splits import build_split_manifest
from eval.metrics.schemas import EvaluationReportPlaceholder
from pipelines.dataset.discovery import discover_dataset_files
from pipelines.dataset.integrity import save_json_atomic, validate_dataset
from pipelines.dataset.thumbnails import ensure_thumbnail

LANG_TO_SCRIPT: dict[str, str] = {
    "en": "Latin",
    "ta": "Tamil",
    "kn": "Kannada",
    "mr": "Devanagari",
    "te": "Telugu",
    "bn": "Bengali",
}

STATE_LOCATIONS: dict[str, dict[str, str]] = {
    "Tamil Nadu": {"district": "Chengalpattu", "taluk_or_tehsil": "Tambaram", "village": "Perungalathur"},
    "Karnataka": {"district": "Bengaluru Rural", "taluk_or_tehsil": "Devanahalli", "village": "Avathi"},
    "Maharashtra": {"district": "Pune", "taluk_or_tehsil": "Haveli", "village": "Aundh"},
    "Telangana": {"district": "Sangareddy", "taluk_or_tehsil": "Manoor", "village": "Yelgoi"},
    "West Bengal": {"district": "Nadia", "taluk_or_tehsil": "Krishnanagar-I", "village": "Bahadurpur"},
}


def build_all() -> None:
    v0_path = REPO_ROOT / "datasets" / "manifests" / "dataset_manifest.json"
    v0 = json.loads(v0_path.read_text(encoding="utf-8"))

    # Confirm dynamic discovery sees all 25 files regardless of folder depth (TN/1 vs WB)
    discovered = discover_dataset_files(REPO_ROOT, "BS/DATASET")
    if len(discovered) != 25:
        raise RuntimeError(f"Expected 25 approved dataset PNGs, discovered {len(discovered)}.")

    canonical_docs: list[CanonicalDocumentRecord] = []
    case_doc_map: dict[str, list[str]] = {}
    case_state_map: dict[str, str] = {}

    for d in v0["documents"]:
        langs = d.get("language") or ["en"]
        primary = langs[0]
        secondary = langs[1:]
        scripts = list(dict.fromkeys(LANG_TO_SCRIPT.get(lg, "Unknown") for lg in langs))
        loc = STATE_LOCATIONS.get(d["state"], {})
        dims = d.get("image_dimensions") or {}
        rec = CanonicalDocumentRecord(
            document_id=d["document_id"],
            dataset_version="1.0.0",
            case_id=d["case_id"],
            original_filename=d["original_filename"],
            relative_path=d["relative_path"],
            state=d["state"],
            district=loc.get("district"),
            taluk_or_tehsil=loc.get("taluk_or_tehsil"),
            village=loc.get("village"),
            jurisdiction=d.get("jurisdiction"),
            document_type=d["document_type"],
            document_subtype=d.get("document_title"),
            document_title=d.get("document_title"),
            issuing_authority=None,
            issue_date=None,
            primary_language=primary,
            secondary_languages=secondary,
            script=scripts,
            file_format=d.get("file_format", "png"),
            mime_type="image/png" if d.get("file_format", "png").lower() == "png" else "application/octet-stream",
            file_size_bytes=d["file_size"],
            image_width=dims.get("width"),
            image_height=dims.get("height"),
            page_count=1,
            checksum_sha256=d["checksum_sha256"],
            source_category="synthetic_approved_specimen",
            synthetic_status=True,
            approval_status=d.get("approval_status", "guide_approved_synthetic"),
            annotation_status="REQUIRES_REVIEW",
            ground_truth_status="UNANNOTATED",
            processing_status="unprocessed_original",
            notes=d.get("notes"),
        )
        canonical_docs.append(rec)
        case_doc_map.setdefault(rec.case_id, []).append(rec.document_id)
        case_state_map[rec.case_id] = rec.state

        # Generate cached thumbnail (never touches BS/DATASET)
        src = REPO_ROOT / rec.relative_path
        ensure_thumbnail(src, REPO_ROOT / "datasets" / "thumbnails", rec.document_id, rec.checksum_sha256)

    manifest = CanonicalDatasetManifest(
        manifest_version="1.0.0",
        dataset_version="1.0.0",
        previous_manifest_version=v0.get("manifest_version", "0.1.0"),
        previous_manifest_path="datasets/manifests/dataset_manifest.json",
        dataset_name=v0["dataset_name"],
        originals_preserved_in_place=True,
        total_documents=len(canonical_docs),
        total_cases=len(case_doc_map),
        states=v0["states"],
        change_summary="Backward-compatible v1.0.0 canonical schema upgrade preserving v0.1.0 manifest untouched.",
        documents=canonical_docs,
    )
    save_json_atomic(
        REPO_ROOT / "datasets" / "manifests" / "dataset_manifest_v1.0.0.json",
        manifest.model_dump(mode="json"),
    )

    cases: list[CaseRecord] = []
    for cid, doc_ids in case_doc_map.items():
        st = case_state_map[cid]
        loc = STATE_LOCATIONS.get(st, {})
        cases.append(
            CaseRecord(
                case_id=cid,
                legacy_case_id=cid,
                case_title=f"{st} Fictional Highway Land Record Set ({loc.get('village', 'Locality')})",
                state=st,
                district=loc.get("district"),
                locality=loc.get("village"),
                domain="land_acquisition",
                synthetic_status=True,
                document_ids=doc_ids,
                document_count=len(doc_ids),
                dataset_version="1.0.0",
                annotation_status="REQUIRES_REVIEW",
                validation_status="pending",
                review_status="pending_human_review",
            )
        )
    registry = CaseRegistry(
        registry_version="1.0.0",
        dataset_version="1.0.0",
        total_cases=len(cases),
        states_represented=sorted({c.state for c in cases}),
        cases=cases,
    )
    save_json_atomic(
        REPO_ROOT / "datasets" / "manifests" / "case_registry_v1.0.0.json",
        registry.model_dump(mode="json"),
    )

    # Export machine-readable JSON Schemas
    schema_dir = REPO_ROOT / "datasets" / "schemas"
    save_json_atomic(schema_dir / "canonical_manifest.schema.json", CanonicalDatasetManifest.model_json_schema())
    save_json_atomic(schema_dir / "case_registry.schema.json", CaseRegistry.model_json_schema())
    save_json_atomic(schema_dir / "document_annotation.schema.json", DocumentAnnotation.model_json_schema())
    save_json_atomic(schema_dir / "discrepancy_annotation.schema.json", DiscrepancyAnnotation.model_json_schema())
    save_json_atomic(schema_dir / "evidence_reference.schema.json", EvidenceReference.model_json_schema())

    # Build 25 preliminary annotation scaffolds (ALL REQUIRES_REVIEW — zero HUMAN_VERIFIED fabricated)
    doc_annotations: list[DocumentAnnotation] = []
    for doc in canonical_docs:
        ev_id = f"EV-{doc.document_id}-META-01"
        field_id = f"FLD-{doc.document_id}-SUMMARY"
        ev = EvidenceReference(
            evidence_id=ev_id,
            dataset_version="1.0.0",
            case_id=doc.case_id,
            document_id=doc.document_id,
            page_number=1,
            field_id=field_id,
            raw_text=doc.notes,
            source_image_checksum=doc.checksum_sha256,
            bounding_box=None,
            coordinate_system="unavailable",
            extraction_method="manifest_v0_1_0_seed_unverified",
            confidence=None,
            verification_status="REQUIRES_REVIEW",
        )
        summary_field = FieldAnnotation(
            field_id=field_id,
            document_id=doc.document_id,
            field_name="manifest_observed_summary",
            raw_value=doc.notes,
            normalized_value=None,
            data_type="string",
            original_language=doc.primary_language,
            page_number=1,
            bounding_box=None,
            evidence_text=doc.notes,
            annotation_source="manifest_note",
            annotation_method="seed_from_phase0a_manifest_unverified",
            annotation_confidence=None,
            verification_status="REQUIRES_REVIEW",
            reviewer=None,
            reviewed_at=None,
            notes="Seeded from Phase 0A discovery notes; requires direct human verification against original PNG.",
        )
        uncertain = ["issuing_authority", "issue_date"]
        if doc.primary_language in ("mr", "bn") and not doc.secondary_languages:
            uncertain.append("indic_only_body_transcription")
        if doc.document_id == "DOC-TG-004":
            uncertain.append("archival_handwritten_row_legibility")

        ann = DocumentAnnotation(
            annotation_version="1.0.0",
            dataset_version="1.0.0",
            document_id=doc.document_id,
            case_id=doc.case_id,
            document_classification=doc.document_type,
            document_language=[doc.primary_language, *doc.secondary_languages],
            issuing_authority=None,
            document_date=None,
            overall_status="REQUIRES_REVIEW",
            missing_fields=["issuing_authority", "issue_date", "bounding_boxes"],
            uncertain_fields=uncertain,
            fields=[summary_field],
            evidence_references=[ev],
            notes="Preliminary research scaffold only; zero fields HUMAN_VERIFIED.",
        )
        doc_annotations.append(ann)
        save_json_atomic(
            REPO_ROOT / "datasets" / "annotations" / "documents" / f"{doc.document_id}.json",
            ann.model_dump(mode="json"),
        )

    # Candidate discrepancies (derived from observed manifest notes — ALL REQUIRES_REVIEW!)
    doc_by_id = {d.document_id: d for d in canonical_docs}

    def ev_for(did: str, suffix: str) -> EvidenceReference:
        d = doc_by_id[did]
        return EvidenceReference(
            evidence_id=f"EV-{did}-{suffix}",
            dataset_version="1.0.0",
            case_id=d.case_id,
            document_id=did,
            page_number=1,
            field_id=None,
            raw_text=d.notes,
            source_image_checksum=d.checksum_sha256,
            bounding_box=None,
            coordinate_system="unavailable",
            extraction_method="phase0a_manifest_note_seed",
            confidence=None,
            verification_status="REQUIRES_REVIEW",
        )

    candidates = [
        DiscrepancyAnnotation(
            discrepancy_id="DISC-TN-001", case_id="CASE-TN-001", discrepancy_type="D04",
            taxonomy_label=DISCREPANCY_TAXONOMY["D04"], nature="direct_contradiction",
            involved_document_ids=["DOC-TN-001", "DOC-TN-002", "DOC-TN-003"],
            observed_values={"DOC-TN-001_002": "2.40 Acres", "DOC-TN-003": "2.25 Acres", "diff": "0.15 Acres"},
            expected_relationship="Patta/Sale Deed extent matches FMB survey extent.",
            evidence_references=[ev_for("DOC-TN-001", "DISC1"), ev_for("DOC-TN-003", "DISC1")],
            explanation="Manifest notes report 2.40 Acres vs 2.25 Acres measured extent in FMB.",
            severity_annotation="high", verification_status="REQUIRES_REVIEW",
            recommended_review_action="Human surveyor re-verification of FMB subdivision measurements.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-TN-002", case_id="CASE-TN-001", discrepancy_type="D12",
            taxonomy_label=DISCREPANCY_TAXONOMY["D12"], nature="potential_inconsistency",
            involved_document_ids=["DOC-TN-001", "DOC-TN-002", "DOC-TN-004"],
            observed_values={"recorded_owner": "R. Srinivasan", "purchaser": "Arjun Raman", "status": "PENDING"},
            expected_relationship="Mutation updates revenue record after sale deed execution.",
            evidence_references=[ev_for("DOC-TN-001", "DISC2"), ev_for("DOC-TN-004", "DISC2")],
            explanation="Mutation application MUT-TN-2026-00918 remains pending; delay alone does not imply wrongdoing.",
            severity_annotation="medium", verification_status="REQUIRES_REVIEW",
            ambiguity_notes="Pending mutation can be legitimate during ongoing dispute resolution.",
            recommended_review_action="Review mutation office docket status alongside dispute notice TN-LIT-2026-00128.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-KA-001", case_id="CASE-KA-001", discrepancy_type="D04",
            taxonomy_label=DISCREPANCY_TAXONOMY["D04"], nature="direct_contradiction",
            involved_document_ids=["DOC-KA-001", "DOC-KA-002", "DOC-KA-004", "DOC-KA-005"],
            observed_values={"DOC-KA-001": "223.00 sq.m.", "DOC-KA-002_004_005": "215.00 sq.m.", "diff": "8.00 sq.m."},
            expected_relationship="Converted RTC extent agrees with survey sketch and Form 9/11A.",
            evidence_references=[ev_for("DOC-KA-001", "DISC1"), ev_for("DOC-KA-002", "DISC1")],
            explanation="Manifest notes report 223.00 sq.m. vs 215.00 sq.m. (and differing dimension pairs).",
            severity_annotation="medium", verification_status="REQUIRES_REVIEW",
            recommended_review_action="Verify physical site sketch vs referenced Sale Deed (not included in KA set).",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-KA-002", case_id="CASE-KA-001", discrepancy_type="D08",
            taxonomy_label=DISCREPANCY_TAXONOMY["D08"], nature="missing_evidence",
            involved_document_ids=["DOC-KA-001"],
            observed_values={"referenced_sale_deed": "Referenced in RTC", "present_in_case": False},
            expected_relationship="Supporting sale deed present in dossier for transfer verification.",
            evidence_references=[ev_for("DOC-KA-001", "DISC2")],
            explanation="No standalone Sale Deed PNG exists inside the 5-document Karnataka set.",
            severity_annotation="medium", verification_status="REQUIRES_REVIEW",
            recommended_review_action="Request certified copy of referenced sale deed from registering authority.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-MH-001", case_id="CASE-MH-001", discrepancy_type="D04",
            taxonomy_label=DISCREPANCY_TAXONOMY["D04"], nature="direct_contradiction",
            involved_document_ids=["DOC-MH-003", "DOC-MH-005"],
            observed_values={"DOC-MH-003": "1,020.00 sq.m.", "DOC-MH-005": "1,120.00 sq.m.", "diff": "100.00 sq.m."},
            expected_relationship="Property Card area matches registered Sale Deed area.",
            evidence_references=[ev_for("DOC-MH-003", "DISC1"), ev_for("DOC-MH-005", "DISC1")],
            explanation="Manifest notes record 100.00 sq.m. difference between Property Card and Sale Deed.",
            severity_annotation="high", verification_status="REQUIRES_REVIEW",
            recommended_review_action="Compare municipal survey extract with Sale Deed schedule.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-MH-002", case_id="CASE-MH-001", discrepancy_type="D11",
            taxonomy_label=DISCREPANCY_TAXONOMY["D11"], nature="potential_inconsistency",
            involved_document_ids=["DOC-MH-003"],
            observed_values={"observed_refs": "TN-SD-2026-00481 / TN-MUT-2026-00918", "state": "Maharashtra"},
            expected_relationship="Maharashtra record should cite MH-prefixed identifiers.",
            evidence_references=[ev_for("DOC-MH-003", "DISC2")],
            explanation="Synthetic generation quirk / cross-state reference anomaly observed in Property Card; do NOT label as fraud.",
            severity_annotation="medium", verification_status="REQUIRES_REVIEW",
            ambiguity_notes="Observed synthetic specimen artifact preserved for robustness evaluation.",
            recommended_review_action="Inspect original certified register to rule out clerical error or template leakage.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-TG-001", case_id="CASE-TG-001", discrepancy_type="D04",
            taxonomy_label=DISCREPANCY_TAXONOMY["D04"], nature="direct_contradiction",
            involved_document_ids=["DOC-TG-001", "DOC-TG-002", "DOC-TG-003", "DOC-TG-004"],
            observed_values={"component_sum": "1.3400 + 1.1600 = 2.5000 Ac", "passbook_sethwar_total": "3.1000 Ac", "diff": "0.6000 Ac"},
            expected_relationship="Sum of listed survey extents equals stated total holding.",
            evidence_references=[ev_for("DOC-TG-001", "DISC1"), ev_for("DOC-TG-002", "DISC1"), ev_for("DOC-TG-004", "DISC1")],
            explanation="Internal sum mismatch across ROR/Pahani (2.5000 Ac) vs Passbook/Sethwar (3.1000 Ac); Sethwar notes faint row 124 (0.20).",
            severity_annotation="high", verification_status="REQUIRES_REVIEW",
            recommended_review_action="Reconcile original Sethwar register row 124 and survey parcel totals.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-WB-001", case_id="CASE-WB-001", discrepancy_type="D04",
            taxonomy_label=DISCREPANCY_TAXONOMY["D04"], nature="direct_contradiction",
            involved_document_ids=["DOC-WB-001", "DOC-WB-002", "DOC-WB-003", "DOC-WB-004"],
            observed_values={"DOC-WB-001_002_004": "0.120 Acre", "DOC-WB-003": "0.150 Acre", "diff": "0.030 Acre"},
            expected_relationship="Khatian, Certified Copy, Khajna receipt, and Sale Deed extents agree.",
            evidence_references=[ev_for("DOC-WB-001", "DISC1"), ev_for("DOC-WB-003", "DISC1")],
            explanation="Manifest notes report 0.120 Acre in revenue records vs 0.150 Acre in Sale Deed.",
            severity_annotation="high", verification_status="REQUIRES_REVIEW",
            recommended_review_action="Verify Bengali Sale Deed schedule against BL&LRO Khatian extract.",
        ),
        DiscrepancyAnnotation(
            discrepancy_id="DISC-WB-002", case_id="CASE-WB-001", discrepancy_type="D11",
            taxonomy_label=DISCREPANCY_TAXONOMY["D11"], nature="potential_inconsistency",
            involved_document_ids=["DOC-WB-003"],
            observed_values={"observed_refs": "TG-SETH/PAH/MUT IDs cited in Clause 11", "state": "West Bengal"},
            expected_relationship="West Bengal Sale Deed should reference WB identifiers only.",
            evidence_references=[ev_for("DOC-WB-003", "DISC2")],
            explanation="Synthetic cross-state reference anomaly observed in Clause 11; do NOT classify as fraud.",
            severity_annotation="medium", verification_status="REQUIRES_REVIEW",
            ambiguity_notes="Observed synthetic specimen quirk preserved intentionally.",
            recommended_review_action="Verify Clause 11 cross-references directly in original Bengali deed image.",
        ),
    ]
    save_json_atomic(
        REPO_ROOT / "datasets" / "annotations" / "discrepancies" / "discrepancy_candidates.json",
        {
            "annotation_version": "1.0.0",
            "dataset_version": "1.0.0",
            "taxonomy": DISCREPANCY_TAXONOMY,
            "candidates": [c.model_dump(mode="json") for c in candidates],
        },
    )

    # Isolated case-level ground truth scaffolds (never loaded by normal APIs)
    for case in cases:
        c_discs = [d.discrepancy_id for d in candidates if d.case_id == case.case_id]
        gt = CaseGroundTruth(
            case_id=case.case_id,
            state=case.state,
            document_ids=case.document_ids,
            expected_entities=[
                EntityAnnotation(
                    entity_id=f"ENT-{case.case_id}-LOC",
                    case_id=case.case_id,
                    entity_type="land_parcel",
                    canonical_label=f"{case.locality}, {case.district}, {case.state}",
                    raw_mentions=[f"{case.locality}"],
                    document_ids=case.document_ids,
                    verification_status="REQUIRES_REVIEW",
                    notes="Seed entity placeholder pending direct human transcription review.",
                )
            ],
            expected_document_links=[
                {"from_doc": case.document_ids[0], "to_doc": did, "relation": "same_case_dossier"}
                for did in case.document_ids[1:]
            ],
            candidate_discrepancy_ids=c_discs,
            confirmed_discrepancy_ids=[],
            expected_review_actions=["Human reviewer verification of all raw Indic/English fields and candidate discrepancies."],
            verification_status="REQUIRES_REVIEW",
            notes="Isolated ground-truth scaffold. ZERO confirmed/HUMAN_VERIFIED labels claimed.",
        )
        save_json_atomic(
            REPO_ROOT / "datasets" / "ground_truth" / "cases" / f"{case.case_id}.json",
            gt.model_dump(mode="json"),
        )

    # Evaluation splits (case-level, zero within-case leakage)
    splits = build_split_manifest(registry)
    save_json_atomic(REPO_ROOT / "datasets" / "splits" / "evaluation_splits_v1.0.0.json", splits)

    # Metric specs placeholder (all measured_value = null)
    save_json_atomic(
        REPO_ROOT / "eval" / "reports" / "metric_specs_placeholder.json",
        EvaluationReportPlaceholder().model_dump(mode="json"),
    )

    # Run full integrity validator
    integrity = validate_dataset(REPO_ROOT, manifest, registry, doc_annotations, candidates, splits)
    save_json_atomic(REPO_ROOT / "datasets" / "reports" / "integrity_report.json", integrity.model_dump(mode="json"))

    # Update case validation status based on integrity report
    for c in registry.cases:
        c.validation_status = "valid" if integrity.error_count == 0 else "errors"
    save_json_atomic(REPO_ROOT / "datasets" / "manifests" / "case_registry_v1.0.0.json", registry.model_dump(mode="json"))

    # Summary & coverage reports
    by_state = dict(Counter(d.state for d in canonical_docs))
    by_type = dict(Counter(d.document_type for d in canonical_docs))
    by_lang = dict(Counter(lg for d in canonical_docs for lg in [d.primary_language, *d.secondary_languages]))
    by_script = dict(Counter(sc for d in canonical_docs for sc in d.script))
    human_verified = sum(1 for a in doc_annotations if a.overall_status == "HUMAN_VERIFIED")
    requires_review = sum(1 for a in doc_annotations if a.overall_status == "REQUIRES_REVIEW")
    bbox_count = sum(1 for a in doc_annotations for ev in a.evidence_references if ev.bounding_box is not None)

    summary = {
        "dataset_version": "1.0.0",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "total_documents": len(canonical_docs),
        "total_cases": len(cases),
        "state_distribution": by_state,
        "document_type_distribution": by_type,
        "language_distribution": by_lang,
        "script_distribution": by_script,
        "integrity_status": integrity.status,
        "verified_files": integrity.verified_files,
        "thumbnails_generated": len(list((REPO_ROOT / "datasets" / "thumbnails").glob("*.webp"))),
    }
    coverage = {
        "dataset_version": "1.0.0",
        "total_documents": len(doc_annotations),
        "annotation_scaffold_coverage": f"{len(doc_annotations)} / {len(canonical_docs)} (100%)",
        "human_verified_documents": human_verified,
        "requires_review_documents": requires_review,
        "candidate_discrepancies": len(candidates),
        "confirmed_discrepancies": 0,
        "evidence_references_total": sum(len(a.evidence_references) for a in doc_annotations),
        "evidence_with_verified_bounding_boxes": bbox_count,
        "note": "Infrastructure complete for 25/25 docs; human field-level verification remains pending.",
    }
    save_json_atomic(REPO_ROOT / "datasets" / "reports" / "dataset_summary.json", summary)
    save_json_atomic(REPO_ROOT / "datasets" / "reports" / "annotation_coverage.json", coverage)

    md = (
        "# Dataset Validation Summary (Phase 1B)\n\n"
        f"- **Dataset Version:** `1.0.0` (preserves `v0.1.0` manifest untouched)\n"
        f"- **Integrity Status:** `{integrity.status.upper()}` (`{integrity.verified_files}/{integrity.total_documents}` files verified, `{integrity.error_count}` errors, `{integrity.warning_count}` warnings)\n"
        f"- **Hash Mismatches:** `{integrity.hash_mismatches}` | **Corrupted PNGs:** `{integrity.corrupted_images}` | **Cross-Split Leakage:** `{integrity.cross_split_duplicates}`\n"
        f"- **Annotation Scaffolds:** `{len(doc_annotations)}/25` (`REQUIRES_REVIEW`: `{requires_review}`, `HUMAN_VERIFIED`: `{human_verified}`)\n"
        f"- **Candidate Discrepancies:** `{len(candidates)}` (`confirmed`: `0`)\n"
        f"- **Evidence Bounding Boxes:** `{bbox_count}` (null-safe; zero fabricated coordinates)\n"
    )
    (REPO_ROOT / "datasets" / "reports" / "validation_summary.md").write_text(md, encoding="utf-8")

    print(f"OK | verified={integrity.verified_files}/{integrity.total_documents} errors={integrity.error_count} warnings={integrity.warning_count} thumbs={summary['thumbnails_generated']} candidates={len(candidates)}")


if __name__ == "__main__":
    build_all()
