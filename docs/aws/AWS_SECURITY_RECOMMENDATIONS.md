# AWS & Application Security Recommendations (`docs/aws/AWS_SECURITY_RECOMMENDATIONS.md`)

**Assessment Date:** 2026-12-19  
**Security Baseline:** Zero secrets in code/docs/Git/prompts, least-privilege IAM, private encrypted storage, untrusted-input defense.

---

## 1. Current Security Posture Summary
| Control | Status | Details |
| :--- | :---: | :--- |
| Root active access keys | `VERIFIED GOOD` | `IAM Dashboard` confirms zero active root access keys |
| IAM users / static developer keys | `VERIFIED GOOD` | `0` IAM users; no permanent access keys created |
| Root user MFA | `DEFERRED` (Open Risk) | Not enabled as of 2026-12-19; deferred by project owner (no repeated prompts) |
| Dedicated Observer (`BhoomiSetu-Observer`) | `DEFERRED` (Phase 0C) | Unfinished IAM draft cancelled cleanly; defer to Phase 0C |
| `.gitignore` secret exclusion | `VERIFIED` | Excludes `.env`, `*.pem`, `*.key`, `*credentials*.json`, `*secret*` |
| Cloud execution safety default | `IMPLEMENTED` (config) | `AWS_EXECUTION_ENABLED=false` in `.env.example` |
| Untrusted document prompt-injection defense | `PROPOSED` (Phase 3C/5B) | Schema validation, system/data separation, Critic verification |

## 2. Recommended Least-Privilege Role Separation (Phase 0C)
| Identity / Role | Purpose | Allowed Scope | Explicitly Forbidden |
| :--- | :--- | :--- | :--- |
| `BhoomiSetu-Observer` | Read-only console discovery & resource inventory | `ViewOnlyAccess` (+ optional `AWSBillingReadOnlyAccess`) | Write/delete, S3 objects, Secrets values, IAM admin |
| `BhoomiSetu-Developer` | Scoped cloud testing during approved phases | Scoped S3 dev prefix, allowlisted Bedrock models, Textract Detect/Analyze, CloudWatch read | Root/billing changes, IAM full admin, EC2/RDS/Organizations |
| `BhoomiSetu-Runtime` | Application runtime execution | Single private S3 bucket prefix, specific Bedrock model IDs, Textract APIs, minimal logs | ListAllBuckets, DeleteBucket, Secrets admin, wildcard `*` |

## 3. Deferred & Ongoing Recommendations
1. **Optional MFA (Deferred — Recorded Risk `SEC-001`):** Whenever convenient for the project owner (especially before enabling write-capable IAM roles or production workloads), enabling MFA on Root and future IAM users protects the `$200` credits and account integrity. Per updated policy, do **not** repeatedly prompt for optional MFA during local phases.
2. **Temporary Credentials:** Avoid long-lived IAM access keys; prefer short-lived sessions or scoped local profiles. Never expose AWS keys in React/Vite frontend env variables (`VITE_*`).
3. **Private S3 Defaults (Phase 2C):** Block all public access, enable SSE-S3 encryption, enforce bucket policy HTTPS-only (`aws:SecureTransport`), and set lifecycle auto-deletion for test artifacts.
4. **Prompt-Injection Defense (Phase 3C+):** Wrap OCR text and news content as untrusted data delimiters; enforce strict Pydantic JSON output validation; reject any finding lacking verified `document_id` + page/field provenance.
5. **Sensitive Real Data Prohibition:** Use only the 25 approved synthetic records and clearly labelled fictional demo data until formal privacy/authorization approval exists.
