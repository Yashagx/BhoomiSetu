/** Shared institutional status and terminology mappings (keeps internal enum codes clean). */

export const STATUS_LABELS: Record<string, string> = {
  AWAITING_REFERENCE_DATA: "Awaiting verified reference data",
  EXPOSED_DEVELOPMENT_DIAGNOSTIC: "Development reference dataset",
  DETERMINISTIC_ONLY: "Standard Analysis",
  HYBRID_WITH_LOCAL_LLM: "Hybrid Local Analysis",
  PARTIALLY_SUPPORTED: "Partially supported by evidence",
  SUPPORTED_WITH_QUALIFICATIONS: "Supported with qualifications",
  TEMPORALLY_CONTEXTUALIZED: "Explained by historical context",
  INSUFFICIENT_EVIDENCE: "Insufficient supporting evidence",
  REQUIRES_HUMAN_REVIEW: "Review required",
  REQUIRES_REVIEW: "Review required",
  DISABLED_BY_POLICY: "Disabled by administrator",
  BLOCKED: "Currently unavailable",
  ACCESS_UNVERIFIED: "Access pending verification",
  FROZEN: "Published",
  DRAFT: "Draft",
  HUMAN_REVIEWED_ASSISTED: "Assisted Review",
  HUMAN_VERIFIED: "Reviewed",
  UNREVIEWED: "Pending Review",
  COMPLETED: "Completed",
  FAILED: "Failed",
  CANCELLED: "Cancelled",
  RUNNING: "Running",
  PENDING: "Pending",
};

export function formatStatusLabel(value: string | null | undefined, fallback = "Unknown"): string {
  if (!value) return fallback;
  const key = value.trim().toUpperCase();
  return STATUS_LABELS[key] ?? value.replaceAll("_", " ");
}

export function formatEnvironmentLabel(env: string | null | undefined): string {
  if (!env) return "Local Installation";
  const lower = env.toLowerCase();
  if (lower === "production" || lower === "aws_hosted") return "AWS Hosted";
  if (lower === "staging") return "Staging";
  return "Local Installation";
}
