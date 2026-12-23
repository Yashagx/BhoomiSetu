"""Explainable deterministic entity, parcel, and organization matching engine (Phase 4A).

Uses Python stdlib SequenceMatcher + token/initial/jurisdiction/conflict features (zero heavy ML deps).
Scores are heuristic diagnostics, NOT calibrated probabilities. Missing info != agreement.
"""

from __future__ import annotations

import difflib
import uuid

from agents.entity.normalizer import initials_compatible, parse_survey_parent, sorted_name_tokens
from core.contracts.entity_intelligence import (
    DEFAULT_MATCH_WEIGHTS,
    POSSIBLE_MATCH_THRESHOLD,
    REVIEW_THRESHOLD,
    STRONG_CANDIDATE_THRESHOLD,
    EntityCandidateMatch,
    EntityMentionRecord,
    MatchStatusLiteral,
    ParcelRelationLiteral,
)


def _token_jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _seq_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def compare_person_mentions(
    a: EntityMentionRecord,
    b: EntityMentionRecord,
    weights: dict[str, float] | None = None,
) -> EntityCandidateMatch:
    w = weights or DEFAULT_MATCH_WEIGHTS
    matching: list[str] = []
    conflicts: list[str] = []
    missing: list[str] = []
    contribs: dict[str, float] = {}

    na, nb = a.normalized_value, b.normalized_value
    ta, tb = sorted_name_tokens(na), sorted_name_tokens(nb)
    score = 0.0

    # Cross-script check: do not fabricate equivalence without transliteration/evidence
    if a.script != b.script and a.script != "unknown" and b.script != "unknown":
        conflicts.append(f"Different scripts ({a.script} vs {b.script}); no automatic transliteration match.")
        return EntityCandidateMatch(
            match_id=str(uuid.uuid4()),
            entity_type="PERSON",
            mention_a_id=a.mention_id,
            mention_b_id=b.mention_id,
            raw_value_a=a.raw_value,
            raw_value_b=b.raw_value,
            normalized_a=na,
            normalized_b=nb,
            similarity_score=0.1,
            match_status="REQUIRES_REVIEW",
            matching_features=[],
            conflicting_features=conflicts,
            missing_attributes=["verified_transliteration"],
            feature_contributions={"cross_script_penalty": -0.3},
            review_required=True,
            explanation="Cross-script person names require human review or verified transliteration.",
        )

    if na and na == nb:
        matching.append("Exact normalized name match")
        contribs["exact_normalized_name"] = w["exact_normalized_name"]
        score += w["exact_normalized_name"]
    elif ta and ta == tb:
        matching.append("Identical name tokens (order variation)")
        contribs["token_order_match"] = round(w["exact_normalized_name"] * 0.9, 3)
        score += w["exact_normalized_name"] * 0.9
    elif initials_compatible(na.split(), nb.split()):
        matching.append("Compatible initials (e.g. abbreviated initial matches full token)")
        contribs["initial_compatibility"] = w["initial_compatibility"] + 0.35
        score += w["initial_compatibility"] + 0.35
    else:
        jac = _token_jaccard(ta, tb)
        ed = _seq_ratio(na, nb)
        tok_sim = max(jac, ed)
        if tok_sim >= 0.65:
            matching.append(f"Similar name tokens (similarity {tok_sim:.2f})")
            c_val = round(w["token_similarity"] * tok_sim, 3)
            contribs["token_similarity"] = c_val
            score += c_val
        elif tok_sim < 0.45:
            conflicts.append(f"Dissimilar names ({tok_sim:.2f})")

    # Contextual attributes (missing != agreement)
    ca, cb = a.context_attributes, b.context_attributes

    # Parent/spouse comparison
    pa, pb = (ca.get("parent_name") or "").strip().lower(), (cb.get("parent_name") or "").strip().lower()
    if pa and pb:
        if pa == pb or _seq_ratio(pa, pb) >= 0.85:
            matching.append("Matching parent/spouse reference")
            contribs["parent_spouse_match"] = w["parent_spouse_match"]
            score += w["parent_spouse_match"]
        else:
            conflicts.append(f"Conflicting parent/spouse reference ('{pa}' vs '{pb}')")
            contribs["parent_spouse_conflict"] = -0.35
            score -= 0.35
    else:
        missing.append("parent_or_spouse_name")

    # Explicit identifier (e.g., passbook/account ID)
    ida, idb = (ca.get("identifier") or "").strip().lower(), (cb.get("identifier") or "").strip().lower()
    if ida and idb:
        if ida == idb:
            matching.append("Matching explicit identifier")
            contribs["explicit_identifier_match"] = w["explicit_identifier_match"]
            score += w["explicit_identifier_match"]
        else:
            conflicts.append(f"Conflicting explicit identifier ('{ida}' vs '{idb}')")
            contribs["identifier_conflict"] = -0.50
            score -= 0.50
    else:
        missing.append("explicit_identifier")

    # Locality comparison
    va, vb = (ca.get("village") or "").strip().lower(), (cb.get("village") or "").strip().lower()
    sa, sb = (ca.get("state") or "").strip().lower(), (cb.get("state") or "").strip().lower()
    if sa and sb and sa != sb:
        conflicts.append(f"Different states ('{sa}' vs '{sb}')")
        contribs["state_conflict"] = -0.25
        score -= 0.25
    if va and vb:
        if va == vb:
            matching.append("Shared village/locality")
            contribs["locality_similarity"] = w["locality_similarity"]
            score += w["locality_similarity"]
        else:
            conflicts.append(f"Different villages ('{va}' vs '{vb}')")
    else:
        missing.append("village_or_locality")

    # Shared parcel references
    parcels_a = {str(p).lower() for p in (ca.get("parcel_refs") or []) if p}
    parcels_b = {str(p).lower() for p in (cb.get("parcel_refs") or []) if p}
    if parcels_a and parcels_b:
        if parcels_a & parcels_b:
            matching.append("Shared parcel reference")
            contribs["shared_parcel"] = w["shared_parcel"]
            score += w["shared_parcel"]
    else:
        missing.append("shared_parcel_reference")

    # Role compatibility (never merge witness/issuing_officer automatically with landowner)
    ra, rb = (a.semantic_role or "unknown"), (b.semantic_role or "unknown")
    incompatible_pairs = {("father", "claimed_owner"), ("witness", "purchaser"), ("issuing_officer", "claimed_owner"), ("issuing_officer", "pattadar")}
    if (ra, rb) in incompatible_pairs or (rb, ra) in incompatible_pairs:
        conflicts.append(f"Incompatible contextual roles ({ra} vs {rb})")
        contribs["role_conflict"] = -0.30
        score -= 0.30
    elif ra == rb and ra != "unknown":
        matching.append(f"Compatible role ({ra})")
        contribs["role_compatibility"] = w["role_compatibility"]
        score += w["role_compatibility"]

    clamped = round(max(0.0, min(1.0, score)), 4)

    # Conservative decision logic: conflicts always block STRONG_CANDIDATE!
    if any("identifier" in c.lower() or "parent/spouse" in c.lower() or "incompatible" in c.lower() for c in conflicts):
        status: MatchStatusLiteral = "CONFLICTING_IDENTITY"
        rev_req = True
    elif clamped >= STRONG_CANDIDATE_THRESHOLD and not conflicts and (bool(matching) and len(matching) >= 2):
        status = "STRONG_CANDIDATE"
        rev_req = True
    elif clamped >= POSSIBLE_MATCH_THRESHOLD:
        status = "POSSIBLE_MATCH"
        rev_req = True
    elif clamped >= REVIEW_THRESHOLD:
        status = "REQUIRES_REVIEW"
        rev_req = True
    else:
        status = "DISTINCT"
        rev_req = False

    expl = (
        f"Score {clamped:.2f} (heuristic, not probability). "
        f"Matches: {len(matching)}. Conflicts: {len(conflicts)}. Missing: {len(missing)}."
    )
    return EntityCandidateMatch(
        match_id=str(uuid.uuid4()),
        entity_type="PERSON",
        mention_a_id=a.mention_id,
        mention_b_id=b.mention_id,
        raw_value_a=a.raw_value,
        raw_value_b=b.raw_value,
        normalized_a=na,
        normalized_b=nb,
        similarity_score=clamped,
        match_status=status,
        matching_features=matching,
        conflicting_features=conflicts,
        missing_attributes=missing,
        feature_contributions=contribs,
        supporting_evidence=[
            {"document_id": a.document_id, "field_id": a.field_id, "page": a.source_page, "text": a.supporting_text},
            {"document_id": b.document_id, "field_id": b.field_id, "page": b.source_page, "text": b.supporting_text},
        ],
        review_required=rev_req,
        explanation=expl,
    )


