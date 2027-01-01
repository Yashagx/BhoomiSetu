import { ArrowRight, CheckCircle2, FileSearch, Network, ShieldCheck, Workflow } from "lucide-react";
import { Link } from "react-router-dom";

export function LandingPage() {
  const pillars = [
    {
      icon: FileSearch,
      title: "Multilingual Document Intelligence",
      desc: "Structured extraction and evidence-span verification across English, Tamil, Kannada, Marathi, Telugu, and Bengali records.",
    },
    {
      icon: Network,
      title: "Entity & Knowledge Graph",
      desc: "Conservative case-isolated entity resolution, parcel anchoring, and interactive relationship exploration.",
    },
    {
      icon: Workflow,
      title: "Cross-Document & Temporal Reasoning",
      desc: "Interval-aware chronology, discrepancy detection, and checkpointed multi-stage investigation workflows.",
    },
    {
      icon: ShieldCheck,
      title: "Independent Evidence Verification",
      desc: "Multi-dimensional verification checks, counter-evidence retrieval, and immutable citation-backed case briefs.",
    },
  ];

  return (
    <div className="min-h-screen bg-[#F7F9FC] text-[#172B4D]">
      <header className="bg-white border-b border-slate-200 px-6 py-4 flex items-center justify-between max-w-6xl mx-auto">
        <div>
          <div className="text-lg font-bold text-[#102A43] tracking-tight">BhoomiSetu AI</div>
          <div className="text-[11px] text-slate-500">Intelligent Land Records & Acquisition Investigation Platform</div>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/login" className="px-4 py-2 text-xs font-semibold rounded-md bg-[#102A43] text-white hover:bg-[#0B1F33]">
            Sign In
          </Link>
          <Link to="/" className="px-3 py-2 text-xs font-medium rounded-md border border-slate-300 bg-white text-slate-700 hover:bg-slate-50">
            Open Workspace
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-12 space-y-12">
        <section className="text-center max-w-3xl mx-auto space-y-4">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-[#087F5B] text-xs font-medium">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Evidence-Grounded Decision Support Platform
          </div>
          <h1 className="text-3xl sm:text-4xl font-bold text-[#102A43] leading-tight">
            From Land Records to Evidence-Grounded Intelligence
          </h1>
          <p className="text-sm sm:text-base text-slate-600">
            An integrated platform for document intelligence, entity resolution, land-record verification, and evidence-based acquisition investigations.
          </p>
          <div className="pt-2 flex flex-wrap justify-center gap-3">
            <Link to="/login" className="inline-flex items-center gap-2 px-5 py-2.5 rounded-md bg-[#102A43] text-white text-sm font-semibold hover:bg-[#0B1F33]">
              Authorized Sign In
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link to="/intelligence/cloud" className="px-5 py-2.5 rounded-md border border-slate-300 bg-white text-sm font-medium text-[#102A43] hover:bg-slate-50">
              Platform Architecture
            </Link>
          </div>
        </section>

        <section className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {pillars.map((p) => {
            const Icon = p.icon;
            return (
              <div key={p.title} className="bg-white border border-slate-200 rounded-lg p-5 space-y-2">
                <Icon className="h-5 w-5 text-[#087F5B]" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-[#102A43]">{p.title}</h2>
                <p className="text-xs text-slate-600 leading-relaxed">{p.desc}</p>
              </div>
            );
          })}
        </section>

        <section className="bg-white border border-slate-200 rounded-lg p-6 text-xs text-slate-600 space-y-2">
          <div className="font-semibold text-[#102A43] text-sm">Responsible AI & Demonstration Environment Notice</div>
          <p>
            BhoomiSetu AI provides structured decision support for authorized investigators and reviewers. It never independently determines legal ownership, title validity, fraud, criminal liability, or compensation entitlement.
          </p>
          <p className="text-slate-500">
            Demonstration deployments use isolated fictional records only. Not an officially endorsed government deployment.
          </p>
        </section>
      </main>
    </div>
  );
}
