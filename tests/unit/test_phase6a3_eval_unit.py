"""Phase 6A.3 unit tests: CER, WER, Unicode NFC, classification, extraction, entity, discrepancy, IoU."""

from __future__ import annotations

from eval.metrics import (
    compute_bbox_iou,
    compute_cer,
    compute_classification_metrics,
    compute_discrepancy_metrics,
    compute_extraction_metrics,
    compute_pairwise_entity_metrics,
    compute_prf1,
    compute_wer,
    run_controlled_metric_validation,
)


def test_controlled_metric_validation_suite_all_pass():
    res = run_controlled_metric_validation()
    assert res["total_checks"] == 15
    assert res["passed"] == 15
    assert res["failed"] == 0


def test_cer_wer_unicode_and_empty_reference():
    assert compute_cer("abc", "abc")["cer"] == 0.0
    assert compute_cer("", "abc")["cer"] is None
    assert compute_wer("", "x y")["wer"] is None
    assert (compute_cer("a", "abcd")["cer"] or 0.0) > 1.0
    # NFC normalization check
    assert compute_cer("\u00e9", "e\u0301")["cer"] == 0.0


def test_classification_extraction_entity_discrepancy_and_iou():
    cm = compute_classification_metrics(["sale_deed", "patta", "sale_deed"], ["sale_deed", "patta", "unknown"])
    assert cm["accuracy"] == round(2 / 3, 4)
    assert cm["abstention_rate"] == round(1 / 3, 4)

    ex = compute_extraction_metrics([("survey", "125/3")], [("survey", "125/3"), ("survey", "125/3")])
    assert ex["tp"] == 1 and ex["fp"] == 1 and ex["fn"] == 0

    ent = compute_pairwise_entity_metrics({("p1", "p2")}, {("p1", "p2"), ("p3", "p4")})
    assert ent["false_merges"] == 1 and ent["missed_matches"] == 0

    disc = compute_discrepancy_metrics({"d1"}, {"d1", "neg1"}, {"neg1", "neg2"})
    assert disc["tn"] == 1 and disc["fp"] == 1 and disc["fpr"] == 0.5

    assert compute_bbox_iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert compute_bbox_iou((0, 0, 5, 5), (10, 10, 15, 15)) == 0.0
    assert compute_prf1(0, 0, 0)["f1"] is None
