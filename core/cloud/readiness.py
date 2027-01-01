"""Pure local, fail-closed AWS readiness, credit safety, and Decimal cost-estimation engine.

IMPORTANT:
- Contains ZERO AWS SDK imports and makes ZERO network calls.
- Never treats historical or manually entered snapshots as automatically live.
- Blocks execution whenever authoritative credit, expiry, eligibility, or pricing data is missing or stale.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

CloudReadinessStatus = Literal[
    "READY_FOR_CONTROLLED_PILOT",
    "CONFIGURATION_REQUIRED",
    "ELIGIBILITY_UNCONFIRMED",
    "ACCESS_RESTRICTED",
    "DISABLED",
    "STALE_VERIFICATION",
    "BLOCKED",
]


class CreditEligibility(BaseModel):
    remaining_credits_usd: Decimal | None = None
    verified_at: datetime | None = None
    expires_at: datetime | None = None
    eligible_services: list[str] = Field(default_factory=list)
    source: Literal["manual_console_observation", "historical_snapshot", "unverified"] = "unverified"
    is_free_plan: bool = True


class PricingSnapshot(BaseModel):
    model_id: str
    region: str = "ap-south-1"
    input_usd_per_1m_tokens: Decimal | None = None
    output_usd_per_1m_tokens: Decimal | None = None
    image_usd_per_image: Decimal | None = None
    verified_at: datetime | None = None
    source_note: str = "Official AWS Bedrock pricing documentation (verify in live console before execution)."


class ServiceEligibility(BaseModel):
    service_id: str
    label: str
    region: str = "ap-south-1"
    readiness_status: CloudReadinessStatus
    credit_eligible: Literal["YES", "NO", "UNKNOWN"] = "UNKNOWN"
    free_plan_compatible: Literal["YES", "NO", "LIMITED", "UNKNOWN"] = "UNKNOWN"
    note: str = ""


class CloudExecutionPolicy(BaseModel):
    aws_execution_enabled: bool = False
    project_ceiling_usd: Decimal = Decimal("120.00")
    protected_reserve_usd: Decimal = Decimal("80.00")
    suspension_threshold_usd: Decimal = Decimal("110.00")
    out_of_pocket_allowed: bool = False
    max_snapshot_age_hours: int = 24
    allow_cloud_fallback: bool = False


class CloudPreflightResult(BaseModel):
    allowed: bool
    status: CloudReadinessStatus
    estimated_cost_usd: str | None = None
    worst_case_cost_usd: str | None = None
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def _round6(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def build_default_service_matrix(region: str = "ap-south-1") -> list[ServiceEligibility]:
    return [
        ServiceEligibility(
            service_id="bedrock",
            label="Amazon Bedrock (On-Demand)",
            region=region,
            readiness_status="DISABLED",
            credit_eligible="YES",
            free_plan_compatible="LIMITED",
            note="Eligible for Free Plan promotional credits (no Always Free tier). Live model access & account state require console verification before enabling.",
        ),
        ServiceEligibility(
            service_id="textract",
            label="Amazon Textract",
            region=region,
            readiness_status="ELIGIBILITY_UNCONFIRMED",
            credit_eligible="YES",
            free_plan_compatible="YES",
            note="Documented support for English & Hindi only; Tamil, Kannada, Marathi, Telugu, and Bengali are UNSUPPORTED. Local Tesseract remains recommended for Indic OCR.",
        ),
        ServiceEligibility(
            service_id="s3",
            label="Amazon S3 (Private Buckets)",
            region=region,
            readiness_status="DISABLED",
            credit_eligible="YES",
            free_plan_compatible="YES",
            note="Standard storage ~$0.025/GB-month in ap-south-1. Local storage retained during research benchmarking; no buckets provisioned.",
        ),
        ServiceEligibility(
            service_id="lambda",
            label="AWS Lambda",
            region=region,
            readiness_status="DISABLED",
            credit_eligible="YES",
            free_plan_compatible="YES",
            note="Permanent Free Tier: 1M requests + 400,000 GB-seconds/month. Suitable for lightweight future orchestration hooks.",
        ),
        ServiceEligibility(
            service_id="api_gateway",
            label="Amazon API Gateway",
            region=region,
            readiness_status="DISABLED",
            credit_eligible="YES",
            free_plan_compatible="LIMITED",
            note="Optional future serverless edge; local FastAPI retained for current research.",
        ),
        ServiceEligibility(
            service_id="cloudwatch",
            label="Amazon CloudWatch",
            region=region,
            readiness_status="DISABLED",
            credit_eligible="YES",
            free_plan_compatible="YES",
            note="No paid monitoring enabled.",
        ),
    ]


# Reference pricing verified from official AWS Bedrock docs (approximate; re-verify in live console before spending!)
_REFERENCE_PRICING: dict[str, PricingSnapshot] = {
    "amazon.nova-micro-v1:0": PricingSnapshot(
        model_id="amazon.nova-micro-v1:0",
        region="ap-south-1",
        input_usd_per_1m_tokens=Decimal("0.035"),
        output_usd_per_1m_tokens=Decimal("0.140"),
        source_note="AWS Bedrock reference rate (~$0.035/1M in, ~$0.14/1M out). Text-only. Verify live console rate before use.",
    ),
    "amazon.nova-lite-v1:0": PricingSnapshot(
        model_id="amazon.nova-lite-v1:0",
        region="ap-south-1",
        input_usd_per_1m_tokens=Decimal("0.060"),
        output_usd_per_1m_tokens=Decimal("0.240"),
        source_note="AWS Bedrock reference rate (~$0.06/1M in, ~$0.24/1M out). Multimodal. Verify live console rate before use.",
    ),
    "amazon.nova-pro-v1:0": PricingSnapshot(
        model_id="amazon.nova-pro-v1:0",
        region="ap-south-1",
        input_usd_per_1m_tokens=Decimal("0.800"),
        output_usd_per_1m_tokens=Decimal("3.200"),
        source_note="AWS Bedrock reference rate (~$0.80/1M in, ~$3.20/1M out). Multimodal reasoning. Verify live console rate before use.",
    ),
}


def _estimate_tokens_cost(
    pricing: PricingSnapshot,
    *,
    input_tokens: int,
    max_output_tokens: int,
    requests: int,
    retry_multiplier: Decimal = Decimal("1.25"),
) -> tuple[Decimal | None, Decimal | None]:
    if pricing.input_usd_per_1m_tokens is None or pricing.output_usd_per_1m_tokens is None:
        return None, None
    per_req = (
        (Decimal(input_tokens) / Decimal(1_000_000)) * pricing.input_usd_per_1m_tokens
        + (Decimal(max_output_tokens) / Decimal(1_000_000)) * pricing.output_usd_per_1m_tokens
    )
    base = _round6(per_req * Decimal(requests))
    worst = _round6(base * retry_multiplier)
    return base, worst


def build_default_cost_estimates() -> list[dict[str, Any]]:
    """Conservative Decimal cost estimates for Scenarios A–G (zero spend executed)."""
    micro = _REFERENCE_PRICING["amazon.nova-micro-v1:0"]
    lite = _REFERENCE_PRICING["amazon.nova-lite-v1:0"]
    pro = _REFERENCE_PRICING["amazon.nova-pro-v1:0"]
    scenarios = [
        ("A", "Single text extraction request", micro, 700, 360, 1, 0),
        ("B", "5-document multilingual text pilot", micro, 700, 360, 5, 0),
        ("C", "25-document structured text benchmark", micro, 700, 360, 25, 0),
        ("D", "5-document multimodal pilot (Nova Lite)", lite, 1600, 500, 5, 5),
        ("E", "25-document multimodal benchmark (Nova Lite)", lite, 1600, 500, 25, 25),
        ("F", "Two-model comparative benchmark (Nova Micro + Pro, 25 docs)", pro, 700, 400, 25, 0),
        ("G", "Limited Critic/report comparison (5 cases, Nova Pro)", pro, 1800, 600, 5, 0),
    ]
    out: list[dict[str, Any]] = []
    for code, label, pr, in_tok, out_tok, reqs, imgs in scenarios:
        base, worst = _estimate_tokens_cost(pr, input_tokens=in_tok, max_output_tokens=out_tok, requests=reqs)
        if code == "F" and base is not None and worst is not None:
            mb, mw = _estimate_tokens_cost(micro, input_tokens=in_tok, max_output_tokens=out_tok, requests=reqs)
            if mb is not None and mw is not None:
                base = _round6(base + mb)
                worst = _round6(worst + mw)
        out.append({
            "scenario": code,
            "label": label,
            "model_id": pr.model_id if code != "F" else "nova-micro + nova-pro",
            "region": pr.region,
            "requests": reqs,
            "input_tokens_per_req": in_tok,
            "max_output_tokens_per_req": out_tok,
            "images": imgs,
            "estimated_cost_usd": str(base) if base is not None else "UNKNOWN",
            "worst_case_cost_usd": str(worst) if worst is not None else "UNKNOWN",
            "retry_allowance": "1.25x",
            "credit_eligible": "YES (verify live console before execution)",
            "pricing_status": "REFERENCE_ESTIMATE_NOT_LIVE_BILLING",
        })
    return out


class CloudReadinessService:
    """Fail-closed preflight evaluator ensuring zero unauthorized or unpriced AWS spend."""

    def __init__(self, policy: CloudExecutionPolicy | None = None) -> None:
        self.policy = policy or CloudExecutionPolicy()

    def preflight(
        self,
        *,
        service_id: str,
        credit: CreditEligibility,
        pricing: PricingSnapshot | None,
        input_tokens: int,
        max_output_tokens: int,
        requests: int = 1,
        committed_actual_usd: Decimal = Decimal("0.00"),
        active_reserved_usd: Decimal = Decimal("0.00"),
        retry_multiplier: Decimal = Decimal("1.25"),
        now: datetime | None = None,
    ) -> CloudPreflightResult:
        now_utc = now or datetime.now(UTC)
        blockers: list[str] = []
        warnings: list[str] = []

        if not self.policy.aws_execution_enabled:
            blockers.append("AWS execution is disabled by policy (AWS_EXECUTION_ENABLED=false).")

        if credit.verified_at is None or credit.remaining_credits_usd is None:
            blockers.append("Authoritative remaining credit balance is missing or unverified.")
        else:
            age = now_utc - credit.verified_at
            if age > timedelta(hours=self.policy.max_snapshot_age_hours):
                blockers.append(f"Credit verification snapshot is stale ({int(age.total_seconds() // 3600)}h old > {self.policy.max_snapshot_age_hours}h limit).")

        if credit.expires_at is None:
            blockers.append("Credit expiration date is unverified.")
        elif credit.expires_at <= now_utc:
            blockers.append("Promotional credit entry is expired.")

        if service_id not in credit.eligible_services:
            blockers.append(f"Service '{service_id}' is not confirmed eligible under current credit terms.")

        if pricing is None or pricing.input_usd_per_1m_tokens is None or pricing.output_usd_per_1m_tokens is None:
            blockers.append("Model pricing is UNKNOWN; refusing unpriced cloud invocation.")
            return CloudPreflightResult(allowed=False, status="BLOCKED", blockers=blockers, warnings=warnings)

        base, worst = _estimate_tokens_cost(
            pricing,
            input_tokens=input_tokens,
            max_output_tokens=max_output_tokens,
            requests=requests,
            retry_multiplier=retry_multiplier,
        )
        assert base is not None and worst is not None

        projected_total = committed_actual_usd + active_reserved_usd + worst
        if projected_total > self.policy.project_ceiling_usd:
            blockers.append(f"Projected total (${projected_total}) exceeds project ceiling (${self.policy.project_ceiling_usd}).")
        elif projected_total > self.policy.suspension_threshold_usd:
            blockers.append(f"Projected total (${projected_total}) exceeds suspension threshold (${self.policy.suspension_threshold_usd}).")

        # Never double-count committed_actual_usd if remaining_credits_usd already reflects account spend
        if credit.remaining_credits_usd is not None:
            remaining_after = credit.remaining_credits_usd - active_reserved_usd - worst
            if remaining_after < self.policy.protected_reserve_usd:
                blockers.append(
                    f"Projected remaining credits (${remaining_after}) would breach protected reserve (${self.policy.protected_reserve_usd})."
                )

        if any("stale" in b.lower() for b in blockers) and len(blockers) == 1:
            return CloudPreflightResult(allowed=False, status="STALE_VERIFICATION", estimated_cost_usd=str(base), worst_case_cost_usd=str(worst), blockers=blockers, warnings=warnings)
        if blockers:
            status: CloudReadinessStatus = "DISABLED" if (len(blockers) == 1 and not self.policy.aws_execution_enabled) else "BLOCKED"
            return CloudPreflightResult(allowed=False, status=status, estimated_cost_usd=str(base), worst_case_cost_usd=str(worst), blockers=blockers, warnings=warnings)

        return CloudPreflightResult(
            allowed=True,
            status="READY_FOR_CONTROLLED_PILOT",
            estimated_cost_usd=str(base),
            worst_case_cost_usd=str(worst),
            blockers=[],
            warnings=["Application-level reservations do not guarantee an account-wide AWS billing cap."],
        )

    def build_status_summary(self, *, region: str = "ap-south-1") -> dict[str, Any]:
        return {
            "cloud_execution_enabled": self.policy.aws_execution_enabled,
            "overall_status": "DISABLED" if not self.policy.aws_execution_enabled else "ELIGIBILITY_UNCONFIRMED",
            "region": region,
            "policy": {
                "project_ceiling_usd": str(self.policy.project_ceiling_usd),
                "protected_reserve_usd": str(self.policy.protected_reserve_usd),
                "suspension_threshold_usd": str(self.policy.suspension_threshold_usd),
                "out_of_pocket_allowed": self.policy.out_of_pocket_allowed,
                "allow_cloud_fallback": self.policy.allow_cloud_fallback,
            },
            "credit_snapshot_status": "AWAITING_LIVE_CONSOLE_VERIFICATION",
            "credit_snapshot_verified_at": None,
            "blockers": [
                "AWS execution disabled by policy (AWS_EXECUTION_ENABLED=false).",
                "Live AWS Console credit balance, expiry, and model access require authenticated read-only verification.",
            ],
            "services": [s.model_dump() for s in build_default_service_matrix(region)],
            "cost_estimates": build_default_cost_estimates(),
            "multilingual_ocr_matrix": [
                {"language": "English", "tesseract_local": "DOCUMENTED_SUPPORT", "amazon_textract": "DOCUMENTED_SUPPORT", "bedrock_multimodal": "EXPERIMENT_REQUIRED"},
                {"language": "Tamil", "tesseract_local": "DOCUMENTED_SUPPORT", "amazon_textract": "UNSUPPORTED", "bedrock_multimodal": "EXPERIMENT_REQUIRED"},
                {"language": "Kannada", "tesseract_local": "DOCUMENTED_SUPPORT", "amazon_textract": "UNSUPPORTED", "bedrock_multimodal": "EXPERIMENT_REQUIRED"},
                {"language": "Marathi", "tesseract_local": "DOCUMENTED_SUPPORT", "amazon_textract": "LIMITED_SUPPORT", "bedrock_multimodal": "EXPERIMENT_REQUIRED"},
                {"language": "Telugu", "tesseract_local": "DOCUMENTED_SUPPORT", "amazon_textract": "UNSUPPORTED", "bedrock_multimodal": "EXPERIMENT_REQUIRED"},
                {"language": "Bengali", "tesseract_local": "DOCUMENTED_SUPPORT", "amazon_textract": "UNSUPPORTED", "bedrock_multimodal": "EXPERIMENT_REQUIRED"},
            ],
            "note": "Pure local readiness report (zero AWS calls made; no account IDs, emails, or credentials stored).",
        }
