import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Users } from "lucide-react";
import {
  getEntityDetail,
  getEntityMentions,
  getEntityRelationships,
  type EntityMention,
  type EntityRelationship,
  type ResolvedEntity,
} from "../services/entities";

export function EntityProfilePage() {
  const { id: caseId = "", entityId = "" } = useParams();
  const [entity, setEntity] = useState<ResolvedEntity | null>(null);
  const [mentions, setMentions] = useState<EntityMention[]>([]);
  const [rels, setRels] = useState<EntityRelationship[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      getEntityDetail(caseId, entityId),
      getEntityMentions(caseId, entityId),
      getEntityRelationships(caseId, entityId),
    ])
      .then(([e, m, r]) => {
        setEntity(e);
        setMentions(m);
        setRels(r);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load entity profile."));
  }, [caseId, entityId]);

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <Link to="/entities" className="inline-flex items-center gap-1 text-xs text-slate-600 hover:text-navy">
          <ArrowLeft className="h-3.5 w-3.5" /> Entity Explorer
        </Link>
        <span className="text-slate-300">/</span>
        <h1 className="text-lg font-semibold text-navy flex items-center gap-2">
          <Users className="h-5 w-5 text-tealbrand" /> Entity Profile
        </h1>
      </div>

      {error && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>}
      {entity && (
        <>
          <section className="rounded-lg border border-slate-200 bg-white p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div><div className="text-[10px] uppercase text-slate-500">Display Name</div><div className="font-semibold text-navy">{entity.display_name}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Type</div><div>{entity.entity_type}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Normalized</div><div>{entity.normalized_name}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Roles</div><div>{entity.roles.join(", ") || "—"}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Aliases</div><div>{entity.aliases.join(", ") || "None"}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Resolution</div><div>{entity.resolution_status}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Mentions</div><div>{entity.mention_count}</div></div>
            <div><div className="text-[10px] uppercase text-slate-500">Documents</div><div>{entity.document_count}</div></div>
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-2 text-xs">
            <h2 className="text-sm font-semibold text-navy">Mentions &amp; Evidence ({mentions.length})</h2>
            <div className="divide-y divide-slate-100">
              {mentions.map((m) => (
                <div key={m.id} className="py-2 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-medium text-slate-900">{m.raw_value} ({m.semantic_role || m.entity_type})</div>
                    <div className="text-[11px] text-slate-500">Page {m.source_page} · Words: {m.source_word_ids.join(", ") || "none"} · {m.evidence_status}</div>
                  </div>
                  <Link
                    to={`/cases/${caseId}/documents/${m.document_id}/ocr`}
                    className="text-teal-700 font-medium hover:underline"
                  >
                    Open Evidence
                  </Link>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-2 text-xs">
            <h2 className="text-sm font-semibold text-navy">Relationships ({rels.length})</h2>
            {rels.length === 0 ? (
              <div className="text-slate-500">No relationships recorded.</div>
            ) : (
              <div className="divide-y divide-slate-100">
                {rels.map((r) => (
                  <div key={r.id} className="py-2">
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-semibold text-[10px] mr-2">{r.relationship_type}</span>
                    <span className="text-slate-700">Doc {r.source_document_id.slice(0, 8)} · {r.review_status}</span>
                    {r.uncertainty && <div className="text-[11px] text-amber-800 mt-0.5">{r.uncertainty}</div>}
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
