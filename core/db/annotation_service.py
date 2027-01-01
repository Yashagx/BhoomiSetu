"""Phase 6A.2 Single-Researcher Annotation Service.

Automatically prepares blank neutral scaffolds for all 25 approved documents and 50 unordered
document pairs (10 per case). Never fabricates human verification.
"""

from __future__ import annotations

import itertools
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.contracts.annotation import (
    ANNOTATION_SCHEMA_VERSION,
    compute_intra_annotator_consistency,
    compute_release_checksum,
    validate_annotation_record,
)
from core.db.case_service import CaseServiceError
from core.db.models.annotation import (
    GroundTruthRelease,
    ResearchAnnotationRecord,
    ResearchAnnotationRevision,
    ResearchReferenceComparison,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "datasets" / "manifests" / "dataset_manifest.json"
OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"


def _resolve_manifest_path() -> Path:
    env_root = os.environ.get("DATASET_ROOT", "").strip()
    env_man = os.environ.get("DATASET_MANIFEST_PATH", "").strip()
    if env_root:
        root = Path(env_root)
        if env_man and (root / env_man).is_file():
            return root / env_man
        for rel in (
            "datasets/manifests/dataset_manifest_v1.0.0.json",
            "datasets/manifests/dataset_manifest.json",
        ):
            if (root / rel).is_file():
                return root / rel
    return MANIFEST_PATH


def _resolve_ocr_dir() -> Path:
    env_root = os.environ.get("DATASET_ROOT", "").strip()
    if env_root:
        cand = Path(env_root) / "datasets" / "processed" / "ocr_phase3a"
        if cand.is_dir():
            return cand
    return OCR_DIR


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_record(r: ResearchAnnotationRecord, *, blind: bool = False) -> dict[str, Any]:
    out = {
        "id": str(r.id),
        "document_id": r.document_id,
        "neutral_ref": r.neutral_ref,
        "case_code": r.case_code,
        "state": r.state,
        "source_sha256": r.source_sha256,
        "relative_path": "" if blind else r.relative_path,
        "priority_tier": r.priority_tier,
        "annotation_mode": r.annotation_mode,
        "status": r.status,
        "assistance_exposed": r.assistance_exposed,
        "provenance_origin": r.provenance_origin,
        "classification_data": dict(r.classification_data or {}),
        "ocr_transcription": r.ocr_transcription,
        "fields_data": list(r.fields_data or []),
        "parties_data": list(r.parties_data or []),
        "parcels_data": list(r.parcels_data or []),
        "measurements_data": list(r.measurements_data or []),
        "dates_data": list(r.dates_data or []),
        "regions_data": list(r.regions_data or []),
        "notes": r.notes,
        "researcher": r.researcher,
        "revision": r.revision,
        "finalized_at": r.finalized_at.isoformat() if r.finalized_at else None,
        "updated_at": r.updated_at.isoformat(),
    }
    return out


def ensure_scaffolds_initialized(session: Session) -> int:
    """Idempotently prepare blank neutral scaffolds for all 25 documents & 50 unordered pairs."""
    man_path = _resolve_manifest_path()
    if not man_path.is_file():
        return 0
    man = json.loads(man_path.read_text(encoding="utf-8"))
    docs = man.get("documents", [])
    existing_ids = {r[0] for r in session.execute(select(ResearchAnnotationRecord.document_id)).all()}
    created = 0
    by_case: dict[str, tuple[str, list[str]]] = {}

    for idx, d in enumerate(sorted(docs, key=lambda x: str(x.get("document_id") or "")), start=1):
        did = str(d.get("document_id") or f"DOC-{idx:03d}")
        state = str(d.get("state") or "Unknown")
        case_code = str(d.get("case_id") or d.get("case_code") or state)
        sha = str(d.get("sha256_checksum") or d.get("checksum_sha256") or d.get("sha256") or "")
        rel = str(d.get("source_path") or d.get("relative_path") or "")
        by_case.setdefault(case_code, (state, []))[1].append(did)
        if did in existing_ids:
            continue
        session.add(
            ResearchAnnotationRecord(
                document_id=did,
                neutral_ref=f"REF-{idx:02d}",
                case_code=case_code,
                state=state,
                source_sha256=sha,
                relative_path=rel,
                priority_tier=1,
                annotation_mode="INDEPENDENT_MANUAL",
                status="NOT_STARTED",
                assistance_exposed=False,
                provenance_origin="NONE",
            )
        )
        created += 1

    # 10 unordered pairs per 5-doc case = 50 total pairs
    existing_pairs = {
        (r[0], r[1], r[2])
        for r in session.execute(
            select(ResearchReferenceComparison.case_code, ResearchReferenceComparison.doc_a_id, ResearchReferenceComparison.doc_b_id)
        ).all()
    }
    for case_code, (state, d_list) in by_case.items():
        for a, b in itertools.combinations(sorted(d_list), 2):
            if (case_code, a, b) not in existing_pairs:
                session.add(
                    ResearchReferenceComparison(
                        case_code=case_code,
                        state=state,
                        doc_a_id=a,
                        doc_b_id=b,
                        label="UNANNOTATED",
                    )
                )
    session.flush()
    return created


def get_annotation_summary(session: Session) -> dict[str, Any]:
    ensure_scaffolds_initialized(session)
    rows = list(session.execute(select(ResearchAnnotationRecord)).scalars())
    by_status: dict[str, int] = {}
    by_state: dict[str, dict[str, int]] = {}
    for r in rows:
        by_status[r.status] = by_status.get(r.status, 0) + 1
        st_b = by_state.setdefault(r.state, {"total": 0, "completed": 0})
        st_b["total"] += 1
        if r.status in {"HUMAN_ANNOTATED_INDEPENDENT", "HUMAN_REVIEWED_ASSISTED", "FINALIZED", "FROZEN"}:
            st_b["completed"] += 1

    pairs_total = len(list(session.execute(select(ResearchReferenceComparison.id)).all()))
    pairs_done = len(
        list(
            session.execute(
                select(ResearchReferenceComparison.id).where(ResearchReferenceComparison.label != "UNANNOTATED")
            ).all()
        )
    )
    releases = len(list(session.execute(select(GroundTruthRelease.id)).all()))
    return {
        "total_documents": len(rows),
        "total_cases": len(by_state),
        "by_status": by_status,
        "by_state": by_state,
        "comparison_pairs_total": pairs_total,
        "comparison_pairs_annotated": pairs_done,
        "human_verified_count": by_status.get("HUMAN_ANNOTATED_INDEPENDENT", 0) + by_status.get("FINALIZED", 0) + by_status.get("FROZEN", 0),
        "assisted_reviewed_count": by_status.get("HUMAN_REVIEWED_ASSISTED", 0),
        "frozen_releases": releases,
        "intra_annotator_consistency": compute_intra_annotator_consistency([]).model_dump(),
        "dataset_partition": "exposed_development_diagnostic",
    }


def save_annotation_draft(
    session: Session,
    *,
    document_id: str,
    expected_revision: int,
    payload: dict[str, Any],
) -> ResearchAnnotationRecord:
    rec = session.execute(
        select(ResearchAnnotationRecord).where(ResearchAnnotationRecord.document_id == document_id)
    ).scalar_one_or_none()
    if rec is None:
        raise CaseServiceError("Annotation record not found.", status_code=404, error_code="ANNOTATION_NOT_FOUND")
    if rec.status == "FROZEN":
        raise CaseServiceError("Frozen annotation cannot be modified.", status_code=409, error_code="ANNOTATION_FROZEN")
    if rec.revision != expected_revision:
        raise CaseServiceError(f"Stale revision: expected {expected_revision}, current is {rec.revision}.", status_code=409, error_code="STALE_REVISION")

    # Preserve immutable revision snapshot before mutating
    session.add(
        ResearchAnnotationRevision(
            document_id=rec.document_id,
            revision=rec.revision,
            status=rec.status,
            annotation_mode=rec.annotation_mode,
            snapshot=serialize_record(rec),
            researcher=rec.researcher,
        )
    )

    for field in (
        "classification_data",
        "ocr_transcription",
        "fields_data",
        "parties_data",
        "parcels_data",
        "measurements_data",
        "dates_data",
        "regions_data",
        "notes",
        "annotation_mode",
    ):
        if field in payload and payload[field] is not None:
            setattr(rec, field, payload[field])

    if payload.get("assistance_exposed"):
        rec.assistance_exposed = True
        rec.provenance_origin = "ASSISTED"
    elif rec.provenance_origin == "NONE":
        rec.provenance_origin = "INDEPENDENT"

    requested_status = str(payload.get("status") or "")
    if requested_status in {"DRAFT", "UNCERTAIN", "ILLEGIBLE", "NOT_PRESENT", "HUMAN_ANNOTATED_INDEPENDENT", "HUMAN_REVIEWED_ASSISTED", "MACHINE_DRAFT"}:
        # Never allow an assisted draft to masquerade as independent!
        if requested_status == "HUMAN_ANNOTATED_INDEPENDENT" and rec.assistance_exposed:
            rec.status = "HUMAN_REVIEWED_ASSISTED"
        else:
            rec.status = requested_status
    elif rec.status == "NOT_STARTED":
        rec.status = "DRAFT"

    rec.revision += 1
    rec.updated_at = _utcnow()
    session.flush()
    return rec


def finalize_annotation(session: Session, *, document_id: str, expected_revision: int) -> ResearchAnnotationRecord:
    rec = session.execute(
        select(ResearchAnnotationRecord).where(ResearchAnnotationRecord.document_id == document_id)
    ).scalar_one_or_none()
    if rec is None:
        raise CaseServiceError("Annotation record not found.", status_code=404, error_code="ANNOTATION_NOT_FOUND")
    if rec.status == "FROZEN":
        raise CaseServiceError("Already frozen.", status_code=409, error_code="ANNOTATION_FROZEN")
    if rec.revision != expected_revision:
        raise CaseServiceError("Stale revision.", status_code=409, error_code="STALE_REVISION")
    issues = validate_annotation_record({**serialize_record(rec), "status": "FINALIZED"})
    errs = [i for i in issues if i.severity == "ERROR"]
    if errs:
        raise CaseServiceError(f"Cannot finalize: {errs[0].message}", status_code=422, error_code="QUALITY_ERROR")
    rec.status = "FINALIZED"
    rec.finalized_at = _utcnow()
    rec.revision += 1
    rec.updated_at = _utcnow()
    session.flush()
    return rec


def get_assisted_suggestions(document_id: str) -> dict[str, Any]:
    """Optional Mode B suggestions from existing Phase 3A OCR JSON (strictly MACHINE_DRAFT)."""
    ocr_file = _resolve_ocr_dir() / f"{document_id}.json"
    if not ocr_file.is_file():
        return {"document_id": document_id, "available": False, "origin": "MACHINE_DRAFT", "suggestions": []}
    data = json.loads(ocr_file.read_text(encoding="utf-8"))
    raw = str(data.get("raw_text") or "")
    return {
        "document_id": document_id,
        "available": True,
        "origin": "MACHINE_DRAFT",
        "warning": "Assisted draft only. Reviewing/accepting marks provenance as HUMAN_REVIEWED_ASSISTED.",
        "ocr_preview": raw[:1200],
        "suggestions": [
            {"field": "ocr_transcription", "proposed_value": raw, "status": "MACHINE_DRAFT"},
        ],
    }


def run_quality_audit(session: Session) -> dict[str, Any]:
    ensure_scaffolds_initialized(session)
    rows = list(session.execute(select(ResearchAnnotationRecord)).scalars())
    all_issues = []
    for r in rows:
        for iss in validate_annotation_record(serialize_record(r)):
            all_issues.append(iss.model_dump())
    return {
        "documents_checked": len(rows),
        "errors": sum(1 for i in all_issues if i["severity"] == "ERROR"),
        "warnings": sum(1 for i in all_issues if i["severity"] == "WARNING"),
        "informational": sum(1 for i in all_issues if i["severity"] == "INFORMATIONAL"),
        "issues": all_issues,
    }


def freeze_ground_truth_release(
    session: Session,
    *,
    version_tag: str,
    release_notes: str = "",
    is_test_only: bool = False,
) -> GroundTruthRelease:
    ensure_scaffolds_initialized(session)
    if session.execute(select(GroundTruthRelease).where(GroundTruthRelease.version_tag == version_tag)).scalar_one_or_none():
        raise CaseServiceError(f"Release version '{version_tag}' already exists.", status_code=409, error_code="VERSION_EXISTS")

    rows = list(session.execute(select(ResearchAnnotationRecord).order_by(ResearchAnnotationRecord.document_id)).scalars())
    included = [r for r in rows if r.status in {"HUMAN_ANNOTATED_INDEPENDENT", "HUMAN_REVIEWED_ASSISTED", "FINALIZED", "FROZEN"}]
    indep = sum(1 for r in included if not r.assistance_exposed)
    assist = sum(1 for r in included if r.assistance_exposed)
    unres = len(rows) - len(included)

    snap = {
        "version_tag": version_tag,
        "schema_version": ANNOTATION_SCHEMA_VERSION,
        "dataset_partition": "exposed_development_diagnostic",
        "records": [serialize_record(r) for r in included],
    }
    checksum = compute_release_checksum(snap)

    rel = GroundTruthRelease(
        version_tag=version_tag,
        schema_version=ANNOTATION_SCHEMA_VERSION,
        dataset_partition="exposed_development_diagnostic",
        included_documents=len(included),
        independent_count=indep,
        assisted_count=assist,
        unresolved_count=unres,
        checksum_sha256=checksum,
        release_notes=release_notes,
        snapshot=snap,
        is_test_only=is_test_only,
    )
    session.add(rel)
    if not is_test_only:
        for r in included:
            r.status = "FROZEN"
    session.flush()
    return rel
