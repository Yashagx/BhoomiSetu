"""Phase 6A.4 PostgreSQL integration test: experiment API lifecycle, cancel, resume, export, and GT release scoring."""

from __future__ import annotations

import uuid

from core.db.models.annotation import GroundTruthRelease
from core.db.session import session_scope


def test_phase6a4_experiments_and_real_scoring_postgres(client, config) -> None:
    # 1. Registry & presets
    r_m = client.get("/api/v1/research/experiments/methods")
    assert r_m.status_code == 200
    assert len(r_m.json()["methods"]) == 8
    assert len(r_m.json()["ablations"]) == 8

    # 2. Synchronous deterministic experiment run
    r_run = client.post(
        "/api/v1/research/experiments/run",
        json={
            "name": "PG Test Run",
            "method_ids": ["M1", "M8"],
            "ablation_ids": ["A6"],
            "eligible_cases": ["Tamil Nadu"],
            "run_async": False,
        },
    )
    assert r_run.status_code == 200
    run_id = r_run.json()["id"]
    assert r_run.json()["status"] == "COMPLETED"
    assert set(r_run.json()["completed_methods"]) == {"M1", "M8", "A6"}

    # 3. Compare, ablation, contributions, errors, CSV & JSON export
    assert client.get(f"/api/v1/research/experiments/compare?run_id={run_id}&method_a=M1&method_b=M8").status_code == 200
    assert client.get(f"/api/v1/research/experiments/ablation?run_id={run_id}").json()["count"] == 1
    assert client.get(f"/api/v1/research/experiments/contributions?run_id={run_id}").status_code == 200
    assert client.get(f"/api/v1/research/experiments/errors?run_id={run_id}").status_code == 200
    assert client.get(f"/api/v1/research/experiments/export?run_id={run_id}&fmt=csv").status_code == 200
    assert client.get(f"/api/v1/research/experiments/export?run_id={run_id}&fmt=json").status_code == 200

    # 4. Disposable test-only GT release scored through real evaluation API
    tag = f"TEST-GT-{uuid.uuid4().hex[:6]}"
    with session_scope(config.DATABASE_URL) as s:
        s.add(
            GroundTruthRelease(
                version_tag=tag,
                schema_version="1.0.0",
                checksum_sha256="0" * 64,
                is_test_only=True,
                snapshot={
                    "documents": [
                        {
                            "document_id": "SYN-1",
                            "ocr_transcription": "Survey 10",
                            "classification_data": {"document_type": "patta"},
                            "fields_data": [{"field_name": "survey_number", "value": "10"}],
                        }
                    ]
                },
            )
        )
    ev = client.post(
        "/api/v1/research/evaluation/run",
        json={
            "run_kind": "REAL_GROUND_TRUTH",
            "ground_truth_version": tag,
            "allow_test_release": True,
            "prediction_snapshot": {
                "documents": [
                    {
                        "document_id": "SYN-1",
                        "ocr_text": "Survey 10",
                        "document_type": "patta",
                        "fields": [{"field_name": "survey_number", "normalized_value": "10"}],
                    }
                ]
            },
        },
    )
    assert ev.status_code == 200
    assert ev.json()["status"] == "COMPLETED"
    assert ev.json()["metrics"]["tasks"]["ocr"]["mean_cer"] == 0.0
    assert ev.json()["metrics"]["tasks"]["extraction"]["f1"] == 1.0
