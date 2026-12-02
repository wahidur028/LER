"""Conditional-versus-always-on study, always-on LER selection with policies U1 and U2 from ONE execution of one cohort.

U2 = always-on selection, then one GroundedReader read WITH its standard retry (one more request only when the cleaned
first answer is NOT_FOUND; admission rejection is not retried), exactly the reader rule of conditional LER.
U1 = the same execution's first request only (no retry): U1's answer is U2's answer when no retry was made, and
NOT_FOUND when a retry was made (the first answer was NOT_FOUND); U1's tokens and calls are the first request's.
Both are recorded in every row. (Protocol PROTOCOL_U.md; the earlier U1-only protocol is superseded.)

Always-on selection, for every question (no initial Top-4 reader call):
  1. E0 = the first 4 passages of the recorded question-only ranking (AV2/AV3 backbone rows; text hashes checked).
  2. ler_select(question, E0, pool, k=2): the original LER selector (v2_common.ler_select). The augmented query is the
     question + "Already known:" + "<title>: <first 220 stored characters>" of each E0 passage; candidates are pool
     passages outside E0; linked candidates (title found in the E0 text) first, then conditioned cross-encoder score
     (bge-reranker-v2-m3, batch 16), ties by pool order; the first 2 are appended (E0 alone if nothing can be added).
  3. One GroundedReader read of E0 + added: common-reader prompt and P1 admission (READER_CONTRACT.md), 1,800-character
     clip, no document cap, no verifier, allow_retry=True (see U1/U2 above). The reader receives the plain question;
     the augmented query is used only for selection.
Everything else is the common-reader runner (common_reader_v1/cr_runner.py): pools, ranking guards, question
preparation, Recorder decoding (temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32,768), warm-up, per-request server
metadata (including prompt_eval_cached_count), manifest fingerprint and resume rules.

Timing (time.perf_counter, client side): the U1 clock starts at selection and stops when the final answer is available
(selection + read). Outside the boundary and recorded separately: question preparation and one re-scoring of the
question-only ranking (timing only), exactly as in CR-v1.

Modes
  run             the U1 execution (requests.jsonl, rows.jsonl, status.txt, run_manifest.json in --out).
  selector-check  no model calls: for every question that triggered LER repair in a saved CR-v1 execution
                  (--compare-run), recompute U1's selection and build U1's reader prompt with a capture stub, then
                  compare with CR-v1's recorded query, ranking, link flags, added passages and first repair prompt.

    python tkde_validation/conditional_vs_always_on_v1/aon_runner.py --root . --cohort 101 --execution 1 \
        --backbone-run reports/ler_tkde_validation_v1/AV2_AV3/cohort101 --dataset-file hotpotqa=... (x3) \
        --protocol reports/ler_tkde_validation_v1/conditional_vs_always_on_v1/PROTOCOL_U.md \
        --out reports/ler_tkde_validation_v1/conditional_vs_always_on_v1/runs/U/c101_e1
"""
from __future__ import annotations
import argparse, json, platform, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TV = HERE.parent
sys.path.insert(0, str(TV)); sys.path.insert(0, str(TV.parent)); sys.path.insert(0, str(TV / "common_reader_v1"))
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, ce_rank, closed_pool_passages, is_nf,  # noqa: E402
                       ler_select, linked, sha_file, sha_text, strict_verdict, summarize_requests)
import cr_runner as CR                                            # noqa: E402  warm-up prompt and metadata rules

STUDY = "CAO-v1"
POLICY = "U"          # one execution unit; rows carry the derived U1 and U2 results
DATASETS = ("hotpotqa", "2wiki", "musique")


