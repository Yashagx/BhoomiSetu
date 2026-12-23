# AWS Cost & Credit Tracker (`docs/AWS_COST_TRACKER.md`)

**Last Updated:** 2026-12-23 (Phase 2B VERIFIED — Application Ledger Active, `$0.00` Spent)  
**Governing Policy:** [docs/aws/AWS_FINANCIAL_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_FINANCIAL_POLICY.md) · [docs/aws/AWS_COST_CONTROL_ARCHITECTURE.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_COST_CONTROL_ARCHITECTURE.md)

## Phase 2B · 23 December 2026

The local PostgreSQL budget summary reported actual USD 0.000000 and active reservations USD 0.000000. No cloud access, external processing, purchases or billing queries occurred. Account-wide reconciliation remains deferred. Phase authorization and personal spend are USD 0. The cumulative cap stays USD 120, protected reserve USD 80 and execution remains disabled.

---

## 1. Account & Credit Status
| Field | Value | Status |
| :--- | :--- | :--- |
| **Account Plan** | AWS Free Plan | `VERIFIED` (Console Home 2026-12-19) |
| **Displayed Credits Remaining** | **USD 200.00** | `VERIFIED` (Console Home 2026-12-19; itemized grant breakdown `UNVERIFIED`) |
| **Displayed Free Period Expiration** | **18 June 2027** (`183 days remaining`) | `VERIFIED` (Console Home 2026-12-19) |
| **Cumulative Project Ceiling** | **USD 120.00** (entire project Dec 2026 – Jun 2027) | `APPROVED POLICY` |
| **Protected Unused Reserve** | **USD 80.00** | `APPROVED POLICY` |
| **Out-of-Pocket Expenditure Allowed** | **USD 0.00** | `APPROVED POLICY` |
| **Cumulative Measured Spend** | **USD 0.00** (Phases 0A–1C strictly local / `$0` cloud) | `VERIFIED` (`0` real rows in `aws_usage_ledger`) |
| **Current Month / Forecast / Breakdown** | `Data unavailable` on Console Home | `UNVERIFIED` (Phase 0B) |

---

## 2. Maximum Project Planning Allocations (Cumulative Cap = USD 120.00)

| Category | Max Cap (USD) | Scenario B Target (USD) | Measured Spend (USD) | Remaining Inside Cap (USD) | Controls |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Amazon Bedrock | $40.00 | $22.00 | $0.00 | $40.00 | Mock default, Nova Lite/Micro first, token caps, SHA-256 cache |
| Amazon Textract | $10.00 | $3.00 | $0.00 | $10.00 | English/Latin only, local OCR default, page caps |
| Amazon S3 | $3.00 | $1.00 | $0.00 | $3.00 | Always Free 5 GB tier; lifecycle cleanup |
| AWS Lambda & API Gateway | $5.00 | $2.00 | $0.00 | $5.00 | Local FastAPI default; tiny demo invocations |
| Temporary Deployment | $12.00 | $6.00 | $0.00 | $12.00 | Demo window only; immediate teardown |
| DB & Supporting Services | $5.00 | $2.00 | $0.00 | $5.00 | Local PostgreSQL + NetworkX default |
| Research Experiments | $15.00 | $8.00 | $0.00 | $15.00 | Controlled baselines; per-case cost log |
| Monitoring & Miscellaneous | $5.00 | $3.00 | $0.00 | $5.00 | Minimal CloudWatch retention |
| Internal Contingency | $25.00 | $13.00 | $0.00 | $25.00 | Unallocated buffer inside `$120` |
| **TOTAL PROJECT CEILING** | **$120.00** | **$60.00** | **$0.00** | **$120.00** | **`AWS_EXECUTION_ENABLED=false` default** |
| **PROTECTED UNUSED RESERVE** | **$80.00** | **$140.00** | — | — | **Never spend** |

**Enforcement Thresholds:** `$30` (info checkpoint) · `$60` (review) · `$90` (restrict non-essential) · `$105` (disable optional experiments) · **`$110` (suspend chargeable app ops; `$10` billing-lag buffer)**.
