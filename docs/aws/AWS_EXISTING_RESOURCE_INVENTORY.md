# Existing AWS Resource Inventory (`docs/aws/AWS_EXISTING_RESOURCE_INVENTORY.md`)

**Inspection Date:** 2026-12-19  
**Coverage Status:** **PARTIAL / INDIRECT ONLY** — Direct per-service console enumeration was **not** executed because autonomous operations under the Root session are prohibited and `BhoomiSetu-Observer` creation was deferred to Phase 0C.

---

## 1. Confirmed IAM Metadata (`VERIFIED`)
| Resource Type | Count | Scope | Notes |
| :--- | :---: | :--- | :--- |
| IAM Users | `0` | Global | Unfinished `BhoomiSetu-Observer` draft cancelled cleanly |
| IAM User Groups | `0` | Global | None |
| IAM Roles | `3` | Global | Role names/trust policies `UNVERIFIED` (likely AWS default/service-linked roles) |
| Customer-Managed Policies | `0` | Global | None |
| Identity Providers | `0` | Global | None |
| Root Active Access Keys | `0` | Global | Good security baseline |

## 2. Recently Visited Services Signal (Console Home — Indirect Indicator)
Because the account owner completed 5 AWS promotional learning activities prior to Phase 0A, the Console Home **Recently visited** widget listed these services (presence in *Recently visited* does **not** confirm active billable resources exist, only that the consoles were opened):

`Billing and Cost Management` · `AWS Resource Explorer` · `Lambda` · `CloudWatch` · `AWS User Notifications` · `CloudTrail` · `Cognito` · `AWS AppSync` · `Amazon OpenSearch Service` · `Secrets Manager` · `Key Management Service` · `AWS Backup` · `Systems Manager` · `CodePipeline`

> **Priority Watchlist for Phase 0B Inspection:**
> - **Amazon OpenSearch Service** — high recurring charge risk if any domain/collection was left running!
> - **Secrets Manager** — charged per secret/month if any promotional secret remains.
> - **Key Management Service (KMS)** — customer-managed keys incur monthly fees (~$1/key/month).
> - **AWS Backup** — vault storage charges if backups exist.
> - **CloudTrail / CloudWatch / Systems Manager / CodePipeline** — check for active trails/pipelines/log retention beyond free tier.

## 3. Uninspected Resource Categories (`UNVERIFIED — Phase 0B Scope`)
All of the following remain **`UNVERIFIED`** across `ap-south-1` and any other regions touched during promotional activities:
- **Compute:** EC2 instances, EBS volumes/snapshots, Elastic IPs, AMIs, Load Balancers, Auto Scaling groups.
- **Networking:** NAT Gateways, VPC endpoints, Public IPv4 allocations.
- **Database:** RDS instances/snapshots, Aurora, DynamoDB tables, ElastiCache.
- **Storage:** S3 buckets/object metadata, EFS file systems.
- **AI/ML:** Bedrock provisioned throughput/knowledge bases/agents, SageMaker endpoints/notebooks.
- **Serverless:** Lambda functions, API Gateway APIs, EventBridge schedules, Step Functions.
- **Other:** CloudWatch log groups/alarms, CloudFormation stacks, Secrets Manager (metadata only), KMS CMKs, OpenSearch domains, AWS Backup vaults, AWS Budgets.

**Policy Compliance:** Zero resources were created, stopped, modified, or deleted during Phase 0A.
