"""Clean SQLAlchemy 2.x repositories for datasets, operational counts & safe DB summaries."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.db.models.claims import Claim, EvidenceReferenceRecord, Finding
from core.db.models.dataset import DatasetCase, DatasetDocument, DatasetVersion
from core.db.models.investigation import Document, Entity, InvestigationCase
from core.db.models.ledger import AgentExecution, AuditEvent, AWSUsageLedger, ProcessingJob


class DatasetDBRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_active_version(self) -> DatasetVersion | None:
        return self.session.execute(
            select(DatasetVersion).order_by(DatasetVersion.created_at.desc()).limit(1)
        ).scalar_one_or_none()

    def get_sync_status(self) -> dict:
        ver = self.get_active_version()
        if ver is None:
            return {
                "synced": False,
                "active_dataset_version": None,
                "manifest_checksum": None,
                "dataset_cases_count": 0,
                "dataset_documents_count": 0,
                "last_synced_at": None,
            }
        cases_cnt = self.session.execute(
            select(func.count(DatasetCase.id)).where(DatasetCase.dataset_version_id == ver.id)
        ).scalar_one()
        docs_cnt = self.session.execute(
            select(func.count(DatasetDocument.id)).where(DatasetDocument.dataset_version_id == ver.id)
        ).scalar_one()
        return {
            "synced": True,
            "active_dataset_version": ver.version,
            "schema_version": ver.schema_version,
            "manifest_checksum": ver.manifest_checksum,
            "validation_status": ver.validation_status,
            "dataset_cases_count": cases_cnt,
            "dataset_documents_count": docs_cnt,
            "last_synced_at": ver.created_at.isoformat(),
        }

    def list_dataset_cases(self, version: str | None = None) -> list[DatasetCase]:
        stmt = select(DatasetCase)
        if version:
            stmt = stmt.join(DatasetVersion).where(DatasetVersion.version == version)
        return list(self.session.execute(stmt.order_by(DatasetCase.external_case_id)).scalars())

    def list_dataset_documents(
        self,
        *,
        state: str | None = None,
        case_id: str | None = None,
        document_type: str | None = None,
        language: str | None = None,
        search: str | None = None,
    ) -> list[DatasetDocument]:
        stmt = select(DatasetDocument).join(DatasetCase)
        if state:
            stmt = stmt.where(func.lower(DatasetCase.state) == state.strip().lower())
        if case_id:
            stmt = stmt.where(func.lower(DatasetCase.external_case_id) == case_id.strip().lower())
        if document_type:
            stmt = stmt.where(func.lower(DatasetDocument.document_type) == document_type.strip().lower())
        if language:
            lang = language.strip().lower()
            stmt = stmt.where(DatasetDocument.languages.contains([lang]))
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                DatasetDocument.external_document_id.ilike(like)
                | DatasetDocument.original_filename.ilike(like)
                | DatasetDocument.document_type.ilike(like)
            )
        return list(self.session.execute(stmt.order_by(DatasetDocument.external_document_id)).scalars())


def get_database_summary_counts(session: Session) -> dict:
    """Return strictly non-sensitive aggregate table counts (separating research vs operational)."""
    return {
        "research_dataset_versions": session.execute(select(func.count(DatasetVersion.id))).scalar_one(),
        "research_dataset_cases": session.execute(select(func.count(DatasetCase.id))).scalar_one(),
        "research_dataset_documents": session.execute(select(func.count(DatasetDocument.id))).scalar_one(),
        "operational_investigation_cases": session.execute(select(func.count(InvestigationCase.id)).where(InvestigationCase.is_synthetic_sandbox.is_(False))).scalar_one(),
        "operational_documents": session.execute(select(func.count(Document.id)).join(InvestigationCase).where(InvestigationCase.is_synthetic_sandbox.is_(False))).scalar_one(),
        "operational_entities": session.execute(select(func.count(Entity.id))).scalar_one(),
        "operational_claims": session.execute(select(func.count(Claim.id))).scalar_one(),
        "operational_evidence_refs": session.execute(select(func.count(EvidenceReferenceRecord.id))).scalar_one(),
        "operational_findings": session.execute(select(func.count(Finding.id))).scalar_one(),
        "processing_jobs": session.execute(select(func.count(ProcessingJob.id))).scalar_one(),
        "agent_executions": session.execute(select(func.count(AgentExecution.id))).scalar_one(),
        "aws_usage_ledger_entries": session.execute(select(func.count(AWSUsageLedger.id))).scalar_one(),
        "audit_events": session.execute(select(func.count(AuditEvent.id))).scalar_one(),
    }
