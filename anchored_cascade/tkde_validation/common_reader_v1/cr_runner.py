"""CR-v1 common-reader study: ONE execution of TOP4 / TOP6 / TOP8 / LER over every question of one cohort.

Protocol: reports/ler_tkde_validation_v1/common_reader_v1/PROTOCOL.md (frozen before the smoke run).

Reader and decoding (every policy): GroundedReader, policy P1 of READER_CONTRACT.md (1,800-character clip, no
document cap, one retry when the model answers NOT_FOUND, P1 admission on the full passage text, no verifier);
Recorder decoding (temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32,768). Pools and the question-only ranking
are the frozen ones in the AV2/AV3 backbone rows (passage text hashes checked); nothing is reranked for selection.

Policies
  TOP4 / TOP6 / TOP8  the first 4 / 6 / 8 passages of the recorded ranking (fewer if the pool is smaller).
  LER                 the LER unit: TOP4, then, only if TOP4's FINAL result is NOT_FOUND (after its first attempt,
                      its retry if the model abstained, and P1 admission), ler_select(question, E0 = ranking[:4],
                      pool, k=2) and one more grounded read of E0 + added (E0 again if nothing can be added, as
                      in the primary LER runner). LER's answer is TOP4's answer when TOP4 answered.

Schedule: questions in a seeded shuffle (random.Random("CR-v1:<cohort>:<execution>")); per question the three
units LER_UNIT (TOP4 then conditional repair, uninterrupted), TOP6 and TOP8 run in one of the 3! = 6 orders,
index (position + 2*(execution-1)) mod 6 (overall balance per execution; positions come from each execution's own
shuffle, so a question's three orders are not guaranteed to differ). Prompt cache (protocol v1.1): the shared server
reuses cached prompt prefixes and nothing isolates them, so measured latency is shared-server latency with prompt
caching enabled. Every request's server metadata is kept (prompt-evaluation, generation and load durations, and
prompt_eval_cached_count when the server returns it); the Ollama version is recorded and must not change.

Timing (time.perf_counter, client side): a unit's clock starts at its first reader request and stops when its
final answer is available. LER_UNIT wall = TOP4 + transition + selection + repair; TOP4's own wall
is taken at TOP4's final answer. Component sums (request wall times, selection) are recorded separately and are
reconstructions. Outside every boundary and measured separately: question preparation (extractor, options) and
one re-scoring of the question-only ranking per question (timing only; agreement with the recorded order logged).

Records: requests.jsonl (every reader request, appended as it finishes), rows.jsonl (one row per
question, written only when all its units finished; a resumed execution redoes an unfinished question and its
earlier requests stay in the log as discarded), status.txt. Warm-up: three generations on a fixed synthetic prompt
and one cross-encoder batch at the start of every invocation (role "warmup", never scored).

    python tkde_validation/common_reader_v1/cr_runner.py --root . --cohort 101 --execution 1 \
        --backbone-run reports/ler_tkde_validation_v1/AV2_AV3/cohort101 \
        --dataset-file hotpotqa=... --dataset-file 2wiki=... --dataset-file musique=... \
        --protocol reports/ler_tkde_validation_v1/common_reader_v1/PROTOCOL.md \
        --out reports/ler_tkde_validation_v1/common_reader_v1/c101_e1
"""
from __future__ import annotations
import argparse, itertools, json, platform, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TV = HERE.parent
sys.path.insert(0, str(TV)); sys.path.insert(0, str(TV.parent))
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, ce_rank, closed_pool_passages, is_nf,  # noqa: E402
                       ler_select, linked, sha_file, sha_text, strict_verdict, summarize_requests)

STUDY = "CR-v1"
DATASETS = ("hotpotqa", "2wiki", "musique")
UNITS = ("LER_UNIT", "TOP6", "TOP8")
ORDERS = [list(p) for p in itertools.permutations(UNITS)]
assert len(ORDERS) == 6
K_OF = {"TOP4": 4, "TOP6": 6, "TOP8": 8}
WARMUP_QUESTION = "In the toy document, which colour is the sky?"
WARMUP_DOC = ("Toy document", "This short toy document exists only to warm up the server. In it, the sky is green.")
SCORED_ROLES = ("TOP4", "TOP6", "TOP8", "LER_REPAIR")
META_SKIP = ("message", "model", "created_at", "context")       # every other response field is kept per request


def shuffled(items: list, cohort: str, execution: int) -> list:
    """The execution's question order (items in dataset order, then file order)."""
    items = list(items); random.Random(f"{STUDY}:{cohort}:{execution}").shuffle(items); return items


