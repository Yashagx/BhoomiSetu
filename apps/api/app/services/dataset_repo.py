"""Manifest-backed read-only dataset repository & isolated research annotation service."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.configuration.settings import Settings
from core.contracts.annotations.models import (
    DiscrepancyAnnotation,
    DocumentAnnotation,
)
from core.contracts.dataset.models import (
    CanonicalDatasetManifest,
    CanonicalDocumentRecord,
    CaseRecord,
    CaseRegistry,
    IntegrityReport,
)
from pipelines.dataset.integrity import save_json_atomic, validate_dataset
from pipelines.dataset.thumbnails import ensure_thumbnail


class DatasetRepository:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root = Path(settings.DATASET_ROOT).resolve()
        self.manifest_path = self.root / settings.DATASET_MANIFEST_PATH
        self.registry_path = self.root / "datasets" / "manifests" / "case_registry_v1.0.0.json"
        self.annotations_dir = self.root / "datasets" / "annotations" / "documents"
        self.history_dir = self.root / "datasets" / "annotations" / "history"
        self.discrepancies_path = (
            self.root / "datasets" / "annotations" / "discrepancies" / "discrepancy_candidates.json"
        )
        self.splits_path = self.root / "datasets" / "splits" / "evaluation_splits_v1.0.0.json"
        self.thumb_dir = self.root / "datasets" / "thumbnails"

    def load_manifest(self) -> CanonicalDatasetManifest:
        raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return CanonicalDatasetManifest.model_validate(raw)

    def load_registry(self) -> CaseRegistry:
        raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        return CaseRegistry.model_validate(raw)

    def _safe_doc_path(self, doc: CanonicalDocumentRecord) -> Path:
        if "\\" in doc.relative_path or doc.relative_path.startswith("/") or ":" in doc.relative_path:
            raise PermissionError("Unsafe manifest path rejected.")
        candidate = (self.root / doc.relative_path).resolve()
        candidate.relative_to(self.root)
        return candidate

    def get_public_doc_dict(self, doc: CanonicalDocumentRecord) -> dict[str, Any]:
        """Serialize safe document metadata WITHOUT filesystem roots or ground-truth answers."""
        return {
            "document_id": doc.document_id,
            "dataset_version": doc.dataset_version,
            "case_id": doc.case_id,
            "original_filename": doc.original_filename,
            "state": doc.state,
            "district": doc.district,
            "taluk_or_tehsil": doc.taluk_or_tehsil,
            "village": doc.village,
            "jurisdiction": doc.jurisdiction,
            "document_type": doc.document_type,
            "document_subtype": doc.document_subtype,
            "document_title": doc.document_title,
            "issuing_authority": doc.issuing_authority,
            "issue_date": doc.issue_date,
            "primary_language": doc.primary_language,
            "secondary_languages": doc.secondary_languages,
            "script": doc.script,
            "file_format": doc.file_format,
            "mime_type": doc.mime_type,
            "file_size_bytes": doc.file_size_bytes,
            "image_width": doc.image_width,
            "image_height": doc.image_height,
            "page_count": doc.page_count,
            "checksum_sha256": doc.checksum_sha256,
            "synthetic_status": doc.synthetic_status,
            "approval_status": doc.approval_status,
            "processing_status": doc.processing_status,
            "preview_url": f"/api/v1/datasets/documents/{doc.document_id}/preview",
            "thumbnail_url": f"/api/v1/datasets/documents/{doc.document_id}/thumbnail",
        }

    def get_document(self, document_id: str) -> CanonicalDocumentRecord | None:
        manifest = self.load_manifest()
        return next((d for d in manifest.documents if d.document_id == document_id), None)

    def get_preview_file(self, document_id: str) -> tuple[Path, str] | None:
        doc = self.get_document(document_id)
        if not doc:
            return None
        path = self._safe_doc_path(doc)
        if not path.is_file():
            return None
        return path, doc.mime_type

    def get_thumbnail_file(self, document_id: str) -> Path | None:
        doc = self.get_document(document_id)
        if not doc:
            return None
        src = self._safe_doc_path(doc)
        if not src.is_file():
            return None
        return ensure_thumbnail(src, self.thumb_dir, doc.document_id, doc.checksum_sha256)

    def get_summary(self) -> dict[str, Any]:
        manifest = self.load_manifest()
        registry = self.load_registry()
        integrity_path = self.root / "datasets" / "reports" / "integrity_report.json"
        integrity_status = "pending"
        verified_files = 0
        if integrity_path.is_file():
            ir = json.loads(integrity_path.read_text(encoding="utf-8"))
            integrity_status = ir.get("status", "pending")
            verified_files = ir.get("verified_files", 0)

        by_state: dict[str, int] = {}
        by_type: dict[str, int] = {}
        by_lang: dict[str, int] = {}
        for d in manifest.documents:
            by_state[d.state] = by_state.get(d.state, 0) + 1
            by_type[d.document_type] = by_type.get(d.document_type, 0) + 1
            for lg in [d.primary_language, *d.secondary_languages]:
                by_lang[lg] = by_lang.get(lg, 0) + 1

        return {
            "dataset_name": manifest.dataset_name,
            "dataset_version": manifest.dataset_version,
            "manifest_version": manifest.manifest_version,
            "total_documents": manifest.total_documents,
            "total_cases": registry.total_cases,
            "states": manifest.states,
            "state_distribution": by_state,
            "document_type_distribution": by_type,
            "language_distribution": by_lang,
            "integrity_status": integrity_status,
            "verified_files": verified_files,
            "originals_preserved_in_place": manifest.originals_preserved_in_place,
            "research_mode_enabled": self.settings.RESEARCH_MODE_ENABLED,
        }

    def list_documents(
        self,
        state: str | None = None,
        case_id: str | None = None,
        document_type: str | None = None,
        language: str | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        manifest = self.load_manifest()
        items = manifest.documents
        if state:
            items = [d for d in items if d.state.lower() == state.strip().lower()]
        if case_id:
            items = [d for d in items if d.case_id.lower() == case_id.strip().lower()]
        if document_type:
            items = [d for d in items if d.document_type.lower() == document_type.strip().lower()]
        if language:
            lang = language.strip().lower()
            items = [d for d in items if lang in [d.primary_language.lower(), *[x.lower() for x in d.secondary_languages]]]
        if search:
            q = search.strip().lower()
            items = [
                d for d in items
                if q in d.document_id.lower()
                or q in (d.document_title or "").lower()
                or q in d.original_filename.lower()
                or q in d.state.lower()
                or q in (d.village or "").lower()
                or q in d.document_type.lower()
            ]
        total = len(items)
        page = items[offset : offset + limit]
        return {
            "total": total,
            "offset": offset,
            "limit": limit,
            "documents": [self.get_public_doc_dict(d) for d in page],
        }

    def get_case(self, case_id: str) -> tuple[CaseRecord, list[dict[str, Any]]] | None:
        registry = self.load_registry()
        case = next((c for c in registry.cases if c.case_id == case_id), None)
        if not case:
            return None
        manifest = self.load_manifest()
        doc_map = {d.document_id: d for d in manifest.documents}
        docs = [self.get_public_doc_dict(doc_map[did]) for did in case.document_ids if did in doc_map]
        return case, docs

    def run_integrity_check(self) -> IntegrityReport:
        manifest = self.load_manifest()
        registry = self.load_registry()
        annotations = self._load_all_annotations()
        discrepancies = self._load_discrepancies()
        splits = json.loads(self.splits_path.read_text(encoding="utf-8")) if self.splits_path.is_file() else None
        report = validate_dataset(self.root, manifest, registry, annotations, discrepancies, splits)
        save_json_atomic(self.root / "datasets" / "reports" / "integrity_report.json", report.model_dump(mode="json"))
        return report

    def load_cached_integrity(self) -> IntegrityReport:
        p = self.root / "datasets" / "reports" / "integrity_report.json"
        if p.is_file():
            return IntegrityReport.model_validate(json.loads(p.read_text(encoding="utf-8")))
        return self.run_integrity_check()

    # ---- Research-mode only (strictly separated from ordinary dataset APIs) ----
    def _load_all_annotations(self) -> list[DocumentAnnotation]:
        if not self.annotations_dir.is_dir():
            return []
        result = []
        for p in sorted(self.annotations_dir.glob("DOC-*.json")):
            result.append(DocumentAnnotation.model_validate(json.loads(p.read_text(encoding="utf-8"))))
        return result

    def _load_discrepancies(self) -> list[DiscrepancyAnnotation]:
        if not self.discrepancies_path.is_file():
            return []
        raw = json.loads(self.discrepancies_path.read_text(encoding="utf-8"))
        return [DiscrepancyAnnotation.model_validate(c) for c in raw.get("candidates", [])]

    def get_annotations_summary(self, status_filter: str | None = None) -> dict[str, Any]:
        anns = self._load_all_annotations()
        discs = self._load_discrepancies()
        by_status: dict[str, int] = {}
        for a in anns:
            by_status[a.overall_status] = by_status.get(a.overall_status, 0) + 1
        filtered = anns
        if status_filter:
            sf = status_filter.strip().upper()
            filtered = [a for a in anns if a.overall_status == sf]
        return {
            "total_documents": len(anns),
            "by_status": by_status,
            "human_verified_count": by_status.get("HUMAN_VERIFIED", 0),
            "requires_review_count": by_status.get("REQUIRES_REVIEW", 0),
            "candidate_discrepancy_count": len(discs),
            "confirmed_discrepancy_count": sum(1 for d in discs if d.verification_status == "HUMAN_VERIFIED"),
            "documents": [
                {
                    "document_id": a.document_id,
                    "case_id": a.case_id,
                    "overall_status": a.overall_status,
                    "field_count": len(a.fields),
                    "evidence_count": len(a.evidence_references),
                    "missing_fields": a.missing_fields,
                    "uncertain_fields": a.uncertain_fields,
                }
                for a in filtered
            ],
        }

    def get_annotation(self, document_id: str) -> DocumentAnnotation | None:
        safe = "".join(c for c in document_id if c.isalnum() or c == "-")
        p = self.annotations_dir / f"{safe}.json"
        if not p.is_file():
            return None
        return DocumentAnnotation.model_validate(json.loads(p.read_text(encoding="utf-8")))

    def save_annotation_draft(
        self,
        document_id: str,
        field_id: str,
        normalized_value: str | None,
        notes: str | None,
        new_status: str,
        reviewer: str | None = None,
    ) -> DocumentAnnotation:
        ann = self.get_annotation(document_id)
        if not ann:
            raise FileNotFoundError(f"Annotation not found for {document_id}.")
        target = next((f for f in ann.fields if f.field_id == field_id), None)
        if not target:
            raise FileNotFoundError(f"Field {field_id} not found in {document_id}.")

        if new_status == "HUMAN_VERIFIED":
            if not reviewer or not reviewer.strip():
                raise ValueError("Explicit human reviewer name is required to assign HUMAN_VERIFIED.")
            target.reviewer = reviewer.strip()
            target.reviewed_at = datetime.now(UTC)
            target.annotation_source = "human_transcription"
        target.normalized_value = normalized_value
        target.notes = notes
        target.verification_status = new_status  # type: ignore[assignment]
        ann.updated_at_utc = datetime.now(UTC)
        ann.overall_status = (
            "HUMAN_VERIFIED"
            if all(f.verification_status == "HUMAN_VERIFIED" for f in ann.fields)
            else new_status  # type: ignore[assignment]
        )

        # Preserve prior version in history before atomic replace
        src_path = self.annotations_dir / f"{document_id}.json"
        if src_path.is_file():
            self.history_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            shutil.copy2(src_path, self.history_dir / f"{document_id}_{stamp}.json")

        save_json_atomic(src_path, ann.model_dump(mode="json"))
        return ann

    def get_discrepancies(self, case_id: str | None = None) -> dict[str, Any]:
        raw = json.loads(self.discrepancies_path.read_text(encoding="utf-8"))
        cands = raw.get("candidates", [])
        if case_id:
            cands = [c for c in cands if c["case_id"].lower() == case_id.strip().lower()]
        return {
            "annotation_version": raw.get("annotation_version", "1.0.0"),
            "dataset_version": raw.get("dataset_version", "1.0.0"),
            "taxonomy": raw.get("taxonomy", {}),
            "total": len(cands),
            "candidates": cands,
        }
