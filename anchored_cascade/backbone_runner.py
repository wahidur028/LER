"""Run the frozen backbone on a cohort and emit its predictions plus the trigger manifest.

Default backbone = BGE-M3 hybrid retrieval -> bge-reranker-v2-m3 -> AnswerAgent, i.e. the archived
`run_rerank_baseline(pipeline, question, "hybrid_rerank")` path with `max_evidence` documents.

Context modes (the efficiency-study axis, E1):

    topk   retrieve, rerank, keep --max-evidence documents          [DEFAULT]
    all    skip retrieval and reranking, give the reader the whole candidate pool

Sweeping `--max-evidence` over {2,4,6,8,10} with `--context-mode topk`, plus one `all` run, produces
the context-budget curve that Local Evidence Repair is compared against.

Outputs:
    backbone_rows.jsonl    one row per question: answer, evidence, calls, TOKENS, latency, GPU memory
    trigger_manifest.jsonl the NOT_FOUND subset, in the schema cascade_runner.py consumes

Gold is never loaded. Resumable: rows already on disk are skipped.
"""
from __future__ import annotations

import argparse
import inspect
import json
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from instrumentation import (Cost, count_generation, count_reranker,  # noqa: E402
                             count_retrieval, gpu_memory_mb, reset_gpu_peak, set_num_ctx)


