"""E4 — published baselines re-implemented on OUR retriever and reader, so the comparison is like-for-like.

Both are faithful re-implementations of the published algorithms, not the authors' code, run over the
same candidate pool, the same BGE-M3 retriever, the same cross-encoder and the same reader as our
backbone. Differences from the originals are stated here and must be stated in the paper.

**IRCoT** (Trivedi et al., ACL 2023). Interleave retrieval and chain-of-thought: retrieve with the
question, generate one reasoning sentence conditioned on what has been retrieved so far, use that
sentence as the next query, repeat. Deviation: the original retrieves from full Wikipedia; here
retrieval is over the question's candidate pool, which is the setting all our systems share.

**Adaptive-RAG** (Jeong et al., NAACL 2024). Classify query complexity, then route: no retrieval for
simple queries, one-step retrieval for moderate ones, iterative retrieval for complex ones.
Deviation: the original trains a T5-large complexity classifier on silver labels; we use a zero-shot
classifier prompt on the same reader, because no trained checkpoint is available. This is the honest
substitution and it must be disclosed — it may under- or over-estimate the original.

Every arm records tokens, calls and latency through the shared instrumentation, so E4 rows drop
straight into the efficiency table.

    python exp_e4_baselines.py --root . --method ircot --output-dir ... --dataset-file ...
"""
from __future__ import annotations

import argparse
import inspect
import json
import platform
import re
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


def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


IRCOT_PROMPT = """You are answering a multi-hop question step by step.
Write ONE next sentence of reasoning, grounded in the passages. Do not write more than one sentence.
When you know the final answer, write a sentence that begins exactly with "So the answer is".

Question: {question}

Passages:
{docs}

Reasoning so far:
{cot}
Next sentence:"""

COMPLEXITY_PROMPT = """Classify how much retrieval this question needs. Reply with exactly one letter.

A — answerable from general knowledge, no documents needed
B — answerable from a single document
C — requires combining two or more documents

Question: {question}
Letter:"""


def retrieve(pipeline, query: str, k: int, cost: Cost):
    """Hybrid retrieval over the question's candidate pool; returns EvidenceItems."""
    out, seen = [], set()
    for backend in (getattr(pipeline, "sparse", None), getattr(pipeline, "semantic", None)):
        if backend is None:
            continue
        try:
            hits = backend.search(query, top_k=k)
        except Exception:
            continue
        for h in hits:
            did = str(getattr(h, "source_doc_id", "") or getattr(h, "evidence_id", ""))
            if did and did not in seen:
                seen.add(did)
                out.append(h)
    return out[: k]


