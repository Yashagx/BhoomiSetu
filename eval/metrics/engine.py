"""Phase 6A.3 Research Evaluation Metrics Engine.

Mathematically sound, explicit undefined-denominator handling (never fabricates 0% or 100%).
Supports: OCR CER/WER, Classification Acc/P/R/F1/Macro/Weighted/Confusion Matrix, Extraction 1-to-1,
Entity Pairwise, Discrepancy (explicit negatives only), Temporal Ordering, and Evidence IoU.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from typing import Any


def _levenshtein(seq_a: list[Any] | str, seq_b: list[Any] | str) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        ai = seq_a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ai == seq_b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[m]


def compute_prf1(tp: int, fp: int, fn: int) -> dict[str, float | int | None]:
    prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
    rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec is not None and rec is not None and (prec + rec) > 0) else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1}


def compute_cer(reference: str, hypothesis: str, *, normalize_nfc: bool = True) -> dict[str, Any]:
    ref = unicodedata.normalize("NFC", reference) if normalize_nfc else reference
    hyp = unicodedata.normalize("NFC", hypothesis) if normalize_nfc else hypothesis
    if len(ref) == 0:
        return {"cer": None, "edit_distance": _levenshtein(ref, hyp), "ref_length": 0, "status": "EMPTY_REFERENCE"}
    dist = _levenshtein(ref, hyp)
    return {"cer": round(dist / len(ref), 4), "edit_distance": dist, "ref_length": len(ref), "status": "COMPUTED"}


def compute_wer(reference: str, hypothesis: str, *, normalize_nfc: bool = True) -> dict[str, Any]:
    ref_s = unicodedata.normalize("NFC", reference) if normalize_nfc else reference
    hyp_s = unicodedata.normalize("NFC", hypothesis) if normalize_nfc else hypothesis
    ref_w = ref_s.split()
    hyp_w = hyp_s.split()
    if len(ref_w) == 0:
        return {"wer": None, "edit_distance": _levenshtein(ref_w, hyp_w), "ref_words": 0, "status": "EMPTY_REFERENCE"}
    dist = _levenshtein(ref_w, hyp_w)
    return {"wer": round(dist / len(ref_w), 4), "edit_distance": dist, "ref_words": len(ref_w), "status": "COMPUTED"}


def compute_classification_metrics(refs: list[str], preds: list[str]) -> dict[str, Any]:
    if not refs or len(refs) != len(preds):
        return {"accuracy": None, "macro_f1": None, "weighted_f1": None, "status": "INSUFFICIENT_DATA", "support": 0}
    correct = sum(1 for r, p in zip(refs, preds, strict=True) if r == p)
    abstentions = sum(1 for p in preds if p.lower() in {"unknown", "abstain", ""})
    labels = sorted(set(refs) | set(preds))
    per_class: dict[str, dict[str, Any]] = {}
    confusion: dict[str, dict[str, int]] = {r: {c: 0 for c in labels} for r in labels}
    for r, p in zip(refs, preds, strict=True):
        confusion[r][p] += 1
    f1s: list[float] = []
    weighted_sum = 0.0
    total_ref = len(refs)
    for lbl in labels:
        tp = sum(1 for r, p in zip(refs, preds, strict=True) if r == lbl and p == lbl)
        fp = sum(1 for r, p in zip(refs, preds, strict=True) if r != lbl and p == lbl)
        fn = sum(1 for r, p in zip(refs, preds, strict=True) if r == lbl and p != lbl)
        m = compute_prf1(tp, fp, fn)
        sup = sum(1 for r in refs if r == lbl)
        per_class[lbl] = {**m, "support": sup}
        if m["f1"] is not None:
            f1s.append(float(m["f1"]))
            weighted_sum += float(m["f1"]) * sup
    return {
        "support": total_ref,
        "accuracy": round(correct / total_ref, 4),
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else None,
        "weighted_f1": round(weighted_sum / total_ref, 4) if total_ref > 0 else None,
        "abstention_rate": round(abstentions / total_ref, 4),
        "per_class": per_class,
        "confusion_matrix": confusion,
        "status": "COMPUTED",
    }


def compute_extraction_metrics(ref_items: list[tuple[str, str]], pred_items: list[tuple[str, str]]) -> dict[str, Any]:
    """One-to-one multiset alignment on (field_name, normalized_value) preventing double counting."""
    rc = Counter((k.lower(), v.strip().lower()) for k, v in ref_items)
    pc = Counter((k.lower(), v.strip().lower()) for k, v in pred_items)
    tp = sum((rc & pc).values())
    fp = sum((pc - rc).values())
    fn = sum((rc - pc).values())
    return {**compute_prf1(tp, fp, fn), "ref_count": len(ref_items), "pred_count": len(pred_items)}


def compute_pairwise_entity_metrics(
    ref_same_pairs: set[tuple[str, str]],
    pred_same_pairs: set[tuple[str, str]],
) -> dict[str, Any]:
    r_norm = {tuple(sorted(p)) for p in ref_same_pairs}
    p_norm = {tuple(sorted(p)) for p in pred_same_pairs}
    tp = len(r_norm & p_norm)
    fp = len(p_norm - r_norm)  # false merges
    fn = len(r_norm - p_norm)  # missed matches
    return {**compute_prf1(tp, fp, fn), "false_merges": fp, "missed_matches": fn}


def compute_discrepancy_metrics(
    ref_positive: set[str],
    pred_positive: set[str],
    explicit_negative: set[str] | None = None,
) -> dict[str, Any]:
    tp = len(ref_positive & pred_positive)
    fp = len(pred_positive - ref_positive)
    fn = len(ref_positive - pred_positive)
    tn = len((explicit_negative or set()) - pred_positive)
    out = compute_prf1(tp, fp, fn)
    out["tn"] = tn if explicit_negative is not None else None
    out["fpr"] = round(fp / (fp + tn), 4) if (explicit_negative is not None and (fp + tn) > 0) else None
    return out


def compute_bbox_iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """Intersection-over-Union for (x1, y1, x2, y2) boxes in common page coordinates."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return round(inter / union, 4) if union > 0 else 0.0


