"""phase5c_investigation_reports

Revision ID: c9d7e8f0a1b2
Revises: b8c6d7e9f0a1
Create Date: 2026-12-23 23:12:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c9d7e8f0a1b2"
down_revision: str | None = "b8c6d7e9f0a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "investigation_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("report_number", sa.String(length=64), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(length=64), nullable=False),
        sa.Column("eligibility_policy_version", sa.String(length=64), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("source_run_refs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("executive_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("citation_validation", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('DRAFT','PARTIAL','VERIFIED_BRIEF','STALE','SUPERSEDED')", name=op.f("ck_investigation_reports_valid_inv_report_status")),
        sa.ForeignKeyConstraint(["investigation_case_id"], ["investigation_cases.id"], name=op.f("fk_investigation_reports_investigation_case_id_investigation_cases"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investigation_reports")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_inv_report_case"),
        sa.UniqueConstraint("investigation_case_id", "version_number", name="uq_inv_report_case_version"),
    )
    for col in ("content_hash", "input_fingerprint", "investigation_case_id", "report_number", "review_status", "status"):
        op.create_index(op.f(f"ix_investigation_reports_{col}"), "investigation_reports", [col], unique=False)

    op.create_table(
        "investigation_report_reviews",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('ACKNOWLEDGE','APPROVE_INTERNAL_BRIEF','REQUEST_REVISIONS','FLAG_STALE','REOPEN')",
            name=op.f("ck_investigation_report_reviews_valid_report_review_action"),
        ),
        sa.ForeignKeyConstraint(["report_id", "investigation_case_id"], ["investigation_reports.id", "investigation_reports.investigation_case_id"], name="fk_report_review_report_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investigation_report_reviews")),
    )
    for col in ("investigation_case_id", "report_id"):
        op.create_index(op.f(f"ix_investigation_report_reviews_{col}"), "investigation_report_reviews", [col], unique=False)

    op.create_table(
        "investigation_report_actions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action_key", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("linked_finding_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("linked_document_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_link", sa.String(length=256), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["report_id", "investigation_case_id"], ["investigation_reports.id", "investigation_reports.investigation_case_id"], name="fk_report_action_report_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investigation_report_actions")),
    )
    for col in ("investigation_case_id", "report_id", "status"):
        op.create_index(op.f(f"ix_investigation_report_actions_{col}"), "investigation_report_actions", [col], unique=False)


def downgrade() -> None:
    op.drop_table("investigation_report_actions")
    op.drop_table("investigation_report_reviews")
    op.drop_table("investigation_reports")
