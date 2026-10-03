"""Closed-pool uniform-context policies on the passage-faithful pipeline (LER-v2.0).

One run = one policy over a question set: every question's pool passages (identity pid = ds:qid:index) are
selected and read by the historical backbone reader (AnswerAgent), with reader settings as flags.

  --select topk K   cross-encoder over every pool passage (no title dedup), top K by (-score, pool index)
  --select all      the whole pool, in pool order, no cross-encoder (the "no reranker" uniform policy)

Reader flags reproduce the historical context study: --max-docs-for-prompt (the inherited cap is 8),
--no-sentence-filter, --max-candidate-spans, --simple-prompt, --num-ctx (served window). --doc-order permutes
the selected passages: rerank (default), random (stable seed), gold_first / gold_last (DIAGNOSTIC: reads gold,
requires --allow-gold-diagnostic; stamped in the manifest).

Output rows use the AV2 backbone schema (pool, ranking, e0 = passages given to the reader in reader order,
answer, trigger, cost), so arms_v2_runner.py can run repair arms on any run's abstentions.

    python tkde_validation/uniform_v2_runner.py --root . --dataset-file hotpotqa=... --dataset-file 2wiki=... \
        --dataset-file musique=... --select topk --K 4 --out reports/.../uniform_K4
"""
from __future__ import annotations
import argparse, hashlib, inspect, json, os, platform, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, ce_rank, closed_pool_passages, is_nf,  # noqa: E402
                       sha_file, sha_text, summarize_requests)

DATASETS = ("hotpotqa", "2wiki", "musique")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--select", choices=["topk", "all"], default="topk"); p.add_argument("--K", type=int, default=4)
    p.add_argument("--doc-order", choices=["rerank", "random", "gold_first", "gold_last"], default="rerank")
    p.add_argument("--allow-gold-diagnostic", action="store_true")
    p.add_argument("--max-docs-for-prompt", type=int, default=None)
    p.add_argument("--no-sentence-filter", action="store_true")
    p.add_argument("--max-candidate-spans", type=int, default=None)
    p.add_argument("--simple-prompt", action="store_true")
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda", help="cross-encoder device (cpu only for tests)")
    p.add_argument("--ce-batch", type=int, default=8)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--limit-per-dataset", type=int, default=0)
    return p.parse_args()


def stable_rng(seed: int, *parts) -> random.Random:
    return random.Random(int(hashlib.sha256(":".join([str(seed), *map(str, parts)]).encode()).hexdigest()[:16], 16))


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else root / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    gold_needed = a.doc_order in ("gold_first", "gold_last")
    if gold_needed and not a.allow_gold_diagnostic:
        print("REFUSING: gold-based document order needs --allow-gold-diagnostic", file=sys.stderr); return 2
    if a.simple_prompt:
        os.environ["RECOVER_SIMPLE_EXTRACTIVE_QA_PROMPT"] = "1"
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.config import PipelineConfig
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from cessa_phase1.schemas import QueryContext, SearchState

    code = [HERE / "uniform_v2_runner.py", HERE / "v2_common.py", root / "cessa_phase1/agents/answer_agent.py",
            root / "cessa_phase1/retrieval/support_unit_extractor.py", root / "cessa_phase1/evaluation/direct_and_rerank_baselines.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {ds: sha_file(f) for ds, f in files.items()}, "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model); digest = rec.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.uniform_v2_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "document order only (diagnostic)" if gold_needed else "none",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    gold = None
    if gold_needed:
        from score_v2 import GoldV2
        gold = GoldV2([(ds, files[ds]) for ds in DATASETS])

    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device=a.device, batch_size=a.ce_batch) \
        if a.select == "topk" else None
    pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=a.K) \
        if "enable_theme" in PipelineConfig.__dataclass_fields__ else PipelineConfig()
    extractor = HeuristicSupportUnitExtractor(verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
                                              max_constraint_phrases=pcfg.max_constraint_phrases,
                                              max_bridge_targets=pcfg.max_bridge_targets,
                                              question_content_words=pcfg.question_content_words)
    ak = {"verbose": False, "use_ollama": True, "model": a.ollama_model, "base_url": a.ollama_base_url}
    if a.max_docs_for_prompt is not None: ak["max_docs_for_prompt"] = int(a.max_docs_for_prompt)
    if a.no_sentence_filter: ak["use_sentence_filter"] = False
    if a.max_candidate_spans is not None: ak["max_candidate_spans"] = int(a.max_candidate_spans)
    params = inspect.signature(AnswerAgent).parameters
    missing = [k for k in ak if k not in params]
    assert not missing, f"AnswerAgent does not accept {missing}"
    agent = AnswerAgent(**ak)

    bb_path, rq_path = out / "backbone.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, bb_path.open())} if bb_path.exists() else set()
    n_items = 0; t_job = time.perf_counter()
    with rec:
        for ds in DATASETS:
            ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
            if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
            for e in ex:
                n_items += 1; key = (ds, str(e.example_id))
                if key in done: continue
                q = str(e.question); passages = closed_pool_passages(ds, e)
                t0 = time.perf_counter()
                if a.select == "topk":
                    ranking = ce_rank(reranker, q, passages, a.ce_batch); sel = [p for p, _ in ranking[: a.K]]
                    ce_pairs = len(passages)
                else:
                    ranking = [(p, None) for p in passages]; sel = list(passages); ce_pairs = 0
                ce_s = time.perf_counter() - t0
                if a.doc_order == "random":
                    sel = list(sel); stable_rng(a.seed, ds, e.example_id).shuffle(sel)
                elif gold_needed:
                    gp = {p for grp in gold.groups[key] for p in grp}
                    g = [p for p in sel if p.pid in gp]; o = [p for p in sel if p.pid not in gp]
                    sel = g + o if a.doc_order == "gold_first" else o + g
                units, gist, sig = extractor.extract(q)
                ctx = QueryContext(query_id=str(e.example_id), question=q, support_units=units, query_gist=gist, query_signature=sig)
                mk = rec.mark()
                res = agent.answer(ctx, SearchState(selected=[p.item for p in sel]))
                reqs = rec.since(mk)
                for r in reqs: r["role"] = "uniform"; r["key"] = list(key); append_jsonl(rq_path, r)
                ans = str(getattr(res, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                append_jsonl(bb_path, {"dataset": ds, "example_id": str(e.example_id), "question": q,
                                       "pool": [p.ref() for p in passages],
                                       "ranking": [{"pid": p.pid, "score": s} for p, s in ranking],
                                       "e0": [p.pid for p in sel], "answer": ans,
                                       "answer_reasoning": str(getattr(res, "reasoning", ""))[:600], "trigger": is_nf(ans),
                                       "signature": {k: sig.get(k) for k in ("answer_type", "question_family")},
                                       "cost": {"ce_pairs": ce_pairs, "ce_s": ce_s, "retrieval_calls": 0, **summarize_requests(reqs)}})
                done.add(key)
                print(f"PROGRESS {len(done)} {ds} {e.example_id} answer={ans[:40]!r}", flush=True)
    nb = sum(1 for _ in bb_path.open()) if bb_path.exists() else 0
    complete = nb == n_items
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nQUESTIONS={n_items}\nROWS={nb}\n"
                                    f"GOLD_USED={'DOC_ORDER_DIAGNOSTIC' if gold_needed else 'NONE'}\n"
                                    f"JOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
