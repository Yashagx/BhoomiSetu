"""Phase 6B.1 fail-closed cloud readiness, credit safety, and Decimal cost-estimation unit tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from core.cloud import (
    CloudExecutionPolicy,
    CloudReadinessService,
    CreditEligibility,
    PricingSnapshot,
    build_default_cost_estimates,
)


def _fresh_credit(remaining: str = "200.00", services: list[str] | None = None) -> CreditEligibility:
    now = datetime.now(UTC)
    return CreditEligibility(
        remaining_credits_usd=Decimal(remaining),
        verified_at=now,
        expires_at=now + timedelta(days=90),
        eligible_services=services if services is not None else ["bedrock", "s3"],
        source="manual_console_observation",
    )


def _nova_micro() -> PricingSnapshot:
    return PricingSnapshot(
        model_id="amazon.nova-micro-v1:0",
        input_usd_per_1m_tokens=Decimal("0.035"),
        output_usd_per_1m_tokens=Decimal("0.140"),
    )


def test_disabled_by_default_blocks_without_network() -> None:
    svc = CloudReadinessService()
    res = svc.preflight(
        service_id="bedrock",
        credit=_fresh_credit(),
        pricing=_nova_micro(),
        input_tokens=700,
        max_output_tokens=360,
    )
    assert res.allowed is False
    assert res.status == "DISABLED"
    assert any("AWS_EXECUTION_ENABLED=false" in b for b in res.blockers)


def test_missing_stale_and_expired_credits_block() -> None:
    svc = CloudReadinessService(CloudExecutionPolicy(aws_execution_enabled=True))
    now = datetime.now(UTC)

    missing = svc.preflight(service_id="bedrock", credit=CreditEligibility(), pricing=_nova_micro(), input_tokens=100, max_output_tokens=100, now=now)
    assert not missing.allowed

    stale_c = _fresh_credit()
    stale_c.verified_at = now - timedelta(hours=48)
    stale = svc.preflight(service_id="bedrock", credit=stale_c, pricing=_nova_micro(), input_tokens=100, max_output_tokens=100, now=now)
    assert not stale.allowed
    assert stale.status == "STALE_VERIFICATION"

    exp_c = _fresh_credit()
    exp_c.expires_at = now - timedelta(days=1)
    exp = svc.preflight(service_id="bedrock", credit=exp_c, pricing=_nova_micro(), input_tokens=100, max_output_tokens=100, now=now)
    assert not exp.allowed
    assert any("expired" in b.lower() for b in exp.blockers)


def test_unknown_pricing_and_ineligible_service_block() -> None:
    svc = CloudReadinessService(CloudExecutionPolicy(aws_execution_enabled=True))
    no_price = svc.preflight(service_id="bedrock", credit=_fresh_credit(), pricing=None, input_tokens=500, max_output_tokens=200)
    assert not no_price.allowed
    assert any("UNKNOWN" in b for b in no_price.blockers)

    inelig = svc.preflight(service_id="bedrock", credit=_fresh_credit(services=["s3"]), pricing=_nova_micro(), input_tokens=500, max_output_tokens=200)
    assert not inelig.allowed
    assert any("not confirmed eligible" in b for b in inelig.blockers)


def test_reserve_ceiling_and_suspension_enforced() -> None:
    svc = CloudReadinessService(CloudExecutionPolicy(aws_execution_enabled=True))

    breach_reserve = svc.preflight(
        service_id="bedrock",
        credit=_fresh_credit(remaining="80.00"),
        pricing=_nova_micro(),
        input_tokens=1000,
        max_output_tokens=1000,
    )
    assert not breach_reserve.allowed
    assert any("reserve" in b.lower() for b in breach_reserve.blockers)

    breach_susp = svc.preflight(
        service_id="bedrock",
        credit=_fresh_credit(remaining="200.00"),
        pricing=_nova_micro(),
        input_tokens=1000,
        max_output_tokens=1000,
        committed_actual_usd=Decimal("110.00"),
    )
    assert not breach_susp.allowed
    assert any("suspension threshold" in b.lower() for b in breach_susp.blockers)

    ok = svc.preflight(
        service_id="bedrock",
        credit=_fresh_credit(remaining="200.00"),
        pricing=_nova_micro(),
        input_tokens=700,
        max_output_tokens=360,
        requests=5,
    )
    assert ok.allowed is True
    assert ok.status == "READY_FOR_CONTROLLED_PILOT"


def test_cost_estimates_scenarios_a_through_g() -> None:
    ests = build_default_cost_estimates()
    assert [e["scenario"] for e in ests] == ["A", "B", "C", "D", "E", "F", "G"]
    for e in ests:
        assert Decimal(e["worst_case_cost_usd"]) >= Decimal(e["estimated_cost_usd"])
