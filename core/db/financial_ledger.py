"""Atomic transactional AWS financial usage ledger & budget guard service (exact Decimal)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.models.ledger import AuditEvent, AWSUsageLedger, FinancialBudgetState

THRESHOLD_INFO_USD = Decimal("30.00")
THRESHOLD_REVIEW_USD = Decimal("60.00")
THRESHOLD_RESTRICT_USD = Decimal("90.00")
THRESHOLD_OPTIONAL_OFF_USD = Decimal("105.00")
THRESHOLD_SUSPEND_USD = Decimal("110.00")
HARD_CAP_USD = Decimal("120.00")
PROTECTED_RESERVE_USD = Decimal("80.00")

ExecutionMode = Literal["mock", "simulated", "real_aws"]


class BudgetPolicyError(ValueError):
    """Raised when an operation violates financial safety, pricing, or idempotency rules."""


class BudgetEvaluation(BaseModel):
    allowed: bool
    threshold_stage: str
    reason: str
    projected_total_usd: str
    remaining_before_suspend_usd: str
    remaining_inside_cap_usd: str


class FinancialLedgerService:
    """Application-level cost-control ledger.

    NOTE: Application-level reservations cannot guarantee an account-wide AWS billing limit
    against manual console actions or delayed AWS billing. Always reconcile with Billing Console.
    """

    def __init__(self, state_id: str = "bhoomisetu_primary") -> None:
        self.state_id = state_id

    def ensure_budget_state(
        self,
        session: Session,
        *,
        cloud_execution_enabled: bool = False,
    ) -> FinancialBudgetState:
        state = session.get(FinancialBudgetState, self.state_id)
        if state is None:
            state = FinancialBudgetState(
                id=self.state_id,
                project_budget_usd=HARD_CAP_USD,
                protected_reserve_usd=PROTECTED_RESERVE_USD,
                out_of_pocket_allowed_usd=Decimal("0.0000"),
                suspension_threshold_usd=THRESHOLD_SUSPEND_USD,
                committed_actual_usd=Decimal("0.000000"),
                active_reserved_usd=Decimal("0.000000"),
                cloud_execution_enabled=cloud_execution_enabled,
                live_billing_reconciliation_status="pending_live_aws_billing_reconciliation",
            )
            session.add(state)
            session.flush()
        return state

    @staticmethod
    def _stage_for(projected: Decimal) -> str:
        if projected >= HARD_CAP_USD:
            return "EXCEEDS_HARD_CAP_120"
        if projected >= THRESHOLD_SUSPEND_USD:
            return "SUSPEND_CHARGEABLE_110"
        if projected >= THRESHOLD_OPTIONAL_OFF_USD:
            return "OPTIONAL_OFF_105"
        if projected >= THRESHOLD_RESTRICT_USD:
            return "RESTRICT_NON_ESSENTIAL_90"
        if projected >= THRESHOLD_REVIEW_USD:
            return "EXPENDITURE_REVIEW_60"
        if projected >= THRESHOLD_INFO_USD:
            return "INFO_CHECKPOINT_30"
        return "NORMAL"

    def evaluate_operation(
        self,
        session: Session,
        *,
        estimated_cost_usd: Decimal,
        execution_mode: ExecutionMode,
        verified_account_balance_usd: Decimal | None = None,
        is_optional_experiment: bool = False,
    ) -> BudgetEvaluation:
        state = self.ensure_budget_state(session)
        if estimated_cost_usd < 0:
            raise BudgetPolicyError("Estimated cost cannot be negative.")

        if execution_mode == "mock" and estimated_cost_usd == 0:
            rem_susp = max(Decimal(0), state.suspension_threshold_usd - state.committed_actual_usd - state.active_reserved_usd)
            rem_cap = max(Decimal(0), state.project_budget_usd - state.committed_actual_usd - state.active_reserved_usd)
            return BudgetEvaluation(
                allowed=True,
                threshold_stage="NORMAL",
                reason="Zero-cost mock operation permitted.",
                projected_total_usd=str(state.committed_actual_usd + state.active_reserved_usd),
                remaining_before_suspend_usd=str(rem_susp),
                remaining_inside_cap_usd=str(rem_cap),
            )

        if execution_mode == "real_aws" and not state.cloud_execution_enabled:
            return BudgetEvaluation(
                allowed=False,
                threshold_stage="CLOUD_DISABLED",
                reason="Cloud execution is suspended (AWS_EXECUTION_ENABLED=false).",
                projected_total_usd=str(state.committed_actual_usd + state.active_reserved_usd + estimated_cost_usd),
                remaining_before_suspend_usd=str(max(Decimal(0), state.suspension_threshold_usd - state.committed_actual_usd - state.active_reserved_usd)),
                remaining_inside_cap_usd=str(max(Decimal(0), state.project_budget_usd - state.committed_actual_usd - state.active_reserved_usd)),
            )

        projected = state.committed_actual_usd + state.active_reserved_usd + estimated_cost_usd
        stage = self._stage_for(projected)
        rem_susp = max(Decimal(0), state.suspension_threshold_usd - (state.committed_actual_usd + state.active_reserved_usd))
        rem_cap = max(Decimal(0), state.project_budget_usd - (state.committed_actual_usd + state.active_reserved_usd))

        if (
            verified_account_balance_usd is not None
            and (verified_account_balance_usd - state.active_reserved_usd - estimated_cost_usd) < state.protected_reserve_usd
        ):
            return BudgetEvaluation(
                allowed=False,
                threshold_stage="PROTECTED_RESERVE_AT_RISK",
                reason="Operation would breach the protected USD 80.00 credit reserve.",
                projected_total_usd=str(projected),
                remaining_before_suspend_usd=str(rem_susp),
                remaining_inside_cap_usd=str(rem_cap),
            )

        if projected > state.project_budget_usd:
            return BudgetEvaluation(
                allowed=False,
                threshold_stage=stage,
                reason="Operation would exceed the USD 120.00 cumulative project ceiling.",
                projected_total_usd=str(projected),
                remaining_before_suspend_usd=str(rem_susp),
                remaining_inside_cap_usd=str(rem_cap),
            )
        if projected > state.suspension_threshold_usd:
            return BudgetEvaluation(
                allowed=False,
                threshold_stage=stage,
                reason="Operation blocked at USD 110.00 suspension threshold (USD 10 billing-lag buffer preserved).",
                projected_total_usd=str(projected),
                remaining_before_suspend_usd=str(rem_susp),
                remaining_inside_cap_usd=str(rem_cap),
            )
        if is_optional_experiment and projected >= THRESHOLD_OPTIONAL_OFF_USD:
            return BudgetEvaluation(
                allowed=False,
                threshold_stage=stage,
                reason="Optional cloud experiments are disabled at/above USD 105.00.",
                projected_total_usd=str(projected),
                remaining_before_suspend_usd=str(rem_susp),
                remaining_inside_cap_usd=str(rem_cap),
            )

        return BudgetEvaluation(
            allowed=True,
            threshold_stage=stage,
            reason="Within authorized budget envelope.",
            projected_total_usd=str(projected),
            remaining_before_suspend_usd=str(rem_susp),
            remaining_inside_cap_usd=str(rem_cap),
        )

    def reserve_operation(
        self,
        session: Session,
        *,
        operation_id: str,
        idempotency_key: str,
        service_name: str,
        operation_type: str,
        estimated_cost_usd: Decimal | None,
        pricing_version: str | None,
        execution_mode: ExecutionMode = "simulated",
        region: str = "ap-south-1",
        model_identifier: str | None = None,
        verified_account_balance_usd: Decimal | None = None,
        is_optional_experiment: bool = False,
        track_in_live_budget: bool = True,
    ) -> AWSUsageLedger:
        """Atomically reserve budget using SELECT ... FOR UPDATE row locking."""
        if estimated_cost_usd is None:
            raise BudgetPolicyError("Pricing estimate is required for chargeable reservations.")
        if estimated_cost_usd < 0:
            raise BudgetPolicyError("Negative cost values are prohibited.")
        if estimated_cost_usd > 0 and not pricing_version:
            raise BudgetPolicyError("pricing_version is required for non-zero cost operations.")

        # Idempotency check BEFORE locking or charging again
        existing = session.execute(
            select(AWSUsageLedger).where(
                (AWSUsageLedger.operation_id == operation_id)
                | (AWSUsageLedger.idempotency_key == idempotency_key)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        # Acquire row-level exclusive lock so concurrent callers serialize safely
        state = session.execute(
            select(FinancialBudgetState)
            .where(FinancialBudgetState.id == self.state_id)
            .with_for_update()
        ).scalar_one_or_none()
        if state is None:
            state = self.ensure_budget_state(session)
            session.flush()
            state = session.execute(
                select(FinancialBudgetState)
                .where(FinancialBudgetState.id == self.state_id)
                .with_for_update()
            ).scalar_one()

        ev = self.evaluate_operation(
            session,
            estimated_cost_usd=estimated_cost_usd,
            execution_mode=execution_mode,
            verified_account_balance_usd=verified_account_balance_usd,
            is_optional_experiment=is_optional_experiment,
        )

        # Simulated test entries do NOT mutate real live committed_actual_usd unless caller opts in for isolated tests
        affects_budget = track_in_live_budget and execution_mode != "mock"
        if not ev.allowed:
            entry = AWSUsageLedger(
                operation_id=operation_id,
                idempotency_key=idempotency_key,
                service_name=service_name,
                region=region,
                model_identifier=model_identifier,
                operation_type=operation_type,
                estimated_cost_usd=estimated_cost_usd,
                reserved_cost_usd=Decimal(0),
                actual_cost_usd=Decimal(0),
                pricing_version=pricing_version,
                execution_mode=execution_mode,
                status="REJECTED",
                notes=ev.reason,
            )
            session.add(entry)
            session.add(
                AuditEvent(
                    event_type="budget_rejection",
                    actor_type="cost_guard",
                    resource_type="aws_usage_ledger",
                    resource_id=operation_id,
                    action="reject",
                    sanitized_metadata={"stage": ev.threshold_stage, "mode": execution_mode},
                )
            )
            session.flush()
            return entry

        reserved = estimated_cost_usd if affects_budget else Decimal(0)
        if affects_budget:
            state.active_reserved_usd += reserved

        entry = AWSUsageLedger(
            operation_id=operation_id,
            idempotency_key=idempotency_key,
            service_name=service_name,
            region=region,
            model_identifier=model_identifier,
            operation_type=operation_type,
            estimated_cost_usd=estimated_cost_usd,
            reserved_cost_usd=reserved,
            actual_cost_usd=Decimal(0),
            pricing_version=pricing_version,
            execution_mode=execution_mode,
            status="EXECUTED" if execution_mode == "mock" and estimated_cost_usd == 0 else "RESERVED",
        )
        session.add(entry)
        session.flush()
        return entry

    def settle_operation(
        self,
        session: Session,
        *,
        operation_id: str,
        actual_cost_usd: Decimal,
        input_tokens: int = 0,
        output_tokens: int = 0,
        page_count: int = 0,
        reconciled: bool = False,
    ) -> AWSUsageLedger:
        if actual_cost_usd < 0:
            raise BudgetPolicyError("Actual cost cannot be negative.")
        entry = session.execute(
            select(AWSUsageLedger).where(AWSUsageLedger.operation_id == operation_id).with_for_update()
        ).scalar_one()
        if entry.status in ("EXECUTED", "RECONCILED"):
            return entry  # idempotent settle

        state = session.execute(
            select(FinancialBudgetState)
            .where(FinancialBudgetState.id == self.state_id)
            .with_for_update()
        ).scalar_one()

        if entry.reserved_cost_usd > 0:
            state.active_reserved_usd = max(Decimal(0), state.active_reserved_usd - entry.reserved_cost_usd)
            state.committed_actual_usd += actual_cost_usd
        entry.actual_cost_usd = actual_cost_usd
        entry.input_tokens = input_tokens
        entry.output_tokens = output_tokens
        entry.page_count = page_count
        entry.status = "RECONCILED" if reconciled else "EXECUTED"
        if reconciled:
            entry.reconciled_at = datetime.now(UTC)
        session.flush()
        return entry

    def mark_unknown_outcome(self, session: Session, *, operation_id: str, note: str) -> AWSUsageLedger:
        """Retain reservation when provider outcome is unknown so budget is never over-committed."""
        entry = session.execute(
            select(AWSUsageLedger).where(AWSUsageLedger.operation_id == operation_id).with_for_update()
        ).scalar_one()
        entry.status = "UNKNOWN_OUTCOME"
        entry.notes = note
        session.flush()
        return entry

    def release_verified_cancellation(self, session: Session, *, operation_id: str, reason: str) -> AWSUsageLedger:
        """Release reservation ONLY for a verified cancellation (never for unknown outcomes)."""
        entry = session.execute(
            select(AWSUsageLedger).where(AWSUsageLedger.operation_id == operation_id).with_for_update()
        ).scalar_one()
        if entry.status == "UNKNOWN_OUTCOME":
            raise BudgetPolicyError("Cannot release reservation while provider outcome is UNKNOWN_OUTCOME.")
        if entry.status == "RELEASED":
            return entry
        state = session.execute(
            select(FinancialBudgetState)
            .where(FinancialBudgetState.id == self.state_id)
            .with_for_update()
        ).scalar_one()
        if entry.reserved_cost_usd > 0:
            state.active_reserved_usd = max(Decimal(0), state.active_reserved_usd - entry.reserved_cost_usd)
        entry.reserved_cost_usd = Decimal(0)
        entry.status = "RELEASED"
        entry.notes = reason
        session.flush()
        return entry

    def get_budget_summary(self, session: Session) -> dict:
        state = self.ensure_budget_state(session)
        # Only count real_aws rows toward live actuals reported to users (keep simulated separate!)
        real_actual = sum(
            (r.actual_cost_usd for r in session.execute(
                select(AWSUsageLedger).where(AWSUsageLedger.execution_mode == "real_aws")
            ).scalars()),
            Decimal(0),
        )
        used = state.committed_actual_usd + state.active_reserved_usd
        rem_suspend = max(Decimal(0), state.suspension_threshold_usd - used)
        rem_cap = max(Decimal(0), state.project_budget_usd - used)
        return {
            "project_budget_usd": float(state.project_budget_usd),
            "protected_reserve_usd": float(state.protected_reserve_usd),
            "out_of_pocket_allowed_usd": float(state.out_of_pocket_allowed_usd),
            "suspension_threshold_usd": float(state.suspension_threshold_usd),
            "cloud_execution_enabled": state.cloud_execution_enabled,
            "application_recorded_actual_usd": str(state.committed_actual_usd),
            "real_aws_ledger_actual_usd": str(real_actual),
            "active_reserved_usd": str(state.active_reserved_usd),
            "remaining_before_suspend_usd": str(rem_suspend),
            "remaining_inside_cap_usd": str(rem_cap),
            "threshold_stage": self._stage_for(used),
            "live_billing_reconciliation_status": "Live AWS billing reconciliation pending",
            "disclaimer": (
                "Application-level ledger values are NOT verified account-wide AWS billing figures."
            ),
        }
