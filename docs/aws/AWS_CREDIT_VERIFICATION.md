# AWS Credit Verification Report (`docs/aws/AWS_CREDIT_VERIFICATION.md`)

**Verification Date:** 2026-12-19  
**Policy Reference:** [AWS_FINANCIAL_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_FINANCIAL_POLICY.md)

---

## 1. Credit & Plan Status Matrix

| Item | Value | Status | Source |
| :--- | :--- | :--- | :--- |
| **AWS Account Plan** | **AWS Free Plan** | `VERIFIED` | Console Home (`Cost and usage` widget) |
| **Displayed Remaining Credits** | **USD 200.00** | `VERIFIED` | Console Home (`Cost and usage` widget) |
| **Displayed Free Period End Date** | **18 June 2027** (`183 days remaining`) | `VERIFIED` | Console Home (`Cost and usage` widget) |
| **Current Month Cost / Forecast / Breakdown** | `Data unavailable` on Console Home | `UNVERIFIED` | Console Home |
| **Initial Sign-Up Credit vs. 5 × USD 20 Promo Grants** | Official Free Plan docs describe `$100` initial + up to `$100` activity rewards = `$200` total; matches observed `$200.00` balance, **not itemized on-screen** | `UNVERIFIED` (itemized) | Owner context + official AWS Free Plan docs |
| **Pending Promotional Rewards** | Unknown (balance already shows `$200.00`, matching expected max Free Plan total) | `UNVERIFIED` | Requires `Billing → Credits` |
| **Individual Credit Expiration Dates** | Unknown separately from plan end date (`18 June 2027`) | `UNVERIFIED` | Requires `Billing → Credits` |
| **Per-Service Eligibility & Restrictions** | Official docs confirm Free Plan credits cover `Bedrock`, `S3`, `Textract`, `Lambda`, etc., while blocking certain enterprise-heavy resources | `UNVERIFIED` (account-specific) | Official AWS Free Plan docs |
| **Existing AWS Budgets / Alerts** | Unknown | `UNVERIFIED` | Requires `Billing → Budgets` (Phase 0B/0C) |
| **Authorized Cumulative Project Ceiling** | **USD 120.00** (Dec 2026 – Jun 2027 total) | `APPROVED POLICY` | Permanent Financial Policy (2026-12-19) |
| **Protected Unused Credit Reserve** | **USD 80.00** | `APPROVED POLICY` | Permanent Financial Policy (2026-12-19) |
| **Out-of-Pocket Expenditure Allowed** | **USD 0.00** | `APPROVED POLICY` | Permanent Financial Policy (2026-12-19) |

## 2. Important Free Plan Distinctions
- **Plan End Date vs. Credit Expiry:** Displayed end date (`18 June 2027`) indicates when the Free Plan period closes; unused credits do **not** automatically extend Free Plan access beyond that date.
- **No Automatic Paid Upgrade:** Under the AWS Free Plan, services stop when credits deplete or the free period ends rather than billing a card automatically (verify live terms in Phase 0B).
- **Phase 0B Action Required:** Inspect `Billing and Cost Management → Credits`, `Bills`, `Free Tier`, and `Budgets` using a read-only/billing-scoped view or owner snapshot to convert `UNVERIFIED` rows to `VERIFIED`.
