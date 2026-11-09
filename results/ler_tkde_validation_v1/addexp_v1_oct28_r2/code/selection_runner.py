"""Studies 1-2 (additional-experiment campaign, brief rev. 2, 2026-10-28): matched conditional passage selection and
title-metadata sensitivity on the abstentions of a frozen passage-faithful backbone run.

A restricted copy of review_closure_v1/four_policy/scripts/arms_v2_runner.py (sha256 e72fa2b4fe1a6f3e...): the same
inputs, E0 checks, reader (GroundedReader, clip 1,800, retry), recording, strict verdict, arm rotation and resume
fingerprint. Only the selection rule differs between arms; every arm appends at most 2 ORIGINAL pool passages to E0.
Arms:
  S_LER      = LER_k2: candidates = pool minus E0 by pid; key (linked first, conditioned CE score, pool index)
  S_APPEND2  = Q_NOLINK: candidates in the backbone's question-only CE order (title-bearing scores reused)
  S_ICR_Q    ICR (masked_NA_calibration, icr_adapter.py) over the candidates in pool order with query q; top 2
  T_COND     title-free selector view: digest q + "\\nAlready known: " + body[:220] of E0 (no titles); CE over
             candidate bodies only; no link prior; key (-score, pool index)
  T_QONLY    title-free selector view: CE(q, candidate body) recomputed; key (-score, pool index)
Selector views are separate EvidenceItem copies (title/metadata removed); the reader always receives the original
passage objects. Arm order rotates by (trigger index + execution index) (cyclic Latin square; recorded).
Gold, aliases, support labels and question types are never read.
"""
from __future__ import annotations
import argparse, dataclasses, json, platform, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1" / "tkde_validation"
for p in (str(HERE), str(TV), str(TV.parent), str(ROOT)):
    sys.path.insert(0, p)
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, closed_pool_passages, is_nf, ler_select,  # noqa: E402
                       sha_file, sha_text, strict_verdict, summarize_requests)
