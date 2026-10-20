"""Repair arms (ablations) on the abstentions of a frozen passage-faithful backbone run (LER-v2.0).

Input: a backbone run directory (ler_v2_runner.py or uniform_v2_runner.py output: backbone.jsonl) and the
question files it was built from. For every abstention (trigger), every requested arm is run back to back,
arm order rotated by trigger index, all in ONE execution, so arms are compared within the same serving run.
E0 is the backbone's exact passages (pid + text hash checked against the backbone run).

Arms (name: selection rule / budget / reader):
  LER_k2       main: candidates = pool minus E0 by pid; key (linked first, conditioned CE score, pool index); k=2
  LER_k1/k3/k4 same rule, k = 1 / 3 / 4;   LER_k4_noretry  k=4, reader without retry
  Q_NOLINK     plain reranker: candidates in the backbone's question-only CE order (scores reused); k=2
  Q_LINK       linked first, then question-only CE order; k=2
  COND_NOLINK  conditioned CE order without the link prior; k=2
  LINK_ONLY    linked first (pool order), then the rest in pool order; no cross-encoder; k=2
  RANDOM       stable seeded shuffle of the candidates (sha256 of seed:dataset:qid); k=2
  ORACLE       DIAGNOSTIC (reads gold; needs --allow-gold-diagnostic): one passage per gold group missing from
               E0 (best LER rank in the group), then non-gold filler in LER order, up to k=2
  LEGACY       LER k=2, read by the historical AnswerAgent instead of the grounded reader
  NORETRY      LER k=2, grounded reader without its retry;  VERIFY  LER k=2, grounded reader + verification call
  STAGE1       re-read E0 only with the grounded reader (no evidence added)
  STAGES12     STAGE1, then LER k=2 if still NOT_FOUND
  K_ADAPTIVE   LER rule with k from the historical requirement-counting rule (cascade_runner.adaptive_k, 1..4)
  Q_TOP8_CONDITIONAL  review-closure control (review_closure_v1/PROTOCOL_conditional_top8.md): the backbone's
               question-only CE order (scores reused), next 4 after E0 (8 passages in total); grounded reader

Timing (fixed 2026-10-19): arm_wall_s = candidate pick + reader calls and EXCLUDES the conditioned ranking, which is
computed once per trigger before the arms; selection_s (digest/query preparation + cross-encoder scoring) and
ce_score_s (forward passes only) are recorded and attributed to the arms that use the conditioned ranking;
total_repair_latency_s = selection_s + arm_wall_s; shared_prep_s (extractor, options, link flags, cached ordering)
is recorded per trigger and not attributed. Arm order rotates by trigger index (cyclic Latin square; recorded).
Gold is read only when ORACLE is requested (manifest stamps it). The conditioned ranking is computed once per
trigger with the same cross-encoder and query as ler_v2_runner and shared by every arm that uses it.

    python tkde_validation/arms_v2_runner.py --root . --backbone-run reports/.../AV2_AV3/cohort101 \
        --dataset-file hotpotqa=... --dataset-file 2wiki=... --dataset-file musique=... \
        --arms LER_k2,Q_NOLINK,... --out reports/.../ablations_c101
"""
from __future__ import annotations
import argparse, hashlib, json, platform, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, closed_pool_passages, is_nf, ler_select,  # noqa: E402
                       linked, sha_file, sha_text, strict_verdict, summarize_requests)

DATASETS = ("hotpotqa", "2wiki", "musique")
ALL_ARMS = ["LER_k2", "LER_k1", "LER_k3", "LER_k4", "LER_k4_noretry", "Q_NOLINK", "Q_LINK", "COND_NOLINK",
            "LINK_ONLY", "RANDOM", "ORACLE", "LEGACY", "NORETRY", "VERIFY", "STAGE1", "STAGES12", "K_ADAPTIVE",
            "Q_TOP8_CONDITIONAL"]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--backbone-run", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--arms", required=True, help="comma-separated arm names, see module docstring")
    p.add_argument("--allow-gold-diagnostic", action="store_true")
    p.add_argument("--snippet-chars", type=int, default=220); p.add_argument("--clip", type=int, default=1800)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda", help="cross-encoder device (cpu only for tests)")
    p.add_argument("--repair-ce-batch", type=int, default=16)
    p.add_argument("--limit-triggers", type=int, default=0, help="smoke runs only")
    return p.parse_args()