def compute_temporal_order_metrics(
    ref_orders: dict[tuple[str, str], str],
    pred_orders: dict[tuple[str, str], str],
) -> dict[str, Any]:
    """Compare predicted temporal relations (e.g., BEFORE/AFTER/OVERLAPS) against reference pairs."""
    if not ref_orders:
        return {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "evaluated_pairs": 0, "accuracy": None, "correct": 0}
    correct = 0
    missing = 0
    for pair, ref_rel in ref_orders.items():
        if pair not in pred_orders:
            missing += 1
        elif str(pred_orders[pair]).upper() == str(ref_rel).upper():
            correct += 1
    evaluated = len(ref_orders)
    return {
        "status": "COMPUTED",
        "evaluated_pairs": evaluated,
        "missing_predictions": missing,
        "correct": correct,
        "accuracy": round(correct / evaluated, 4) if evaluated > 0 else None,
    }


def compute_relationship_metrics(
    ref_rels: set[tuple[str, str, str]],
    pred_rels: set[tuple[str, str, str]],
) -> dict[str, Any]:
    """Exact tuple match on (source_id, relation_type, target_id)."""
    r = {(a.strip().lower(), rel.strip().upper(), b.strip().lower()) for a, rel, b in ref_rels}
    p = {(a.strip().lower(), rel.strip().upper(), b.strip().lower()) for a, rel, b in pred_rels}
    if not r and not p:
        return {**compute_prf1(0, 0, 0), "status": "INSUFFICIENT_REFERENCE_COVERAGE"}
    return {**compute_prf1(len(r & p), len(p - r), len(r - p)), "status": "COMPUTED"}


def compute_critic_alignment_metrics(
    ref_verdicts: dict[str, str],
    pred_verdicts: dict[str, str],
) -> dict[str, Any]:
    if not ref_verdicts:
        return {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "evaluated": 0, "accuracy": None}
    keys = sorted(ref_verdicts.keys())
    refs = [str(ref_verdicts[k]).upper() for k in keys]
    preds = [str(pred_verdicts.get(k, "UNKNOWN")).upper() for k in keys]
    return compute_classification_metrics(refs, preds)


