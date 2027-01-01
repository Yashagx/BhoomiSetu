import { Cloud, Cpu, Eye, Lock, Server, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { IntelligenceModeSelector } from "../components/IntelligenceModeSelector";
import { getApiBaseUrl } from "../services/api";

interface CloudSummary {
  overall_status: string;
  deployment_environment?: string;
  intelligence_mode?: string;
  cloud_model_execution?: string;
  region: string;
  credit_snapshot_status: string;
  blockers: string[];
  cost_estimates: Array<{
    scenario: string;
    label: string;
    model_id: string;
    estimated_cost_usd: string;
    worst_case_cost_usd: string;
  }>;
}

const MODEL_CATALOGUE = [
  { id: "amazon.nova-micro-v1:0", family: "Amazon Nova", modality: "Text", region: "ap-south-1", status: "DISABLED_BY_POLICY", note: "Lowest-cost text extraction candidate (~$0.035/1M in)." },
  { id: "amazon.nova-lite-v1:0", family: "Amazon Nova", modality: "Multimodal", region: "ap-south-1", status: "DISABLED_BY_POLICY", note: "Balanced image + text candidate (~$0.06/1M in)." },
  { id: "amazon.nova-pro-v1:0", family: "Amazon Nova", modality: "Multimodal", region: "ap-south-1", status: "DISABLED_BY_POLICY", note: "Structured reasoning / Critic candidate (~$0.80/1M in)." },
  { id: "amazon.nova-2-lite-v1:0", family: "Amazon Nova", modality: "Multimodal", region: "ap-south-1", status: "ACCESS_UNVERIFIED", note: "Observed in catalog; invocation not authorized." },
  { id: "openai.gpt-oss-20b", family: "OpenAI OSS", modality: "Text", region: "ap-south-1", status: "ACCESS_UNVERIFIED", note: "Regional routing & credit eligibility require verification before use." },
  { id: "openai.gpt-oss-120b", family: "OpenAI OSS", modality: "Text", region: "ap-south-1", status: "ACCESS_UNVERIFIED", note: "Regional routing & credit eligibility require verification before use." },
];

export function CloudIntelligencePage() {
  const [summary, setSummary] = useState<CloudSummary | null>(null);
  const [mode, setMode] = useState<"STANDARD" | "AWS_ASSISTED" | "COMPARATIVE">("STANDARD");
  const [previewText, setPreviewText] = useState("Survey No 125/3A, Owner: A. Kumar, Phone: 9876543210, Email: sample@example.com, Extent: 2.50 acre");
  const [maskPii, setMaskPii] = useState(true);
  const [previewOut, setPreviewOut] = useState<{
    destination_service: string;
    estimated_max_cost_usd: string;
    payload_chars: number;
    estimated_input_tokens: number;
    redaction_counts: { emails: number; phones: number; id_like_numbers: number };
    preview_text: string;
    warning: string;
    transmitted: boolean;
  } | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const res = await fetch(`${getApiBaseUrl()}/api/v1/system/cloud-readiness`);
        if (res.ok) setSummary(await res.json());
      } catch {
        setSummary(null);
      }
    })();
  }, []);

  const runPreview = async () => {
    try {
      const res = await fetch(`${getApiBaseUrl()}/api/v1/system/transfer-preview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: previewText, mask_pii: maskPii }),
      });
      if (res.ok) setPreviewOut(await res.json());
    } catch {
      setPreviewOut(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-[#102A43] flex items-center gap-2">
            <Cloud className="h-6 w-6 text-[#FF9900]" aria-hidden="true" />
            Cloud Intelligence Centre
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Hosting topology, optional AWS-assisted AI readiness, privacy transfer preview, and financial safeguards.
          </p>
        </div>
        <Link to="/research/experiments" className="px-3 py-1.5 text-xs font-medium rounded-md border border-slate-300 bg-white text-[#102A43] hover:bg-slate-50">
          Comparative Intelligence
        </Link>
      </div>

      <div
        role="status"
        className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900"
      >
        <span className="font-semibold">Cloud Enhancement Status:</span> Cloud enhancement is currently unavailable pending AWS service access. Standard Intelligence remains fully available.
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 flex items-center gap-1"><Server className="h-3.5 w-3.5" /> AWS Hosting</div>
          <div className="text-lg font-semibold text-[#102A43] mt-1">
            {summary?.deployment_environment === "AWS_HOSTED" ? "Operational" : (summary?.deployment_environment ?? "LOCAL")}
          </div>
          <div className="text-[11px] text-slate-500">Region: {summary?.region ?? "ap-south-1"}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 flex items-center gap-1"><Cpu className="h-3.5 w-3.5" /> Standard Intelligence</div>
          <div className="text-lg font-semibold text-[#087F5B] mt-1">Available</div>
          <div className="text-[11px] text-slate-500">Built-in engine active</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 flex items-center gap-1"><Lock className="h-3.5 w-3.5" /> Amazon Bedrock</div>
          <div className="text-sm font-semibold text-amber-700 mt-1">Configured — Service Access Pending</div>
          <div className="text-[11px] text-slate-500">Cloud execution: {summary?.cloud_model_execution ?? "Disabled"}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 flex items-center gap-1"><ShieldAlert className="h-3.5 w-3.5" /> Credit Policy</div>
          <div className="text-lg font-semibold text-[#102A43] mt-1">$120 Cap</div>
          <div className="text-[11px] text-slate-500">$80 reserve protected</div>
        </div>
      </div>

      <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
        <h2 className="text-sm font-semibold text-[#102A43]">Architecture Explorer (Solid = Active · Dashed = Disabled / Planned)</h2>
        <div className="overflow-x-auto">
          <svg viewBox="0 0 860 220" className="w-full min-w-[640px] h-auto" role="img" aria-label="BhoomiSetu AI hybrid hosting and optional AWS intelligence architecture">
            <rect x="20" y="70" width="140" height="75" rx="8" fill="#FFFFFF" stroke="#102A43" strokeWidth="2" />
            <text x="90" y="102" textAnchor="middle" fontSize="12" fontWeight="600" fill="#102A43">User Device</text>
            <text x="90" y="122" textAnchor="middle" fontSize="10" fill="#64748B">Browser / Mobile PWA</text>

            <rect x="220" y="25" width="190" height="80" rx="8" fill="#F0FDF4" stroke="#087F5B" strokeWidth="2" />
            <text x="315" y="55" textAnchor="middle" fontSize="12" fontWeight="600" fill="#087F5B">Local Installation (Active)</text>
            <text x="315" y="75" textAnchor="middle" fontSize="10" fill="#334155">FastAPI · PG16 · Tesseract</text>
            <text x="315" y="90" textAnchor="middle" fontSize="10" fill="#334155">Optional llama.cpp (Qwen3)</text>

            <rect x="220" y="125" width="190" height="75" rx="8" fill="#F8FAFC" stroke="#102A43" strokeWidth="1.5" strokeDasharray={summary?.deployment_environment === "AWS_HOSTED" ? undefined : "6 4"} />
            <text x="315" y="154" textAnchor="middle" fontSize="12" fontWeight="600" fill="#102A43">AWS Hosting ({summary?.deployment_environment === "AWS_HOSTED" ? "Active" : "Ready"})</text>
            <text x="315" y="174" textAnchor="middle" fontSize="10" fill="#475569">Caddy HTTPS · EC2 t3.small · EBS</text>

            <rect x="470" y="70" width="160" height="75" rx="8" fill="#FFFFFF" stroke="#087F5B" strokeWidth="2" />
            <text x="550" y="100" textAnchor="middle" fontSize="12" fontWeight="600" fill="#102A43">Standard Pipeline</text>
            <text x="550" y="118" textAnchor="middle" fontSize="10" fill="#475569">BRAHMA · Critic · Reports</text>

            <rect x="690" y="70" width="150" height="75" rx="8" fill="#FFF7ED" stroke="#FF9900" strokeWidth="2" strokeDasharray="6 4" />
            <text x="765" y="100" textAnchor="middle" fontSize="12" fontWeight="600" fill="#9A3412">Amazon Bedrock</text>
            <text x="765" y="118" textAnchor="middle" fontSize="10" fill="#9A3412">Disabled by Policy</text>

            <line x1="160" y1="95" x2="220" y2="65" stroke="#087F5B" strokeWidth="2" />
            <line x1="160" y1="120" x2="220" y2="160" stroke="#64748B" strokeWidth="1.5" strokeDasharray="6 4" />
            <line x1="410" y1="65" x2="470" y2="95" stroke="#087F5B" strokeWidth="2" />
            <line x1="410" y1="160" x2="470" y2="120" stroke="#64748B" strokeWidth="1.5" strokeDasharray="6 4" />
            <line x1="630" y1="107" x2="690" y2="107" stroke="#FF9900" strokeWidth="2" strokeDasharray="6 4" />
          </svg>
        </div>
      </section>

      <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
        <h2 className="text-sm font-semibold text-[#102A43]">Investigation Processing Mode Selector</h2>
        <IntelligenceModeSelector value={mode} onChange={setMode} awsEnabled={false} />
      </section>

      <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-[#102A43]">
          <Eye className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          Local Data Transfer & Privacy Redaction Preview (AI Second Opinion)
        </div>
        <textarea
          value={previewText}
          onChange={(e) => setPreviewText(e.target.value)}
          rows={3}
          className="w-full rounded-md border border-slate-300 p-2.5 text-xs font-mono"
        />
        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={maskPii} onChange={(e) => setMaskPii(e.target.checked)} />
            Apply best-effort email/phone/ID masking
          </label>
          <button
            type="button"
            onClick={() => void runPreview()}
            className="px-3.5 py-1.5 rounded-md bg-[#2563EB] text-white text-xs font-medium hover:opacity-90"
          >
            Preview Payload & Cost (Local Only)
          </button>
        </div>
        {previewOut && (
          <div className="rounded-md bg-slate-50 border border-slate-200 p-3 text-xs space-y-1.5">
            <div className="font-semibold text-[#102A43]">
              Destination: {previewOut.destination_service} · Transmitted: {String(previewOut.transmitted)} · Est. Max Cost: ${previewOut.estimated_max_cost_usd}
            </div>
            <div className="text-slate-600">
              Tokens (est.): {previewOut.estimated_input_tokens} · Masked: {previewOut.redaction_counts.emails} email(s), {previewOut.redaction_counts.phones} phone(s), {previewOut.redaction_counts.id_like_numbers} ID(s)
            </div>
            <pre className="bg-white border border-slate-200 rounded p-2 whitespace-pre-wrap text-[11px]">{previewOut.preview_text}</pre>
            <div className="text-amber-800">{previewOut.warning}</div>
          </div>
        )}
      </section>

      <section className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
        <div className="px-5 py-3 border-b border-slate-200 text-sm font-semibold text-[#102A43]">
          Foundation Model Catalogue (ap-south-1 · In-Region Preferred)
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase">
            <tr>
              <th className="px-4 py-2.5">Model ID</th>
              <th className="px-4 py-2.5">Family</th>
              <th className="px-4 py-2.5">Modality</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {MODEL_CATALOGUE.map((m) => (
              <tr key={m.id}>
                <td className="px-4 py-2 font-mono font-medium text-[#102A43] whitespace-nowrap">{m.id}</td>
                <td className="px-4 py-2">{m.family}</td>
                <td className="px-4 py-2">{m.modality}</td>
                <td className="px-4 py-2 font-mono text-amber-700 whitespace-nowrap">{m.status}</td>
                <td className="px-4 py-2 text-slate-600">{m.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