def add_if_supported(cls, values: dict):
    params = inspect.signature(cls).parameters
    return cls(**{k: v for k, v in values.items() if k in params})


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH")
    p.add_argument("--source", default="untouched_test", help="label written into the trigger manifest")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--context-mode", choices=["topk", "all"], default="topk")
    p.add_argument("--max-evidence", type=int, default=4, help="documents kept in topk mode")
    p.add_argument("--num-ctx", type=int, default=None,
                   help="E9: served context window requested from Ollama (server default 32768; "
                        "gemma4 supports 131072, qwen3 262144)")
    p.add_argument("--no-sentence-filter", action="store_true",
                   help="E9: give the reader whole paragraphs instead of 7 keyword-selected sentences")
    p.add_argument("--max-sentences-per-doc", type=int, default=None)
    p.add_argument("--max-candidate-spans", type=int, default=None,
                   help="E9: the reader picks from a fixed-size candidate list (default 45); more "
                        "documents means more competition for those slots")
    p.add_argument("--simple-prompt", action="store_true",
                   help="E9: plain extractive prompt with no candidate-span list at all")
    p.add_argument("--doc-order", choices=["rerank", "reverse", "random", "gold_first", "gold_last"],
                   default="rerank",
                   help="E9: order of documents in the prompt. gold_* REQUIRE --gold-file and are "
                        "oracle placements used only to test position sensitivity.")
    p.add_argument("--gold-file", action="append", default=[],
                   help="DATASET=PATH, only for --doc-order gold_first/gold_last")
    p.add_argument("--max-docs-for-prompt", type=int, default=None,
                   help="E8: how many documents the reader may actually place in its prompt. The "
                        "archived AnswerAgent caps this at 8, which silently binds for K>8. Raising "
                        "it separates a code cap from a model context limit from a distraction effect.")
    p.add_argument("--dense-model-name", default="models/hf/bge-m3-safetensors-complete")
    p.add_argument("--dense-device", default="cuda")
    p.add_argument("--dense-batch-size", type=int, default=64)
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--reranker-device", default=None)
    p.add_argument("--rerank-candidate-top-k", type=int, default=20)
    p.add_argument("--reranker-batch-size", type=int, default=8)
    p.add_argument("--reranker-max-length", type=int, default=512)
    p.add_argument("--hybrid-alpha", type=float, default=0.5)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    sys.path.insert(0, str(root))
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "backbone_rows.jsonl"
    manifest_path = out / "trigger_manifest.jsonl"
    status_path = out / "status.txt"
    try:
        import os
        import random as _random
        from cessa_phase1.agents.answer_agent import AnswerAgent
        from cessa_phase1.config import PipelineConfig, RuntimeConfig
        from cessa_phase1.evaluation.benchmark_loader import load_benchmark
        from cessa_phase1.orchestration.pipeline import CESSAPipeline
        from cessa_phase1.schemas import SearchState
        try:
            from cessa_phase1.evaluation.direct_and_rerank_baselines import run_rerank_baseline
        except ImportError:
            from cessa_phase1.evaluation.evaluator import _run_rerank_baseline as run_rerank_baseline

        dataset_files = {}
        for v in args.dataset_file:
            name, path = v.split("=", 1)
            pp = Path(path)
            dataset_files[name.strip().lower()] = pp if pp.is_absolute() else root / pp
        if not dataset_files:
            raise ValueError("at least one --dataset-file is required")

        runtime = add_if_supported(RuntimeConfig, {
            "verbose": False, "seed": int(args.seed), "use_ollama": True, "use_llm_repair": False,
            "ollama_model": args.ollama_model, "ollama_base_url": args.ollama_base_url,
            "dense_model_name": args.dense_model_name, "dense_device": args.dense_device,
            "dense_batch_size": int(args.dense_batch_size), "dense_normalize_embeddings": True,
            "dense_fallback_to_tfidf": False})
        for k, v in {"reranker_model_name": args.reranker_model,
                     "rerank_candidate_top_k": int(args.rerank_candidate_top_k),
                     "baseline_candidate_top_k": int(args.rerank_candidate_top_k),
                     "hybrid_alpha": float(args.hybrid_alpha),
                     "reranker_batch_size": int(args.reranker_batch_size),
                     "reranker_max_length": int(args.reranker_max_length),
                     "reranker_device": args.reranker_device or args.dense_device}.items():
            setattr(runtime, k, v)
        pipeline_cfg = add_if_supported(PipelineConfig, {
            "enable_theme": False, "enable_episode": False, "max_evidence": int(args.max_evidence)})

        existing = set()
        if rows_path.exists():
            for l in rows_path.open(encoding="utf-8"):
                if l.strip():
                    r = json.loads(l)
                    existing.add((r["dataset"], r["example_id"]))

        (out / "run_manifest.json").write_text(json.dumps({
            "schema_version": "recover.backbone_run_manifest.v2",
            "role": ("frozen backbone: BGE-M3 hybrid retrieval -> cross-encoder rerank -> AnswerAgent"
                     if args.context_mode == "topk"
                     else "no-rerank control: the entire candidate pool is given to the reader"),
            "context_mode": args.context_mode, "max_evidence": args.max_evidence,
            "max_docs_for_prompt": args.max_docs_for_prompt, "num_ctx": args.num_ctx,
            "sentence_filter": not args.no_sentence_filter,
            "max_candidate_spans": args.max_candidate_spans,
            "simple_prompt": args.simple_prompt, "doc_order": args.doc_order,
            "gold_used": args.doc_order.startswith("gold_"),
            "root": str(root), "dataset_files": {k: str(v) for k, v in dataset_files.items()},
            "seed": args.seed, "dense_model_name": args.dense_model_name,
            "reranker_model": args.reranker_model,
            "rerank_candidate_top_k": args.rerank_candidate_top_k,
            "ollama_model": args.ollama_model,
            "python": sys.version, "platform": platform.platform(),
        }, indent=2, sort_keys=True), encoding="utf-8")

        def is_nf(v): return str(v or "").strip().upper() == "NOT_FOUND"

        if args.simple_prompt:
            os.environ["RECOVER_SIMPLE_EXTRACTIVE_QA_PROMPT"] = "1"
        set_num_ctx(args.num_ctx)

        gold_docs: dict = {}
        if args.doc_order.startswith("gold_"):
            if not args.gold_file:
                raise ValueError(f"--doc-order {args.doc_order} requires --gold-file")
            import re as _re
            def _tn(t):
                t = str(t or "").lower(); t = _re.sub(r"[^a-z0-9\s]", " ", t)
                return _re.sub(r"\s+", " ", t).strip()
            for spec in args.gold_file:
                ds_, path_ = spec.split("=", 1)
                pp_ = Path(path_); pp_ = pp_ if pp_.is_absolute() else root / pp_
                for e_ in load_benchmark(ds_, pp_):
                    gold_docs[(ds_, str(e_.example_id))] = {_tn(x) for x in (e_.supporting_facts or [])}
            print(f"ORACLE PLACEMENT: gold documents loaded for {len(gold_docs)} questions", flush=True)

        def reorder(docs, key):
            if args.doc_order == "rerank":
                return docs
            if args.doc_order == "reverse":
                return list(reversed(docs))
            if args.doc_order == "random":
                r = _random.Random(args.seed + abs(hash(key)) % 99991)
                d = list(docs); r.shuffle(d); return d
            import re as _re2
            def _tn2(t):
                t = str(t or "").lower(); t = _re2.sub(r"[^a-z0-9\s]", " ", t)
                return _re2.sub(r"\s+", " ", t).strip()
            G = gold_docs.get(key, set())
            g = [d for d in docs if _tn2(d.source_doc_id) in G]
            o = [d for d in docs if _tn2(d.source_doc_id) not in G]
            return g + o if args.doc_order == "gold_first" else o + g

        reset_gpu_peak()
        total = processed = triggered = 0
        t_start = time.perf_counter()
        for dataset, path in sorted(dataset_files.items()):
            limit = None if args.limit <= 0 else int(args.limit)
            examples = load_benchmark(dataset, path, limit=limit, seed=args.seed, shuffle=False)
            total += len(examples)
            for ex in examples:
                key = (dataset, str(ex.example_id))
                if key in existing:
                    continue
                pipeline = CESSAPipeline(**{k: v for k, v in {
                    "corpus": ex.context_docs, "verbose": False,
                    "memory_dir": str(out / "memory" / dataset),
                    "enable_theme": False, "enable_episode": False, "use_ollama": True,
                    "pipeline_settings": pipeline_cfg, "runtime_settings": runtime,
                    "retrieval_mode": "hybrid_rerank", "support_extractor_type": "heuristic",
                }.items() if k in inspect.signature(CESSAPipeline.__init__).parameters})
                agent_kwargs = {"verbose": False, "use_ollama": True,
                                "model": args.ollama_model, "base_url": args.ollama_base_url}
                if args.max_docs_for_prompt is not None:
                    agent_kwargs["max_docs_for_prompt"] = int(args.max_docs_for_prompt)
                if args.no_sentence_filter:
                    agent_kwargs["use_sentence_filter"] = False
                if args.max_sentences_per_doc is not None:
                    agent_kwargs["max_sentences_per_doc"] = int(args.max_sentences_per_doc)
                if args.max_candidate_spans is not None:
                    agent_kwargs["max_candidate_spans"] = int(args.max_candidate_spans)
                agent = add_if_supported(AnswerAgent, agent_kwargs)

                cost = Cost()
                with count_retrieval(pipeline, cost), count_generation(cost), cost:
                    if args.context_mode == "all":
                        # No retrieval, no reranking: the reader sees the whole pool.
                        ctx = pipeline.build_context(str(ex.question))
                        state = SearchState(selected=reorder(list(ex.context_docs), key))
                    else:
                        ctx, state = run_rerank_baseline(pipeline, str(ex.question), "hybrid_rerank")
                        cost.cross_encoder_pairs += min(len(ex.context_docs),
                                                        int(args.rerank_candidate_top_k))
                        if args.doc_order != "rerank":
                            state = SearchState(selected=reorder(
                                list(getattr(state, "selected", []) or []), key))
                    result = agent.answer(ctx, state)

                answer = str(getattr(result, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                selected = [str(getattr(i, "source_doc_id", "") or getattr(i, "evidence_id", ""))
                            for i in (getattr(state, "selected", []) or [])]
                sig = getattr(ctx, "query_signature", {}) or {}

                row = {"schema_version": "recover.backbone_row.v2", "dataset": dataset,
                       "example_id": str(ex.example_id), "question": str(ex.question),
                       "predicted_answer": answer, "triggered": is_nf(answer),
                       "context_mode": args.context_mode, "max_evidence": int(args.max_evidence),
                       "max_docs_for_prompt": args.max_docs_for_prompt,
                       "selected_doc_ids": selected,
                       "pool_doc_ids": [str(d.source_doc_id) for d in ex.context_docs],
                       "pool_size": len(ex.context_docs),
                       "answer_type": sig.get("answer_type", "fact"),
                       "question_family": sig.get("question_family", "unknown"),
                       "answer_method": str(getattr(result, "method", "")),
                       "answer_reason": str(getattr(result, "reasoning", ""))[:300],
                       **cost.snapshot()}
                with rows_path.open("a", encoding="utf-8") as h:
                    h.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
                existing.add(key)
                processed += 1
                triggered += int(row["triggered"])
                if processed % 25 == 0:
                    el = time.perf_counter() - t_start
                    print(f"PROGRESS {dataset} processed={processed} triggered={triggered} "
                          f"q/min={processed / max(el, 1) * 60:.1f}", flush=True)
                (out / "progress.json").write_text(json.dumps(
                    {"processed": processed, "rows": len(existing), "triggered": triggered,
                     "total_expected": total,
                     "questions_per_minute": processed / max(time.perf_counter() - t_start, 1) * 60,
                     "gpu": gpu_memory_mb()}, indent=2), encoding="utf-8")

        all_rows = [json.loads(l) for l in rows_path.open(encoding="utf-8") if l.strip()]
        with manifest_path.open("w", encoding="utf-8") as h:
            for r in all_rows:
                if not r["triggered"]:
                    continue
                h.write(json.dumps({
                    "source": args.source, "dataset": r["dataset"], "example_id": r["example_id"],
                    "question": r["question"], "incumbent_doc_ids": r["selected_doc_ids"],
                    "backbone_answer": r["predicted_answer"], "comparator": {},
                }, ensure_ascii=False, sort_keys=True) + "\n")

        elapsed = time.perf_counter() - t_start
        n_trig = sum(1 for r in all_rows if r["triggered"])
        complete = len(all_rows) == total
        (out / "cost_summary.json").write_text(json.dumps({
            "context_mode": args.context_mode, "max_evidence": args.max_evidence,
            "ollama_model": args.ollama_model, "n": len(all_rows),
            "mean_prompt_tokens": sum(r.get("prompt_tokens", 0) for r in all_rows) / max(1, len(all_rows)),
            "mean_completion_tokens": sum(r.get("completion_tokens", 0) for r in all_rows) / max(1, len(all_rows)),
            "mean_total_tokens": sum(r.get("total_tokens", 0) for r in all_rows) / max(1, len(all_rows)),
            "mean_generation_calls": sum(r.get("generation_calls", 0) for r in all_rows) / max(1, len(all_rows)),
            "mean_retrieval_calls": sum(r.get("retrieval_calls", 0) for r in all_rows) / max(1, len(all_rows)),
            "mean_cross_encoder_pairs": sum(r.get("cross_encoder_pairs", 0) for r in all_rows) / max(1, len(all_rows)),
            "mean_latency_ms": sum(r.get("latency_ms", 0) for r in all_rows) / max(1, len(all_rows)),
            "wall_clock_s_this_invocation": elapsed,
            "questions_per_minute": processed / max(elapsed, 1) * 60 if processed else None,
            "trigger_rate": n_trig / max(1, len(all_rows)), "gpu": gpu_memory_mb(),
        }, indent=2), encoding="utf-8")

        status = ("STATUS=PASS\nDECISION=BACKBONE_RUN_COMPLETE\n" if complete
                  else "STATUS=INCOMPLETE\nDECISION=RESUME_REQUIRED\n")
        status += (f"QUESTIONS={total}\nROWS={len(all_rows)}\nTRIGGERS={n_trig}\n"
                   f"TRIGGER_RATE={n_trig / max(1, len(all_rows)):.4f}\n"
                   f"CONTEXT_MODE={args.context_mode}\nMAX_EVIDENCE={args.max_evidence}\n"
                   f"READER={args.ollama_model}\nGOLD_USED=NEVER\n")
        status_path.write_text(status, encoding="utf-8")
        print(status.strip())
        print(f"TRIGGER_MANIFEST={manifest_path}")
        return 0 if complete else 3
    except Exception as exc:
        status_path.write_text(f"STATUS=FAIL\nERROR={type(exc).__name__}: {exc}\n", encoding="utf-8")
        import traceback
        traceback.print_exc()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