def score_release_against_predictions(
    gt_snapshot: dict[str, Any],
    pred_snapshot: dict[str, Any],
) -> dict[str, Any]:
    """Score a real frozen GroundTruthRelease snapshot against a separately prepared prediction snapshot.

    Never fabricates accuracy percentages when reference fields are absent; returns
    INSUFFICIENT_REFERENCE_COVERAGE for any task without reference labels.
    """
    gt_docs: list[dict[str, Any]] = list(gt_snapshot.get("documents") or [])
    pred_docs_map: dict[str, dict[str, Any]] = {
        str(d.get("document_id")): d for d in (pred_snapshot.get("documents") or []) if d.get("document_id")
    }
    if not gt_docs:
        return {
            "status": "AWAITING_REFERENCE_DATA",
            "evaluated_documents": 0,
            "tasks": {},
            "errors": [],
        }

    errors: list[dict[str, Any]] = []
    # OCR
    cer_vals: list[float] = []
    wer_vals: list[float] = []
    # Classification
    cls_refs: list[str] = []
    cls_preds: list[str] = []
    # Extraction
    ext_refs: list[tuple[str, str]] = []
    ext_preds: list[tuple[str, str]] = []
    # Evidence IoU
    ious: list[float] = []

    for gd in gt_docs:
        doc_id = str(gd.get("document_id") or "")
        pd = pred_docs_map.get(doc_id)
        if pd is None:
            errors.append({"document_id": doc_id, "category": "MISSING_PREDICTION", "detail": "No prediction for reference document."})
            continue

        ref_ocr = str(gd.get("ocr_transcription") or "").strip()
        if ref_ocr:
            hyp_ocr = str(pd.get("ocr_text") or "")
            c_res = compute_cer(ref_ocr, hyp_ocr)
            w_res = compute_wer(ref_ocr, hyp_ocr)
            if c_res["cer"] is not None:
                cer_vals.append(float(c_res["cer"]))
            if w_res["wer"] is not None:
                wer_vals.append(float(w_res["wer"]))
            if c_res["cer"] and c_res["cer"] > 0.05:
                errors.append({"document_id": doc_id, "category": "OCR_CHARACTER_ERROR", "detail": f"CER={c_res['cer']}"})

        ref_cls = str((gd.get("classification_data") or {}).get("document_type") or gd.get("document_type") or "").strip()
        if ref_cls:
            pred_cls = str(pd.get("document_type") or "unknown").strip()
            cls_refs.append(ref_cls.lower())
            cls_preds.append(pred_cls.lower())
            if ref_cls.lower() != pred_cls.lower():
                errors.append({"document_id": doc_id, "category": "DOCUMENT_CLASSIFICATION_ERROR", "detail": f"ref={ref_cls}, pred={pred_cls}"})

        for f in gd.get("fields_data") or []:
            k = str(f.get("field_name") or f.get("name") or "").strip()
            v = str(f.get("value") or f.get("normalized_value") or "").strip()
            if k and v:
                ext_refs.append((k, v))
        for f in pd.get("fields") or []:
            k = str(f.get("field_name") or f.get("name") or "").strip()
            v = str(f.get("normalized_value") or f.get("value") or f.get("raw_value") or "").strip()
            if k and v:
                ext_preds.append((k, v))

        for reg in gd.get("regions_data") or []:
            rb = reg.get("bbox")
            target_field = str(reg.get("field_name") or "")
            if isinstance(rb, (list, tuple)) and len(rb) == 4:
                match_pb = next(
                    (pf.get("bbox") for pf in (pd.get("fields") or []) if str(pf.get("field_name") or "") == target_field and isinstance(pf.get("bbox"), (list, tuple)) and len(pf.get("bbox")) == 4),
                    None,
                )
                if match_pb is not None:
                    ious.append(compute_bbox_iou(tuple(float(x) for x in rb), tuple(float(x) for x in match_pb)))

    # Comparisons / Discrepancies
    ref_pos: set[str] = set()
    explicit_neg: set[str] = set()
    for cmp_item in gt_snapshot.get("comparisons") or []:
        pair_key = "|".join(sorted([str(cmp_item.get("doc_a_id") or ""), str(cmp_item.get("doc_b_id") or "")]))
        lbl = str(cmp_item.get("label") or "").upper()
        if lbl in {"DISCREPANCY", "INCONSISTENT", "CONFLICT"}:
            ref_pos.add(pair_key)
        elif lbl in {"CONSISTENT", "NO_DISCREPANCY", "COMPATIBLE"}:
            explicit_neg.add(pair_key)
    pred_pos = {
        "|".join(sorted([str(x.get("doc_a_id") or ""), str(x.get("doc_b_id") or "")]))
        for x in (pred_snapshot.get("discrepancies") or [])
    }

    # Entity pairs
    ref_ent = {tuple(sorted((str(p[0]), str(p[1])))) for p in (gt_snapshot.get("same_entity_pairs") or []) if len(p) == 2}
    pred_ent = {tuple(sorted((str(p[0]), str(p[1])))) for p in (pred_snapshot.get("same_entity_pairs") or []) if len(p) == 2}

    # Relationships
    ref_rels = {(str(r[0]), str(r[1]), str(r[2])) for r in (gt_snapshot.get("relationships") or []) if len(r) == 3}
    pred_rels = {(str(r[0]), str(r[1]), str(r[2])) for r in (pred_snapshot.get("relationships") or []) if len(r) == 3}

    # Temporal ordering
    ref_temp = {(str(t["a"]), str(t["b"])): str(t["relation"]) for t in (gt_snapshot.get("temporal_orders") or []) if {"a", "b", "relation"} <= set(t)}
    pred_temp = {(str(t["a"]), str(t["b"])): str(t["relation"]) for t in (pred_snapshot.get("temporal_orders") or []) if {"a", "b", "relation"} <= set(t)}

    # Critic verdicts
    ref_critic = {str(k): str(v) for k, v in (gt_snapshot.get("critic_verdicts") or {}).items()}
    pred_critic = {str(k): str(v) for k, v in (pred_snapshot.get("critic_verdicts") or {}).items()}

    tasks: dict[str, Any] = {
        "ocr": (
            {
                "status": "COMPUTED",
                "documents": len(cer_vals),
                "mean_cer": round(sum(cer_vals) / len(cer_vals), 4),
                "mean_wer": round(sum(wer_vals) / len(wer_vals), 4) if wer_vals else None,
            }
            if cer_vals
            else {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "documents": 0, "mean_cer": None, "mean_wer": None}
        ),
        "classification": compute_classification_metrics(cls_refs, cls_preds),
        "extraction": (
            {**compute_extraction_metrics(ext_refs, ext_preds), "status": "COMPUTED"}
            if ext_refs
            else {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "precision": None, "recall": None, "f1": None, "ref_count": 0, "pred_count": len(ext_preds)}
        ),
        "entity_resolution": (
            {**compute_pairwise_entity_metrics(ref_ent, pred_ent), "status": "COMPUTED"}
            if ref_ent
            else {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "precision": None, "recall": None, "f1": None}
        ),
        "relationships": compute_relationship_metrics(ref_rels, pred_rels),
        "discrepancies": (
            {**compute_discrepancy_metrics(ref_pos, pred_pos, explicit_neg), "status": "COMPUTED"}
            if (ref_pos or explicit_neg)
            else {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "precision": None, "recall": None, "f1": None}
        ),
        "temporal_ordering": compute_temporal_order_metrics(ref_temp, pred_temp),
        "evidence_localization": (
            {"status": "COMPUTED", "regions": len(ious), "mean_iou": round(sum(ious) / len(ious), 4)}
            if ious
            else {"status": "INSUFFICIENT_REFERENCE_COVERAGE", "regions": 0, "mean_iou": None}
        ),
        "critic_alignment": compute_critic_alignment_metrics(ref_critic, pred_critic),
        "report_faithfulness": {"status": "AWAITING_REFERENCE_DATA", "score": None, "note": "Requires human-reviewed claim-to-evidence faithfulness judgments."},
    }
    return {
        "status": "COMPLETED",
        "evaluated_documents": len(gt_docs),
        "tasks": tasks,
        "errors": errors,
    }


