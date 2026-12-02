#!/usr/bin/env python3
"""P1b feature step (GPU; dev only; no reader, no Ollama). All 1,738 unique dev300 seed-43/44 questions (always-on
population; the 563 triggers are a subset). Differences from P1: no question-copy filter -- every clue except the
model's own "unanswerable" output gets cross-encoder scores. Plan: p1b/P1B_PLAN.md (frozen sha 55d1182b...).
    python -B p1b_features.py [--limit N]
"""
from __future__ import annotations
import argparse, hashlib, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p1_features as F                                                  # noqa: E402  (shared helpers, unchanged)
from p1_features import gen_batch, qa_prompt, sub_question, ROOT, FILES, SU, V3, BASE, RERANKER, HOP_ROLES, MAX_HOPS  # noqa: E402
import torch                                                             # noqa: E402
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer           # noqa: E402
from v2_common import closed_pool_passages, ce_rank, ler_select, ler_query  # noqa: E402
from score_v2 import GoldV2                                              # noqa: E402
from cessa_phase1.evaluation.benchmark_loader import load_benchmark     # noqa: E402
from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker  # noqa: E402
from cessa_phase1.retrieval.learned_support_unit_extractor import parse_model_output  # noqa: E402
from pa_core import canon, clue_query, norm, NULLS                       # noqa: E402

OUT = ROOT / "reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1b"
DEV = ROOT.parent / "LER/results/baselines"
TRIG = ROOT.parent / "LER/results/trigger_manifest_seed43_44.jsonl"