def compare_parcel_mentions(a: EntityMentionRecord, b: EntityMentionRecord) -> EntityCandidateMatch:
    """Jurisdiction- and namespace-aware parcel comparison. Never equates survey nos across states or different namespaces."""
    matching: list[str] = []
    conflicts: list[str] = []
    missing: list[str] = []
    contribs: dict[str, float] = {}

    ns_a = str(a.context_attributes.get("namespace") or a.semantic_role or "parcel")
    ns_b = str(b.context_attributes.get("namespace") or b.semantic_role or "parcel")
    st_a = str(a.context_attributes.get("state") or "").lower()
    st_b = str(b.context_attributes.get("state") or "").lower()
    vil_a = str(a.context_attributes.get("village") or "").lower()
    vil_b = str(b.context_attributes.get("village") or "").lower()
    area_a = a.context_attributes.get("area_sqm")
    area_b = b.context_attributes.get("area_sqm")

    score = 0.0
    rel: ParcelRelationLiteral = "DISTINCT_PARCEL"
    status: MatchStatusLiteral = "DISTINCT"

    if st_a and st_b and st_a != st_b:
        conflicts.append(f"Different states ({st_a} vs {st_b}); identical identifiers are NOT assumed same parcel.")
        rel = "DISTINCT_PARCEL"
        status = "CONFLICTING_IDENTITY"
    elif ns_a != ns_b:
        conflicts.append(f"Different identifier namespaces ({ns_a} vs {ns_b}).")
        rel = "RELATED_PARCEL" if (vil_a and vil_a == vil_b) else "DISTINCT_PARCEL"
        status = "REQUIRES_REVIEW" if rel == "RELATED_PARCEL" else "DISTINCT"
    else:
        na, nb = a.normalized_value, b.normalized_value
        if na and na == nb:
            matching.append(f"Exact {ns_a} identifier match ({na})")
            contribs["identifier_exact"] = 0.65
            score += 0.65
            rel = "SAME_PARCEL_CANDIDATE"
        elif parse_survey_parent(na) and parse_survey_parent(na) == parse_survey_parent(nb) and na != nb:
            matching.append(f"Shared parent survey number ({parse_survey_parent(na)})")
            conflicts.append(f"Different subdivision ({na} vs {nb})")
            contribs["parent_survey"] = 0.45
            score += 0.45
            rel = "POSSIBLE_SUBDIVISION"
        else:
            missing.append("matching_identifier")

        if vil_a and vil_b:
            if vil_a == vil_b:
                matching.append("Same village/mouza")
                contribs["same_village"] = 0.25
                score += 0.25
            else:
                conflicts.append(f"Different villages ({vil_a} vs {vil_b})")
                score -= 0.20
        else:
            missing.append("village_or_mouza")

        if area_a and area_b:
            if str(area_a) == str(area_b):
                matching.append("Matching normalized area (sq.m)")
                contribs["area_match"] = 0.10
                score += 0.10
            else:
                conflicts.append(f"Area disagreement ({area_a} vs {area_b} sq.m) — relationship preserved for review")
        else:
            missing.append("normalized_area")

        score = round(max(0.0, min(1.0, score)), 4)
        if rel == "SAME_PARCEL_CANDIDATE" and not any("Different villages" in c for c in conflicts):
            status = "STRONG_CANDIDATE" if score >= STRONG_CANDIDATE_THRESHOLD else "POSSIBLE_MATCH"
        elif rel == "POSSIBLE_SUBDIVISION":
            status = "REQUIRES_REVIEW"
        elif score >= POSSIBLE_MATCH_THRESHOLD:
            status = "POSSIBLE_MATCH"
        else:
            status = "DISTINCT"

    return EntityCandidateMatch(
        match_id=str(uuid.uuid4()),
        entity_type="LAND_PARCEL",
        mention_a_id=a.mention_id,
        mention_b_id=b.mention_id,
        raw_value_a=a.raw_value,
        raw_value_b=b.raw_value,
        normalized_a=a.normalized_value,
        normalized_b=b.normalized_value,
        similarity_score=round(max(0.0, min(1.0, score)), 4),
        match_status=status,
        parcel_relation=rel,
        matching_features=matching,
        conflicting_features=conflicts,
        missing_attributes=missing,
        feature_contributions=contribs,
        review_required=status not in {"DISTINCT"},
        explanation=f"Parcel relation: {rel}. Heuristic score {score:.2f}.",
    )


