"""Safe database status, metadata summary, budget safeguards, and dataset sync status endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends

from core.configuration.settings import Settings
from core.db.financial_ledger import FinancialLedgerService
from core.db.repositories import DatasetDBRepository, get_database_summary_counts
from core.db.session import probe_database, session_scope

SettingsDep = Annotated[Settings, Depends(get_settings)]

db_router = APIRouter(prefix="/api/v1", tags=["database"])


@db_router.get("/system/database/status", summary="Safe PostgreSQL connectivity and migration status")
def database_status(settings: SettingsDep) -> dict[str, Any]:
    state, rev, detail = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    persistence_mode = "postgresql" if state == "connected" else "manifest_readonly_fallback"
    return {
        "technology": "PostgreSQL 16",
        "status": state,
        "migration_status": "up_to_date" if state == "connected" else ("pending" if state == "migration_pending" else "unavailable"),
        "schema_revision": rev,
        "persistence_mode": persistence_mode,
        "detail": detail,
    }


@db_router.get("/system/database/summary", summary="Non-sensitive table counts (research vs operational)")
def database_summary(settings: SettingsDep) -> dict[str, Any]:
    state, rev, detail = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    if state != "connected" or not settings.DATABASE_URL:
        return {
            "status": state,
            "schema_revision": rev,
            "detail": detail,
            "counts": None,
        }
    with session_scope(settings.DATABASE_URL) as session:
        counts = get_database_summary_counts(session)
    return {
        "status": "connected",
        "schema_revision": rev,
        "detail": "Live aggregate counts retrieved safely.",
        "counts": counts,
    }


@db_router.get("/system/budget/summary", summary="Application-level AWS financial safeguards summary")
def budget_summary(settings: SettingsDep) -> dict[str, Any]:
    state, _, _ = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    if state != "connected" or not settings.DATABASE_URL:
        return {
            "source": "policy_defaults_db_unavailable",
            "project_budget_usd": settings.AWS_PROJECT_BUDGET_USD,
            "protected_reserve_usd": settings.AWS_PROTECTED_RESERVE_USD,
            "out_of_pocket_allowed_usd": 0.0,
            "suspension_threshold_usd": 110.0,
            "cloud_execution_enabled": settings.AWS_EXECUTION_ENABLED,
            "application_recorded_actual_usd": "0.000000",
            "active_reserved_usd": "0.000000",
            "remaining_before_suspend_usd": "110.000000",
            "remaining_inside_cap_usd": "120.000000",
            "threshold_stage": "NORMAL",
            "live_billing_reconciliation_status": "Live AWS billing reconciliation pending",
            "disclaimer": "Application-level ledger values are NOT verified account-wide AWS billing figures.",
        }
    with session_scope(settings.DATABASE_URL) as session:
        summary = FinancialLedgerService().get_budget_summary(session)
        summary["source"] = "postgresql_ledger"
        return summary


@db_router.get("/datasets/sync/status", summary="Research dataset synchronization status")
def dataset_sync_status(settings: SettingsDep) -> dict[str, Any]:
    state, _, detail = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    if state != "connected" or not settings.DATABASE_URL:
        return {
            "database_status": state,
            "persistence_mode": "manifest_readonly_fallback",
            "synced": False,
            "detail": detail,
            "active_dataset_version": None,
            "dataset_cases_count": 0,
            "dataset_documents_count": 0,
            "last_synced_at": None,
        }
    with session_scope(settings.DATABASE_URL) as session:
        sync = DatasetDBRepository(session).get_sync_status()
        sync["database_status"] = "connected"
        sync["persistence_mode"] = "postgresql"
        return sync