def order_index(position: int, execution: int) -> int:
    """Unit-order index of the question at 0-based position in its execution's shuffled order."""
    return (position + 2 * max(execution - 1, 0)) % 6


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--backbone-run", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--cohort", required=True, choices=["101", "102", "103"])
    p.add_argument("--execution", type=int, required=True, choices=[0, 1, 2, 3], help="1-3 scored; 0 = smoke")
    p.add_argument("--protocol", type=Path, required=True, help="PROTOCOL.md (its sha256 enters the manifest)")
    p.add_argument("--question-ids", type=Path, default=None, help="JSON list of [dataset, example_id] (smoke)")
    p.add_argument("--limit-per-dataset", type=int, default=0, help="functional tests only (needs --allow-limited)")
    p.add_argument("--allow-limited", action="store_true", help="functional tests: allow a limited scored execution")
    p.add_argument("--max-reader-calls", type=int, default=10000, help="per-execution budget stop (engineering cap)")
    p.add_argument("--k", type=int, default=2); p.add_argument("--snippet-chars", type=int, default=220)
    p.add_argument("--clip", type=int, default=1800)
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda", help="cross-encoder device (cpu only for tests)")
    p.add_argument("--question-ce-batch", type=int, default=8)      # as the backbone's question-only ranking
    p.add_argument("--repair-ce-batch", type=int, default=16)       # as every LER-v2 repair run
    p.add_argument("--warmup", type=int, default=3)
    p.add_argument("--request-timeout", type=int, default=900)
    return p.parse_args()


