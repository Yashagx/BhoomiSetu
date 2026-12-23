"""PostgreSQL-backed integration tests for Phase 1C (schema, sync, integrity, concurrency & 20 policy checks)."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from core.db.financial_ledger import BudgetPolicyError, FinancialLedgerService
from core.db.models.claims import Claim, ClaimEvidenceLink, EvidenceReferenceRecord
from core.db.models.investigation import (
    Document,
    DocumentPage,
    DocumentVersion,
    Entity,
    EntityRelationship,
    InvestigationCase,
)
from core.db.models.ledger import AWSUsageLedger
from core.db.repositories import DatasetDBRepository, get_database_summary_counts
from core.db.session import build_engine, probe_database, session_scope
from scripts.sync_dataset_metadata import sync_dataset_metadata

TEST_DB_URL = os.getenv("BHOOMISETU_TEST_DATABASE_URL")
MIGRATE_TEST_URL = os.getenv("BHOOMISETU_TEST_MIGRATION_URL") or TEST_DB_URL

pytestmark = pytest.mark.skipif(
    not TEST_DB_URL,
    reason="Set BHOOMISETU_TEST_DATABASE_URL to run real PostgreSQL integration tests.",
)


@pytest.fixture(autouse=True)
def _clean_operational_and_ledger():
    assert TEST_DB_URL is not None
    from sqlalchemy.engine import make_url
    url = make_url(TEST_DB_URL)
    assert (url.host,url.port,url.database)==("127.0.0.1",5433,"bhoomisetu_test")
    # Wipe ONLY operational/test rows inside isolated bhoomisetu_test (never dev!)
    with session_scope(TEST_DB_URL) as s:
        s.execute(text("TRUNCATE TABLE claim_evidence_links, finding_evidence_links, verification_results, findings, events, claims, evidence_references, entity_relationships, land_parcels, entity_aliases, entities, document_pages, document_versions, documents, agent_executions, aws_usage_ledger, processing_jobs, investigation_cases, audit_events, financial_budget_state CASCADE"))
    yield


def test_probe_connected_and_bad_port():
    assert TEST_DB_URL is not None
    st, rev, _ = probe_database(TEST_DB_URL)
    assert st == "connected"
    assert rev is not None

    bad_st, _, _ = probe_database("postgresql+psycopg://bad:bad@127.0.0.1:59999/none", connect_timeout=1)
    assert bad_st == "disconnected"


def test_dataset_sync_idempotent_and_counts():
    assert TEST_DB_URL is not None
    r1 = sync_dataset_metadata(TEST_DB_URL, Path(__file__).resolve().parents[2])
    r2 = sync_dataset_metadata(TEST_DB_URL, Path(__file__).resolve().parents[2])
    assert r1["post_sync_checksums_verified"] == "25/25"
    assert r2["inserted"] == {"versions": 0, "cases": 0, "documents": 0}
    assert r2["unchanged"]["documents"] == 25

    with session_scope(TEST_DB_URL) as s:
        counts = get_database_summary_counts(s)
        assert counts["research_dataset_versions"] == 1
        assert counts["research_dataset_cases"] == 5
        assert counts["research_dataset_documents"] == 25
        assert counts["operational_investigation_cases"] == 0
        assert counts["operational_findings"] == 0
        assert counts["aws_usage_ledger_entries"] == 0

        repo = DatasetDBRepository(s)
        assert len(repo.list_dataset_documents(state="West Bengal")) == 5
        assert len(repo.list_dataset_documents(language="mr")) == 5


def test_relational_constraints_and_cross_case_rejection():
    assert TEST_DB_URL is not None
    with session_scope(TEST_DB_URL) as s:
        c1 = InvestigationCase(case_number="INV-A", title="Case A")
        c2 = InvestigationCase(case_number="INV-B", title="Case B")
        s.add_all([c1, c2])
        s.flush()

        e1 = Entity(investigation_case_id=c1.id, entity_type="PERSON", display_name="Owner One")
        e2 = Entity(investigation_case_id=c2.id, entity_type="PERSON", display_name="Owner Two")
        s.add_all([e1, e2])
        s.flush()

        # Cross-case entity relationship MUST fail via composite FK!
        s.add(EntityRelationship(
            investigation_case_id=c1.id,
            source_entity_id=e1.id,
            target_entity_id=e2.id,
            relationship_type="linked",
        ))
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()

    with session_scope(TEST_DB_URL) as s:
        c1 = InvestigationCase(case_number="INV-A2", title="Case A2")
        c2 = InvestigationCase(case_number="INV-B2", title="Case B2")
        s.add_all([c1, c2])
        s.flush()
        d1 = Document(investigation_case_id=c1.id, document_type="sale_deed", original_filename="a.png")
        d2 = Document(investigation_case_id=c2.id, document_type="patta", original_filename="b.png")
        s.add_all([d1, d2])
        s.flush()
        dv1 = DocumentVersion(document_id=d1.id, investigation_case_id=c1.id, version_number=1, storage_key="k1", checksum_sha256="a"*64, mime_type="image/png", file_size_bytes=10)
        dv2 = DocumentVersion(document_id=d2.id, investigation_case_id=c2.id, version_number=1, storage_key="k2", checksum_sha256="b"*64, mime_type="image/png", file_size_bytes=10)
        s.add_all([dv1, dv2])
        s.flush()

        # Duplicate page number blocked
        s.add_all([DocumentPage(document_version_id=dv1.id, page_number=1), DocumentPage(document_version_id=dv1.id, page_number=1)])
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()

    # Conflicting claims preserved independently + cross-case evidence rejected
    with session_scope(TEST_DB_URL) as s:
        c1 = InvestigationCase(case_number="INV-C1", title="C1")
        c2 = InvestigationCase(case_number="INV-C2", title="C2")
        s.add_all([c1, c2])
        s.flush()
        e1 = Entity(investigation_case_id=c1.id, entity_type="LAND_PARCEL", display_name="Parcel 1")
        d2 = Document(investigation_case_id=c2.id, document_type="patta", original_filename="b.png")
        s.add_all([e1, d2])
        s.flush()
        dv2 = DocumentVersion(document_id=d2.id, investigation_case_id=c2.id, version_number=1, storage_key="k2b", checksum_sha256="c"*64, mime_type="image/png", file_size_bytes=10)
        s.add(dv2)
        s.flush()
        ev2 = EvidenceReferenceRecord(investigation_case_id=c2.id, document_version_id=dv2.id, source_checksum="c"*64)
        cl_a = Claim(investigation_case_id=c1.id, subject_entity_id=e1.id, predicate="recorded_owner", raw_value="Owner A")
        cl_b = Claim(investigation_case_id=c1.id, subject_entity_id=e1.id, predicate="recorded_owner", raw_value="Owner B")
        s.add_all([ev2, cl_a, cl_b])
        s.flush()
        assert s.execute(select(func.count(Claim.id))).scalar_one() == 2

        s.add(ClaimEvidenceLink(investigation_case_id=c1.id, claim_id=cl_a.id, evidence_reference_id=ev2.id))
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()


def test_invalid_confidence_and_negative_cost_rejected():
    assert TEST_DB_URL is not None
    with session_scope(TEST_DB_URL) as s:
        c = InvestigationCase(case_number="INV-BAD", title="Bad")
        s.add(c)
        s.flush()
        s.add(Entity(investigation_case_id=c.id, entity_type="PERSON", display_name="X", confidence=Decimal("1.5")))
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()

    with session_scope(TEST_DB_URL) as s:
        s.add(AWSUsageLedger(operation_id="op-neg", idempotency_key="ik-neg", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal(-1)))
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()


def test_financial_policy_all_20_scenarios():
    assert TEST_DB_URL is not None
    svc = FinancialLedgerService()
    with session_scope(TEST_DB_URL) as s:
        # 1. Zero-cost mock
        r0 = svc.reserve_operation(s, operation_id="op-mock-0", idempotency_key="ik-0", service_name="mock", operation_type="test", estimated_cost_usd=Decimal(0), pricing_version="v0", execution_mode="mock")
        assert r0.status == "EXECUTED" and r0.reserved_cost_usd == 0

        # 2. Normal charge reservation + 17. Settlement
        r1 = svc.reserve_operation(s, operation_id="op-1", idempotency_key="ik-1", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal("10.00"), pricing_version="p1", execution_mode="simulated")
        assert r1.status == "RESERVED"
        # 3 & 4. Duplicate op_id & idempotency_key return original row without double charge
        r1_dup = svc.reserve_operation(s, operation_id="op-1", idempotency_key="ik-1-alt", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal("10.00"), pricing_version="p1", execution_mode="simulated")
        assert r1_dup.id == r1.id
        r1_idem = svc.reserve_operation(s, operation_id="op-1-alt", idempotency_key="ik-1", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal("10.00"), pricing_version="p1", execution_mode="simulated")
        assert r1_idem.id == r1.id

        # 6 & 7. Negative cost & missing pricing rejected
        with pytest.raises(BudgetPolicyError):
            svc.reserve_operation(s, operation_id="op-bad1", idempotency_key="ik-b1", service_name="bedrock", operation_type="x", estimated_cost_usd=Decimal("-0.5"), pricing_version="p1")
        with pytest.raises(BudgetPolicyError):
            svc.reserve_operation(s, operation_id="op-bad2", idempotency_key="ik-b2", service_name="bedrock", operation_type="x", estimated_cost_usd=None, pricing_version="p1")
        with pytest.raises(BudgetPolicyError):
            svc.reserve_operation(s, operation_id="op-bad3", idempotency_key="ik-b3", service_name="bedrock", operation_type="x", estimated_cost_usd=Decimal("1.0"), pricing_version=None)

        # 8. Suspended cloud execution blocks real_aws
        rr = svc.reserve_operation(s, operation_id="op-real-blocked", idempotency_key="ik-rb", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal("1.0"), pricing_version="p1", execution_mode="real_aws")
        assert rr.status == "REJECTED"

        # 16. Settle retry without double charge
        s1 = svc.settle_operation(s, operation_id="op-1", actual_cost_usd=Decimal("8.00"))
        s2 = svc.settle_operation(s, operation_id="op-1", actual_cost_usd=Decimal("8.00"))
        assert s1.status == "EXECUTED" and s2.actual_cost_usd == Decimal("8.00")

        # 9-14. Threshold stages ($30, $60, $90, $105, $110, $120)
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("22.00"), execution_mode="simulated").threshold_stage == "INFO_CHECKPOINT_30"
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("52.00"), execution_mode="simulated").threshold_stage == "EXPENDITURE_REVIEW_60"
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("82.00"), execution_mode="simulated").threshold_stage == "RESTRICT_NON_ESSENTIAL_90"
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("97.00"), execution_mode="simulated", is_optional_experiment=True).allowed is False
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("103.00"), execution_mode="simulated").allowed is False
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("115.00"), execution_mode="simulated").allowed is False

        # 15. Protected $80 reserve enforcement (balance = $85 -> cannot spend $10)
        assert svc.evaluate_operation(s, estimated_cost_usd=Decimal("10.00"), execution_mode="simulated", verified_account_balance_usd=Decimal("85.00")).threshold_stage == "PROTECTED_RESERVE_AT_RISK"

        # 18. Unknown outcome holds reservation (cannot release)
        svc.reserve_operation(s, operation_id="op-unk", idempotency_key="ik-unk", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal("5.00"), pricing_version="p1", execution_mode="simulated")
        svc.mark_unknown_outcome(s, operation_id="op-unk", note="Network timeout")
        with pytest.raises(BudgetPolicyError):
            svc.release_verified_cancellation(s, operation_id="op-unk", reason="attempt")

        # 19. Verified cancellation releases reservation
        svc.reserve_operation(s, operation_id="op-can", idempotency_key="ik-can", service_name="bedrock", operation_type="invoke", estimated_cost_usd=Decimal("4.00"), pricing_version="p1", execution_mode="simulated")
        rel = svc.release_verified_cancellation(s, operation_id="op-can", reason="Aborted before HTTP call")
        assert rel.status == "RELEASED" and rel.reserved_cost_usd == 0

        # 20. Simulated entries excluded from real_aws_ledger_actual_usd
        summary = svc.get_budget_summary(s)
        assert Decimal(summary["real_aws_ledger_actual_usd"]) == Decimal(0)


def test_concurrent_budget_reservations_never_exceed_limit():
    """Spawn 8 parallel threads each requesting $30 against the $110 cutoff -> at most 3 succeed!"""
    assert TEST_DB_URL is not None
    svc = FinancialLedgerService()
    with session_scope(TEST_DB_URL) as s:
        svc.ensure_budget_state(s)

    def worker(i: int) -> str:
        with session_scope(TEST_DB_URL) as s:
            row = svc.reserve_operation(
                s,
                operation_id=f"conc-{i}",
                idempotency_key=f"conc-ik-{i}",
                service_name="bedrock",
                operation_type="stress",
                estimated_cost_usd=Decimal("30.00"),
                pricing_version="conc-v1",
                execution_mode="simulated",
            )
            return row.status

    with ThreadPoolExecutor(max_workers=8) as ex:
        statuses = list(ex.map(worker, range(8)))

    assert statuses.count("RESERVED") == 3
    assert statuses.count("REJECTED") == 5
    with session_scope(TEST_DB_URL) as s:
        state = svc.ensure_budget_state(s)
        assert state.active_reserved_usd == Decimal("90.000000")
        assert state.active_reserved_usd <= Decimal("110.000000")


def test_engine_table_inventory_all_23():
    assert TEST_DB_URL is not None
    eng = build_engine(TEST_DB_URL)
    try:
        with eng.connect() as conn:
            tables = {
                r[0]
                for r in conn.execute(
                    text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                ).fetchall()
            }
        expected = {
            "dataset_versions", "dataset_cases", "dataset_documents",
            "investigation_cases", "documents", "document_versions", "document_pages",
            "entities", "entity_aliases", "land_parcels", "entity_relationships",
            "claims", "evidence_references", "claim_evidence_links",
            "events", "findings", "finding_evidence_links", "verification_results",
            "processing_jobs", "agent_executions", "aws_usage_ledger",
            "financial_budget_state", "audit_events",
        }
        assert expected.issubset(tables)
    finally:
        eng.dispose()