def run_controlled_metric_validation() -> dict[str, Any]:
    """Validate all metric formulas against mathematically known synthetic expected values."""
    checks = [
        ("ocr_cer_perfect", compute_cer("abc", "abc")["cer"] == 0.0),
        ("ocr_cer_one_sub", compute_cer("abc", "axc")["cer"] == round(1 / 3, 4)),
        ("ocr_cer_over_100pct", (compute_cer("a", "abcd")["cer"] or 0) > 1.0),
        ("ocr_cer_empty_ref", compute_cer("", "abc")["cer"] is None),
        ("ocr_wer_perfect", compute_wer("a b c", "a b c")["wer"] == 0.0),
        ("ocr_wer_one_del", compute_wer("a b c", "a c")["wer"] == round(1 / 3, 4)),
        ("ocr_wer_empty_ref", compute_wer("", "x")["wer"] is None),
        ("cls_accuracy_macro", compute_classification_metrics(["a", "b", "a"], ["a", "b", "b"])["accuracy"] == round(2 / 3, 4)),
        ("extraction_no_double_count", compute_extraction_metrics([("k", "v")], [("k", "v"), ("k", "v")])["fp"] == 1),
        ("entity_false_merge", compute_pairwise_entity_metrics({("a", "b")}, {("a", "b"), ("c", "d")})["false_merges"] == 1),
        ("discrepancy_explicit_tn", compute_discrepancy_metrics({"p1"}, {"p1", "n1"}, {"n1", "n2"})["tn"] == 1),
        ("iou_exact", compute_bbox_iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0),
        ("iou_disjoint", compute_bbox_iou((0, 0, 5, 5), (10, 10, 15, 15)) == 0.0),
        ("iou_partial", compute_bbox_iou((0, 0, 10, 10), (5, 0, 15, 10)) == round(50 / 150, 4)),
        ("undefined_denom_none", compute_prf1(0, 0, 0)["precision"] is None),
    ]
    passed = sum(1 for _, ok in checks if ok)
    return {
        "label": "controlled_synthetic_metric_validation",
        "total_checks": len(checks),
        "passed": passed,
        "failed": len(checks) - passed,
        "checks": [{"name": n, "passed": ok} for n, ok in checks],
    }