def shuffled(items: list, cohort: str, execution: int) -> list:
    items = list(items); random.Random(f"{STUDY}:{POLICY}:{cohort}:{execution}").shuffle(items); return items


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=["run", "selector-check"], default="run")
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--backbone-run", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--cohort", required=True, help="101/102/103, or dev for the smoke")
    p.add_argument("--execution", type=int, required=True, choices=[0, 1, 2, 3], help="1-3 scored; 0 = smoke/check")
    p.add_argument("--protocol", type=Path, required=True, help="PROTOCOL_U1.md (its sha256 enters the manifest)")
    p.add_argument("--compare-run", type=Path, default=None, help="selector-check: a CR-v1 execution folder")
    p.add_argument("--question-ids", type=Path, default=None, help="smoke (execution 0) only: JSON list of [dataset, example_id]")
    p.add_argument("--max-reader-calls", type=int, default=10000)
    p.add_argument("--k", type=int, default=2); p.add_argument("--snippet-chars", type=int, default=220)
    p.add_argument("--clip", type=int, default=1800)
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda")
    p.add_argument("--question-ce-batch", type=int, default=8)
    p.add_argument("--repair-ce-batch", type=int, default=16)
    p.add_argument("--warmup", type=int, default=3)
    p.add_argument("--request-timeout", type=int, default=900)
    return p.parse_args()


