from __future__ import annotations

from pathlib import Path
from collections import Counter
from dataclasses import asdict

from .config import ExperimentConfig
from .evaluation.benchmark_loader import load_benchmark
from .evaluation.evaluator import RetrievalEvaluator, EndToEndEvaluator, WarmStartEvaluator
from .reporting.results_io import ensure_dir, save_csv, save_json
from .reporting.report_generator import generate_report
from .utils import print_block


_METHOD_DISPLAY_MAP = {
    # Old internal/paper names -> new display names
    "CESSA_Core": "CARE_Core",
    "CESSA_Core_Theme": "CARE_Core_Theme",
    "CESSA_Core_Theme_Memory": "CARE_Core_Theme_Memory",
    "CARE_Core": "CARE_Core",
    "CARE_Core_Theme": "CARE_Core_Theme",
    "CARE_Core_Theme_Memory": "CARE_Core_Theme_Memory",
    "Sparse": "Sparse",
    "Semantic": "Semantic",
    "Hybrid": "Hybrid",
}

_THEME_METHODS = {
    "CARE_Core_Theme",
    "CARE_Core_Theme_Memory",
}


def canonical_method_name(method: str) -> str:
    return _METHOD_DISPLAY_MAP.get(str(method), str(method))


def normalize_method_list(methods: list[str]) -> list[str]:
    out = []
    seen = set()
    for method in methods:
        canonical = canonical_method_name(method)
        if canonical not in seen:
            seen.add(canonical)
            out.append(canonical)
    return out


def _theme_enabled_for_method(method: str) -> bool:
    return canonical_method_name(method) in _THEME_METHODS


def classify_retrieval_error(row: dict) -> str:
    method = canonical_method_name(str(row.get("method", "")))

    if float(row.get("support_recall", 0.0)) == 0:
        return "bridge_miss_or_total_miss"

    if float(row.get("must_cover_rate", 0.0)) < 1 and float(row.get("feasible_rate", 0.0)) == 0:
        return "must_cover_failure"

    # Only label off-theme when theme is actually enabled for that method
    if _theme_enabled_for_method(method):
        if float(row.get("theme_score", 0.0)) < 0.45 and float(row.get("support_recall", 0.0)) > 0:
            return "off_theme_distractor"

    if float(row.get("redundancy_score", 0.0)) > 0.35:
        return "redundant_set"

    if float(row.get("support_recall", 0.0)) < 1.0:
        return "partial_support"

    return "ok"


def classify_answer_error(row: dict) -> str:
    if float(row.get("f1", 0.0)) >= 0.8:
        return "ok"
    if float(row.get("support_recall", 0.0)) >= 0.8 and float(row.get("coverage", 0.0)) >= 0.7 and float(row.get("f1", 0.0)) < 0.2:
        return "answerer_failure_after_retrieval"
    if float(row.get("support_recall", 0.0)) < 0.5 or float(row.get("coverage", 0.0)) < 0.5:
        return "retrieval_insufficient"
    return "unsupported_or_incomplete_answer"


def _dataset_map(cfg: ExperimentConfig):
    return {
        "hotpotqa": cfg.datasets.hotpotqa,
        "musique": cfg.datasets.musique,
        "2wiki": cfg.datasets.twowiki,
    }


def _method_settings(method: str) -> dict:
    method = canonical_method_name(method)

    if method == "Sparse":
        return {"retrieval_mode": "bm25", "enable_theme": False, "enable_episode": False}
    if method == "Semantic":
        return {"retrieval_mode": "dense", "enable_theme": False, "enable_episode": False}
    if method == "Hybrid":
        return {"retrieval_mode": "hybrid", "enable_theme": False, "enable_episode": False}
    if method == "Iterative_Hybrid":
        return {"retrieval_mode": "iterative_hybrid", "enable_theme": False, "enable_episode": False}
    if method == "CARE_Core":
        return {"retrieval_mode": "cessa", "enable_theme": False, "enable_episode": False}
    if method == "CARE_Core_Theme":
        return {"retrieval_mode": "cessa", "enable_theme": True, "enable_episode": False}
    if method == "CARE_Core_Theme_Memory":
        return {"retrieval_mode": "cessa", "enable_theme": True, "enable_episode": True}

    return {"retrieval_mode": "cessa", "enable_theme": False, "enable_episode": False}


def build_pipeline_kwargs(
    cfg: ExperimentConfig,
    memory_dir: Path,
    retrieval_mode: str = "cessa",
    enable_theme: bool | None = None,
    enable_episode: bool | None = None,
):
    return dict(
        verbose=cfg.runtime.verbose,
        memory_dir=str(memory_dir),
        enable_theme=cfg.pipeline.enable_theme if enable_theme is None else enable_theme,
        enable_episode=cfg.pipeline.enable_episode if enable_episode is None else enable_episode,
        use_ollama=cfg.runtime.use_ollama,
        pipeline_settings=cfg.pipeline,
        runtime_settings=cfg.runtime,
        retrieval_mode=retrieval_mode,
    )


