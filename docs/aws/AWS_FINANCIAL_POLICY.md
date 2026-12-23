# AWS Financial Policy (`docs/aws/AWS_FINANCIAL_POLICY.md`)

**Effective Date:** 2026-12-19  
**Supersedes:** All earlier USD 80 preliminary budget allocations in the 10-page blueprint and initial Phase 0A drafts.  
**Enforcement Scope:** Entire BhoomiSetu AI lifecycle (December 2026 – June 2027, including Review 1 on 9 January 2027 and Final Prototype in June 2027).

---

## 1. Binding Financial Caps

| Parameter | Value | Status / Definition |
| :--- | :---: | :--- |
| **Observed AWS Credits (Console Home)** | **USD 200.00** | `VERIFIED` on Console Home (2026-12-19); itemized grant breakdown pending `Billing → Credits` (`UNVERIFIED`) |
| **Account Plan** | **AWS Free Plan** | `VERIFIED` on Console Home (2026-12-19); access ends when credits deplete or free period ends |
| **Displayed Plan Expiration** | **18 June 2027** | `VERIFIED` on Console Home (183 days remaining as of 2026-12-19) |
| **Maximum Cumulative Project Spend** | **USD 120.00** | **Hard project-wide ceiling** (NOT monthly, NOT per-phase, NOT recurring) |
| **Protected Unused Credit Reserve** | **USD 80.00** | **Untouchable reserve**; reduce project budget automatically if balance drops unexpectedly |
| **Maximum Out-of-Pocket Expenditure** | **USD 0.00** | Zero personal/card/external payment allowed |

> **Critical Rule:** Seeing USD 200.00 in credits is **NOT** authorization to spend USD 200.00. Aim to complete the entire research prototype **substantially below USD 120.00**.

---

## 2. Maximum Planning Allocations (Cumulative: Dec 2026 – Jun 2027)

| Category | Max Cap (USD) | Primary Controls |
| :--- | :---: | :--- |
| Amazon Bedrock | $40.00 | Local mock default; economical models (Nova Micro/Lite) first; token caps; SHA-256 caching |
| Amazon Textract | $10.00 | English/Latin scans only; local OCR default; page cap; never for unsupported Indic scripts |
| Amazon S3 | $3.00 | Small synthetic set only; Always Free 5 GB tier covers prototype; lifecycle cleanup |
| AWS Lambda & API Gateway | $5.00 | Local FastAPI for dev; Free Tier offsets tiny demo invocations |
| Temporary Deployment | $12.00 | External demo windows only; immediate teardown after review/demo |
| Database & Supporting Services | $5.00 | Local PostgreSQL + NetworkX default; no RDS/Neptune/OpenSearch |
| Research Experiments | $15.00 | Controlled baseline comparisons; per-case cost ledger |
| Monitoring & Miscellaneous | $5.00 | Minimal CloudWatch retention; avoid paid dashboards/alarms sprawl |
| Internal Contingency | $25.00 | Held inside the $120 ceiling for unforeseen overruns/re-runs |
| **TOTAL PROJECT CEILING** | **$120.00** | **Not a spending target — minimize actual burn** |
| **PROTECTED UNUSED RESERVE** | **$80.00** | **Must remain unused** |

Internal reallocations require technical justification, documentation in [docs/DECISION_LOG.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/DECISION_LOG.md) and [docs/AWS_COST_TRACKER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/AWS_COST_TRACKER.md), and must preserve the total USD 120.00 ceiling.

---

## 3. Strictly Prohibited Financial Actions
Never independently perform:
- Upgrading the AWS Free Plan or enabling a Paid Plan.
- Adding or modifying a payment method / using personal cards.
- Purchasing external API credits, third-party AI APIs, or paid subscriptions.
- Accepting paid AWS Marketplace agreements or model subscriptions requiring payment.
- Purchasing Reserved Instances, Savings Plans, or Bedrock Provisioned Throughput.
- Creating AWS Organizations or enabling services that automatically upgrade the account plan.
- Provisioning uncontrolled recurring infrastructure (EC2, RDS, Neptune, OpenSearch, NAT Gateway, persistent ECS, SageMaker endpoints, GPU instances, dedicated vector DBs, persistent load balancers).

If a feature requires a Paid Plan or external payment, select a free/local alternative and document the limitation.

---

## 4. Mandatory Enforcement Thresholds (Cumulative Project Spend)

| Threshold | Action Required |
| :---: | :--- |
| **USD 30.00** | Informational checkpoint — verify ledger vs. Billing console |
| **USD 60.00** | Formal expenditure review — confirm remaining Review/prototype runway |
| **USD 90.00** | Restrict non-essential experiments; prefer local/mock modes |
| **USD 105.00** | Disable all optional cloud experiments |
| **USD 110.00** | **Suspend all new chargeable application operations** (keep USD 10 buffer inside USD 120 cap for delayed billing & residual charges) |

Suspend cloud execution **earlier** if the verified account credit balance risks falling below the **USD 80.00 protected reserve**.
