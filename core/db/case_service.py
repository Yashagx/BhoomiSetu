"""Phase 2A Investigation Case Management, Readiness & Research Sandbox Service."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import case as sql_case
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adapters.domains.land_acquisition.preparation import EXPECTED_CATEGORIES_BY_TYPE, INVESTIGATION_TYPES
from adapters.providers.storage.base import StorageProvider
from core.configuration.settings import Settings
from core.db.evidence_storage import store_evidence
from core.db.models.investigation import (
    CaseNote,
    CaseParcelReference,
    Document,
    DocumentVersion,
    InvestigationCase,
)
from core.db.models.ledger import AuditEvent

IST_ZONE = ZoneInfo("Asia/Kolkata")
LOCAL_DEV_ACTOR = "local_dev_investigator"

CASE_PRIORITIES: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "URGENT")

CASE_STATUSES: tuple[str, ...] = (
    "DRAFT",
    "COLLECTING_DOCUMENTS",
    "READY_FOR_ANALYSIS",
    "PROCESSING",
    "UNDER_REVIEW",
    "COMPLETED",
    "ARCHIVED",
)

INTELLIGENCE_RESERVED_STATUSES: frozenset[str] = frozenset({"PROCESSING", "UNDER_REVIEW", "COMPLETED"})

ALLOWED_PHASE2A_TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"COLLECTING_DOCUMENTS"},
    "COLLECTING_DOCUMENTS": {"READY_FOR_ANALYSIS", "DRAFT"},
    "READY_FOR_ANALYSIS": {"COLLECTING_DOCUMENTS"},
}

NOTE_CATEGORIES: tuple[str, ...] = (
    "general",
    "observation",
    "document_request",
    "follow_up",
    "review_comment",
)


class CaseServiceError(Exception):
    def __init__(
        self, message: str, status_code: int = 400, error_code: str = "CASE_ERROR", detail: dict | None = None
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.detail = detail or {}


def _utcnow() -> datetime:
    return datetime.now(UTC)


def allocate_case_number(session: Session) -> str:
    """Atomically allocate BS-YYYY-NNNNNN using PostgreSQL row-level upsert."""
    year = datetime.now(IST_ZONE).year
    seq = session.execute(
        text(
            "INSERT INTO case_number_sequences (year, last_seq) VALUES (:yr, 1) "
            "ON CONFLICT (year) DO UPDATE SET last_seq = case_number_sequences.last_seq + 1 "
            "RETURNING last_seq"
        ),
        {"yr": year},
    ).scalar_one()
    if seq > 999999:
        raise CaseServiceError("Annual case capacity reached.", 409)
    return f"BS-{year}-{seq:06d}"


def record_audit_event(
    session: Session,
    *,
    case_id: uuid.UUID | None,
    event_type: str,
    resource_type: str,
    resource_id: str,
    action: str,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    actor_type: str = "local_development_user",
    actor_reference: str = LOCAL_DEV_ACTOR,
) -> AuditEvent:
    ev = AuditEvent(
        investigation_case_id=case_id,
        event_type=event_type,
        actor_type=actor_type,
        actor_reference=actor_reference,
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        request_id=request_id,
        sanitized_metadata=metadata or {},
    )
    session.add(ev)
    return ev


def get_case_or_404(session: Session, case_id: uuid.UUID) -> InvestigationCase:
    case = session.get(InvestigationCase, case_id, with_for_update=session.info.get("writing", False))
    if case and case.is_synthetic_sandbox and not session.info.get("research"):
        raise CaseServiceError("Research mode required.", 403)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")
    return case


def _check_version(case: InvestigationCase, expected_version: int) -> None:
    if case.version != expected_version:
        raise CaseServiceError(
            f"Version conflict: case is currently at version {case.version}, but version {expected_version} was submitted. Reload current data before retrying.",
            status_code=409,
            error_code="VERSION_CONFLICT",
            detail={
                "current_version": case.version,
                "expected_version": expected_version,
                "case_id": str(case.id),
            },
        )


def _create_parcel_row(session: Session, case_id: uuid.UUID, p: dict[str, Any]) -> CaseParcelReference:
    area = p.get("original_area")
    row = CaseParcelReference(
        investigation_case_id=case_id,
        country=(p.get("country") or "India").strip(),
        state=p.get("state"),
        district=p.get("district"),
        taluk_or_tehsil=p.get("taluk_or_tehsil"),
        village=p.get("village"),
        survey_number=p.get("survey_number"),
        subdivision_number=p.get("subdivision_number"),
        parcel_reference=p.get("parcel_reference"),
        patta_khatian_reference=p.get("patta_khatian_reference"),
        original_area=Decimal(str(area)) if area is not None else None,
        original_unit=p.get("original_unit"),
        reference_notes=p.get("reference_notes"),
        is_user_entered=True,
    )
    session.add(row)
    return row


def create_case(
    session: Session,
    *,
    title: str,
    description: str | None = None,
    investigation_type: str = "land_acquisition",
    domain: str = "land_acquisition",
    priority: str = "MEDIUM",
    country: str = "India",
    state: str | None = None,
    district: str | None = None,
    taluk_or_tehsil: str | None = None,
    village: str | None = None,
    administrative_code: str | None = None,
    pin_code: str | None = None,
    jurisdiction: str | None = None,
    parcels: list[dict[str, Any]] | None = None,
    idempotency_key: str | None = None,
    request_digest: str | None = None,
    request_id: str | None = None,
) -> tuple[InvestigationCase, bool]:
    """Create a new operational investigation case atomically. Returns (case, created_new)."""
    if investigation_type not in INVESTIGATION_TYPES:
        raise CaseServiceError(
            f"Unsupported investigation_type: {investigation_type}",
            status_code=422,
            error_code="INVALID_TYPE",
        )
    if priority not in CASE_PRIORITIES:
        raise CaseServiceError(
            f"Unsupported priority: {priority}", status_code=422, error_code="INVALID_PRIORITY"
        )

    clean_idem = idempotency_key.strip() if idempotency_key else None
    if clean_idem:
        session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": clean_idem})
        existing = session.execute(
            select(InvestigationCase).where(InvestigationCase.idempotency_key == clean_idem)
        ).scalar_one_or_none()
        if existing is not None:
            original = session.scalar(
                select(AuditEvent.sanitized_metadata).where(
                    AuditEvent.investigation_case_id == existing.id, AuditEvent.event_type == "case_created"
                )
            )
            if original and original.get("request_digest") and original["request_digest"] != request_digest:
                raise CaseServiceError("This creation key has already been used for different details.", 409)
            return existing, False

    case_number = allocate_case_number(session)
    jurisdiction_val = (
        jurisdiction or ", ".join(x for x in [village, taluk_or_tehsil, district, state] if x) or None
    )
    case = InvestigationCase(
        case_number=case_number,
        title=title.strip(),
        description=description.strip() if description else None,
        investigation_type=investigation_type,
        domain=domain,
        country=country.strip() or "India",
        state=state.strip() if state else None,
        district=district.strip() if district else None,
        taluk_or_tehsil=taluk_or_tehsil.strip() if taluk_or_tehsil else None,
        village=village.strip() if village else None,
        administrative_code=administrative_code.strip() if administrative_code else None,
        pin_code=pin_code.strip() if pin_code else None,
        jurisdiction=jurisdiction_val[:256] if jurisdiction_val else None,
        status="DRAFT",
        priority=priority,
        idempotency_key=clean_idem,
        is_synthetic_sandbox=False,
        version=1,
    )
    session.add(case)
    session.flush()

    for p in parcels or []:
        _create_parcel_row(session, case.id, p)

    record_audit_event(
        session,
        case_id=case.id,
        event_type="case_created",
        resource_type="investigation_case",
        resource_id=str(case.id),
        action="create",
        request_id=request_id,
        metadata={
            "request_digest": request_digest,
            "case_number": case.case_number,
            "investigation_type": investigation_type,
            "priority": priority,
            "status": "DRAFT",
        },
    )
    session.flush()
    return case, True


def list_cases(
    session: Session,
    *,
    page: int = 1,
    page_size: int = 12,
    search: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    state: str | None = None,
    district: str | None = None,
    investigation_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    include_archived: bool = False,
    include_sandbox: bool = False,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
) -> tuple[list[dict[str, Any]], int]:
    if (
        (status and status not in CASE_STATUSES)
        or (priority and priority not in CASE_PRIORITIES)
        or (investigation_type and investigation_type not in INVESTIGATION_TYPES)
        or sort_order not in ("asc", "desc")
        or (date_from and date_to and date_from > date_to)
    ):
        raise CaseServiceError("Invalid filter or sort order.", 422)
    stmt = select(InvestigationCase)
    if not include_sandbox:
        stmt = stmt.where(InvestigationCase.is_synthetic_sandbox.is_(False))
    if not include_archived and not status:
        stmt = stmt.where(InvestigationCase.status != "ARCHIVED")
    if status:
        stmt = stmt.where(InvestigationCase.status == status)
    if priority:
        stmt = stmt.where(InvestigationCase.priority == priority)
    if state:
        stmt = stmt.where(func.lower(InvestigationCase.state) == state.strip().lower())
    if district:
        stmt = stmt.where(func.lower(InvestigationCase.district) == district.strip().lower())
    if investigation_type:
        stmt = stmt.where(InvestigationCase.investigation_type == investigation_type)
    if date_from:
        stmt = stmt.where(func.date(InvestigationCase.created_at) >= date_from)
    if date_to:
        stmt = stmt.where(func.date(InvestigationCase.created_at) <= date_to)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                InvestigationCase.case_number.ilike(like),
                InvestigationCase.title.ilike(like),
                InvestigationCase.description.ilike(like),
                InvestigationCase.district.ilike(like),
                InvestigationCase.village.ilike(like),
            )
        )

    total = session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    sort_col_map = {
        "updated_at": InvestigationCase.updated_at,
        "created_at": InvestigationCase.created_at,
        "case_number": InvestigationCase.case_number,
        "priority": sql_case({v: i for i, v in enumerate(CASE_PRIORITIES)}, value=InvestigationCase.priority),
        "status": InvestigationCase.status,
        "title": InvestigationCase.title,
    }
    if sort_by not in sort_col_map:
        raise CaseServiceError("Unsupported sort field.", 422)
    col = sort_col_map[sort_by]
    order_expr = col.asc() if sort_order.lower() == "asc" else col.desc()
    rows = list(
        session.execute(
            stmt.order_by(order_expr, InvestigationCase.id).offset((page - 1) * page_size).limit(page_size)
        ).scalars()
    )

    case_ids = [r.id for r in rows]
    doc_counts: dict[uuid.UUID, int] = {}
    parcel_counts: dict[uuid.UUID, int] = {}
    if case_ids:
        for cid, cnt in session.execute(
            select(Document.investigation_case_id, func.count(Document.id))
            .where(Document.investigation_case_id.in_(case_ids))
            .group_by(Document.investigation_case_id)
        ):
            doc_counts[cid] = cnt
        for cid, cnt in session.execute(
            select(CaseParcelReference.investigation_case_id, func.count(CaseParcelReference.id))
            .where(CaseParcelReference.investigation_case_id.in_(case_ids))
            .group_by(CaseParcelReference.investigation_case_id)
        ):
            parcel_counts[cid] = cnt

    items = [
        {
            "case": c,
            "document_count": doc_counts.get(c.id, 0),
            "parcel_count": parcel_counts.get(c.id, 0),
        }
        for c in rows
    ]
    return items, total


def update_case(
    session: Session,
    *,
    case_id: uuid.UUID,
    expected_version: int,
    updates: dict[str, Any],
    request_id: str | None = None,
) -> InvestigationCase:
    case = get_case_or_404(session, case_id)
    _check_version(case, expected_version)
    if case.status == "ARCHIVED":
        raise CaseServiceError(
            "Archived cases must be restored before editing.", status_code=409, error_code="CASE_ARCHIVED"
        )

    if not updates or any(
        not updates[k] for k in ("title", "country", "priority", "investigation_type") if k in updates
    ):
        raise CaseServiceError("Supply valid case fields.", 422)
    if "jurisdiction" not in updates and updates.keys() & {"state", "district", "village", "taluk_or_tehsil"}:
        updates["jurisdiction"] = (
            ", ".join(
                x
                for k in ("village", "taluk_or_tehsil", "district", "state")
                if (x := updates.get(k, getattr(case, k)))
            )[:256]
            or None
        )
    if "priority" in updates and updates["priority"] not in CASE_PRIORITIES:
        raise CaseServiceError(
            f"Invalid priority: {updates['priority']}", status_code=422, error_code="INVALID_PRIORITY"
        )
    if "investigation_type" in updates and updates["investigation_type"] not in INVESTIGATION_TYPES:
        raise CaseServiceError(
            f"Invalid investigation_type: {updates['investigation_type']}",
            status_code=422,
            error_code="INVALID_TYPE",
        )

    old_priority = case.priority
    changed_fields: list[str] = []
    allowed_fields = {
        "title",
        "description",
        "investigation_type",
        "priority",
        "country",
        "state",
        "district",
        "taluk_or_tehsil",
        "village",
        "administrative_code",
        "pin_code",
        "jurisdiction",
    }
    for k, v in updates.items():
        if k in allowed_fields:
            clean_val = v.strip() if isinstance(v, str) else v
            if getattr(case, k) != clean_val:
                setattr(case, k, clean_val)
                changed_fields.append(k)

    case.version += 1
    case.updated_at = _utcnow()

    if "priority" in changed_fields:
        record_audit_event(
            session,
            case_id=case.id,
            event_type="priority_changed",
            resource_type="investigation_case",
            resource_id=str(case.id),
            action="priority_change",
            request_id=request_id,
            metadata={
                "previous_priority": old_priority,
                "new_priority": case.priority,
                "version": case.version,
            },
        )
    if changed_fields:
        record_audit_event(
            session,
            case_id=case.id,
            event_type="case_updated",
            resource_type="investigation_case",
            resource_id=str(case.id),
            action="update",
            request_id=request_id,
            metadata={"changed_fields": changed_fields, "version": case.version},
        )
    session.flush()
    return case


def transition_case_status(
    session: Session,
    *,
    case_id: uuid.UUID,
    target_status: str,
    expected_version: int,
    reason: str | None = None,
    request_id: str | None = None,
) -> InvestigationCase:
    if target_status not in CASE_STATUSES:
        raise CaseServiceError(
            f"Unknown status: {target_status}", status_code=422, error_code="INVALID_STATUS"
        )
    if target_status in INTELLIGENCE_RESERVED_STATUSES:
        raise CaseServiceError(
            f"Status '{target_status}' is reserved for future AI/review pipeline phases (Phases 3A-5C) and cannot be set manually in Phase 2A.",
            status_code=409,
            error_code="INTELLIGENCE_STAGE_RESERVED",
        )
    if target_status == "ARCHIVED":
        raise CaseServiceError(
            "Use the /archive endpoint with an explicit archival reason.",
            status_code=409,
            error_code="USE_ARCHIVE_ENDPOINT",
        )

    case = get_case_or_404(session, case_id)
    _check_version(case, expected_version)
    allowed = ALLOWED_PHASE2A_TRANSITIONS.get(case.status, set())
    if target_status not in allowed:
        raise CaseServiceError(
            f"Transition from '{case.status}' to '{target_status}' is not permitted.",
            status_code=409,
            error_code="INVALID_TRANSITION",
        )
    if target_status == "READY_FOR_ANALYSIS":
        readiness = compute_case_readiness(session, case)
        if readiness["doc_count"] == 0 or readiness["validation_failures"] > 0:
            raise CaseServiceError(
                "Case requires at least one validated document and zero technical validation failures before READY_FOR_ANALYSIS.",
                status_code=409,
                error_code="NOT_READY_FOR_ANALYSIS",
            )

    prev = case.status
    case.status = target_status
    case.version += 1
    case.updated_at = _utcnow()
    record_audit_event(
        session,
        case_id=case.id,
        event_type="status_changed",
        resource_type="investigation_case",
        resource_id=str(case.id),
        action="transition",
        request_id=request_id,
        metadata={
            "previous_status": prev,
            "new_status": target_status,
            "reason": reason or "Workflow transition",
            "version": case.version,
        },
    )
    session.flush()
    return case


def archive_case(
    session: Session,
    *,
    case_id: uuid.UUID,
    expected_version: int,
    reason: str,
    request_id: str | None = None,
) -> InvestigationCase:
    clean_reason = reason.strip()
    if len(clean_reason) < 3:
        raise CaseServiceError(
            "A meaningful archival reason (at least 3 characters) is required.",
            status_code=422,
            error_code="ARCHIVE_REASON_REQUIRED",
        )
    case = get_case_or_404(session, case_id)
    _check_version(case, expected_version)
    if case.status == "ARCHIVED":
        raise CaseServiceError("Case is already archived.", status_code=409, error_code="ALREADY_ARCHIVED")

    prev = case.status
    case.previous_status = prev
    case.status = "ARCHIVED"
    case.archive_reason = clean_reason
    case.archived_at = _utcnow()
    case.version += 1
    case.updated_at = _utcnow()
    record_audit_event(
        session,
        case_id=case.id,
        event_type="case_archived",
        resource_type="investigation_case",
        resource_id=str(case.id),
        action="archive",
        request_id=request_id,
        metadata={
            "previous_status": prev,
            "new_status": "ARCHIVED",
            "reason": clean_reason,
            "version": case.version,
        },
    )
    session.flush()
    return case


def restore_case(
    session: Session,
    *,
    case_id: uuid.UUID,
    expected_version: int,
    reason: str | None = None,
    request_id: str | None = None,
) -> InvestigationCase:
    case = get_case_or_404(session, case_id)
    _check_version(case, expected_version)
    if case.status != "ARCHIVED":
        raise CaseServiceError(
            "Only archived cases can be restored.", status_code=409, error_code="NOT_ARCHIVED"
        )

    restored_to = (
        case.previous_status
        if case.previous_status in {"DRAFT", "COLLECTING_DOCUMENTS", "READY_FOR_ANALYSIS"}
        else "DRAFT"
    )
    case.status = restored_to
    case.archived_at = None
    case.archive_reason = None
    case.version += 1
    case.updated_at = _utcnow()
    record_audit_event(
        session,
        case_id=case.id,
        event_type="case_restored",
        resource_type="investigation_case",
        resource_id=str(case.id),
        action="restore",
        request_id=request_id,
        metadata={
            "previous_status": "ARCHIVED",
            "new_status": restored_to,
            "reason": (reason or "Restored from archive").strip(),
            "version": case.version,
        },
    )
    session.flush()
    return case


def add_parcel_reference(
    session: Session,
    *,
    case_id: uuid.UUID,
    payload: dict[str, Any],
    request_id: str | None = None,
) -> CaseParcelReference:
    case = get_case_or_404(session, case_id)
    if case.status == "ARCHIVED":
        raise CaseServiceError(
            "Cannot add parcel references to an archived case.", status_code=409, error_code="CASE_ARCHIVED"
        )
    case.version += 1
    row = _create_parcel_row(session, case.id, payload)
    session.flush()
    record_audit_event(
        session,
        case_id=case.id,
        event_type="parcel_added",
        resource_type="case_parcel_reference",
        resource_id=str(row.id),
        action="add_parcel",
        request_id=request_id,
        metadata={
            "survey_number": row.survey_number,
            "subdivision_number": row.subdivision_number,
            "village": row.village,
        },
    )
    session.flush()
    return row


def add_case_note(
    session: Session,
    *,
    case_id: uuid.UUID,
    category: str,
    content: str,
    request_id: str | None = None,
) -> CaseNote:
    if category not in NOTE_CATEGORIES:
        raise CaseServiceError(
            f"Invalid note category: {category}", status_code=422, error_code="INVALID_NOTE_CATEGORY"
        )
    clean = content.strip()
    if not clean:
        raise CaseServiceError("Note content cannot be empty.", status_code=422, error_code="EMPTY_NOTE")
    case = get_case_or_404(session, case_id)
    if case.status == "ARCHIVED":
        raise CaseServiceError("Restore before adding notes.", 409)
    case.version += 1
    note = CaseNote(
        investigation_case_id=case.id,
        category=category,
        content=clean,
        author_actor=LOCAL_DEV_ACTOR,
    )
    session.add(note)
    session.flush()
    record_audit_event(
        session,
        case_id=case.id,
        event_type="note_added",
        resource_type="case_note",
        resource_id=str(note.id),
        action="add_note",
        request_id=request_id,
        metadata={"category": category, "note_id": str(note.id)},
    )
    session.flush()
    return note


def list_case_notes(session: Session, case_id: uuid.UUID) -> list[CaseNote]:
    get_case_or_404(session, case_id)
    return list(
        session.execute(
            select(CaseNote)
            .where(CaseNote.investigation_case_id == case_id)
            .order_by(CaseNote.created_at.desc())
        ).scalars()
    )


def list_case_parcels(session: Session, case_id: uuid.UUID) -> list[CaseParcelReference]:
    get_case_or_404(session, case_id)
    return list(
        session.execute(
            select(CaseParcelReference)
            .where(CaseParcelReference.investigation_case_id == case_id)
            .order_by(CaseParcelReference.created_at.asc())
        ).scalars()
    )


def list_case_activity(session: Session, case_id: uuid.UUID) -> list[AuditEvent]:
    get_case_or_404(session, case_id)
    return list(
        session.execute(
            select(AuditEvent)
            .where(AuditEvent.investigation_case_id == case_id)
            .order_by(AuditEvent.timestamp.desc())
        ).scalars()
    )


def open_requests(session: Session, case_id: uuid.UUID) -> list[str]:
    requested = session.scalars(
        select(CaseNote.id).where(
            CaseNote.investigation_case_id == case_id, CaseNote.category == "document_request"
        )
    )
    resolved = set(
        session.scalars(
            select(AuditEvent.resource_id).where(
                AuditEvent.investigation_case_id == case_id, AuditEvent.event_type == "request_resolved"
            )
        )
    )
    return [str(i) for i in requested if str(i) not in resolved]


def compute_case_readiness(session: Session, case: InvestigationCase) -> dict[str, Any]:
    """Deterministic, non-LLM Investigation Preparation / Document Readiness calculation."""
    parcels = list(
        session.execute(
            select(CaseParcelReference).where(CaseParcelReference.investigation_case_id == case.id)
        ).scalars()
    )
    docs = list(
        session.execute(
            select(Document).where(Document.investigation_case_id == case.id, Document.archived_at.is_(None))
        ).scalars()
    )
    requests = open_requests(session, case.id)
    doc_requests = len(requests)

    expected_cats = EXPECTED_CATEGORIES_BY_TYPE.get(case.investigation_type, ("ownership_record",))
    present_cats = {d.document_type for d in docs}
    missing_cats = [c for c in expected_cats if c not in present_cats]
    compromised = set(
        session.scalars(
            select(DocumentVersion.document_id)
            .join(Document)
            .where(
                Document.investigation_case_id == case.id,
                DocumentVersion.version_number == Document.current_version_number,
                DocumentVersion.integrity_status.in_(["MISSING", "UNREADABLE", "CHECKSUM_MISMATCH"]),
            )
        )
    )
    failed_docs = [d for d in docs if d.processing_status == "FAILED_VALIDATION" or d.id in compromised]
    validated_docs = [d for d in docs if d.processing_status in {"VALIDATED", "AWAITING_PROCESSING"}]

    checks = [
        {
            "key": "title_provided",
            "label": "Investigation title provided",
            "completed": bool(case.title and case.title.strip()),
        },
        {
            "key": "purpose_provided",
            "label": "Investigation description/purpose provided",
            "completed": bool(case.description and case.description.strip()),
        },
        {
            "key": "jurisdiction_available",
            "label": "Jurisdiction (state and district) entered",
            "completed": bool(case.state and case.district),
        },
        {
            "key": "parcel_reference_available",
            "label": "At least one land or parcel reference entered",
            "completed": len(parcels) > 0,
        },
        {"key": "documents_uploaded", "label": "Supporting documents uploaded", "completed": len(docs) > 0},
        {
            "key": "documents_validated",
            "label": "All uploaded documents passed technical validation",
            "completed": len(docs) > 0 and len(failed_docs) == 0 and len(validated_docs) == len(docs),
        },
        {
            "key": "expected_categories_present",
            "label": f"Project-defined evidence categories represented ({', '.join(expected_cats)})",
            "completed": len(missing_cats) == 0,
        },
    ]

    checks.append({"key": "requests", "label": "No outstanding document requests", "completed": not requests})
    completed_items = [c for c in checks if c["completed"]]
    pending_items = [c for c in checks if not c["completed"]]
    total = len(checks)
    pct = round((len(completed_items) / total) * 100) if total else 0

    if len(docs) == 0:
        next_action = "Upload supporting land records in the Documents tab."
    elif len(failed_docs) > 0:
        next_action = "Replace or upload valid versions for documents that failed technical validation."
    elif missing_cats:
        next_action = f"Consider uploading missing illustrative categories: {', '.join(missing_cats)}."
    elif requests:
        next_action = "Review open document requests in Notes."
    elif pending_items:
        next_action = "Complete the pending case and parcel details."
    else:
        next_action = "Preparation complete. Review the evidence manually."

    return {
        "indicator_label": "Investigation Preparation (Document Readiness)",
        "disclaimer": (
            "Measures technical preparation against project-defined checklist items only. "
            "Does NOT indicate legal validity, ownership confidence, fraud probability, or AI accuracy."
        ),
        "readiness_percent": pct,
        "completed_count": len(completed_items),
        "total_count": total,
        "doc_count": len(docs),
        "parcel_count": len(parcels),
        "validation_failures": len(failed_docs),
        "document_request_notes": doc_requests,
        "open_request_ids": requests,
        "expected_categories": list(expected_cats),
        "missing_categories": missing_cats,
        "items": checks,
        "recommended_next_action": next_action,
    }


def get_operational_statistics(session: Session) -> dict[str, Any]:
    """Return real operational investigation counts (strictly excluding synthetic sandbox cases)."""
    base_filter = InvestigationCase.is_synthetic_sandbox.is_(False)
    total = session.execute(select(func.count(InvestigationCase.id)).where(base_filter)).scalar_one()
    draft = session.execute(
        select(func.count(InvestigationCase.id)).where(base_filter, InvestigationCase.status == "DRAFT")
    ).scalar_one()
    collecting = session.execute(
        select(func.count(InvestigationCase.id)).where(
            base_filter, InvestigationCase.status == "COLLECTING_DOCUMENTS"
        )
    ).scalar_one()
    ready = session.execute(
        select(func.count(InvestigationCase.id)).where(
            base_filter, InvestigationCase.status == "READY_FOR_ANALYSIS"
        )
    ).scalar_one()
    archived = session.execute(
        select(func.count(InvestigationCase.id)).where(base_filter, InvestigationCase.status == "ARCHIVED")
    ).scalar_one()
    active = total - archived
    op_docs = session.execute(
        select(func.count(Document.id))
        .join(InvestigationCase, Document.investigation_case_id == InvestigationCase.id)
        .where(InvestigationCase.is_synthetic_sandbox.is_(False))
    ).scalar_one()
    sandbox_count = session.execute(
        select(func.count(InvestigationCase.id)).where(InvestigationCase.is_synthetic_sandbox.is_(True))
    ).scalar_one()
    recent = list(
        session.execute(
            select(InvestigationCase)
            .where(base_filter, InvestigationCase.status != "ARCHIVED")
            .order_by(InvestigationCase.updated_at.desc())
            .limit(5)
        ).scalars()
    )
    return {
        "total_investigations": total,
        "active_investigations": active,
        "draft_investigations": draft,
        "collecting_documents_investigations": collecting,
        "ready_for_analysis_investigations": ready,
        "archived_investigations": archived,
        "uploaded_operational_documents": op_docs,
        "synthetic_sandbox_investigations": sandbox_count,
        "recent_investigations": recent,
    }


def create_research_sandbox_case(
    session: Session,
    *,
    dataset_case_id: str,
    settings: Settings,
    manifest_path: Path,
    dataset_root: Path,
    storage: StorageProvider,
    request_id: str | None = None,
) -> tuple[InvestigationCase, int]:
    """
    Create an isolated Synthetic Research Case from an approved dataset case.
    Strictly excludes ground truth, candidate discrepancies, and expected owner/entity answers.
    """
    from core.db.document_service import validate_document_bytes

    manifest = json.loads(manifest_path.read_text(encoding="utf8"))
    ds_docs = [
        d
        for d in manifest["documents"]
        if d["case_id"] == dataset_case_id
        and d["synthetic_status"] is True
        and d["approval_status"] == "guide_approved_synthetic"
        and d["dataset_version"] == manifest["dataset_version"]
    ]
    if len(ds_docs) != 5 or len({d["document_id"] for d in ds_docs}) != 5:
        raise CaseServiceError("Approved five-document case unavailable.", 404)
    ds_case = ds_docs[0]
    case_number = allocate_case_number(session)
    case = InvestigationCase(
        case_number=case_number,
        title=f"[Synthetic Research Case] {dataset_case_id} · {ds_case['state']}",
        description=(
            f"Controlled research replay created from approved synthetic dataset case {dataset_case_id} "
            f"(manifest v{manifest.get('dataset_version', '1.0.0')}). Ground truth and discrepancy labels excluded."
        ),
        investigation_type="land_acquisition",
        domain=ds_case.get("domain", "land_acquisition"),
        country="India",
        state=ds_case.get("state"),
        district=ds_case.get("district"),
        jurisdiction=ds_case.get("jurisdiction"),
        status="COLLECTING_DOCUMENTS",
        priority="MEDIUM",
        is_synthetic_sandbox=True,
        source_dataset_case_id=dataset_case_id,
        source_dataset_version=manifest.get("dataset_version", "1.0.0"),
        version=1,
    )
    session.add(case)
    session.flush()

    try:
        for d in ds_docs:
            src_path = (dataset_root / d["relative_path"]).resolve()
            if not src_path.is_relative_to((dataset_root / "BS/DATASET").resolve()):
                raise CaseServiceError("Invalid dataset path.", 422)
            raw = src_path.read_bytes()
            validate_document_bytes(
                filename=d["original_filename"],
                raw_bytes=raw,
                declared_content_type=d["mime_type"],
                settings=settings,
            )
            sha = hashlib.sha256(raw).hexdigest()
            if sha != d["checksum_sha256"]:
                raise CaseServiceError(
                    f"Source dataset checksum mismatch for {d['document_id']}.",
                    status_code=409,
                    error_code="SOURCE_CHECKSUM_MISMATCH",
                )
            doc_id = uuid.uuid4()
            ext = Path(d["original_filename"]).suffix.lower() or ".png"
            storage_key = f"sandbox/{case.id}/docs/{doc_id}/v1/{uuid.uuid4().hex}{ext}"
            store_evidence(session, storage, storage_key, raw, d["mime_type"])

            doc = Document(
                id=doc_id,
                investigation_case_id=case.id,
                document_type=d.get("document_type", "other"),
                classification_status="unclassified",
                original_filename=d["original_filename"],
                source_category="research_sandbox_replay",
                primary_language=d.get("primary_language"),
                jurisdiction=d.get("jurisdiction"),
                processing_status="VALIDATED",
                current_version_number=1,
                notes=f"Controlled replay of {d['document_id']} (ground-truth annotations excluded).",
            )
            session.add(doc)
            session.flush()

            ver = DocumentVersion(
                document_id=doc.id,
                investigation_case_id=case.id,
                version_number=1,
                storage_provider=storage.provider_id,
                storage_key=storage_key,
                checksum_sha256=sha,
                mime_type=d.get("mime_type", "image/png"),
                file_size_bytes=len(raw),
                page_count=d.get("page_count", 1),
                preprocessing_metadata={
                    "image_width": d.get("image_width"),
                    "image_height": d.get("image_height"),
                    "source_dataset_document_id": d["document_id"],
                    "validation_status": "VALIDATED",
                    "ground_truth_excluded": True,
                },
            )
            session.add(ver)

        record_audit_event(
            session,
            case_id=case.id,
            event_type="sandbox_case_created",
            resource_type="investigation_case",
            resource_id=str(case.id),
            action="create_sandbox",
            request_id=request_id,
            metadata={
                "source_dataset_case_id": dataset_case_id,
                "source_dataset_version": manifest.get("dataset_version", "1.0.0"),
                "imported_documents": len(ds_docs),
                "ground_truth_excluded": True,
            },
        )
        session.flush()
    except IntegrityError as exc:
        raise CaseServiceError(
            "Database constraint error creating sandbox case.", status_code=409, error_code="SANDBOX_CONFLICT"
        ) from exc

    return case, len(ds_docs)
