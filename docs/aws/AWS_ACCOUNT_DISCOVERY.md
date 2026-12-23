# AWS Account Discovery Report (`docs/aws/AWS_ACCOUNT_DISCOVERY.md`)

**Inspection Date:** 2026-12-19 (Phase 0A, read-only Console inspection + IAM Dashboard read)  
**Account Identifier (Masked):** `********7454` (account alias/name: `yashagarwal`; full ID and root email intentionally omitted)

---

## 1. Verified Console Observations (`VERIFIED`)
| Field | Observed Value | Source |
| :--- | :--- | :--- |
| **Account Plan** | **AWS Free Plan** (*"Credits cover your free plan costs. Your access to AWS services will end when credits are depleted or free period ends."*) | Console Home `Cost and usage` widget |
| **Displayed Credits Remaining** | **USD 200.00** | Console Home `Cost and usage` widget |
| **Displayed Plan Expiration** | **18 June 2027** (`183 days remaining` on 2026-12-19) | Console Home `Cost and usage` widget |
| **Active Region** | **Asia Pacific (Mumbai) — `ap-south-1`** | Console Header |
| **Authenticated Session Used** | Root user (paused before autonomous service inspection; unfinished `BhoomiSetu-Observer` draft cancelled) | Account Menu & IAM Console |
| **IAM Users** | `0` | `IAM → IAM users` |
| **IAM User Groups** | `0` | `IAM Dashboard` |
| **IAM Roles** | `3` (details uninspected) | `IAM Dashboard` |
| **Customer-Managed Policies** | `0` | `IAM Dashboard` |
| **Identity Providers** | `0` | `IAM Dashboard` |
| **Root Active Access Keys** | None (`Root user has no active access keys`) | `IAM Dashboard` |
| **Root MFA Status** | **Not enabled** (`0` MFA devices; optional MFA **deferred** by project owner on 2026-12-19) | `IAM → Security credentials` |
| **AWS Notifications** | None visible | Console Home |

## 2. Unverified / Deferred Items (`UNVERIFIED` / `DEFERRED`)
- `Billing and Cost Management → Credits` itemized breakdown (initial vs. promotional rewards, pending items, per-service exclusions).
- `Bills`, `Cost Explorer`, and `Budgets` pages.
- Exact definitions/trust policies of the 3 existing IAM roles.
- Live console verification of Amazon Bedrock, Textract, S3, Lambda, CloudWatch, API Gateway, and cross-region resources.
- **Reason:** Autonomous operations under an unrestricted Root session are prohibited by project policy, and creation of `BhoomiSetu-Observer` was deferred to Phase 0C to avoid unnecessary manual setup overhead during Phase 0A.

## 3. Recommended Primary AWS Region
**`ap-south-1` (Asia Pacific — Mumbai)** remains the recommended primary candidate:
- Lowest latency and Indian data-residency alignment for SRM/India land-record research.
- Official AWS docs list **Amazon Nova** (`Micro`, `Lite`, `Pro`) and **Titan Text Embeddings V2** as supported in `ap-south-1`.
- Cross-region evaluation (e.g., `us-east-1`) should occur only in Phase 0B/3B if a required model or feature is unavailable in `ap-south-1`. Do not enable new opt-in regions without approval.
