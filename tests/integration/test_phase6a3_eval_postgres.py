"""Phase 6A.3 PostgreSQL integration test: readiness gate, controlled diagnostic run, real GT block, export."""

from __future__ import annotations

from app.main import create_app
from fastapi.testclient import TestClient


def test_phase6a3_evaluation_apis_postgres(config) -> None:
    cfg = config.model_copy(update={"RESEARCH_MODE_ENABLED": True, "AWS_EXECUTION_ENABLED": False})
    client = TestClient(create_app(cfg))

    # Readiness honestly reports AWAITING_REFERENCE_DATA (no frozen non-test GT)
    rd = client.get("/api/v1/research/evaluation/readiness")
    assert rd.status_code == 200
    assert rd.json()["ready_for_real_evaluation"] is False
    assert rd.json()["status"] == "AWAITING_REFERENCE_DATA"

    # Real GT run without frozen release returns AWAITING_REFERENCE_DATA (no fabricated scores)
    real = client.post("/api/v1/research/evaluation/run", json={"run_kind": "REAL_GROUND_TRUTH", "ground_truth_version": "GT-MISSING"})
    assert real.status_code == 200
    assert real.json()["status"] == "AWAITING_REFERENCE_DATA"
    assert real.json()["metrics"] == {}

    # Controlled diagnostic suite executes and persists 15/15 PASS
    ctrl = client.post("/api/v1/research/evaluation/run", json={"run_kind": "CONTROLLED_DIAGNOSTIC"})
    assert ctrl.status_code == 200
    assert ctrl.json()["status"] == "COMPLETED"
    assert ctrl.json()["summary"]["passed"] == 15

    # Summary & export
    sm = client.get("/api/v1/research/evaluation/summary")
    assert sm.status_code == 200
    assert sm.json()["has_run"] is True
    exp = client.get("/api/v1/research/evaluation/export")
    assert exp.status_code == 200
    assert "metrics" in exp.json()
