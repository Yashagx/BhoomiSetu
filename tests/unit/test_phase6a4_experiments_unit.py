"""Phase 6A.4 unit tests for evaluation scoring, experiments registry, ablations, and comparison."""

from __future__ import annotations

from eval.experiments import (
    ABLATION_REGISTRY,
    ERROR_TAXONOMY,
    METHOD_REGISTRY,
    ExperimentRunner,
    compare_method_results,
    compute_descriptive_stats,
    summarize_errors,
)
from eval.experiments.contracts import ErrorRecord
from eval.metrics import score_release_against_predictions


def _sample_docs() -> dict[str, list[dict]]:
    txt = "Survey No 125/3A Owner Ramesh Kumar Extent 2.50 Acre Date 12/03/2021 Village Kattankulathur"
    words = [{"word_identifier": f"p1-w{i+1}", "text": w, "confidence": 92.0} for i, w in enumerate(txt.split())]
    return {
        "Tamil Nadu": [
            {"document_id": "T-DOC-1", "state": "Tamil Nadu", "languages": ["eng"], "pages": [{"page_number": 1, "raw_text": txt, "text": txt, "words": words}]},
            {"document_id": "T-DOC-2", "state": "Tamil Nadu", "languages": ["eng"], "pages": [{"page_number": 1, "raw_text": txt.replace("2.50", "2.00"), "text": txt.replace("2.50", "2.00"), "words": words}]},
        ]
    }


def test_registry_and_error_taxonomy() -> None:
    assert set(METHOD_REGISTRY.keys()) == {"M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"}
    assert set(ABLATION_REGISTRY.keys()) == {"A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"}
    assert len(ERROR_TAXONOMY) == 21
    assert METHOD_REGISTRY["M2"].requires_llm is True
    assert METHOD_REGISTRY["M3"].requires_llm is True
    assert METHOD_REGISTRY["M1"].requires_llm is False


def test_score_release_against_predictions_real_math() -> None:
    gt = {
        "documents": [
            {
                "document_id": "D1",
                "ocr_transcription": "abc def",
                "classification_data": {"document_type": "patta"},
                "fields_data": [{"field_name": "survey_number", "value": "125"}],
                "regions_data": [{"field_name": "survey_number", "bbox": [0, 0, 10, 10]}],
            }
        ],
        "comparisons": [{"doc_a_id": "D1", "doc_b_id": "D2", "label": "DISCREPANCY"}],
        "same_entity_pairs": [["E1", "E2"]],
        "temporal_orders": [{"a": "EV1", "b": "EV2", "relation": "BEFORE"}],
    }
    pred = {
        "documents": [
            {
                "document_id": "D1",
                "ocr_text": "abc def",
                "document_type": "patta",
                "fields": [{"field_name": "survey_number", "normalized_value": "125", "bbox": [0, 0, 10, 10]}],
            }
        ],
        "discrepancies": [{"doc_a_id": "D1", "doc_b_id": "D2"}],
        "same_entity_pairs": [["E1", "E2"]],
        "temporal_orders": [{"a": "EV1", "b": "EV2", "relation": "BEFORE"}],
    }
    out = score_release_against_predictions(gt, pred)
    assert out["status"] == "COMPLETED"
    assert out["tasks"]["ocr"]["mean_cer"] == 0.0
    assert out["tasks"]["classification"]["accuracy"] == 1.0
    assert out["tasks"]["extraction"]["f1"] == 1.0
    assert out["tasks"]["entity_resolution"]["f1"] == 1.0
    assert out["tasks"]["discrepancies"]["f1"] == 1.0
    assert out["tasks"]["temporal_ordering"]["accuracy"] == 1.0
    assert out["tasks"]["evidence_localization"]["mean_iou"] == 1.0
    assert out["tasks"]["report_faithfulness"]["status"] == "AWAITING_REFERENCE_DATA"


def test_runner_m1_m8_ablation_and_comparison() -> None:
    runner = ExperimentRunner()
    res, cancelled = runner.run_methods(
        docs_by_case=_sample_docs(),
        method_ids=["M1", "M8"],
        ablation_ids=["A2", "A6"],
    )
    assert not cancelled
    by_id = {r.method_id: r for r in res}
    assert by_id["M1"].status == "COMPLETED"
    assert by_id["M8"].status == "COMPLETED"
    assert by_id["M8"].reference_metrics_status == "AWAITING_REFERENCE_DATA"
    assert by_id["A2"].metrics["total_fields"] == 0
    assert by_id["A6"].metrics["reports_generated"] == 0
    cmp_out = compare_method_results(by_id["M1"], by_id["M8"])
    assert cmp_out["comparable_population"] is True


def test_stats_and_error_summary() -> None:
    st = compute_descriptive_stats([10.0, 20.0, 30.0], eligible_denominator=4)
    assert st["sample_count"] == 3
    assert st["missing_count"] == 1
    assert st["mean"] == 20.0
    errs = [
        ErrorRecord(category="MODEL_JSON_FAILURE", agent="llm", method_id="M2", detail="bad json"),
        ErrorRecord(category="CITATION_MISMATCH", agent="verifier", method_id="M4", requires_ground_truth=True, detail="unverified"),
    ]
    sm = summarize_errors(errs)
    assert sm["total"] == 2
    assert sm["technical_failures"] == 1
    assert sm["requires_ground_truth_confirmation"] == 1