def _save_error_summary(rows: list[dict], path: Path):
    grouped = Counter((r["dataset"], r["method"], r["error_type"]) for r in rows)
    out = []
    for (dataset, method, err), count in grouped.items():
        out.append({"dataset": dataset, "method": method, "error_type": err, "count": count})
    save_csv(out, path)


def run_small_batch(cfg: ExperimentConfig, project_root: str | Path):
    out_dir = ensure_dir(cfg.paths.output_dir)
    mem_root = ensure_dir(cfg.paths.memory_dir)

    retrieval_methods = normalize_method_list(cfg.evaluation.retrieval_baselines)
    end2end_methods = normalize_method_list(cfg.evaluation.end2end_methods)

    ret_rows_all = []
    ret_sum_all = []
    end_rows_all = []
    end_sum_all = []
    warm_rows_all = []

    for ds, path in _dataset_map(cfg).items():
        examples = load_benchmark(
            ds,
            path,
            limit=cfg.small_batch.limit_per_dataset,
            seed=cfg.runtime.seed,
            shuffle=True,
        )
        warm_examples = examples[:cfg.small_batch.warmup_per_dataset]
        eval_examples = examples[cfg.small_batch.warmup_per_dataset:] or examples

        if cfg.runtime.verbose:
            print_block(
                "run_small_batch dataset",
                [
                    f"Dataset: {ds}",
                    f"Path: {path}",
                    f"Total loaded examples: {len(examples)}",
                    f"Warm-up examples: {len(warm_examples)}",
                    f"Eval examples: {len(eval_examples)}",
                ],
            )

        for method in retrieval_methods:
            settings = _method_settings(method)
            kw = build_pipeline_kwargs(
                cfg,
                mem_root / f"{ds}_{method}",
                retrieval_mode=settings["retrieval_mode"],
                enable_theme=settings["enable_theme"],
                enable_episode=settings["enable_episode"],
            )
            evaluator = RetrievalEvaluator(**kw)
            rows, summary = evaluator.evaluate(eval_examples, method_name=method, update_memory=False)

            for r in rows:
                d = asdict(r)
                d["dataset"] = ds
                d["method"] = method
                d["error_type"] = classify_retrieval_error(d)
                ret_rows_all.append(d)

            ret_sum_all.append({"dataset": ds, "method": method, **summary})

        if cfg.evaluation.run_end2end:
            for method in end2end_methods:
                settings = _method_settings(method)
                kw = build_pipeline_kwargs(
                    cfg,
                    mem_root / f"{ds}_{method}_e2e",
                    retrieval_mode=settings["retrieval_mode"],
                    enable_theme=settings["enable_theme"],
                    enable_episode=settings["enable_episode"],
                )
                evaluator = EndToEndEvaluator(**kw)
                rows, summary = evaluator.evaluate(eval_examples, method_name=method, update_memory=False)

                for r in rows:
                    d = asdict(r)
                    d["dataset"] = ds
                    d["method"] = method
                    d["error_type"] = classify_answer_error(d)
                    end_rows_all.append(d)

                end_sum_all.append({"dataset": ds, "method": method, **summary})

        # Phase 2 default: warm-start is no longer part of the main default flow.
        # If explicitly enabled, run memory-only warm-start with theme disabled.
        if cfg.evaluation.run_warmstart:
            kw = build_pipeline_kwargs(
                cfg,
                mem_root / f"{ds}_warmstart",
                retrieval_mode="cessa",
                enable_theme=False,
                enable_episode=True,
            )
            evaluator = WarmStartEvaluator(
                verbose=cfg.runtime.verbose,
                memory_dir=kw["memory_dir"],
                enable_theme=False,
                use_ollama=cfg.runtime.use_ollama,
                pipeline_settings=cfg.pipeline,
                runtime_settings=cfg.runtime,
                retrieval_mode="cessa",
            )
            summary = evaluator.evaluate(
                eval_examples,
                method_name="CARE_Core_WarmStart",
                warmup_examples=warm_examples,
            )
            warm_rows_all.append({"dataset": ds, **summary})

    save_csv(ret_rows_all, out_dir / "retrieval_rows.csv")
    save_csv(ret_sum_all, out_dir / "retrieval_summary.csv")
    save_csv(end_rows_all, out_dir / "end2end_rows.csv")
    save_csv(end_sum_all, out_dir / "end2end_summary.csv")
    save_csv(warm_rows_all, out_dir / "warmstart_summary.csv")

    _save_error_summary(ret_rows_all, out_dir / "retrieval_error_summary.csv")
    _save_error_summary(end_rows_all, out_dir / "answer_error_summary.csv")

    save_json({"config": asdict(cfg)}, out_dir / "resolved_config.json")
    report_path = generate_report(out_dir, out_dir / "FINAL_REPORT.md")

    if cfg.runtime.verbose:
        print_block(
            "run_small_batch complete",
            [
                f"Output directory: {out_dir}",
                f"Retrieval summary rows: {len(ret_sum_all)}",
                f"End-to-end summary rows: {len(end_sum_all)}",
                f"Warm-start rows: {len(warm_rows_all)}",
                f"Report path: {report_path}",
            ],
        )

    return out_dir