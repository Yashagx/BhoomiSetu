# AWS Service Availability & Role Assessment (`docs/aws/AWS_SERVICE_AVAILABILITY.md`)

**Assessment Date:** 2026-12-19  
**Source Basis:** Official AWS documentation (`search_web` verified 2026-12-19) — **live per-account console verification pending Phase 0B**.

---

| AWS Service | BhoomiSetu Purpose | Review 1 Needed? | Local Alternative (Default) | Free Plan / Pricing Notes | Target Phase | Live Console Status |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| **Amazon Bedrock** | Managed LLM inference, structured extraction, explanations, critic checks, future embeddings | Optional / High value | Mock provider (`LLM_PROVIDER=mock`) | Pay-per-token; Free Plan credits eligible; Nova/Titan Embeddings documented in `ap-south-1` | Phase 3B–3C | `UNVERIFIED` |
| **Amazon Textract** | OCR/layout/table extraction for **English/Latin** scans | Optional | Tesseract / PaddleOCR (local) | Pay-per-page (`$0.0015` DetectText; `$0.015` Tables; `$0.050` Forms); **no ta/kn/mr/te/bn support** | Phase 3A (selective) | `UNVERIFIED` |
| **Amazon S3** | Private encrypted storage for synthetic docs & derived artifacts | Optional | Local filesystem (`STORAGE_PROVIDER=local`) | Always Free tier: 5 GB Standard, 20k GET, 2k PUT/mo; credits cover overage | Phase 2C | `UNVERIFIED` |
| **AWS IAM** | Least-privilege identities (`Observer`, `Developer`, `Runtime`) | Yes (Phase 0C) | N/A | Free service; no charge | Phase 0C | `VERIFIED` (Dashboard read) |
| **IAM Identity Center** | Organization SSO / temporary role sessions | No | Scoped IAM console user (deferred) | **Deferred:** requires AWS Organizations — prohibited on Free Plan bootstrap | Deferred | `NOT ENABLED` (policy) |
| **AWS Budgets** | Spend/usage alerting ($30/$60/$90/$105/$110 thresholds) | Yes (Phase 0C) | Local `CostGuard` ledger | First 2 budgets free (alerts are not hard caps) | Phase 0C | `UNVERIFIED` |
| **Amazon CloudWatch** | Execution metrics, invocation logs, minimal alarms | Optional | Local structured JSON logging | Free tier covers basic logs/metrics; keep retention short | Phase 5A / 6B | `UNVERIFIED` |
| **AWS Lambda** | Lightweight event-driven tasks / temporary demo API | No (defer post-Rev 1) | Local FastAPI | Always Free 1M req/mo + 400k GB-s; Stage D temporary demo | Stage D | `UNVERIFIED` |
| **Amazon API Gateway** | Public HTTPS endpoint for temporary external demo | No (defer post-Rev 1) | Local FastAPI (`127.0.0.1:8000`) | 12-mo free tier on REST/HTTP APIs; tiny cost after | Stage D | `UNVERIFIED` |
| **AWS Systems Manager (Parameter Store)** | Non-secret config / secure parameters | No | Local `.env` (gitignored) | Standard parameters free | Stage D | `UNVERIFIED` |
| **AWS Secrets Manager** | Rotating production secrets comparison | No | Local `.env` / IAM roles | ~$0.40/secret/month — avoid during MVP | Deferred | `UNVERIFIED` |

**Explicitly Excluded Without Separate Authorization:** EC2, RDS, NAT Gateways, Amazon Neptune, OpenSearch clusters, GPU instances, persistent SageMaker endpoints, persistent ECS services, Bedrock Provisioned Throughput, dedicated vector DBs, and persistent load balancers.
