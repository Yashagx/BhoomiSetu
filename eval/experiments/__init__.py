"""Phase 6A.4 Comparative Benchmarking, Multi-Agent Ablation & Experiment Management."""

from eval.experiments.ablation import run_ablation_suite
from eval.experiments.aggregation import compute_descriptive_stats, summarize_errors
from eval.experiments.comparison import build_agent_contributions, compare_method_results
from eval.experiments.configurations import build_experiment_configuration
from eval.experiments.contracts import (
    ERROR_TAXONOMY,
    AblationSpec,
    AgentContributionRecord,
    ErrorRecord,
    ExperimentConfiguration,
    ExperimentMethodResult,
    MethodSpec,
)
from eval.experiments.registry import ABLATION_REGISTRY, METHOD_REGISTRY, get_ablation_spec, get_method_spec
from eval.experiments.reproducibility import capture_reproducibility_metadata
from eval.experiments.runner import ExperimentRunner

__all__ = [
    "ABLATION_REGISTRY",
    "ERROR_TAXONOMY",
    "METHOD_REGISTRY",
    "AblationSpec",
    "AgentContributionRecord",
    "ErrorRecord",
    "ExperimentConfiguration",
    "ExperimentMethodResult",
    "ExperimentRunner",
    "MethodSpec",
    "build_agent_contributions",
    "build_experiment_configuration",
    "capture_reproducibility_metadata",
    "compare_method_results",
    "compute_descriptive_stats",
    "get_ablation_spec",
    "get_method_spec",
    "run_ablation_suite",
    "summarize_errors",
]