class _Doc:                                   # minimal EvidenceItem stand-in for the warm-up prompt only
    def __init__(self, title, text): self.source_doc_id, self.text, self.metadata = title, text, {"title": title}


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    rel = lambda p: p if p.is_absolute() else root / p
    out, bbr, proto = rel(a.out), rel(a.backbone_run), rel(a.protocol)
    out.mkdir(parents=True, exist_ok=True)
    files = {ds: rel(Path(x)) for ds, x in (y.split("=", 1) for y in a.dataset_file)}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    limited = bool(a.question_ids or a.limit_per_dataset)
    if a.execution == 0: assert limited, "the smoke execution (0) must use --question-ids or a limit"
    elif limited: assert a.allow_limited, "scored executions read every question (limits need --allow-limited)"
    import requests
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.llm.ollama_client import OllamaClient
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from reader import GroundedReader, question_options

    code = [HERE / "cr_runner.py", TV / "v2_common.py", TV.parent / "reader.py",
            root / "cessa_phase1/agents/answer_agent.py", root / "cessa_phase1/retrieval/support_unit_extractor.py",
            root / "cessa_phase1/evaluation/direct_and_rerank_baselines.py", root / "cessa_phase1/llm/ollama_client.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"study": STUDY, "config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {**{ds: sha_file(f) for ds, f in files.items()}, "backbone": sha_file(bbr / "backbone.jsonl"),
                      "protocol": sha_file(proto), **({"question_ids": sha_file(rel(a.question_ids))} if a.question_ids else {})},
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
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.cr_v1_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "ollama_version": ollama_version, "orders": ORDERS, "limited": limited, "gold_use": "none",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))

    # ---- questions: frozen pools and recorded question-only ranking -------------------------------------
    backbone = {(b["dataset"], b["example_id"]): b
                for b in (json.loads(l) for l in (bbr / "backbone.jsonl").open() if l.strip())}
    wanted = {tuple(x) for x in json.loads(rel(a.question_ids).read_text())} if a.question_ids else None
    items = []
    for ds in DATASETS:
        n = 0
        for e in load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False):
            key = (ds, str(e.example_id))
            if wanted is not None and key not in wanted: continue
            if a.limit_per_dataset and n >= a.limit_per_dataset: break
            assert key in backbone, f"{key} missing from the backbone run"
            items.append((key, str(e.question), closed_pool_passages(ds, e))); n += 1
    if wanted is not None: assert {k for k, _, _ in items} == wanted, "question-ids not all found"
    if not limited: assert len(items) == 1500 and len(backbone) == 1500, (len(items), len(backbone))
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
    client = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=a.request_timeout)
    reader = GroundedReader(client, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=True)
    extractor = HeuristicSupportUnitExtractor(verbose=False)

    rp_path, rq_path = out / "rows.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rp_path.open())} if rp_path.exists() else set()
    calls = sum(1 for l in rq_path.open() if json.loads(l).get("role") in SCORED_ROLES) if rq_path.exists() else 0
    t_job = time.perf_counter()

    def log_requests(reqs, role, key, extra=None):
        for i, x in enumerate(reqs):
            x.update({"study": STUDY, "cohort": a.cohort, "execution": a.execution, "role": role, "key": list(key),
                      "req_index": i, "req_kind": "first" if i == 0 else "retry", **(extra or {})})
            append_jsonl(rq_path, x)

    def evidence_refs(ev, rank_of):
        return [{**p.ref(), "rank": rank_of.get(p.pid), "chars": len(p.text), "clipped": len(p.text) > a.clip} for p in ev]

    def read(role, key, q, ev, rank_of, atype, fam, opts):
        mk = rec.mark(); t0 = time.perf_counter()
        r = reader.read(q, [p.item for p in ev], answer_type=atype, family=fam)
        wall = time.perf_counter() - t0; reqs = rec.since(mk); log_requests(reqs, role, key)
        cost = summarize_requests(reqs)
        return {"evidence": evidence_refs(ev, rank_of), "displayed_passages": len(ev),
                "any_clipped": any(len(p.text) > a.clip for p in ev),
                "answer": r.answer, "reason": r.reason, "quote": r.quote, "quote_found": r.quote_found,
                "grounded": r.grounded, "notes": r.notes, "prompt_chars": r.prompt_chars,
                "strict": strict_verdict(r.answer if not is_nf(r.answer) else r.notes.get("rejected_answer", ""),
                                         r.quote, ev, a.clip, None, opts),
                "read_wall_s": wall, "reader_request_s": cost["summed_request_latency_s"],
                "prompt_eval_s": sum((x.get("prompt_eval_duration_ns") or 0) for x in reqs) / 1e9,
                "eval_s": sum((x.get("eval_duration_ns") or 0) for x in reqs) / 1e9, "cost": cost}

    with rec:
        last = {}
        _post = requests.post
        def _post_meta(url, *pa, **pk):                 # keep every server metadata field of each /api/chat reply
            r_ = _post(url, *pa, **pk)
            if str(url).endswith("/api/chat"):
                try: last["meta"] = {k_: v_ for k_, v_ in r_.json().items() if k_ not in META_SKIP}
                except Exception: last["meta"] = {}
            return r_
        requests.post = _post_meta
        _gen = OllamaClient.generate                    # the Recorder's patched method
        def _gen_meta(client_self, prompt, system="", seed=42):
            last.pop("meta", None); o_ = _gen(client_self, prompt, system, seed)
            rec.log[-1]["response_meta"] = last.get("meta", {})
            rec.log[-1]["prompt_eval_cached_count"] = last.get("meta", {}).get("prompt_eval_cached_count")
            return o_
        OllamaClient.generate = _gen_meta
        # ---- model warm-up (separate from prompt-cache handling; logged, never scored) ------------------
        mk = rec.mark()
        wp = reader.build_prompt(WARMUP_QUESTION, reader.format_evidence([_Doc(*WARMUP_DOC)]), "fact", "unknown", [])
        for _ in range(a.warmup): client.generate(wp)
        log_requests(rec.since(mk), "warmup", ("warmup", "warmup"))
        reranker.score(WARMUP_QUESTION, [_Doc(*WARMUP_DOC)]); ce_clock["s"] = 0.0

        for pos, (key, q, pool) in enumerate(items):
            if key in done: continue
            if calls >= a.max_reader_calls:
                (out / "status.txt").write_text(f"STATUS=STOPPED_BUDGET\nSTUDY={STUDY}\nCOHORT={a.cohort}\nEXECUTION={a.execution}\n"
                                                f"READER_CALLS={calls}\nCAP={a.max_reader_calls}\nROWS={len(done)}\n")
                print("STOPPED_BUDGET", calls, flush=True); return 5
            b = backbone[key]; pid2p = {p.pid: p for p in pool}
            assert {r["pid"]: r["sha"] for r in b["pool"]} == {p.pid: p.sha for p in pool}, f"pool differs from the backbone: {key}"
            rank_pids = [r["pid"] for r in b["ranking"]]
            assert sorted(rank_pids) == sorted(pid2p) and rank_pids[:4] == b["e0"], f"ranking/E0 inconsistent: {key}"
            ranked = [pid2p[x] for x in rank_pids]; rank_of = {x: i + 1 for i, x in enumerate(rank_pids)}
            e0 = ranked[:4]
            oi = order_index(pos, a.execution); order = ORDERS[oi]

            # ---- outside every policy boundary, measured separately -----------------------------------
            t0 = time.perf_counter()
            units, gist, sig = extractor.extract(q)
            atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
            opts = question_options(q)
            prep_s = time.perf_counter() - t0
            m0 = ce_mem_start(); ce0 = ce_clock["s"]; t0 = time.perf_counter()
            rr = ce_rank(reranker, q, pool, a.question_ce_batch)
            shared = {"prep_s": prep_s, "qrank_s": time.perf_counter() - t0, "qrank_ce_s": ce_clock["s"] - ce0,
                      "qrank_ce_pairs": len(pool), "qrank_ce_mem_base": m0, "qrank_ce_mem_peak": ce_mem_peak(),
                      "qrank_order_agrees": [p.pid for p, _ in rr] == rank_pids,
                      "qrank_top8_agrees": [p.pid for p, _ in rr][:8] == rank_pids[:8], "pool_size": len(pool)}

            res, unit_times = {}, {}
            for unit in order:
                t_u = time.perf_counter()
                if unit in ("TOP6", "TOP8"):
                    ev = ranked[: K_OF[unit]]
                    res[unit] = {**read(unit, key, q, ev, rank_of, atype, fam, opts), "k": K_OF[unit]}
                    unit_times[unit] = time.perf_counter() - t_u
                    continue
                # LER_UNIT: TOP4 to completion, then conditional repair, uninterrupted
                res["TOP4"] = {**read("TOP4", key, q, e0, rank_of, atype, fam, opts), "k": 4}
                unit_times["TOP4"] = time.perf_counter() - t_u            # TOP4 baseline outcome captured here
                trig = is_nf(res["TOP4"]["answer"])
                if not trig:
                    res["LER_REPAIR"] = {"triggered": False}
                else:
                    m0 = ce_mem_start(); ce0 = ce_clock["s"]; t0 = time.perf_counter()
                    sel = ler_select(reranker, q, e0, pool, a.k, a.snippet_chars, a.repair_ce_batch)
                    sel_s = time.perf_counter() - t0; ce_s = ce_clock["s"] - ce0; peak = ce_mem_peak()
                    added = sel["added"]; ev = list(e0) + list(added)
                    assert [p.pid for p in ev[:len(e0)]] == b["e0"] and not ({p.pid for p in added} & set(b["e0"])), "E0 not preserved"
                    res["LER_REPAIR"] = {**read("LER_REPAIR", key, q, ev, rank_of, atype, fam, opts), "triggered": True,
                                         "trigger_reason": res["TOP4"]["reason"],
                                         "added": [p.pid for p in added], "added_linked": [linked(e0, p) for p in added],
                                         "ce_pairs": sel["ce_pairs"], "selection_s": sel_s, "ce_score_s": ce_s,
                                         "ce_mem_base": m0, "ce_mem_peak": peak, "query": sel["query"],
                                         "ler_ranking": sel["ranking"]}
                unit_times["LER"] = time.perf_counter() - t_u
            t4, rp = res["TOP4"], res["LER_REPAIR"]
            ler = {"answer": rp["answer"] if rp["triggered"] else t4["answer"], "triggered": rp["triggered"],
                   "source": "LER_REPAIR" if rp["triggered"] else "TOP4", "unit_wall_s": unit_times["LER"]}
            if not rp["triggered"]: assert ler["answer"] == t4["answer"]
            calls += sum(res[s]["cost"]["generation_calls"] for s in SCORED_ROLES if "cost" in res.get(s, {}))

            append_jsonl(rp_path, {"study": STUDY, "cohort": a.cohort, "execution": a.execution, "invocation": rec.invocation,
                                   "dataset": key[0], "example_id": key[1], "position": pos, "order_index": oi,
                                   "order": order, "unit_positions": {u: order.index(u) + 1 for u in order},
                                   "signature": {"answer_type": atype, "question_family": fam},
                                   "options": opts, "e0": b["e0"], "shared": shared, "unit_wall_s": unit_times,
                                   "steps": res, "LER": ler})
            done.add(key)
            print(f"PROGRESS q={len(done)}/{len(items)} order={oi} calls={calls} wall={time.perf_counter() - t_job:.0f}s", flush=True)
    nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    complete = nr == len(items)
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nSTUDY={STUDY}\nCOHORT={a.cohort}\n"
                                    f"EXECUTION={a.execution}\nLIMITED={limited}\nQUESTIONS={len(items)}\nROWS={nr}\n"
                                    f"READER_CALLS={calls}\nGOLD_USED=NONE\n"
                                    f"JOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    requests.post = _post
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
