from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import copy
import yaml


@dataclass
class RuntimeConfig:
    verbose: bool = True
    seed: int = 42
    use_ollama: bool = False
    use_llm_repair: bool = True
    ollama_model: str = "mistral:latest"
    ollama_base_url: str = "http://localhost:11434"

    # Dense retriever settings
    dense_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    dense_device: str | None = None
    dense_batch_size: int = 32
    dense_normalize_embeddings: bool = True
    dense_fallback_to_tfidf: bool = True


@dataclass
class PipelineConfig:
    # Phase 2 default: main CARE-Core pipeline does NOT enable theme / memory
    enable_theme: bool = False
    enable_episode: bool = False

    beam_size: int = 4
    max_steps: int = 4
    max_evidence: int = 4
    
    cover_threshold: float = 0.55
    soft_cover_threshold: float = 0.38
    support_edge_threshold: float = 0.45
    uncovered_threshold: float = 0.55

    # Tunable final-feasibility thresholds for ConstraintScorer
    anchor_hit_threshold: float = 0.50
    relation_hit_threshold: float = 0.67
    bridge_hit_threshold: float = 0.50

    chain_must_progress_threshold: float = 0.70
    chain_soft_hit_threshold: float = 0.67
    chain_hard_hit_threshold: float = 0.00

    comparison_target_hit_threshold: float = 1.00
    comparison_attribute_hit_threshold: float = 1.00
    comparison_must_progress_threshold: float = 0.70
    comparison_soft_hit_threshold: float = 0.75

    simple_hard_hit_threshold: float = 0.60
    simple_must_progress_threshold: float = 0.75

    candidate_top_k: int = 6
    sparse_top_k: int = 6
    semantic_top_k: int = 6
    theme_top_k: int = 3
    support_unit_top_k: int = 3
    bridge_top_k: int = 3
    theme_alpha: float = 0.6
    theme_lambda: float = 0.7
    theme_gist_threshold: float = 0.12

    # Keep theme / episode weights for compatibility, but they are disabled by default
    score_weights: dict[str, float] = field(
        default_factory=lambda: {
            "coverage": 1.0,
            "bridge": 0.8,
            "theme": 0.4,
            "episode": 0.35,
            "redundancy": 0.5,
            "cost": 0.15,
        }
    )
    support_unit_weights: dict[str, float] = field(
        default_factory=lambda: {
            "answer_type": 0.7,
            "relation": 1.0,
            "constraint": 0.8,
            "bridge_target": 0.9,
        }
    )
    max_constraint_phrases: int = 3
    max_bridge_targets: int = 2
    question_content_words: int = 12


@dataclass
class ExternalBaselineConfig:
    beam_retrieval_hotpotqa: str | None = None
    beam_retrieval_musique: str | None = None
    beam_retrieval_twowiki: str | None = None
    beam_retrieval_top_k: int = 4


@dataclass
class DatasetPaths:
    hotpotqa: str = "data/benchmarks/hotpotqa_sample.json"
    musique: str = "data/benchmarks/musique_sample.json"
    twowiki: str = "data/benchmarks/2wikimultihopqa_sample.json"


@dataclass
class SmallBatchConfig:
    limit_per_dataset: int | None = 6
    warmup_per_dataset: int = 3


@dataclass
class EvaluationConfig:
    run_retrieval: bool = True
    run_end2end: bool = True

    # Phase 2 default: warm-start and ablation are no longer part of the main default flow
    run_warmstart: bool = False
    run_ablation: bool = False

    # Phase 1 default display names use CARE_*.
    # Theme / Memory removed from the main default comparison.
    retrieval_baselines: list[str] = field(
        default_factory=lambda: [
            "Sparse",
            "Semantic",
            "Hybrid",
            "Iterative_Hybrid",
            "CARE_Core",
        ]
    )
    end2end_methods: list[str] = field(
        default_factory=lambda: [
            "Hybrid",
            "Iterative_Hybrid",
            "CARE_Core",
        ]
    )

    # Keep auxiliary variants available for optional appendix/ablation runs
    ablations: list[str] = field(
        default_factory=lambda: [
            "CARE_Core_Theme",
            "CARE_Core_Theme_Memory",
        ]
    )


@dataclass
class PathConfig:
    output_dir: str = "outputs/final_smallcheck"
    memory_dir: str = "outputs/final_smallcheck/memory"


@dataclass
class ExperimentConfig:
    run_name: str = "care_final_smallcheck"
    datasets: DatasetPaths = field(default_factory=DatasetPaths)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)
    pipeline: PipelineConfig = field(default_factory=PipelineConfig)
    small_batch: SmallBatchConfig = field(default_factory=SmallBatchConfig)
    evaluation: EvaluationConfig = field(default_factory=EvaluationConfig)
    paths: PathConfig = field(default_factory=PathConfig)
    external_baselines: ExternalBaselineConfig = field(default_factory=ExternalBaselineConfig)

    def clone(self) -> "ExperimentConfig":
        return copy.deepcopy(self)


def _update_dataclass(dc, values: dict[str, Any]):
    for key, value in values.items():
        current = getattr(dc, key)
        if hasattr(current, "__dataclass_fields__") and isinstance(value, dict):
            _update_dataclass(current, value)
        else:
            setattr(dc, key, value)


def load_experiment_config(path: str | Path) -> ExperimentConfig:
    path = Path(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg = ExperimentConfig()
    _update_dataclass(cfg, raw or {})
    return cfg


def resolve_paths(cfg: ExperimentConfig, project_root: str | Path) -> ExperimentConfig:
    root = Path(project_root)
    out = cfg.clone()

    for attr in ["hotpotqa", "musique", "twowiki"]:
        p = Path(getattr(out.datasets, attr))
        if not p.is_absolute():
            setattr(out.datasets, attr, str((root / p).resolve()))

    for attr in ["output_dir", "memory_dir"]:
        p = Path(getattr(out.paths, attr))
        if not p.is_absolute():
            setattr(out.paths, attr, str((root / p).resolve()))

    return out