DATASETS = ("hotpotqa", "2wiki", "musique")
ALL_ARMS = ["S_LER", "S_APPEND2", "S_ICR_Q", "T_COND", "T_QONLY"]
COND = ("S_LER",)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True); p.add_argument("--backbone-run", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--arms", default=",".join(ALL_ARMS)); p.add_argument("--exec-index", type=int, required=True)
    p.add_argument("--snippet-chars", type=int, default=220); p.add_argument("--clip", type=int, default=1800)
    p.add_argument("--seed", type=int, default=42); p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--icr-model", default="models/hf/gemma-4-E4B-it@ee0ef602")
    p.add_argument("--device", default="cuda"); p.add_argument("--repair-ce-batch", type=int, default=16)
    p.add_argument("--limit-triggers", type=int, default=0, help="smoke runs only")
    return p.parse_args()


def body_view(p):
    """Selector view of a passage without title metadata; the original object is untouched."""
    from cessa_phase1.evaluation.direct_and_rerank_baselines import _evidence_text
    v = dataclasses.replace(p.item, source_doc_id="", metadata={})
    assert _evidence_text(v) == str(p.item.text or "").strip(), f"title leaks into the selector view: {p.pid}"
    return v


def main() -> int:
    a = parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    assert arms and not [x for x in arms if x not in ALL_ARMS], arms
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    bbr = a.backbone_run if a.backbone_run.is_absolute() else ROOT / a.backbone_run
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else ROOT / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.llm.ollama_client import OllamaClient
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from reader import GroundedReader, question_options
    import icr_adapter as ICR

    code = [HERE / "selection_runner.py", HERE / "icr_adapter.py", TV / "v2_common.py", TV.parent / "reader.py",
            ROOT / "cessa_phase1/agents/answer_agent.py", ROOT / "cessa_phase1/retrieval/support_unit_extractor.py",
            ROOT / "cessa_phase1/evaluation/direct_and_rerank_baselines.py"]
    icr_dir = ROOT / a.icr_model
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k != "out"}
    src = {"config": config, "code": {str(p.relative_to(ROOT)): sha_file(p) for p in code},
           "inputs": {**{ds: sha_file(f) for ds, f in files.items()}, "backbone": sha_file(bbr / "backbone.jsonl")},
           "icr_model_files": {f: sha_file(icr_dir / f) for f in ("config.json", "tokenizer.json")} if "S_ICR_Q" in arms else {},
           "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model); digest = rec.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "addexp_v1_oct28.selection_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "arms": arms, "gold_use": "none",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))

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

    reranker = ManualCrossEncoderReranker(model_name=str(ROOT / a.reranker_model), device=a.device, batch_size=a.repair_ce_batch)
    ce_clock = {"s": 0.0}; _orig_score = reranker.score
    def _timed_score(q_, docs):
        t_ = time.perf_counter(); o = _orig_score(q_, docs); ce_clock["s"] += time.perf_counter() - t_; return o
    reranker.score = _timed_score
    icr = ICR.load(str(icr_dir)) if "S_ICR_Q" in arms else None
    agent = AnswerAgent(verbose=False, use_ollama=True, model=a.ollama_model, base_url=a.ollama_base_url)
    client = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=900)
    reader = GroundedReader(client, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=True)
    extractor = HeuristicSupportUnitExtractor(verbose=False)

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
            cand = [p for p in pool if p.pid not in e0_ids]                       # pool order
            qscore = {r["pid"]: r["score"] for r in b["ranking"]}
            t_prep0 = time.perf_counter()
            units, gist, sig = extractor.extract(q)
            atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
            opts = question_options(q)
            qorder = sorted(cand, key=lambda p: (-(qscore.get(p.pid) if qscore.get(p.pid) is not None else float("-inf")), p.pool_index))
            shared_prep_s = time.perf_counter() - t_prep0
            sel = None; sel_s = ce_s = 0.0
            if "S_LER" in arms:
                t_sel0 = time.perf_counter(); ce0 = ce_clock["s"]
                sel = ler_select(reranker, q, e0, pool, 4, a.snippet_chars, a.repair_ce_batch)
                sel_s, ce_s = time.perf_counter() - t_sel0, ce_clock["s"] - ce0
            ler_order = [pid2p[x["pid"]] for x in sel["ranking"]] if sel else []

            def title_free(query: str) -> tuple[list, list, float, float]:
                t0_, c0_ = time.perf_counter(), ce_clock["s"]
                sc = []
                if cand:
                    reranker.batch_size = int(a.repair_ce_batch)
                    sc = [float(s) for s in reranker.score(query, [body_view(p) for p in cand])]
                order = sorted(range(len(cand)), key=lambda i: (-sc[i], cand[i].pool_index))
                return [cand[i] for i in order], [{"pid": cand[i].pid, "score": sc[i]} for i in order], \
                    time.perf_counter() - t0_, ce_clock["s"] - c0_

            def pick(arm: str) -> tuple[list, int, dict, float, float]:
                """(added passages, selector pairs/candidates scored, info, selection_s, model_forward_s)"""
                if arm == "S_LER":
                    return ler_order[:2], len(cand), {"k": 2}, sel_s, ce_s
                if arm == "S_APPEND2":
                    return qorder[:2], 0, {"k": 2, "scores": "backbone question-only CE (reused)"}, 0.0, 0.0
                if arm == "S_ICR_Q":
                    t0_ = time.perf_counter()
                    r_ = ICR.rank(icr[0], icr[1], q, [ICR.display(p.title, p.text, a.clip) for p in cand], ICR.GEMMA4)
                    s_ = time.perf_counter() - t0_
                    info = {"k": 2, "icr_ranking": [{"pid": cand[i].pid, "score": r_["scores"][i]} for i in r_["order"]],
                            **{k_: r_.get(k_) for k_ in ("n_tokens", "n_tokens_calib", "query_tokens", "doc_tokens", "n_layers")}}
                    return [cand[i] for i in r_["order"][:2]], len(cand), info, s_, r_.get("seconds", s_)
                if arm == "T_COND":
                    tfq = f"{q}\nAlready known: " + " ".join(p.text[: a.snippet_chars] for p in e0)
                    order, ranking, s_, c_ = title_free(tfq)
                    return order[:2], len(cand), {"k": 2, "selector_query_sha": sha_text(tfq), "ranking": ranking,
                                                  "link_prior": "disabled"}, s_, c_
                if arm == "T_QONLY":
                    order, ranking, s_, c_ = title_free(q)
                    return order[:2], len(cand), {"k": 2, "ranking": ranking}, s_, c_
                raise ValueError(arm)

            rot = (t + a.exec_index) % len(arms); order = arms[rot:] + arms[:rot]
            res_arms = {}
            for arm in order:
                t0 = time.perf_counter(); added, pairs, info, sel_arm_s, fwd_s = pick(arm)
                t_read = time.perf_counter()
                ev = list(e0) + list(added)
                mk = rec.mark(); r = reader.read(q, [p.item for p in ev], answer_type=atype, family=fam); reqs = rec.since(mk)
                for x in reqs: x["role"] = arm; x["key"] = list(key); append_jsonl(rq_path, x)
                assert [p.pid for p in ev[: len(e0)]] == b["e0"], "E0 not preserved"
                assert all(p is pid2p[p.pid] for p in ev), "reader input is not the original passage object"
                # S_LER's conditioned ranking is computed once before the arms (as in the source runner); for the
                # other arms selection happens inside pick(); total = selection + reading in both cases.
                read_s = time.perf_counter() - t_read
                res_arms[arm] = {**info, "added": [p.pid for p in added], "selector_items": pairs,
                                 "evidence": [{**p.ref(), "chars": len(p.text), "clipped": len(p.text) > a.clip} for p in ev],
                                 "answer": r.answer, "quote": getattr(r, "quote", ""), "quote_found": getattr(r, "quote_found", False),
                                 "grounded": getattr(r, "grounded", None), "reason": getattr(r, "reason", ""),
                                 "notes": getattr(r, "notes", {}),
                                 "strict": strict_verdict(r.answer if not is_nf(r.answer) else (getattr(r, "notes", {}) or {}).get("rejected_answer", ""),
                                                          getattr(r, "quote", ""), ev, a.clip, None, opts),
                                 "selection_s": sel_arm_s, "selector_forward_s": fwd_s, "read_wall_s": read_s,
                                 "shared_prep_s": shared_prep_s, "reader_s": summarize_requests(reqs)["summed_request_latency_s"],
                                 "total_repair_latency_s": sel_arm_s + read_s,
                                 "selected_passages": len(added), "displayed_passages": len(ev),
                                 "cost": {"retrieval_calls": 0, **summarize_requests(reqs)}}
            append_jsonl(rp_path, {"dataset": key[0], "example_id": key[1], "trigger_index": t, "exec_index": a.exec_index,
                                   "arm_order": order, "schedule_rotation": rot, "e0": b["e0"], "n_candidates": len(cand),
                                   "signature": {"answer_type": atype, "question_family": fam},
                                   "ler_ranking": sel["ranking"] if sel else None, "arms": res_arms})
            done.add(key)
            print(f"PROGRESS trig={len(done)}/{len(trig)} {key[0]} {key[1]}", flush=True)
    nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    complete = nr == len(trig)
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nTRIGGERS={len(trig)}\nROWS={nr}\n"
                                    f"ARMS={','.join(arms)}\nGOLD_USED=NONE\nEXEC_INDEX={a.exec_index}\n"
                                    f"JOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\nFINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
