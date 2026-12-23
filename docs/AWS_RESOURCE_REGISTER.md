# AWS Resource Register (`docs/AWS_RESOURCE_REGISTER.md`)

**Last Updated:** 2026-12-19 (Phase 0A Completion)  
**Detailed Reports:** [AWS_ACCOUNT_DISCOVERY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_ACCOUNT_DISCOVERY.md) · [AWS_EXISTING_RESOURCE_INVENTORY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_EXISTING_RESOURCE_INVENTORY.md)  
**Policy:** Zero resources created, modified, stopped, or deleted in Phase 0A. Zero secrets or raw account IDs recorded.

---

## 1. Verified Account Snapshot (Masked ID: `********7454`)
- **Account Plan:** AWS Free Plan (`VERIFIED` on Console Home)
- **Displayed Credits Remaining:** USD 200.00 (`VERIFIED` on Console Home; itemized breakdown `UNVERIFIED`)
- **Displayed Plan End Date:** 18 June 2027 (`183 days remaining`)
- **Active Region:** `ap-south-1` (Asia Pacific — Mumbai)
- **IAM Summary:** `0` users, `0` groups, `3` roles (`UNVERIFIED` details), `0` customer-managed policies, `0` identity providers, `0` root access keys, `0` MFA devices (optional MFA deferred)

---

## 2. Planned Least-Privilege IAM Roles (Deferred to Phase 0C)
| Role / Identity | Purpose | Scope | Status |
| :--- | :--- | :--- | :--- |
| `BhoomiSetu-Observer` | Read-only discovery & resource inventory | `ViewOnlyAccess` (+ optional `AWSBillingReadOnlyAccess`) | `DEFERRED` (Phase 0C; draft cancelled cleanly) |
| `BhoomiSetu-Developer` | Scoped cloud testing | Scoped S3/Bedrock/Textract dev | `PROPOSED` (Phase 0C) |
| `BhoomiSetu-Runtime` | Application runtime execution | Single S3 prefix + allowlisted Bedrock models + Textract | `PROPOSED` (Phase 0C) |

---

## 3. Project AWS Resource Inventory
| Resource Name / ID | AWS Service | Region | Purpose | Created Date | Status | Est. Monthly Cost | Dependencies | Cleanup Procedure |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| *(None created by BhoomiSetu)* | — | — | Phase 0A strictly read-only | — | `VERIFIED` (0 created) | $0.00 | — | — |
| *Pre-existing promo activity resources* | OpenSearch / Secrets Manager / KMS / Backup / Lambda / CloudWatch / etc. | Multi-region TBD | Possibly left from 5 promotional activities | Pre-2026-12-19 | `UNVERIFIED` | Unknown — inspect in Phase 0B | Recently visited signal only | Review before deletion in Phase 0B+ |