def stable_rng(seed: int, *parts) -> random.Random:
    return random.Random(int(hashlib.sha256(":".join([str(seed), *map(str, parts)]).encode()).hexdigest()[:16], 16))


def main() -> int:
    a = parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    bad = [x for x in arms if x not in ALL_ARMS]
    assert not bad, f"unknown arms {bad}"
    if "ORACLE" in arms and not a.allow_gold_diagnostic:
        print("REFUSING: ORACLE reads gold; pass --allow-gold-diagnostic", file=sys.stderr); return 2
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    bbr = a.backbone_run if a.backbone_run.is_absolute() else root / a.backbone_run
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else root / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.llm.ollama_client import OllamaClient
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from cessa_phase1.schemas import QueryContext, SearchState
    from reader import GroundedReader, question_options
    from cascade_runner import adaptive_k

    code = [HERE / "arms_v2_runner.py", HERE / "v2_common.py", HERE.parent / "reader.py", HERE.parent / "cascade_runner.py",
            root / "cessa_phase1/agents/answer_agent.py", root / "cessa_phase1/retrieval/support_unit_extractor.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {**{ds: sha_file(f) for ds, f in files.items()}, "backbone": sha_file(bbr / "backbone.jsonl")},
           "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model); digest = rec.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.arms_v2_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "arms": arms,
                                  "gold_use": "ORACLE arm only (diagnostic)" if "ORACLE" in arms else "none",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    gold = None
    if "ORACLE" in arms:
        from score_v2 import GoldV2
        gold = GoldV2([(ds, files[ds]) for ds in DATASETS])

    backbone = [json.loads(l) for l in (bbr / "backbone.jsonl").open() if l.strip()]
    trig = [b for b in backbone if b["trigger"]]
    if a.limit_triggers:
        per = {}
        trig = [b for b in trig if per.setdefault(b["dataset"], []).append(1) or len(per[b["dataset"]]) <= a.limit_triggers]
    need = {(b["dataset"], b["example_id"]) for b in trig}
    passages = {}
    for ds in DATASETS:
        for e in load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False):
            k = (ds, str(e.example_id))
            if k in need: passages[k] = (str(e.question), closed_pool_passages(ds, e))
    assert set(passages) == need, f"{len(need - set(passages))} triggers missing from the dataset files"

    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device=a.device, batch_size=a.repair_ce_batch)
    ce_clock = {"s": 0.0}; _orig_score = reranker.score            # timing fix (2026-10-19): measure cross-encoder scoring time
    def _timed_score(q_, docs):
        t_ = time.perf_counter(); out = _orig_score(q_, docs); ce_clock["s"] += time.perf_counter() - t_; return out
    reranker.score = _timed_score
    agent = AnswerAgent(verbose=False, use_ollama=True, model=a.ollama_model, base_url=a.ollama_base_url)
    client = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=900)
    readers = {"grounded": GroundedReader(client, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=True),
               "noretry": GroundedReader(client, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=False),
               "verify": GroundedReader(client, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=True, allow_retry=True)}
    extractor = HeuristicSupportUnitExtractor(verbose=False)       # exactly as cascade_runner builds it

    rp_path, rq_path = out / "repair.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rp_path.open())} if rp_path.exists() else set()
    t_job = time.perf_counter()
    with rec:
        for t, b in enumerate(trig):
            key = (b["dataset"], b["example_id"])
            if key in done: continue
            q, pool = passages[key]; pid2p = {p.pid: p for p in pool}
            ref = {r["pid"]: r["sha"] for r in b["pool"]}
            assert all(pid2p[pid].sha == sha for pid, sha in ref.items()), f"passage text differs from the backbone run: {key}"
            e0 = [pid2p[x] for x in b["e0"]]; e0_ids = set(b["e0"])
            cand = [p for p in pool if p.pid not in e0_ids]
            qscore = {r["pid"]: r["score"] for r in b["ranking"]}
            t_prep0 = time.perf_counter()
            units, gist, sig = extractor.extract(q)
            ctx = QueryContext(query_id=b["example_id"], question=q, support_units=units, query_gist=gist, query_signature=sig)
            atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
            opts = question_options(q)
            need_cond = any(x not in ("Q_NOLINK", "Q_LINK", "LINK_ONLY", "RANDOM", "STAGE1", "Q_TOP8_CONDITIONAL") for x in arms)
            t_sel0 = time.perf_counter(); ce_before = ce_clock["s"]
            sel = ler_select(reranker, q, e0, pool, 4, a.snippet_chars, a.repair_ce_batch) if need_cond else None
            sel_s = (time.perf_counter() - t_sel0) if need_cond else 0.0        # digest/query preparation + conditioned scoring
            ce_score_s = ce_clock["s"] - ce_before                                 # the cross-encoder forward passes alone
            ler_order = [pool_p for pool_p in (pid2p[x["pid"]] for x in sel["ranking"])] if sel else []
            lnk = {p.pid: linked(e0, p) for p in cand}
            qorder = sorted(cand, key=lambda p: (-(qscore.get(p.pid) if qscore.get(p.pid) is not None else float("-inf")), p.pool_index))
            shared_prep_s = (time.perf_counter() - t_prep0) - sel_s               # extractor, options, link flags, cached ordering
            COND_ARMS = ("COND_NOLINK", "LEGACY", "NORETRY", "VERIFY", "STAGES12", "K_ADAPTIVE")

            def pick(arm: str) -> tuple[list, int, dict]:
                """returns (added passages, cross-encoder pairs spent on selection, extra info)"""
                if arm.startswith("LER_k") or arm in ("LEGACY", "NORETRY", "VERIFY", "STAGES12"):
                    k = int(arm[5]) if arm.startswith("LER_k") else 2
                    return ler_order[:k], len(cand), {"k": k}
                if arm == "K_ADAPTIVE":
                    k, info = adaptive_k(units, [p.item for p in e0], k_max=4)
                    return ler_order[:k], len(cand), {"k": k, **info}
                if arm == "COND_NOLINK":
                    order = sorted(cand, key=lambda p: (-next(x["score"] for x in sel["ranking"] if x["pid"] == p.pid), p.pool_index))
                    return order[:2], len(cand), {"k": 2}
                if arm == "Q_NOLINK":
                    return qorder[:2], 0, {"k": 2, "scores": "backbone question-only CE (reused)"}
                if arm == "Q_TOP8_CONDITIONAL":
                    return qorder[:4], 0, {"k": 4, "scores": "backbone question-only CE (reused)"}
                if arm == "Q_LINK":
                    order = [p for p in qorder if lnk[p.pid]] + [p for p in qorder if not lnk[p.pid]]
                    return order[:2], 0, {"k": 2, "scores": "backbone question-only CE (reused)"}
                if arm == "LINK_ONLY":
                    order = [p for p in cand if lnk[p.pid]] + [p for p in cand if not lnk[p.pid]]
                    return order[:2], 0, {"k": 2}
                if arm == "RANDOM":
                    order = list(cand); stable_rng(a.seed, *key).shuffle(order)
                    return order[:2], 0, {"k": 2}
                if arm == "ORACLE":
                    groups = gold.groups[key]; rank = {p.pid: i for i, p in enumerate(ler_order)}
                    missing = [g for g in groups if not g & e0_ids]
                    firsts = sorted({min((pid for pid in g if pid in rank), key=lambda x: rank[x]) for g in missing if g & set(rank)},
                                    key=lambda x: rank[x])
                    gold_all = {pid for g in groups for pid in g}
                    filler = [p.pid for p in ler_order if p.pid not in gold_all]
                    chosen = (firsts + filler)[:2]
                    return [pid2p[x] for x in chosen], 0, {"k": 2, "gold_missing_groups": len(missing), "gold_added": len([x for x in chosen if x in gold_all])}
                if arm == "STAGE1":
                    return [], 0, {"k": 0}
                raise ValueError(arm)

            rot = t % len(arms); order = arms[rot:] + arms[:rot]
            res_arms = {}
            for arm in order:
                t0 = time.perf_counter(); added, ce_pairs, info = pick(arm)
                stages = []
                if arm in ("STAGE1", "STAGES12"):                         # stage 1: re-read E0
                    mk = rec.mark(); r1 = readers["grounded"].read(q, [p.item for p in e0], answer_type=atype, family=fam)
                    stages.append(("stage1", e0, r1, rec.since(mk)))
                    if arm == "STAGE1" or not is_nf(r1.answer): added, ce_pairs = [], 0   # stage 2 never ranked
                if arm not in ("STAGE1",) and not (arm == "STAGES12" and not is_nf(stages[0][2].answer)):
                    ev = list(e0) + list(added)
                    mk = rec.mark()
                    if arm == "LEGACY":
                        res = agent.answer(ctx, SearchState(selected=[p.item for p in ev]))
                        ans = str(getattr(res, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                        r2 = type("R", (), {"answer": ans, "quote": "", "quote_found": False, "grounded": None,
                                            "reason": str(getattr(res, "reasoning", ""))[:300], "notes": {}})()
                    else:
                        rd = readers["noretry" if arm in ("NORETRY", "LER_k4_noretry") else "verify" if arm == "VERIFY" else "grounded"]
                        r2 = rd.read(q, [p.item for p in ev], answer_type=atype, family=fam)
                    stages.append(("stage2", ev, r2, rec.since(mk)))
                final_stage, ev, r, _ = next(((s, e, rr, qq) for s, e, rr, qq in stages if not is_nf(rr.answer)), stages[-1])
                reqs = [x for s in stages for x in s[3]]
                for x in reqs: x["role"] = arm; x["key"] = list(key); append_jsonl(rq_path, x)
                assert [p.pid for p in ev[: len(e0)]] == b["e0"], "E0 not preserved"
                res_arms[arm] = {**info, "added": [p.pid for p in added], "ce_pairs": ce_pairs,
                                 "evidence": [{**p.ref(), "chars": len(p.text), "clipped": len(p.text) > a.clip} for p in ev],
                                 "answer": r.answer, "final_stage": final_stage if not is_nf(r.answer) else None,
                                 "quote": getattr(r, "quote", ""), "quote_found": getattr(r, "quote_found", False),
                                 "grounded": getattr(r, "grounded", None), "reason": getattr(r, "reason", ""),
                                 "notes": getattr(r, "notes", {}),
                                 "strict": strict_verdict(r.answer if not is_nf(r.answer) else (getattr(r, "notes", {}) or {}).get("rejected_answer", ""),
                                                          getattr(r, "quote", ""), ev, a.clip, None, opts),
                                 "arm_wall_s": time.perf_counter() - t0,          # pick + reader calls; EXCLUDES conditioned selection
                                 "uses_conditioned_ranking": arm.startswith("LER_k") or arm in COND_ARMS,
                                 "selection_s": sel_s if (arm.startswith("LER_k") or arm in COND_ARMS) else 0.0,
                                 "ce_score_s": ce_score_s if (arm.startswith("LER_k") or arm in COND_ARMS) else 0.0,
                                 "shared_prep_s": shared_prep_s, "reader_s": summarize_requests(reqs)["summed_request_latency_s"],
                                 "total_repair_latency_s": (sel_s if (arm.startswith("LER_k") or arm in COND_ARMS) else 0.0) + (time.perf_counter() - t0),
                                 "selected_passages": len(added), "displayed_passages": len(ev),
                                 "cost": {"retrieval_calls": 0, **summarize_requests(reqs)}}
            append_jsonl(rp_path, {"dataset": key[0], "example_id": key[1], "trigger_index": t, "arm_order": order, "schedule_rotation": rot,
                                   "e0": b["e0"], "signature": {"answer_type": atype, "question_family": fam},
                                   "ler_ranking": sel["ranking"] if sel else None, "arms": res_arms})
            done.add(key)
            print(f"PROGRESS trig={len(done)}/{len(trig)} {key[0]} {key[1]} " +
                  " ".join(f"{x}={res_arms[x]['answer'][:18]!r}" for x in arms[:4]), flush=True)
    nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    complete = nr == len(trig)
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nTRIGGERS={len(trig)}\nROWS={nr}\n"
                                    f"ARMS={','.join(arms)}\nGOLD_USED={'ORACLE_ARM_ONLY' if 'ORACLE' in arms else 'NONE'}\n"
                                    f"JOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\nFINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
