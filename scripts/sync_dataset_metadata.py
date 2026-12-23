"""Idempotent synchronization of approved Phase 1B dataset metadata into PostgreSQL.

- Validates manifest schema and verifies original PNG SHA-256 checksums BEFORE and AFTER.
- Never inserts original binaries into PostgreSQL.
- Never creates operational investigation cases, findings, or fake AWS ledger transactions.
- Never imports research ground-truth labels or candidate discrepancies into operational tables.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.configuration.settings import Settings
from core.contracts.dataset.models import CanonicalDatasetManifest, CaseRegistry
from core.db.financial_ledger import FinancialLedgerService
from core.db.models.dataset import DatasetCase, DatasetDocument, DatasetVersion
from core.db.models.ledger import AuditEvent
from core.db.session import session_scope
from pipelines.dataset.discovery import compute_sha256


def sync_dataset_metadata(database_url: str, repo_root: Path = REPO_ROOT) -> dict:
    manifest_path = repo_root / "datasets" / "manifests" / "dataset_manifest_v1.0.0.json"
    registry_path = repo_root / "datasets" / "manifests" / "case_registry_v1.0.0.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest_checksum = hashlib.sha256(manifest_bytes).hexdigest()

    manifest = CanonicalDatasetManifest.model_validate(json.loads(manifest_bytes.decode("utf-8")))
    registry = CaseRegistry.model_validate(json.loads(registry_path.read_text(encoding="utf-8")))

    # Pre-sync original file & checksum verification
    for doc in manifest.documents:
        fpath = (repo_root / doc.relative_path).resolve()
        if not fpath.is_file():
            raise FileNotFoundError(f"Original missing: {doc.relative_path}")
        if compute_sha256(fpath) != doc.checksum_sha256:
            raise ValueError(f"Pre-sync checksum mismatch for {doc.document_id}")

    inserted = {"versions": 0, "cases": 0, "documents": 0}
    unchanged = {"versions": 0, "cases": 0, "documents": 0}
    conflicts: list[str] = []

    with session_scope(database_url) as session:
        ver = session.execute(
            select(DatasetVersion).where(DatasetVersion.version == manifest.dataset_version)
        ).scalar_one_or_none()
        if ver is None:
            ver = DatasetVersion(
                version=manifest.dataset_version,
                schema_version=manifest.manifest_version,
                manifest_checksum=manifest_checksum,
                source_category="synthetic_approved_specimen",
                document_count=manifest.total_documents,
                case_count=manifest.total_cases,
                validation_status="valid",
                metadata_json={"change_summary": manifest.change_summary, "states": manifest.states},
            )
            session.add(ver)
            session.flush()
            inserted["versions"] += 1
        elif ver.manifest_checksum != manifest_checksum:
            conflicts.append(
                f"Version {manifest.dataset_version} checksum drift: "
                f"db={ver.manifest_checksum[:12]} file={manifest_checksum[:12]}"
            )
        else:
            unchanged["versions"] += 1

        case_by_ext: dict[str, DatasetCase] = {}
        for c in registry.cases:
            existing_case = session.execute(
                select(DatasetCase).where(
                    DatasetCase.dataset_version_id == ver.id,
                    DatasetCase.external_case_id == c.case_id,
                )
            ).scalar_one_or_none()
            if existing_case is None:
                existing_case = DatasetCase(
                    dataset_version_id=ver.id,
                    external_case_id=c.case_id,
                    title=c.case_title,
                    state=c.state,
                    jurisdiction=f"{c.locality}, {c.district}" if c.locality else c.district,
                    domain=c.domain,
                    synthetic_status=c.synthetic_status,
                    metadata_json={"validation_status": c.validation_status},
                )
                session.add(existing_case)
                session.flush()
                inserted["cases"] += 1
            else:
                unchanged["cases"] += 1
            case_by_ext[c.case_id] = existing_case

        for d in manifest.documents:
            dc = case_by_ext.get(d.case_id)
            if dc is None:
                raise ValueError(f"Document {d.document_id} references missing case {d.case_id}")
            existing_doc = session.execute(
                select(DatasetDocument).where(
                    DatasetDocument.dataset_version_id == ver.id,
                    DatasetDocument.external_document_id == d.document_id,
                )
            ).scalar_one_or_none()
            if existing_doc is None:
                session.add(
                    DatasetDocument(
                        dataset_version_id=ver.id,
                        dataset_case_id=dc.id,
                        external_document_id=d.document_id,
                        document_type=d.document_type,
                        primary_language=d.primary_language,
                        languages=[d.primary_language, *d.secondary_languages],
                        scripts=d.script,
                        original_filename=d.original_filename,
                        safe_relative_path=d.relative_path,
                        checksum_sha256=d.checksum_sha256,
                        file_size_bytes=d.file_size_bytes,
                        mime_type=d.mime_type,
                        image_width=d.image_width,
                        image_height=d.image_height,
                        page_count=d.page_count,
                        integrity_status="verified",
                        metadata_json={"document_title": d.document_title},
                    )
                )
                inserted["documents"] += 1
            elif existing_doc.checksum_sha256 != d.checksum_sha256:
                conflicts.append(f"Immutable document checksum conflict for {d.document_id}")
            else:
                unchanged["documents"] += 1

        # Initialize primary budget policy row (ZERO real spend, ZERO fake ledger entries)
        FinancialLedgerService().ensure_budget_state(session, cloud_execution_enabled=False)

        if any(inserted.values()):
            session.add(
                AuditEvent(
                    event_type="dataset_metadata_sync",
                    actor_type="script",
                    actor_reference="scripts/sync_dataset_metadata.py",
                    resource_type="dataset_version",
                    resource_id=manifest.dataset_version,
                    action="sync",
                    sanitized_metadata={"inserted": inserted, "unchanged": unchanged, "conflicts": len(conflicts)},
                )
            )

        if conflicts:
            raise RuntimeError(f"Dataset sync aborted due to conflicts: {conflicts}")

    # Post-sync checksum check confirming originals untouched
    for doc in manifest.documents:
        if compute_sha256((repo_root / doc.relative_path).resolve()) != doc.checksum_sha256:
            raise RuntimeError(f"Post-sync checksum drift detected for {doc.document_id}!")

    return {
        "dataset_version": manifest.dataset_version,
        "manifest_checksum": manifest_checksum,
        "inserted": inserted,
        "unchanged": unchanged,
        "conflicts": conflicts,
        "post_sync_checksums_verified": f"{len(manifest.documents)}/{len(manifest.documents)}",
    }


if __name__ == "__main__":
    cfg = Settings()
    dsn = os.getenv("DATABASE_MIGRATION_URL") or os.getenv("DATABASE_URL") or cfg.DATABASE_URL
    if not dsn:
        raise SystemExit("DATABASE_URL / DATABASE_MIGRATION_URL not configured.")
    print(json.dumps(sync_dataset_metadata(dsn), indent=2))
