"""Deterministic case-level evaluation split generator (zero document-level leakage)."""

from __future__ import annotations

from datetime import UTC, datetime

from core.contracts.dataset.models import CaseRegistry


def build_split_manifest(registry: CaseRegistry) -> dict:
    """Build reproducible holdout, leave-one-case-out, and leave-one-state-out splits.

    Note: Because the current approved dataset has exactly 1 fictional case per state,
    leave-one-case-out and leave-one-state-out yield identical partitions and are NOT
    independent pieces of statistical evidence.
    """
    cases = sorted(registry.cases, key=lambda c: c.case_id)
    case_ids = [c.case_id for c in cases]
    doc_by_case = {c.case_id: list(c.document_ids) for c in cases}

    # Case-level holdout (3 dev / 2 eval — previously inspected specimens!)
    holdout_dev = case_ids[:3]
    holdout_eval = case_ids[3:]

    loco_folds = []
    for eval_case in case_ids:
        train_cases = [c for c in case_ids if c != eval_case]
        loco_folds.append(
            {
                "fold_id": f"LOCO-{eval_case}",
                "train_case_ids": train_cases,
                "eval_case_ids": [eval_case],
                "train_document_ids": [d for cid in train_cases for d in doc_by_case[cid]],
                "eval_document_ids": list(doc_by_case[eval_case]),
                "partition_note": "All 5 records of a case stay strictly together.",
            }
        )

    return {
        "split_manifest_version": "1.0.0",
        "dataset_version": registry.dataset_version,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "blind_evaluation_status": "NOT_BLIND_PREVIOUSLY_INSPECTED",
        "disclosure": (
            "All 5 synthetic cases have been inspected during dataset discovery; therefore none "
            "constitute genuinely unseen blind test data until new cases are collected in Stage B+."
        ),
        "strategies": {
            "case_level_holdout_3_2": {
                "description": "Deterministic 3-case dev / 2-case eval partition (no within-case split).",
                "folds": [
                    {
                        "fold_id": "HOLDOUT-01",
                        "train_case_ids": holdout_dev,
                        "eval_case_ids": holdout_eval,
                        "train_document_ids": [d for cid in holdout_dev for d in doc_by_case[cid]],
                        "eval_document_ids": [d for cid in holdout_eval for d in doc_by_case[cid]],
                    }
                ],
            },
            "leave_one_case_out": {
                "description": "5-fold case-level cross-validation.",
                "folds": loco_folds,
            },
            "leave_one_state_out": {
                "description": (
                    "Equivalent to leave_one_case_out on v1.0.0 because each state has exactly 1 case."
                ),
                "equivalent_to": "leave_one_case_out",
                "folds": [
                    {
                        **fold,
                        "fold_id": fold["fold_id"].replace("LOCO-", "LOSO-"),
                    }
                    for fold in loco_folds
                ],
            },
        },
    }