class _Capture:
    """Stand-in reader client for selector-check: records the prompt, answers NOT_FOUND, never calls a model."""
    def __init__(self): self.prompts = []
    def generate(self, prompt, system="", seed=42):
        self.prompts.append(prompt); return "Support: none\nAnswer: NOT_FOUND"


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    rel = lambda p: p if p.is_absolute() else root / p
    out, bbr, proto = rel(a.out), rel(a.backbone_run), rel(a.protocol)
    files = {ds: rel(Path(x)) for ds, x in (y.split("=", 1) for y in a.dataset_file)}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    scored = a.mode == "run" and a.execution in (1, 2, 3)
    if scored: assert a.cohort in ("101", "102", "103"), "scored executions use the test cohorts"
    if a.question_ids: assert a.execution == 0, "--question-ids is for the unscored smoke execution (0) only"
    import requests
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.llm.ollama_client import OllamaClient
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from reader import GroundedReader, question_options

    # ---- questions: frozen pools and recorded question-only ranking (same guards as cr_runner) -------------
    backbone = {(b["dataset"], b["example_id"]): b for b in (json.loads(l) for l in (bbr / "backbone.jsonl").open() if l.strip())}
    wanted = {tuple(x) for x in json.loads(rel(a.question_ids).read_text())} if a.question_ids else None
    items = []
    for ds in DATASETS:
        for e in load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False):
            key = (ds, str(e.example_id))
            if wanted is not None and key not in wanted: continue
            if key in backbone: items.append((key, str(e.question), closed_pool_passages(ds, e)))
    if wanted is not None: assert {k for k, _, _ in items} == wanted, "question-ids not all found"
    else: assert len(items) == len(backbone), (len(items), len(backbone))
    if scored: assert len(items) == 1500, len(items)
    items = shuffled(items, a.cohort, a.execution)

    import torch
    use_cuda = a.device.startswith("cuda") and torch.cuda.is_available()
    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device=a.device, batch_size=a.repair_ce_batch)
    ce_clock = {"s": 0.0}; _orig_score = reranker.score
    def _timed_score(q_, docs):
        t_ = time.perf_counter(); o_ = _orig_score(q_, docs); ce_clock["s"] += time.perf_counter() - t_; return o_
    reranker.score = _timed_score
    def ce_mem_start():
        if use_cuda: torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); return torch.cuda.memory_allocated()
        return None
    def ce_mem_peak():
        if use_cuda: torch.cuda.synchronize(); return torch.cuda.max_memory_allocated()
        return None
    agent = AnswerAgent(verbose=False, use_ollama=True, model=a.ollama_model, base_url=a.ollama_base_url)
    extractor = HeuristicSupportUnitExtractor(verbose=False)

    def prepare(key, pool):
        b = backbone[key]; pid2p = {p.pid: p for p in pool}
        assert {r["pid"]: r["sha"] for r in b["pool"]} == {p.pid: p.sha for p in pool}, f"pool differs from the backbone: {key}"
        rank_pids = [r["pid"] for r in b["ranking"]]
        assert sorted(rank_pids) == sorted(pid2p) and rank_pids[:4] == b["e0"], f"ranking/E0 inconsistent: {key}"
        ranked = [pid2p[x] for x in rank_pids]
        return b, ranked, {x: i + 1 for i, x in enumerate(rank_pids)}, ranked[:4]

    def select(q, e0, pool):
        m0 = ce_mem_start(); ce0 = ce_clock["s"]; t0 = time.perf_counter()
        sel = ler_select(reranker, q, e0, pool, a.k, a.snippet_chars, a.repair_ce_batch)
        return sel, {"selection_s": time.perf_counter() - t0, "ce_score_s": ce_clock["s"] - ce0, "ce_mem_base": m0, "ce_mem_peak": ce_mem_peak()}

    # ======================================================================== selector-check (no model calls)
    if a.mode == "selector-check":
        cmp_dir = rel(a.compare_run); out.mkdir(parents=True, exist_ok=True)
        crrows = {(r["dataset"], r["example_id"]): r for r in map(json.loads, (cmp_dir / "rows.jsonl").open())}
        first_req = {}
        for x in map(json.loads, (cmp_dir / "requests.jsonl").open()):
            if x.get("role") == "LER_REPAIR": first_req[x["request_id"]] = x["prompt_sha256"]
        cap = _Capture()
        stub_reader = GroundedReader(cap, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=False)
        res, n = [], 0
        for key, q, pool in items:
            r = crrows.get(key)
            if not r or not r["LER"]["triggered"]: continue
            b, ranked, rank_of, e0 = prepare(key, pool)
            sel, _ = select(q, e0, pool); added = sel["added"]; ev = list(e0) + list(added)
            units, gist, sig = extractor.extract(q)
            atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
            cap.prompts.clear(); stub_reader.read(q, [p.item for p in ev], answer_type=atype, family=fam)
            assert len(cap.prompts) == 1, "no-retry reader made more than one call"
            old = r["steps"]["LER_REPAIR"]; oldr = old["ler_ranking"]
            dif = [abs(x["score"] - y["score"]) for x, y in zip(sel["ranking"], oldr) if x["pid"] == y["pid"]]
            row = {"dataset": key[0], "example_id": key[1],
                   "e0_equal": [p.pid for p in e0] == r["e0"],
                   "query_equal": sel["query"] == old["query"],
                   "ranking_equal": [x["pid"] for x in sel["ranking"]] == [x["pid"] for x in oldr],
                   "linked_equal": [x["linked"] for x in sel["ranking"]] == [x["linked"] for x in oldr],
                   "added_equal": [p.pid for p in added] == old["added"],
                   "prompt_equal": sha_text(cap.prompts[0]) == first_req.get(old["cost"]["request_ids"][0]),
                   "max_abs_score_diff": max(dif) if dif else 0.0, "signature_equal": {"answer_type": atype, "question_family": fam} == r["signature"]}
            res.append(row); n += 1
        keys = [k for k in res[0] if k.endswith("_equal")] if res else []
        summ = {"compare_run": str(cmp_dir), "questions_checked": n, **{k: sum(x[k] for x in res) for k in keys},
                "max_abs_score_diff": max((x["max_abs_score_diff"] for x in res), default=0.0),
                "all_equal": all(all(x[k] for k in keys) for x in res)}
        (out / "selector_check_rows.jsonl").write_text("".join(json.dumps(x) + "\n" for x in res))
        (out / "selector_check_summary.json").write_text(json.dumps(summ, indent=2)); print(json.dumps(summ, indent=2))
        return 0 if summ["all_equal"] else 6

    # ======================================================================== run
    out.mkdir(parents=True, exist_ok=True)
    code = [HERE / "aon_runner.py", TV / "common_reader_v1/cr_runner.py", TV / "v2_common.py", TV.parent / "reader.py",
            root / "cessa_phase1/agents/answer_agent.py", root / "cessa_phase1/retrieval/support_unit_extractor.py",
            root / "cessa_phase1/evaluation/direct_and_rerank_baselines.py", root / "cessa_phase1/llm/ollama_client.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"study": STUDY, "policy": POLICY, "config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {**{ds: sha_file(f) for ds, f in files.items()}, "backbone": sha_file(bbr / "backbone.jsonl"), "protocol": sha_file(proto),
                      **({"question_ids": sha_file(rel(a.question_ids))} if a.question_ids else {})},
           "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model, timeout=a.request_timeout)
    digest = rec.check_digest()
    try: ollama_version = requests.get(f"{a.ollama_base_url}/api/version", timeout=30).json().get("version")
    except Exception: ollama_version = None
    if mp.exists() and json.loads(mp.read_text()).get("ollama_version") != ollama_version:
        print("REFUSING TO RESUME: Ollama version differs", file=sys.stderr); return 4
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.cao_v1_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "ollama_version": ollama_version, "gold_use": "none", "scored": scored,
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    client = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=a.request_timeout)
    reader = GroundedReader(client, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=True)
    rp_path, rq_path = out / "rows.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rp_path.open())} if rp_path.exists() else set()
    calls = sum(1 for l in rq_path.open() if json.loads(l).get("role") == POLICY) if rq_path.exists() else 0
    t_job = time.perf_counter()

    def log_requests(reqs, role, key):
        for i, x in enumerate(reqs):
            x.update({"study": STUDY, "policy": POLICY, "cohort": a.cohort, "execution": a.execution, "role": role,
                      "key": list(key), "req_index": i, "req_kind": "first" if i == 0 else "retry"})
            append_jsonl(rq_path, x)

    with rec:
        last = {}; _post = requests.post
        def _post_meta(url, *pa, **pk):                 # keep every server metadata field of each /api/chat reply
            r_ = _post(url, *pa, **pk)
            if str(url).endswith("/api/chat"):
                try: last["meta"] = {k_: v_ for k_, v_ in r_.json().items() if k_ not in CR.META_SKIP}
                except Exception: last["meta"] = {}
            return r_
        requests.post = _post_meta
        _gen = OllamaClient.generate
        def _gen_meta(client_self, prompt, system="", seed=42):
            last.pop("meta", None); o_ = _gen(client_self, prompt, system, seed)
            rec.log[-1]["response_meta"] = last.get("meta", {})
            rec.log[-1]["prompt_eval_cached_count"] = last.get("meta", {}).get("prompt_eval_cached_count")
            return o_
        OllamaClient.generate = _gen_meta
        mk = rec.mark()                                 # warm-up exactly as CR-v1 (logged, never scored)
        wp = reader.build_prompt(CR.WARMUP_QUESTION, reader.format_evidence([CR._Doc(*CR.WARMUP_DOC)]), "fact", "unknown", [])
        for _ in range(a.warmup): client.generate(wp)
        log_requests(rec.since(mk), "warmup", ("warmup", "warmup"))
        reranker.score(CR.WARMUP_QUESTION, [CR._Doc(*CR.WARMUP_DOC)]); ce_clock["s"] = 0.0

        for pos, (key, q, pool) in enumerate(items):
            if key in done: continue
            if calls >= a.max_reader_calls:
                (out / "status.txt").write_text(f"STATUS=STOPPED_BUDGET\nREADER_CALLS={calls}\nROWS={len(done)}\n"); return 5
            b, ranked, rank_of, e0 = prepare(key, pool)
            t0 = time.perf_counter()                    # outside the policy boundary, as CR-v1
            units, gist, sig = extractor.extract(q)
            atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
            opts = question_options(q); prep_s = time.perf_counter() - t0
            m0 = ce_mem_start(); ce0 = ce_clock["s"]; t0 = time.perf_counter()
            rr = ce_rank(reranker, q, pool, a.question_ce_batch)
            shared = {"prep_s": prep_s, "qrank_s": time.perf_counter() - t0, "qrank_ce_s": ce_clock["s"] - ce0,
                      "qrank_ce_pairs": len(pool), "qrank_ce_mem_base": m0, "qrank_ce_mem_peak": ce_mem_peak(),
                      "qrank_order_agrees": [p.pid for p, _ in rr] == [r["pid"] for r in b["ranking"]], "pool_size": len(pool)}
            # ---- always-on unit: selection, then one read with the standard retry (U2); U1 = its first request ----
            t_u = time.perf_counter()
            sel, st = select(q, e0, pool); added = sel["added"]; ev = list(e0) + list(added)
            assert [p.pid for p in ev[:len(e0)]] == b["e0"] and not ({p.pid for p in added} & set(b["e0"])), "E0 not preserved"
            mk = rec.mark(); t_r = time.perf_counter()
            r = reader.read(q, [p.item for p in ev], answer_type=atype, family=fam)
            read_wall = time.perf_counter() - t_r; unit_wall = time.perf_counter() - t_u
            reqs = rec.since(mk); log_requests(reqs, POLICY, key); cost = summarize_requests(reqs)
            n_calls = cost["generation_calls"]
            assert n_calls in (1, 2), f"the reader makes one request plus at most one retry: {key}"
            calls += n_calls
            f0 = reqs[0]
            u1 = {"answer": r.answer if n_calls == 1 else "NOT_FOUND", "generation_calls": 1,
                  "prompt_tokens": f0.get("prompt_eval_count") or 0, "completion_tokens": f0.get("eval_count") or 0,
                  "policy_time_s": st["selection_s"] + (read_wall if n_calls == 1 else (f0.get("wall_s") or 0.0)),
                  "policy_time_reconstructed": n_calls == 2, "first_raw": f0.get("raw")}
            u2 = {"answer": r.answer, "generation_calls": n_calls, "prompt_tokens": cost["prompt_tokens"],
                  "completion_tokens": cost["completion_tokens"], "policy_time_s": unit_wall, "retried": n_calls == 2,
                  "recovered_by_retry": bool((r.notes or {}).get("recovered_by_retry"))}
            step = {"evidence": [{**p.ref(), "rank": rank_of.get(p.pid), "chars": len(p.text), "clipped": len(p.text) > a.clip} for p in ev],
                    "displayed_passages": len(ev), "any_clipped": any(len(p.text) > a.clip for p in ev),
                    "answer": r.answer, "reason": r.reason, "quote": r.quote, "quote_found": r.quote_found,
                    "grounded": r.grounded, "notes": r.notes, "prompt_chars": r.prompt_chars,
                    "strict": strict_verdict(r.answer if not is_nf(r.answer) else r.notes.get("rejected_answer", ""), r.quote, ev, a.clip, None, opts),
                    "read_wall_s": read_wall, "reader_request_s": cost["summed_request_latency_s"],
                    "prompt_eval_s": sum((x.get("prompt_eval_duration_ns") or 0) for x in reqs) / 1e9,
                    "eval_s": sum((x.get("eval_duration_ns") or 0) for x in reqs) / 1e9, "cost": cost,
                    "added": [p.pid for p in added], "added_linked": [linked(e0, p) for p in added], "ce_pairs": sel["ce_pairs"],
                    **st, "query": sel["query"], "ler_ranking": sel["ranking"]}
            append_jsonl(rp_path, {"study": STUDY, "policy": POLICY, "cohort": a.cohort, "execution": a.execution,
                                   "invocation": rec.invocation, "dataset": key[0], "example_id": key[1], "position": pos,
                                   "signature": {"answer_type": atype, "question_family": fam}, "options": opts, "e0": b["e0"],
                                   "shared": shared, "unit_wall_s": {"U": unit_wall}, "steps": {POLICY: step},
                                   "U1": u1, "U2": u2})
            done.add(key)
            print(f"PROGRESS q={len(done)}/{len(items)} calls={calls} wall={time.perf_counter() - t_job:.0f}s", flush=True)
    nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    complete = nr == len(items)
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nSTUDY={STUDY}\nPOLICY={POLICY}\nCOHORT={a.cohort}\n"
                                    f"EXECUTION={a.execution}\nSCORED={scored}\nQUESTIONS={len(items)}\nROWS={nr}\nREADER_CALLS={calls}\n"
                                    f"GOLD_USED=NONE\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    requests.post = _post
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
