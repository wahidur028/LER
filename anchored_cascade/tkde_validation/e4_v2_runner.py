"""Published adaptive policies, adapted, on the passage-faithful pipeline (LER-v2.0): IRCoT and Adaptive-RAG.

Matched design (fixed before running): the question's own pool, passage identity pid = ds:qid:index, the SAME
cross-encoder our backbone uses as the retriever for every retrieval step (query = the question, or one
generated reasoning sentence; top-k by (-score, pool index)), and the same final reader (historical AnswerAgent).
Prompts are the historical ones (imported from exp_e4_baselines, unchanged).

  IRCoT         retrieve k_init=4 for the question; up to max_steps=4 times: generate ONE reasoning sentence;
                stop if it contains "answer is"; else retrieve k_step=2 for that sentence and add the passages
                not already held (by pid). Final read: AnswerAgent over the first 2*max_evidence=8 passages.
  Adaptive-RAG  zero-shot complexity router (A/B/C) on the same reader; A: no evidence; B: backbone selection
                (cross-encoder top-4); C: the IRCoT path.

Every reasoning sentence, query and retrieved pid is logged (no truncation). Gold is never read.

    python tkde_validation/e4_v2_runner.py --root . --method ircot --dataset-file hotpotqa=... (x3) --out ...
"""
from __future__ import annotations
import argparse, json, platform, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, ce_rank, closed_pool_passages, is_nf,  # noqa: E402
                       sha_file, sha_text, summarize_requests)

DATASETS = ("hotpotqa", "2wiki", "musique")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--method", choices=["ircot", "adaptive_rag"], required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--k-init", type=int, default=4); p.add_argument("--k-step", type=int, default=2)
    p.add_argument("--max-steps", type=int, default=4); p.add_argument("--max-evidence", type=int, default=4)
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda", help="cross-encoder device (cpu only for tests)")
    p.add_argument("--ce-batch", type=int, default=8)
    p.add_argument("--limit-per-dataset", type=int, default=0)
    return p.parse_args()


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else root / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.config import PipelineConfig
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.llm.ollama_client import OllamaClient
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from cessa_phase1.schemas import QueryContext, SearchState
    from exp_e4_baselines import COMPLEXITY_PROMPT, IRCOT_PROMPT

    code = [HERE / "e4_v2_runner.py", HERE / "v2_common.py", HERE.parent / "exp_e4_baselines.py",
            root / "cessa_phase1/agents/answer_agent.py", root / "cessa_phase1/retrieval/support_unit_extractor.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {ds: sha_file(f) for ds, f in files.items()}, "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model); digest = rec.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.e4_v2_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "none",
                                  "retriever": "the backbone cross-encoder over the question's pool (passage identity)",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device=a.device, batch_size=a.ce_batch)
    pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=a.max_evidence) \
        if "enable_theme" in PipelineConfig.__dataclass_fields__ else PipelineConfig()
    extractor = HeuristicSupportUnitExtractor(verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
                                              max_constraint_phrases=pcfg.max_constraint_phrases,
                                              max_bridge_targets=pcfg.max_bridge_targets,
                                              question_content_words=pcfg.question_content_words)
    agent = AnswerAgent(verbose=False, use_ollama=True, model=a.ollama_model, base_url=a.ollama_base_url)
    client = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=900)

    rows_path, rq_path = out / "baseline_rows.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rows_path.open())} if rows_path.exists() else set()
    n_items = 0; t_job = time.perf_counter()
    with rec:
        for ds in DATASETS:
            ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
            if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
            for e in ex:
                n_items += 1; key = (ds, str(e.example_id))
                if key in done: continue
                q = str(e.question); pool = closed_pool_passages(ds, e)
                units, gist, sig = extractor.extract(q)
                ctx = QueryContext(query_id=str(e.example_id), question=q, support_units=units, query_gist=gist, query_signature=sig)
                calls, ce = [], {"pairs": 0, "s": 0.0}

                def retrieve(query: str, k: int):
                    t0 = time.perf_counter(); ranking = ce_rank(reranker, query, pool, a.ce_batch)
                    ce["pairs"] += len(pool); ce["s"] += time.perf_counter() - t0
                    hits = [p for p, _ in ranking[:k]]; calls.append({"query": query, "k": k, "hits": [p.pid for p in hits]})
                    return hits

                def ircot():
                    docs = retrieve(q, a.k_init); cot, sents, steps = "", [], 0
                    for _ in range(a.max_steps):
                        steps += 1
                        doc_text = "\n\n".join(f"[{i}] {p.title}: {p.text[:700]}" for i, p in enumerate(docs, 1))
                        sent = str(client.generate(IRCOT_PROMPT.format(question=q, docs=doc_text, cot=cot or "(nothing yet)"))).strip()
                        sent = sent.split("\n")[0].strip(); sents.append(sent); cot = (cot + " " + sent).strip()
                        if "answer is" in sent.lower(): break
                        have = {p.pid for p in docs}
                        docs += [p for p in retrieve(sent, a.k_step) if p.pid not in have]
                    return docs, cot, sents, steps

                mk = rec.mark(); route, cot, sents, steps, docs = "", "", [], 0, []
                if a.method == "adaptive_rag":
                    letter = str(client.generate(COMPLEXITY_PROMPT.format(question=q))).strip().upper()[:1]
                    route = letter if letter in ("A", "B", "C") else "C"
                    if route == "B": docs = retrieve(q, a.max_evidence)
                    elif route == "C":
                        docs, cot, sents, steps = ircot(); docs = docs[: a.max_evidence * 2]
                else:
                    docs, cot, sents, steps = ircot(); docs = docs[: a.max_evidence * 2]
                res = agent.answer(ctx, SearchState(selected=[p.item for p in docs]))
                reqs = rec.since(mk)
                for r in reqs: r["role"] = a.method; r["key"] = list(key); append_jsonl(rq_path, r)
                ans = str(getattr(res, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                append_jsonl(rows_path, {"method": a.method, "dataset": ds, "example_id": str(e.example_id), "question": q,
                                         "predicted_answer": ans, "abstained": is_nf(ans), "route": route, "ircot_steps": steps,
                                         "reasoning_sentences": sents, "chain_of_thought": cot, "retrieval_calls_log": calls,
                                         "selected_pids": [p.pid for p in docs], "pool_size": len(pool),
                                         "cost": {"ce_pairs": ce["pairs"], "ce_s": ce["s"], "retrieval_calls": len(calls),
                                                  **summarize_requests(reqs)}})
                done.add(key)
                print(f"PROGRESS {len(done)} {ds} {e.example_id} route={route or '-'} steps={steps} answer={ans[:30]!r}", flush=True)
    nr = sum(1 for _ in rows_path.open()) if rows_path.exists() else 0
    complete = nr == n_items
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nMETHOD={a.method}\nQUESTIONS={n_items}\nROWS={nr}\n"
                                    f"GOLD_USED=NONE\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
