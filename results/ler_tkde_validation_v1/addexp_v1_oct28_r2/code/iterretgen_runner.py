"""Study 3: Iter-RetGen, closed-pool adaptation (Shao et al. 2023), one frozen 3-iteration trajectory per question;
endpoints T = 1, 2, 3 are the parsed answers after iterations 1, 2, 3 of that trajectory (T only stops; it never
enters the prompt or the state), each charged its cumulative cost.

Per iteration t: query = q (t = 1) or y_{t-1} + " " + q; the shared cross-encoder (bge-reranker-v2-m3, as in the
backbone search component, batch 8) scores every passage of the question's own pool; the top 5 by (-score, pool index)
replace the previous round's evidence; the paper's 3-shot CoT prompt (iterretgen_lib) is sent once to the pinned
primary model (Recorder: temperature 0, top_k 1, seed 42, num_ctx 32,768, digest-checked); y_t and the answer are
cut/parsed by the frozen rules in iterretgen_lib. Gold answers are never read.
"""
from __future__ import annotations
import argparse, json, platform, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1" / "tkde_validation"
for p in (str(HERE), str(TV), str(TV.parent), str(ROOT)):
    sys.path.insert(0, p)
from v2_common import Recorder, append_jsonl, ce_rank, closed_pool_passages, sha_file, sha_text, summarize_requests  # noqa: E402
import iterretgen_lib as L  # noqa: E402
DATASETS = ("hotpotqa", "2wiki", "musique")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--exec-index", type=int, required=True)
    p.add_argument("--num-ctx", type=int, default=32768); p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda"); p.add_argument("--ce-batch", type=int, default=8)
    p.add_argument("--limit-per-dataset", type=int, default=0, help="smoke runs only")
    return p.parse_args()


def main() -> int:
    a = parse_args()
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else ROOT / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker, _evidence_text
    from cessa_phase1.llm.ollama_client import OllamaClient

    code = [HERE / "iterretgen_runner.py", HERE / "iterretgen_lib.py", TV / "v2_common.py",
            ROOT / "cessa_phase1/evaluation/direct_and_rerank_baselines.py", ROOT / "cessa_phase1/llm/ollama_client.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k != "out"}
    src = {"config": config, "code": {str(p.relative_to(ROOT)): sha_file(p) for p in code},
           "inputs": {**{ds: sha_file(f) for ds, f in files.items()}, "demo_knowledge": sha_file(L.DEMO_FILE)},
           "frozen": {"top_k": L.TOP_K, "t_max": L.T_MAX, "max_chars_per_doc": L.MAX_CHARS_PER_DOC, "system": L.SYSTEM, "direct_max_words": L.DIRECT_MAX_WORDS}}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model); digest = rec.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "addexp_v1_oct28.iterretgen_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "none", "label": "Iter-RetGen, closed-pool adaptation",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    demos = L.load_demos()
    qs = []
    for ds in DATASETS:
        ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
        if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
        qs += [(ds, str(e.example_id), str(e.question), closed_pool_passages(ds, e)) for e in ex]
    reranker = ManualCrossEncoderReranker(model_name=str(ROOT / a.reranker_model), device=a.device, batch_size=a.ce_batch)
    tokz, max_len = reranker.tokenizer, reranker.max_length
    client = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=900)

    rp_path, rq_path = out / "iterretgen.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rp_path.open())} if rp_path.exists() else set()
    t_job = time.perf_counter()
    with rec:
        for i, (ds, qid, q, pool) in enumerate(qs):
            if (ds, qid) in done: continue
            y_prev, its, cum = None, [], {"wall_s": 0.0, "ce_s": 0.0, "reader_s": 0.0, "prompt_tokens": 0, "output_tokens": 0}
            for t in range(1, L.T_MAX + 1):
                t0 = time.perf_counter()
                query = L.query_for(q, y_prev)
                ranked = ce_rank(reranker, query, pool, a.ce_batch)
                ce_s = time.perf_counter() - t0
                top = [p for p, _ in ranked[: L.TOP_K]]
                n_q = len(tokz(query, add_special_tokens=False)["input_ids"])
                trunc = sum(1 for p in pool if len(tokz(query, _evidence_text(p.item), truncation=False)["input_ids"]) > max_len)
                prompt = L.render_prompt(demos, ds, q, [p.item for p in top])
                assert "{Knowledge}" not in prompt
                mk = rec.mark(); raw = client.generate(prompt, system=L.SYSTEM); reqs = rec.since(mk)
                for x in reqs: x["role"] = f"iterretgen_t{t}"; x["key"] = [ds, qid]; append_jsonl(rq_path, x)
                y, status = L.cut_generation(raw); ans = L.parse_answer(y, status)
                s = summarize_requests(reqs)
                wall = time.perf_counter() - t0
                cum = {"wall_s": cum["wall_s"] + wall, "ce_s": cum["ce_s"] + ce_s,
                       "reader_s": cum["reader_s"] + s["summed_request_latency_s"],
                       "prompt_tokens": cum["prompt_tokens"] + (s.get("prompt_tokens") or 0),
                       "output_tokens": cum["output_tokens"] + (s.get("completion_tokens") or 0)}
                its.append({"t": t, "query_sha": sha_text(query), "query_chars": len(query), "query_ce_tokens": n_q,
                            "ce_pairs": len(pool), "ce_pairs_truncated": trunc,
                            "top5": [p.pid for p in top], "top5_scores": [s_ for _, s_ in ranked[: L.TOP_K]],
                            "prompt_sha": sha_text(prompt), "prompt_chars": len(prompt), "raw": raw, "y": y,
                            "parse_status": status, "answer": ans, "ce_s": ce_s, "wall_s": wall, "request": s,
                            "cumulative": dict(cum)})
                y_prev = y
            append_jsonl(rp_path, {"dataset": ds, "example_id": qid, "exec_index": a.exec_index, "question_index": i,
                                   "pool_size": len(pool), "iterations": its,
                                   "endpoints": {f"T{t}": {"answer": its[t - 1]["answer"], "cumulative": its[t - 1]["cumulative"]}
                                                 for t in range(1, L.T_MAX + 1)}})
            done.add((ds, qid))
            print(f"PROGRESS q={len(done)}/{len(qs)} {ds} {qid} T3={its[-1]['answer'][:24]!r}", flush=True)
    nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    complete = nr == len(qs)
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nQUESTIONS={len(qs)}\nROWS={nr}\n"
                                    f"EXEC_INDEX={a.exec_index}\nGOLD_USED=NONE\n"
                                    f"JOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\nFINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