def run_ircot(pipeline, agent, ctx, question, cost, max_steps: int, k_init: int, k_step: int,
              client):
    docs = retrieve(pipeline, question, k_init, cost)
    cot = ""
    steps = 0
    for _ in range(max_steps):
        steps += 1
        doc_text = "\n\n".join(f"[{i}] {d.source_doc_id}: {str(d.text)[:700]}"
                               for i, d in enumerate(docs, 1))
        sent = str(client.generate(IRCOT_PROMPT.format(
            question=question, docs=doc_text, cot=cot or "(nothing yet)"))).strip()
        sent = sent.split("\n")[0].strip()
        cot = (cot + " " + sent).strip()
        if "answer is" in sent.lower():
            break
        new = retrieve(pipeline, sent, k_step, cost)
        have = {tnorm(d.source_doc_id) for d in docs}
        docs += [d for d in new if tnorm(d.source_doc_id) not in have]
    return docs, cot, steps


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--dataset-file", action="append", default=[])
    ap.add_argument("--method", choices=["ircot", "adaptive_rag"], required=True)
    ap.add_argument("--max-steps", type=int, default=4)
    ap.add_argument("--k-init", type=int, default=4)
    ap.add_argument("--k-step", type=int, default=2)
    ap.add_argument("--max-evidence", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dense-model-name", default="models/hf/bge-m3-safetensors-complete")
    ap.add_argument("--dense-device", default="cuda")
    ap.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    ap.add_argument("--ollama-model", default="gemma4:latest")
    ap.add_argument("--ollama-base-url", default="http://localhost:11434")
    args = ap.parse_args()
    root = args.root.resolve(); sys.path.insert(0, str(root))
    out = args.output_dir.resolve(); out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "baseline_rows.jsonl"
    status_path = out / "status.txt"
    try:
        from cessa_phase1.agents.answer_agent import AnswerAgent
        from cessa_phase1.config import PipelineConfig, RuntimeConfig
        from cessa_phase1.evaluation.benchmark_loader import load_benchmark
        from cessa_phase1.llm.ollama_client import OllamaClient
        from cessa_phase1.orchestration.pipeline import CESSAPipeline
        from cessa_phase1.schemas import SearchState
        try:
            from cessa_phase1.evaluation.direct_and_rerank_baselines import run_rerank_baseline
        except ImportError:
            from cessa_phase1.evaluation.evaluator import _run_rerank_baseline as run_rerank_baseline

        dataset_files = {}
        for v in args.dataset_file:
            name, path = v.split("=", 1)
            pp = Path(path); dataset_files[name.strip().lower()] = pp if pp.is_absolute() else root / pp

        runtime = add_if_supported(RuntimeConfig, {
            "verbose": False, "seed": int(args.seed), "use_ollama": True, "use_llm_repair": False,
            "ollama_model": args.ollama_model, "ollama_base_url": args.ollama_base_url,
            "dense_model_name": args.dense_model_name, "dense_device": args.dense_device,
            "dense_normalize_embeddings": True, "dense_fallback_to_tfidf": False})
        for k, v in {"reranker_model_name": args.reranker_model,
                     "rerank_candidate_top_k": 20, "baseline_candidate_top_k": 20,
                     "reranker_device": args.dense_device}.items():
            setattr(runtime, k, v)
        pipeline_cfg = add_if_supported(PipelineConfig, {
            "enable_theme": False, "enable_episode": False, "max_evidence": int(args.max_evidence)})

        existing = set()
        if rows_path.exists():
            for l in rows_path.open(encoding="utf-8"):
                if l.strip():
                    r = json.loads(l); existing.add((r["dataset"], r["example_id"]))

        (out / "run_manifest.json").write_text(json.dumps({
            "schema_version": "recover.baseline_run_manifest.v1", "method": args.method,
            "role": ("IRCoT re-implementation: interleaved retrieval and chain-of-thought"
                     if args.method == "ircot" else
                     "Adaptive-RAG re-implementation: zero-shot complexity router over no/one/iterative retrieval"),
            "deviation_from_original": (
                "retrieval is over the question's candidate pool rather than full Wikipedia"
                if args.method == "ircot" else
                "complexity classifier is a zero-shot prompt on the same reader, not the paper's trained T5-large"),
            "max_steps": args.max_steps, "k_init": args.k_init, "k_step": args.k_step,
            "retriever": args.dense_model_name, "reranker": args.reranker_model,
            "reader": args.ollama_model, "gold_used": False,
            "root": str(root), "dataset_files": {k: str(v) for k, v in dataset_files.items()},
            "python": sys.version, "platform": platform.platform()}, indent=2, sort_keys=True),
            encoding="utf-8")

        def is_nf(v): return str(v or "").strip().upper() == "NOT_FOUND"

        reset_gpu_peak()
        client = OllamaClient(model=args.ollama_model, base_url=args.ollama_base_url, timeout=600)
        total = processed = 0
        t0_all = time.perf_counter()
        for dataset, path in sorted(dataset_files.items()):
            examples = load_benchmark(dataset, path, limit=None, seed=args.seed, shuffle=False)
            total += len(examples)
            for ex in examples:
                key = (dataset, str(ex.example_id))
                if key in existing:
                    continue
                q = str(ex.question)
                pipeline = CESSAPipeline(**{k: v for k, v in {
                    "corpus": ex.context_docs, "verbose": False,
                    "memory_dir": str(out / "memory" / dataset),
                    "enable_theme": False, "enable_episode": False, "use_ollama": True,
                    "pipeline_settings": pipeline_cfg, "runtime_settings": runtime,
                    "retrieval_mode": "hybrid_rerank", "support_extractor_type": "heuristic",
                }.items() if k in inspect.signature(CESSAPipeline.__init__).parameters})
                agent = add_if_supported(AnswerAgent, {
                    "verbose": False, "use_ollama": True,
                    "model": args.ollama_model, "base_url": args.ollama_base_url})

                cost = Cost()
                route, cot, steps = "", "", 0
                with count_retrieval(pipeline, cost), count_generation(cost), cost:
                    if args.method == "adaptive_rag":
                        letter = str(client.generate(
                            COMPLEXITY_PROMPT.format(question=q))).strip().upper()[:1]
                        route = letter if letter in ("A", "B", "C") else "C"
                        if route == "A":
                            ctx = pipeline.build_context(q)
                            state = SearchState(selected=[])
                        elif route == "B":
                            ctx, state = run_rerank_baseline(pipeline, q, "hybrid_rerank")
                            cost.cross_encoder_pairs += min(len(ex.context_docs), 20)
                        else:
                            ctx = pipeline.build_context(q)
                            docs, cot, steps = run_ircot(pipeline, agent, ctx, q, cost,
                                                         args.max_steps, args.k_init, args.k_step,
                                                         client)
                            state = SearchState(selected=docs[: args.max_evidence * 2])
                    else:
                        ctx = pipeline.build_context(q)
                        docs, cot, steps = run_ircot(pipeline, agent, ctx, q, cost,
                                                     args.max_steps, args.k_init, args.k_step,
                                                     client)
                        state = SearchState(selected=docs[: args.max_evidence * 2])
                    result = agent.answer(ctx, state)

                answer = str(getattr(result, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                row = {"schema_version": "recover.baseline_row.v1", "method": args.method,
                       "dataset": dataset, "example_id": str(ex.example_id), "question": q,
                       "predicted_answer": answer, "abstained": is_nf(answer),
                       "route": route, "ircot_steps": steps, "chain_of_thought": cot[:600],
                       "selected_doc_ids": [str(d.source_doc_id)
                                            for d in (getattr(state, "selected", []) or [])],
                       "pool_size": len(ex.context_docs), **cost.snapshot()}
                with rows_path.open("a", encoding="utf-8") as h:
                    h.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
                existing.add(key); processed += 1
                if processed % 25 == 0:
                    el = time.perf_counter() - t0_all
                    print(f"PROGRESS {args.method} {dataset} processed={processed} "
                          f"q/min={processed / max(el, 1) * 60:.1f}", flush=True)

        all_rows = [json.loads(l) for l in rows_path.open(encoding="utf-8") if l.strip()]
        n = max(1, len(all_rows))
        (out / "cost_summary.json").write_text(json.dumps({
            "method": args.method, "n": len(all_rows),
            "mean_prompt_tokens": sum(r.get("prompt_tokens", 0) for r in all_rows) / n,
            "mean_completion_tokens": sum(r.get("completion_tokens", 0) for r in all_rows) / n,
            "mean_total_tokens": sum(r.get("total_tokens", 0) for r in all_rows) / n,
            "mean_generation_calls": sum(r.get("generation_calls", 0) for r in all_rows) / n,
            "mean_retrieval_calls": sum(r.get("retrieval_calls", 0) for r in all_rows) / n,
            "mean_cross_encoder_pairs": sum(r.get("cross_encoder_pairs", 0) for r in all_rows) / n,
            "mean_latency_ms": sum(r.get("latency_ms", 0) for r in all_rows) / n,
            "abstention_rate": sum(1 for r in all_rows if r["abstained"]) / n,
            "route_distribution": {k: sum(1 for r in all_rows if r.get("route") == k)
                                   for k in ("A", "B", "C")} if args.method == "adaptive_rag" else None,
            "gpu": gpu_memory_mb()}, indent=2), encoding="utf-8")

        complete = len(all_rows) == total
        status = ("STATUS=PASS\nDECISION=BASELINE_RUN_COMPLETE\n" if complete
                  else "STATUS=INCOMPLETE\nDECISION=RESUME_REQUIRED\n")
        status += f"METHOD={args.method}\nQUESTIONS={total}\nROWS={len(all_rows)}\nGOLD_USED=NEVER\n"
        status_path.write_text(status, encoding="utf-8")
        print(status.strip())
        return 0 if complete else 3
    except Exception as exc:
        status_path.write_text(f"STATUS=FAIL\nERROR={type(exc).__name__}: {exc}\n", encoding="utf-8")
        import traceback; traceback.print_exc()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
