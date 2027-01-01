"""Bounded sequential experiment runner with checkpointing, cancel, and resume."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

from eval.experiments.ablation import run_ablation_suite
from eval.experiments.adapters import run_deterministic_pipeline_method, run_llm_baseline
from eval.experiments.contracts import ExperimentMethodResult
from eval.experiments.registry import METHOD_REGISTRY


class ExperimentRunner:
    def __init__(self) -> None:
        self._cancel_event = threading.Event()

    def request_cancel(self) -> None:
        self._cancel_event.set()

    def run_methods(
        self,
        *,
        docs_by_case: dict[str, list[dict[str, Any]]],
        method_ids: list[str],
        ablation_ids: list[str] | None = None,
        use_cache: bool = True,
        llm_base_url: str = "http://127.0.0.1:8081",
        llm_timeout: float = 45.0,
        cached_m3_outputs: dict[str, dict[str, Any]] | None = None,
        already_completed: set[str] | None = None,
        on_progress: Callable[[str, ExperimentMethodResult], None] | None = None,
    ) -> tuple[list[ExperimentMethodResult], bool]:
        done = set(already_completed or set())
        results: list[ExperimentMethodResult] = []
        shared_cache: dict[str, Any] = {}
        m3_cache = dict(cached_m3_outputs or {})
        cancelled = False

        for mid in [m.upper() for m in method_ids]:
            if self._cancel_event.is_set():
                cancelled = True
                break
            if mid in done:
                continue
            spec = METHOD_REGISTRY.get(mid)
            if spec is None:
                continue
            if mid == "M2":
                res, _ = run_llm_baseline(
                    method_id="M2",
                    method_name=spec.name,
                    docs_by_case=docs_by_case,
                    structured=False,
                    base_url=llm_base_url,
                    timeout=llm_timeout,
                )
            elif mid == "M3":
                res, m3_out = run_llm_baseline(
                    method_id="M3",
                    method_name=spec.name,
                    docs_by_case=docs_by_case,
                    structured=True,
                    base_url=llm_base_url,
                    timeout=llm_timeout,
                    cached_outputs=m3_cache if m3_cache else None,
                )
                m3_cache.update(m3_out)
            else:
                res = run_deterministic_pipeline_method(
                    method_id=mid,
                    method_name=spec.name,
                    docs_by_case=docs_by_case,
                    enable_det_extraction=True,
                    enable_entity=mid in {"M5", "M6", "M7", "M8"},
                    enable_graph=mid in {"M6", "M7", "M8"},
                    enable_reasoning=mid in {"M5", "M6", "M7", "M8"},
                    enable_temporal=mid in {"M7", "M8"},
                    enable_critic=mid == "M8",
                    enable_correction=mid == "M8",
                    enable_report=mid == "M8",
                    use_cache=use_cache,
                    cached_m3_outputs=m3_cache if mid in {"M4", "M5", "M6", "M7", "M8"} else None,
                    stage_cache=shared_cache if use_cache else None,
                )
            results.append(res)
            if on_progress is not None:
                on_progress(mid, res)

        if not cancelled and ablation_ids:
            ab_pending = [a.upper() for a in ablation_ids if a.upper() not in done]
            for res in run_ablation_suite(
                docs_by_case=docs_by_case,
                ablation_ids=ab_pending,
                cached_m3_outputs=m3_cache or None,
            ):
                if self._cancel_event.is_set():
                    cancelled = True
                    break
                results.append(res)
                if on_progress is not None:
                    on_progress(res.method_id, res)

        return results, cancelled
