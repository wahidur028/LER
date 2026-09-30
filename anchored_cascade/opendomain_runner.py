"""E3 — open-domain backbone over a union corpus.

The closed-pool (distractor) setting hands every question its own 10-20 candidates, so first-stage
recall is near-perfect by construction. This runner removes that guarantee: it pools every paragraph
of every question in a cohort into one per-dataset corpus, retrieves the top-P from that corpus with
the same frozen BGE-M3 hybrid retriever, reranks to the top-m, and reads. It is the protocol used by
HippoRAG / SiReRAG / GFM-RAG, and it requires no external download.

Two outputs beyond the usual rows:
  corpus_{dataset}.jsonl   the union corpus, so the cascade can resolve the same pool
  the trigger manifest carries `pool_doc_ids` = the retrieved pool for that question

What the paper needs from this: whether the A/B/C abstention decomposition survives when retrieval
can genuinely miss. If class C (nothing relevant retrieved) grows large, the framing must be scoped.

Gold is never loaded.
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
from instrumentation import (Cost, count_generation, count_retrieval,  # noqa: E402
                             gpu_memory_mb, reset_gpu_peak)


def add_if_supported(cls, values: dict):
    params = inspect.signature(cls).parameters
    return cls(**{k: v for k, v in values.items() if k in params})


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH")
    p.add_argument("--source", default="opendomain")
    p.add_argument("--pool-size", type=int, default=20, help="P: documents retrieved per question")
    p.add_argument("--max-evidence", type=int, default=4, help="m: documents read")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--dense-model-name", default="models/hf/bge-m3-safetensors-complete")
    p.add_argument("--dense-device", default="cuda")
    p.add_argument("--dense-batch-size", type=int, default=64)
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--reranker-batch-size", type=int, default=16)
    p.add_argument("--reranker-max-length", type=int, default=512)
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
        from cessa_phase1.agents.answer_agent import AnswerAgent
        from cessa_phase1.config import PipelineConfig, RuntimeConfig
        from cessa_phase1.evaluation.benchmark_loader import load_benchmark
        from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
        from cessa_phase1.orchestration.pipeline import CESSAPipeline
        from cessa_phase1.schemas import SearchState

        dataset_files = {}
        for v in args.dataset_file:
            name, path = v.split("=", 1)
            pp = Path(path)
            dataset_files[name.strip().lower()] = pp if pp.is_absolute() else root / pp

        runtime = add_if_supported(RuntimeConfig, {
            "verbose": False, "seed": int(args.seed), "use_ollama": True, "use_llm_repair": False,
            "ollama_model": args.ollama_model, "ollama_base_url": args.ollama_base_url,
            "dense_model_name": args.dense_model_name, "dense_device": args.dense_device,
            "dense_batch_size": int(args.dense_batch_size), "dense_normalize_embeddings": True,
            "dense_fallback_to_tfidf": False})
        pipeline_cfg = add_if_supported(PipelineConfig, {
            "enable_theme": False, "enable_episode": False, "max_evidence": int(args.max_evidence)})
        reranker = ManualCrossEncoderReranker(
            model_name=str(root / args.reranker_model), device=args.dense_device,
            batch_size=args.reranker_batch_size, max_length=args.reranker_max_length)

        existing = set()
        if rows_path.exists():
            for l in rows_path.open(encoding="utf-8"):
                if l.strip():
                    r = json.loads(l)
                    existing.add((r["dataset"], r["example_id"]))

        (out / "run_manifest.json").write_text(json.dumps({
            "schema_version": "recover.opendomain_run_manifest.v1",
            "role": "open-domain backbone: union corpus -> BGE-M3 hybrid top-P -> rerank top-m -> reader",
            "pool_size_P": args.pool_size, "max_evidence_m": args.max_evidence,
            "corpus": "union of every paragraph of every question in the cohort, per dataset",
            "root": str(root), "dataset_files": {k: str(v) for k, v in dataset_files.items()},
            "dense_model_name": args.dense_model_name, "reranker_model": args.reranker_model,
            "ollama_model": args.ollama_model, "seed": args.seed, "gold_used": False,
            "python": sys.version, "platform": platform.platform(),
        }, indent=2, sort_keys=True), encoding="utf-8")

        def is_nf(v): return str(v or "").strip().upper() == "NOT_FOUND"

        reset_gpu_peak()
        total = processed = triggered = 0
        t0_all = time.perf_counter()

        for dataset, path in sorted(dataset_files.items()):
            examples = load_benchmark(dataset, path, limit=None, seed=args.seed, shuffle=False)
            total += len(examples)

            # ---- build the union corpus, deduplicated by document id -----------------------
            union, seen = [], set()
            for ex in examples:
                for d in ex.context_docs:
                    did = str(d.source_doc_id)
                    if did not in seen:
                        seen.add(did)
                        union.append(d)
            cf = out / f"corpus_{dataset}.jsonl"
            with cf.open("w", encoding="utf-8") as h:
                for d in union:
                    h.write(json.dumps({"doc_id": str(d.source_doc_id), "text": str(d.text)},
                                       ensure_ascii=False) + "\n")
            print(f"UNION CORPUS {dataset}: {len(union)} unique documents from "
                  f"{len(examples)} questions -> {cf.name}", flush=True)

            # one pipeline over the whole union corpus; built once per dataset
            pipeline = CESSAPipeline(**{k: v for k, v in {
                "corpus": union, "verbose": False, "memory_dir": str(out / "memory" / dataset),
                "enable_theme": False, "enable_episode": False, "use_ollama": True,
                "pipeline_settings": pipeline_cfg, "runtime_settings": runtime,
                "retrieval_mode": "hybrid_rerank", "support_extractor_type": "heuristic",
            }.items() if k in inspect.signature(CESSAPipeline.__init__).parameters})
            agent = add_if_supported(AnswerAgent, {
                "verbose": False, "use_ollama": True,
                "model": args.ollama_model, "base_url": args.ollama_base_url})

            for ex in examples:
                key = (dataset, str(ex.example_id))
                if key in existing:
                    continue
                q = str(ex.question)
                cost = Cost()
                with count_retrieval(pipeline, cost), count_generation(cost), cost:
                    # first stage over the union corpus
                    sparse = pipeline.sparse.search(q, top_k=args.pool_size)
                    dense = pipeline.semantic.search(q, top_k=args.pool_size)
                    merged, seen_ids = [], set()
                    for item in list(sparse) + list(dense):
                        did = str(getattr(item, "source_doc_id", "") or getattr(item, "evidence_id", ""))
                        if did and did not in seen_ids:
                            seen_ids.add(did)
                            merged.append(item)
                    pool = merged[: args.pool_size]
                    # cross-encoder rerank down to m
                    scores = reranker.score(q, pool)
                    cost.cross_encoder_pairs += len(pool)
                    ranked = [d for _, d in sorted(zip(scores, pool), key=lambda x: -x[0])]
                    selected = ranked[: args.max_evidence]
                    ctx = pipeline.build_context(q)
                    state = SearchState(selected=selected)
                    result = agent.answer(ctx, state)

                answer = str(getattr(result, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                sig = getattr(ctx, "query_signature", {}) or {}
                row = {"schema_version": "recover.opendomain_row.v1", "dataset": dataset,
                       "example_id": str(ex.example_id), "question": q,
                       "predicted_answer": answer, "triggered": is_nf(answer),
                       "corpus_size": len(union), "pool_size": len(pool),
                       "max_evidence": int(args.max_evidence),
                       "selected_doc_ids": [str(d.source_doc_id) for d in selected],
                       "pool_doc_ids": [str(d.source_doc_id) for d in pool],
                       "answer_type": sig.get("answer_type", "fact"),
                       "question_family": sig.get("question_family", "unknown"),
                       **cost.snapshot()}
                with rows_path.open("a", encoding="utf-8") as h:
                    h.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
                existing.add(key)
                processed += 1
                triggered += int(row["triggered"])
                if processed % 25 == 0:
                    el = time.perf_counter() - t0_all
                    print(f"PROGRESS {dataset} processed={processed} triggered={triggered} "
                          f"q/min={processed / max(el, 1) * 60:.1f}", flush=True)

        all_rows = [json.loads(l) for l in rows_path.open(encoding="utf-8") if l.strip()]
        with manifest_path.open("w", encoding="utf-8") as h:
            for r in all_rows:
                if not r["triggered"]:
                    continue
                h.write(json.dumps({
                    "source": args.source, "dataset": r["dataset"], "example_id": r["example_id"],
                    "question": r["question"], "incumbent_doc_ids": r["selected_doc_ids"],
                    "pool_doc_ids": r["pool_doc_ids"],          # <- the cascade resolves this
                    "backbone_answer": r["predicted_answer"], "comparator": {},
                }, ensure_ascii=False, sort_keys=True) + "\n")

        n_trig = sum(1 for r in all_rows if r["triggered"])
        complete = len(all_rows) == total
        status = ("STATUS=PASS\nDECISION=OPENDOMAIN_RUN_COMPLETE\n" if complete
                  else "STATUS=INCOMPLETE\nDECISION=RESUME_REQUIRED\n")
        status += (f"QUESTIONS={total}\nROWS={len(all_rows)}\nTRIGGERS={n_trig}\n"
                   f"TRIGGER_RATE={n_trig / max(1, len(all_rows)):.4f}\n"
                   f"POOL_SIZE={args.pool_size}\nGOLD_USED=NEVER\n")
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
