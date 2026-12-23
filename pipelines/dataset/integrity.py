"""Comprehensive non-destructive dataset integrity & validation engine."""

from __future__ import annotations

import json
import unicodedata
from collections import Counter
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from core.contracts.annotations.models import DiscrepancyAnnotation, DocumentAnnotation
from core.contracts.dataset.models import (
    CanonicalDatasetManifest,
    CaseRegistry,
    IntegrityReport,
    ValidationFinding,
)
from pipelines.dataset.discovery import compute_sha256

EXPECTED_STATES = {"Tamil Nadu", "Karnataka", "Maharashtra", "Telangana", "West Bengal"}


def _safe_resolve(repo_root: Path, rel_path: str) -> Path | None:
    if "\\" in rel_path or rel_path.startswith("/") or ":" in rel_path or ".." in rel_path.split("/"):
        return None
    root = repo_root.resolve()
    candidate = (root / rel_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def validate_dataset(
    repo_root: Path,
    manifest: CanonicalDatasetManifest,
    case_registry: CaseRegistry | None = None,
    annotations: list[DocumentAnnotation] | None = None,
    discrepancies: list[DiscrepancyAnnotation] | None = None,
    split_manifest: dict | None = None,
) -> IntegrityReport:
    """Validate dataset files, hashes, PNG integrity, cases, annotations, evidence & splits."""
    findings: list[ValidationFinding] = []
    verified_files = 0
    missing_files = 0
    hash_mismatches = 0
    corrupted_images = 0
    invalid_references = 0
    cross_split_duplicates = 0

    id_counts = Counter(d.document_id for d in manifest.documents)
    dup_ids = sum(1 for _, c in id_counts.items() if c > 1)
    for doc_id, count in id_counts.items():
        if count > 1:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="DUPLICATE_DOCUMENT_ID",
                    message=f"Document ID '{doc_id}' appears {count} times in manifest.",
                    document_id=doc_id,
                )
            )

    hash_counts = Counter(d.checksum_sha256 for d in manifest.documents)
    dup_hashes = sum(1 for _, c in hash_counts.items() if c > 1)
    for sha, count in hash_counts.items():
        if count > 1:
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="DUPLICATE_FILE_HASH",
                    message=f"SHA-256 '{sha[:12]}...' is shared by {count} manifest records.",
                )
            )

    doc_map = {d.document_id: d for d in manifest.documents}

    states_found = {d.state for d in manifest.documents}
    missing_states = EXPECTED_STATES - states_found
    if missing_states:
        findings.append(
            ValidationFinding(
                severity="warning",
                code="MISSING_EXPECTED_STATES",
                message=f"Expected states not represented: {sorted(missing_states)}",
            )
        )

    for doc in manifest.documents:
        if unicodedata.normalize("NFC", doc.original_filename) != doc.original_filename:
            findings.append(
                ValidationFinding(
                    severity="info",
                    code="NON_NFC_FILENAME",
                    message=f"Filename uses non-NFC Unicode: {doc.original_filename}",
                    document_id=doc.document_id,
                )
            )
        resolved = _safe_resolve(repo_root, doc.relative_path)
        if resolved is None:
            invalid_references += 1
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="UNSAFE_PATH",
                    message=f"Unsafe or non-portable relative path: {doc.relative_path}",
                    document_id=doc.document_id,
                )
            )
            continue

        if not resolved.is_file():
            missing_files += 1
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="MISSING_FILE",
                    message=f"File missing on disk: {doc.relative_path}",
                    document_id=doc.document_id,
                )
            )
            continue

        actual_sha = compute_sha256(resolved)
        if actual_sha != doc.checksum_sha256:
            hash_mismatches += 1
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="CHECKSUM_MISMATCH",
                    message=f"SHA-256 mismatch for {doc.document_id} (expected {doc.checksum_sha256[:12]}..., got {actual_sha[:12]}...).",
                    document_id=doc.document_id,
                )
            )
            continue

        # Validate PNG/image integrity without altering file
        if doc.file_format.lower() == "png":
            if resolved.suffix.lower() != ".png":
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="EXTENSION_MISMATCH",
                        message=f"Expected .png extension for {doc.document_id}.",
                        document_id=doc.document_id,
                    )
                )
            try:
                with Image.open(resolved) as img:
                    img.verify()
                with Image.open(resolved) as img2:
                    w, h = img2.size
                if w <= 0 or h <= 0:
                    raise ValueError("Non-positive dimensions")
                if doc.image_width and doc.image_height and (w != doc.image_width or h != doc.image_height):
                    findings.append(
                        ValidationFinding(
                            severity="warning",
                            code="DIMENSION_MISMATCH",
                            message=f"Manifest {doc.image_width}x{doc.image_height} vs actual {w}x{h}.",
                            document_id=doc.document_id,
                        )
                    )
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                corrupted_images += 1
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="CORRUPTED_IMAGE",
                        message=f"Failed to verify PNG integrity: {exc.__class__.__name__}",
                        document_id=doc.document_id,
                    )
                )
                continue

        verified_files += 1

    # Case registry validation
    if case_registry is not None:
        case_ids = {c.case_id for c in case_registry.cases}
        assigned: list[str] = []
        for c in case_registry.cases:
            for did in c.document_ids:
                assigned.append(did)
                if did not in doc_map:
                    invalid_references += 1
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="CASE_MISSING_DOC",
                            message=f"Case {c.case_id} references unknown document {did}.",
                            case_id=c.case_id,
                            document_id=did,
                        )
                    )
                elif doc_map[did].case_id != c.case_id:
                    invalid_references += 1
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="CASE_DOC_MISMATCH",
                            message=f"Document {did} belongs to {doc_map[did].case_id}, not {c.case_id}.",
                            case_id=c.case_id,
                            document_id=did,
                        )
                    )
        for did, cnt in Counter(assigned).items():
            if cnt > 1:
                invalid_references += 1
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="DOC_ASSIGNED_MULTIPLE_CASES",
                        message=f"Document {did} appears {cnt} times across case registry.",
                        document_id=did,
                    )
                )
        for doc in manifest.documents:
            if doc.case_id not in case_ids:
                invalid_references += 1
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="ORPHAN_DOCUMENT",
                        message=f"Document {doc.document_id} references unknown case {doc.case_id}.",
                        document_id=doc.document_id,
                        case_id=doc.case_id,
                    )
                )

    # Annotation & evidence validation
    if annotations is not None:
        for ann in annotations:
            if ann.document_id not in doc_map:
                invalid_references += 1
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="ANNOTATION_UNKNOWN_DOC",
                        message=f"Annotation references unknown document {ann.document_id}.",
                        document_id=ann.document_id,
                    )
                )
                continue
            src = doc_map[ann.document_id]
            field_ids = {f.field_id for f in ann.fields}
            for ev in ann.evidence_references:
                if ev.document_id != ann.document_id or ev.source_image_checksum != src.checksum_sha256:
                    invalid_references += 1
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="INVALID_EVIDENCE_CHECKSUM",
                            message=f"Evidence {ev.evidence_id} checksum/doc mismatch for {ann.document_id}.",
                            document_id=ann.document_id,
                        )
                    )
                if ev.field_id and ev.field_id not in field_ids:
                    invalid_references += 1
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="INVALID_EVIDENCE_FIELD",
                            message=f"Evidence {ev.evidence_id} references missing field {ev.field_id}.",
                            document_id=ann.document_id,
                        )
                    )
                if ev.page_number > src.page_count:
                    invalid_references += 1
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="INVALID_EVIDENCE_PAGE",
                            message=f"Evidence {ev.evidence_id} page {ev.page_number} > {src.page_count}.",
                            document_id=ann.document_id,
                        )
                    )

    if discrepancies is not None:
        for disc in discrepancies:
            for did in disc.involved_document_ids:
                if did not in doc_map:
                    invalid_references += 1
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="DISCREPANCY_UNKNOWN_DOC",
                            message=f"Discrepancy {disc.discrepancy_id} references unknown doc {did}.",
                            document_id=did,
                        )
                    )

    # Cross-split leakage check
    if split_manifest is not None:
        for strategy_name, strategy in split_manifest.get("strategies", {}).items():
            for fold in strategy.get("folds", []):
                train_docs = set(fold.get("train_document_ids", []))
                eval_docs = set(fold.get("eval_document_ids", []))
                overlap = train_docs & eval_docs
                if overlap:
                    cross_split_duplicates += len(overlap)
                    findings.append(
                        ValidationFinding(
                            severity="error",
                            code="CROSS_SPLIT_LEAKAGE",
                            message=f"Strategy '{strategy_name}' fold '{fold.get('fold_id')}' overlaps docs: {sorted(overlap)}",
                        )
                    )

    error_count = sum(1 for f in findings if f.severity == "error")
    warning_count = sum(1 for f in findings if f.severity == "warning")
    info_count = sum(1 for f in findings if f.severity == "info")
    status = "failed" if error_count > 0 else ("warnings" if warning_count > 0 else "valid")

    return IntegrityReport(
        dataset_version=manifest.dataset_version,
        manifest_version=manifest.manifest_version,
        status=status,
        total_documents=len(manifest.documents),
        verified_files=verified_files,
        missing_files=missing_files,
        hash_mismatches=hash_mismatches,
        duplicate_document_ids=dup_ids,
        duplicate_file_hashes=dup_hashes,
        corrupted_images=corrupted_images,
        invalid_references=invalid_references,
        cross_split_duplicates=cross_split_duplicates,
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        findings=findings,
    )


def save_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