def model_null(c: str) -> bool:
    """The model's own abstention output (the prompt asks it to say "unanswerable"); not a content heuristic."""
    n = norm(c); return n in NULLS or n.startswith("unanswerable")


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); t_all = time.time()
    keys = set()
    for s in ("seed43", "seed44"):
        for ds in ("hotpotqa", "2wiki", "musique"):
            for l in (DEV / s / "strong_baselines_verified_full300" / f"{ds}_BGE_M3_Hybrid_Rerank_rows.jsonl").open():
                keys.add((ds, str(json.loads(l)["example_id"])))
    trig = {(r["dataset"], str(r["example_id"])) for r in map(json.loads, TRIG.open())}
    assert trig <= keys
    keys = sorted(keys); ex = {}; ks = set(keys)
    for ds, f in FILES.items():
        for e in load_benchmark(ds, f, limit=None, seed=42, shuffle=False):
            k = (ds, str(e.example_id))
            if k in ks: ex[k] = e
    assert len(ex) == len(keys), f"{len(keys) - len(ex)} dev questions not found"
    if a.limit: keys = keys[: a.limit]
    gold = GoldV2([(ds, f) for ds, f in FILES.items()])
    su_ids, su_q = set(), set()
    for f in ("all_train_su.jsonl", "all_dev_su.jsonl"):
        for l in (SU / f).open():
            r = json.loads(l); su_ids.add(str(r["id"])); su_q.add(norm(r["question"]))
    reranker = ManualCrossEncoderReranker(model_name=str(RERANKER), device="cuda", batch_size=8)
    tok3 = AutoTokenizer.from_pretrained(str(V3)); m3 = AutoModelForSeq2SeqLM.from_pretrained(str(V3)).to("cuda").eval()
    tokb = AutoTokenizer.from_pretrained(str(BASE)); mb = AutoModelForSeq2SeqLM.from_pretrained(str(BASE)).to("cuda").eval()
    row0 = json.loads((SU / "all_dev_su.jsonl").open().readline()); head = row0["input_text"].split("Question:")[0]
    train_prompt = lambda q: f"{head}Question: {q}\nJSON object:"
    assert train_prompt(row0["question"]) == row0["input_text"]
    t0 = time.perf_counter(); dec = gen_batch(tok3, m3, [train_prompt(str(ex[k].question)) for k in keys], 384, beams=4, bs=8)
    t_dec_total = time.perf_counter() - t0
    out_path = OUT / ("features.jsonl" if not a.limit else f"features_limit{a.limit}.jsonl"); n_overlap = 0
    with out_path.open("w", encoding="utf-8") as h:
        for k, (raw, _) in zip(keys, dec):
            ds, qid = k; e = ex[k]; q = str(e.question)
            overlap = qid in su_ids or norm(q) in su_q; n_overlap += overlap
            pool = closed_pool_passages(ds, e)
            t0 = time.perf_counter(); rank0 = ce_rank(reranker, q, pool, 8); e0 = [p for p, _ in rank0[:4]]; t_e0 = time.perf_counter() - t0
            ler = ler_select(reranker, q, e0, pool, k=6, batch_size=16)
            cands = [p for p in pool if p.pid not in {x.pid for x in e0}]
            q0 = ler_query(q, e0); assert q0 == ler["query"]
            units, mode = parse_model_output(raw)
            hops = [u["query"] for u in units if u.get("role") in HOP_ROLES][:MAX_HOPS]
            is_q = not hops; hops = hops or [q]
            prompts, meta = [], []
            for hi, hop in enumerate(hops):
                for p in pool:
                    prompts.append(qa_prompt(p.title, p.text, sub_question(hop, q, is_q))); meta.append((hi, p.pid))
            t0 = time.perf_counter(); res = gen_batch(tokb, mb, prompts, 24, bs=32); t_ext = time.perf_counter() - t0
            extract = {}
            for (hi, pid), (c, conf) in zip(meta, res): extract.setdefault(str(hi), {})[pid] = [c, round(conf, 6)]
            clues = sorted({canon(c) for (c, _) in res if not model_null(c) and canon(c)})
            t0 = time.perf_counter(); ce_clue = {}
            for c in clues:
                sc = reranker.score(clue_query(q0, c), [p.item for p in cands]) if cands else []
                ce_clue[c] = {p.pid: float(s) for p, s in zip(cands, sc)}
            t_cec = time.perf_counter() - t0
            row = {"dataset": ds, "example_id": qid, "question": q, "su_overlap": overlap, "is_trigger": k in trig,
                   "pool": [{"pid": p.pid, "title": p.title, "text": p.text, "pool_index": p.pool_index} for p in pool],
                   "e0": [p.pid for p in e0], "gold_groups": [sorted(g) for g in gold.groups.get(k, [])],
                   "q0": q0, "ler_ranking": ler["ranking"], "ce0": {r["pid"]: r["score"] for r in ler["ranking"]},
                   "decomp_raw": raw, "decomp_mode": mode, "hops": hops, "hops_are_question": is_q,
                   "extract": extract, "ce_clue": ce_clue, "n_prompts": len(prompts), "n_clue_queries": len(clues), "n_cands": len(cands),
                   "time_s": {"e0_ce": t_e0, "ler_ce": ler["latency_s"], "extract_all": t_ext,
                              "extract_per_prompt": t_ext / max(1, len(prompts)), "clue_ce_all": t_cec,
                              "clue_ce_per_pair": t_cec / max(1, len(clues) * len(cands))}}
            h.write(json.dumps(row, ensure_ascii=False) + "\n"); h.flush()
            print(f"{ds} {qid} trig={k in trig} hops={len(hops)} clues={len(clues)} cands={len(cands)}", flush=True)
    meta = {"n": len(keys), "n_triggers": sum(k in trig for k in keys), "su_overlap": n_overlap, "decomp_batch_total_s": t_dec_total,
            "wall_s": time.time() - t_all, "gpu_peak_gb": torch.cuda.max_memory_allocated() / 2**30,
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "p1_features_sha256": hashlib.sha256((HERE / "p1_features.py").read_bytes()).hexdigest(),
            "plan_sha256": hashlib.sha256((OUT / "P1B_PLAN.md").read_bytes()).hexdigest()}
    out_path.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1)); print(json.dumps(meta, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
