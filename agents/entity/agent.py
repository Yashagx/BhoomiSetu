"""Phase 4A EntityIntelligenceAgent — callable, BRAHMA-node-ready deterministic entity resolution agent.

Protects against invalid transitive merges (A~B, B~C, A conflicts with C) and preserves human decisions.
Zero LLM dependency required. Zero ground-truth leakage.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from agents.entity.matcher import (
    compare_org_mentions,
    compare_parcel_mentions,
    compare_person_mentions,
)
from agents.entity.normalizer import (
    detect_script,
    normalize_organization_name,
    normalize_parcel_identifier,
    normalize_person_name,
)
from core.contracts.entity_intelligence import (
    CanonicalEntityRecord,
    EntityCandidateMatch,
    EntityIntelligenceInput,
    EntityIntelligenceResult,
    EntityMentionRecord,
    EntityRelationshipRecord,
    RelationshipTypeLiteral,
)

_ROLE_TO_REL: dict[str, RelationshipTypeLiteral] = {
    "claimed_owner": "CLAIMED_OWNER_OF",
    "landholder": "RECORDED_HOLDER_OF",
    "pattadar": "RECORDED_HOLDER_OF",
    "purchaser": "PURCHASER_IN",
    "seller": "SELLER_IN",
    "transferor": "TRANSFEROR_IN",
    "transferee": "TRANSFEREE_IN",
    "taxpayer": "TAXPAYER_FOR",
    "witness": "WITNESS_TO",
    "issuing_officer": "ISSUED_BY",
    "government_authority": "ISSUED_BY",
    "father": "PARENT_OF",
    "mother": "PARENT_OF",
    "spouse": "SPOUSE_OF",
}

_PARCEL_FIELD_NAMES = frozenset(
    {
        "survey_number",
        "subdivision_number",
        "plot_number",
        "dag_number",
        "lr_dag_number",
        "rs_dag_number",
        "patta_number",
        "khatian_number",
        "khata_number",
        "account_number",
        "property_identifier",
    }
)


def _deterministic_id(*parts: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "bhoomisetu-4a:" + "|".join(parts)))


def _cluster_mentions_conservative(
    mentions: list[EntityMentionRecord],
    matches: list[EntityCandidateMatch],
    *,
    rejected_pairs: set[tuple[str, str]] | None = None,
) -> list[CanonicalEntityRecord]:
    """
    Conservative conflict-aware clustering.
    Only merges pairs with STRONG_CANDIDATE or HUMAN_CONFIRMED_MATCH when NO conflict exists
    between ANY members of the two candidate clusters (prevents A~B~C transitive false merges!).
    """
    rejected = rejected_pairs or set()
    conflict_pairs: set[tuple[str, str]] = set(rejected)
    for m in matches:
        pair = (min(m.mention_a_id, m.mention_b_id), max(m.mention_a_id, m.mention_b_id))
        if m.match_status in {"CONFLICTING_IDENTITY", "HUMAN_REJECTED_MATCH"}:
            conflict_pairs.add(pair)

    by_id = {m.mention_id: m for m in mentions}
    # Start each mention in its own cluster
    clusters: dict[str, set[str]] = {m.mention_id: {m.mention_id} for m in mentions}
    owner_of: dict[str, str] = {m.mention_id: m.mention_id for m in mentions}

    merge_candidates = [
        m
        for m in matches
        if m.match_status in {"STRONG_CANDIDATE", "HUMAN_CONFIRMED_MATCH"}
        and (min(m.mention_a_id, m.mention_b_id), max(m.mention_a_id, m.mention_b_id)) not in conflict_pairs
    ]
    merge_candidates.sort(key=lambda x: x.similarity_score, reverse=True)

    for mc in merge_candidates:
        ca = owner_of.get(mc.mention_a_id)
        cb = owner_of.get(mc.mention_b_id)
        if not ca or not cb or ca == cb:
            continue
        members_a = clusters[ca]
        members_b = clusters[cb]
        # Block transitive merge if ANY cross-cluster pair has a conflict or rejection!
        has_conflict = any(
            (min(xa, xb), max(xa, xb)) in conflict_pairs
            for xa in members_a
            for xb in members_b
        )
        if has_conflict:
            continue
        members_a.update(members_b)
        for xb in members_b:
            owner_of[xb] = ca
        del clusters[cb]

    entities: list[CanonicalEntityRecord] = []
    for root_id, member_ids in clusters.items():
        m_list = sorted((by_id[mid] for mid in member_ids), key=lambda x: (x.document_id, x.source_page, x.mention_id))
        first = m_list[0]
        raw_names = list(dict.fromkeys(m.raw_value for m in m_list if m.raw_value))
        native_names = list(dict.fromkeys(m.raw_value for m in m_list if m.script != "latin" and m.raw_value))
        roles = list(dict.fromkeys(m.semantic_role for m in m_list if m.semantic_role))
        doc_ids = list(dict.fromkeys(m.document_id for m in m_list))
        eid = _deterministic_id(first.entity_type, root_id)
        jurisdiction: dict[str, Any] = {}
        for key in ("state", "district", "taluk", "mandal", "village", "mouza"):
            val = next((m.context_attributes.get(key) for m in m_list if m.context_attributes.get(key)), None)
            if val:
                jurisdiction[key] = val

        entities.append(
            CanonicalEntityRecord(
                entity_id=eid,
                entity_type=first.entity_type,
                display_name=first.raw_value,
                normalized_name=first.normalized_value,
                original_script_names=native_names,
                aliases=raw_names[1:],
                roles=roles,
                jurisdiction=jurisdiction,
                mention_ids=sorted(member_ids),
                document_ids=doc_ids,
                resolution_status="CLUSTERED_CANDIDATE" if len(member_ids) > 1 else "SINGLETON_CANDIDATE",
                attributes={"namespace": first.context_attributes.get("namespace")} if first.context_attributes.get("namespace") else {},
            )
        )
    return entities


def extract_mentions_from_intelligence_docs(
    docs_payload: list[dict[str, Any]],
    *,
    case_id: str | None = None,
) -> list[EntityMentionRecord]:
    """Build EntityMentionRecord objects from Phase 3C document intelligence fields."""
    mentions: list[EntityMentionRecord] = []
    for doc in docs_payload:
        doc_id = str(doc.get("document_id") or "")
        doc_ver_id = str(doc.get("document_version_id") or "") or None
        run_id = str(doc.get("intelligence_run_id") or "") or None
        state = doc.get("state") or (doc.get("location") or {}).get("state")
        village = doc.get("village") or (doc.get("location") or {}).get("village")
        district = doc.get("district") or (doc.get("location") or {}).get("district")
        area_sqm = doc.get("area_sqm")
        fields = doc.get("fields") or []

        parcel_refs = [
            str(f.get("normalized_value") or f.get("raw_value") or "")
            for f in fields
            if f.get("field_name") in _PARCEL_FIELD_NAMES and (f.get("raw_value") or f.get("normalized_value"))
        ]
        parent_name = next(
            (str(f.get("raw_value") or "") for f in fields if f.get("semantic_role") == "father" and f.get("raw_value")),
            None,
        )

        # Always create a DOCUMENT mention so relationships anchor cleanly
        doc_mention_id = _deterministic_id("DOC", doc_id, doc_ver_id or "")
        mentions.append(
            EntityMentionRecord(
                mention_id=doc_mention_id,
                investigation_case_id=case_id,
                document_id=doc_id,
                document_version_id=doc_ver_id,
                intelligence_run_id=run_id,
                entity_type="DOCUMENT",
                raw_value=doc.get("document_name") or doc_id,
                normalized_value=doc_id.lower(),
                script="latin",
                source_page=1,
                evidence_status="EXACT_MATCH",
                context_attributes={"state": state, "village": village, "district": district},
            )
        )

        for f in fields:
            raw = str(f.get("human_value") or f.get("raw_value") or "").strip()
            if not raw:
                continue
            fname = str(f.get("field_name") or "").lower()
            role = f.get("semantic_role")
            fid = str(f.get("field_id") or f.get("id") or "") or None
            pnum = int(f.get("page_number") or 1)
            wids = list(f.get("source_word_ids") or [])
            sup = str(f.get("supporting_text") or "")
            ev_st = str(f.get("evidence_match_status") or "UNSUPPORTED")
            rev_st = str(f.get("review_status") or "EXTRACTED")
            ext_m = str(f.get("extraction_method") or "DETERMINISTIC")

            if f.get("field_group") == "parties" or fname == "party":
                etype = "GOVERNMENT_AUTHORITY" if role in {"issuing_officer", "government_authority"} else "PERSON"
                norm = normalize_organization_name(raw) if etype == "GOVERNMENT_AUTHORITY" else normalize_person_name(raw)
                ctx: dict[str, Any] = {
                    "state": state,
                    "district": district,
                    "village": village,
                    "parcel_refs": parcel_refs[:5],
                    "parent_name": parent_name if role not in {"father", "mother"} else None,
                }
            elif fname in _PARCEL_FIELD_NAMES:
                etype = "LAND_PARCEL"
                norm = normalize_parcel_identifier(raw)
                ctx = {
                    "namespace": fname,
                    "state": state,
                    "district": district,
                    "village": village,
                    "area_sqm": area_sqm,
                }
            elif fname in {"registration_number", "receipt_number"}:
                etype = "TRANSACTION"
                norm = normalize_parcel_identifier(raw)
                ctx = {"namespace": fname, "state": state, "village": village}
            else:
                continue

            if not norm:
                continue
            mid = _deterministic_id(doc_id, fname, norm, str(pnum), ",".join(sorted(wids)), role or "")
            mentions.append(
                EntityMentionRecord(
                    mention_id=mid,
                    investigation_case_id=case_id,
                    document_id=doc_id,
                    document_version_id=doc_ver_id,
                    intelligence_run_id=run_id,
                    field_id=fid,
                    entity_type=etype,  # type: ignore[arg-type]
                    semantic_role=role,
                    raw_value=raw,
                    normalized_value=norm,
                    script=detect_script(raw),
                    source_page=pnum,
                    source_word_ids=wids,
                    supporting_text=sup,
                    evidence_references={"page_number": pnum, "word_ids": wids, "supporting_text": sup},
                    extraction_method=ext_m,
                    evidence_status=ev_st,
                    human_review_status=rev_st,
                    context_attributes=ctx,
                )
            )
    return mentions


class EntityIntelligenceAgent:
    """Bounded, deterministic Entity Intelligence Agent (Phase 4A)."""

    def run(
        self,
        inp: EntityIntelligenceInput,
        *,
        docs_payload: list[dict[str, Any]],
        rejected_pairs: set[tuple[str, str]] | None = None,
        confirmed_pairs: set[tuple[str, str]] | None = None,
    ) -> EntityIntelligenceResult:
        t0 = time.perf_counter()
        case_str = str(inp.investigation_case_id) if inp.investigation_case_id else None
        mentions = extract_mentions_from_intelligence_docs(docs_payload, case_id=case_str)

        # Deduplicate exact mention IDs
        uniq_mentions: dict[str, EntityMentionRecord] = {}
        for m in mentions:
            uniq_mentions.setdefault(m.mention_id, m)
        m_list = list(uniq_mentions.values())

        # Pairwise comparison within entity type (zero self-matches, zero duplicate pairs)
        matches: list[EntityCandidateMatch] = []
        confirmed = confirmed_pairs or set()
        rejected = rejected_pairs or set()
        comparable_types = ("PERSON", "LAND_PARCEL", "ORGANIZATION", "GOVERNMENT_AUTHORITY")
        for et in comparable_types:
            group = [m for m in m_list if m.entity_type == et]
            n = len(group)
            for i in range(n):
                for j in range(i + 1, n):
                    a, b = group[i], group[j]
                    if et == "PERSON":
                        mc = compare_person_mentions(a, b)
                    elif et == "LAND_PARCEL":
                        mc = compare_parcel_mentions(a, b)
                    else:
                        mc = compare_org_mentions(a, b)
                    pair_key = (min(a.mention_id, b.mention_id), max(a.mention_id, b.mention_id))
                    if pair_key in confirmed:
                        mc.match_status = "HUMAN_CONFIRMED_MATCH"
                        mc.review_required = False
                    elif pair_key in rejected:
                        mc.match_status = "HUMAN_REJECTED_MATCH"
                        mc.review_required = False
                    if mc.match_status != "DISTINCT" or mc.conflicting_features:
                        matches.append(mc)

        entities = _cluster_mentions_conservative(m_list, matches, rejected_pairs=rejected)
        mention_to_entity = {mid: e.entity_id for e in entities for mid in e.mention_ids}
        doc_to_entity = {
            m.document_id: mention_to_entity[m.mention_id]
            for m in m_list
            if m.entity_type == "DOCUMENT" and m.mention_id in mention_to_entity
        }

        # Pre-index parcel entities per document for strict semantic relationship endpoints
        doc_parcels: dict[str, list[str]] = {}
        for m in m_list:
            if m.entity_type == "LAND_PARCEL":
                peid = mention_to_entity.get(m.mention_id)
                if peid:
                    doc_parcels.setdefault(m.document_id, []).append(peid)

        # Discover evidence-supported relationships with strict semantic endpoint constraints.
        # NEVER target a DOCUMENT with CLAIMED_OWNER_OF / RECORDED_HOLDER_OF / TAXPAYER_FOR!
        relationships: list[EntityRelationshipRecord] = []
        seen_rel: set[tuple[str, str, str, str]] = set()
        for m in m_list:
            if m.entity_type == "DOCUMENT":
                continue
            src_eid = mention_to_entity.get(m.mention_id)
            doc_eid = doc_to_entity.get(m.document_id)
            if not src_eid or not doc_eid:
                continue
            uncertainty_note: str | None = None
            if m.entity_type == "LAND_PARCEL":
                rtype: RelationshipTypeLiteral = "REFERENCES_PARCEL"
                src_use, tgt_use = doc_eid, src_eid
            elif m.entity_type == "TRANSACTION":
                rtype = "REFERENCES_DOCUMENT"
                src_use, tgt_use = doc_eid, src_eid
            else:
                mapped_type = _ROLE_TO_REL.get(m.semantic_role or "", "MENTIONED_IN")
                if mapped_type in {"CLAIMED_OWNER_OF", "RECORDED_HOLDER_OF", "TAXPAYER_FOR"}:
                    anchored_parcels = doc_parcels.get(m.document_id) or []
                    if anchored_parcels:
                        rtype = mapped_type
                        src_use, tgt_use = src_eid, anchored_parcels[0]
                        uncertainty_note = "Document claim only — NOT legally verified ownership."
                    else:
                        rtype = "MENTIONED_IN"
                        src_use, tgt_use = src_eid, doc_eid
                        uncertainty_note = (
                            f"Role '{m.semantic_role}' extracted from document; "
                            "no anchored land parcel established on this document."
                        )
                else:
                    rtype = mapped_type
                    src_use, tgt_use = src_eid, doc_eid

            rk = (src_use, tgt_use, rtype, m.document_id)
            if rk in seen_rel:
                continue
            seen_rel.add(rk)
            relationships.append(
                EntityRelationshipRecord(
                    relationship_id=_deterministic_id(*rk),
                    source_entity_id=src_use,
                    target_entity_id=tgt_use,
                    relationship_type=rtype,
                    source_document_id=m.document_id,
                    source_document_version_id=m.document_version_id,
                    supporting_field_ids=[m.field_id] if m.field_id else [],
                    evidence_references=m.evidence_references,
                    extraction_method=m.extraction_method,
                    review_status=m.human_review_status,
                    uncertainty=uncertainty_note,
                )
            )

        dur_ms = round((time.perf_counter() - t0) * 1000, 2)
        summary = {
            "total_mentions": len(m_list),
            "person_mentions": sum(1 for m in m_list if m.entity_type == "PERSON"),
            "parcel_mentions": sum(1 for m in m_list if m.entity_type == "LAND_PARCEL"),
            "organization_mentions": sum(1 for m in m_list if m.entity_type == "ORGANIZATION"),
            "government_authority_mentions": sum(1 for m in m_list if m.entity_type == "GOVERNMENT_AUTHORITY"),
            "transaction_mentions": sum(1 for m in m_list if m.entity_type == "TRANSACTION"),
            "candidate_entities": len(entities),
            "candidate_matches": len(matches),
            "strong_candidates": sum(1 for m in matches if m.match_status == "STRONG_CANDIDATE"),
            "possible_matches": sum(1 for m in matches if m.match_status == "POSSIBLE_MATCH"),
            "ambiguous_or_review": sum(1 for m in matches if m.match_status == "REQUIRES_REVIEW"),
            "conflicting_identities": sum(1 for m in matches if m.match_status == "CONFLICTING_IDENTITY"),
            "review_required_matches": sum(1 for m in matches if m.review_required),
            "relationships": len(relationships),
            "duration_ms": dur_ms,
        }
        return EntityIntelligenceResult(
            mentions=m_list,
            entities=entities,
            matches=matches,
            relationships=relationships,
            summary=summary,
            duration_ms=dur_ms,
        )


def run_baseline_comparison(mentions: list[EntityMentionRecord]) -> dict[str, Any]:
    """Compare Method A (exact normalized), Method B (fuzzy name only), Method C (contextual) on identical PERSON mentions."""
    import difflib

    persons = [m for m in mentions if m.entity_type == "PERSON"]
    n = len(persons)
    pairs = [(persons[i], persons[j]) for i in range(n) for j in range(i + 1, n)]

    # Method A: Exact normalized string matching
    t0 = time.perf_counter()
    a_match = sum(1 for x, y in pairs if x.normalized_value and x.normalized_value == y.normalized_value)
    a_ms = round((time.perf_counter() - t0) * 1000, 2)

    # Method B: Lightweight fuzzy name only (SequenceMatcher >= 0.78)
    t1 = time.perf_counter()
    b_match = 0
    b_amb = 0
    for x, y in pairs:
        r = difflib.SequenceMatcher(None, x.normalized_value, y.normalized_value).ratio()
        if r >= 0.78:
            b_match += 1
        elif r >= 0.60:
            b_amb += 1
    b_ms = round((time.perf_counter() - t1) * 1000, 2)

    # Method C: Proposed contextual entity matching
    t2 = time.perf_counter()
    c_match = c_amb = c_conf = 0
    for x, y in pairs:
        mc = compare_person_mentions(x, y)
        if mc.match_status in {"STRONG_CANDIDATE", "POSSIBLE_MATCH"}:
            c_match += 1
        elif mc.match_status == "REQUIRES_REVIEW":
            c_amb += 1
        elif mc.match_status == "CONFLICTING_IDENTITY":
            c_conf += 1
    c_ms = round((time.perf_counter() - t2) * 1000, 2)

    return {
        "person_mentions_compared": n,
        "total_pairs": len(pairs),
        "method_a_exact_normalized": {
            "proposed_matches": a_match,
            "ambiguous_candidates": 0,
            "conflicting_candidates": 0,
            "duration_ms": a_ms,
        },
        "method_b_fuzzy_name_only": {
            "threshold": 0.78,
            "proposed_matches": b_match,
            "ambiguous_candidates": b_amb,
            "conflicting_candidates": 0,
            "duration_ms": b_ms,
        },
        "method_c_proposed_contextual": {
            "proposed_matches": c_match,
            "ambiguous_candidates": c_amb,
            "conflicting_candidates": c_conf,
            "duration_ms": c_ms,
        },
        "note": "Diagnostic comparison only — no ground-truth P/R/F1 claimed without independently verified labels.",
    }