def compare_org_mentions(a: EntityMentionRecord, b: EntityMentionRecord) -> EntityCandidateMatch:
    """Conservative organization/authority matching preserving state/district/branch jurisdiction."""
    matching: list[str] = []
    conflicts: list[str] = []
    missing: list[str] = []
    contribs: dict[str, float] = {}
    score = 0.0

    sa = str(a.context_attributes.get("state") or "").lower()
    sb = str(b.context_attributes.get("state") or "").lower()
    ba = str(a.context_attributes.get("branch") or "").lower()
    bb = str(b.context_attributes.get("branch") or "").lower()

    if a.normalized_value == b.normalized_value and a.normalized_value:
        matching.append("Exact normalized organization name")
        contribs["exact_name"] = 0.65
        score += 0.65
    else:
        r = _seq_ratio(a.normalized_value, b.normalized_value)
        if r >= 0.8:
            matching.append(f"Similar organization name ({r:.2f})")
            contribs["fuzzy_name"] = round(0.45 * r, 3)
            score += 0.45 * r
        else:
            conflicts.append(f"Dissimilar organization names ({r:.2f})")

    if sa and sb and sa != sb:
        conflicts.append(f"Different state jurisdiction ({sa} vs {sb})")
        score -= 0.40
    if ba and bb and ba != bb:
        conflicts.append(f"Different branch/office ({ba} vs {bb})")
        score -= 0.35

    score = round(max(0.0, min(1.0, score)), 4)
    if conflicts and any("Different" in c for c in conflicts):
        status: MatchStatusLiteral = "CONFLICTING_IDENTITY"
    elif score >= STRONG_CANDIDATE_THRESHOLD and not conflicts:
        status = "STRONG_CANDIDATE"
    elif score >= POSSIBLE_MATCH_THRESHOLD:
        status = "POSSIBLE_MATCH"
    else:
        status = "DISTINCT"

    return EntityCandidateMatch(
        match_id=str(uuid.uuid4()),
        entity_type=a.entity_type,
        mention_a_id=a.mention_id,
        mention_b_id=b.mention_id,
        raw_value_a=a.raw_value,
        raw_value_b=b.raw_value,
        normalized_a=a.normalized_value,
        normalized_b=b.normalized_value,
        similarity_score=score,
        match_status=status,
        matching_features=matching,
        conflicting_features=conflicts,
        missing_attributes=missing,
        feature_contributions=contribs,
        review_required=status != "DISTINCT",
        explanation=f"Organization/authority score {score:.2f}.",
    )
