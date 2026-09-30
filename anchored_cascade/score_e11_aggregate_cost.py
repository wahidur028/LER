"""E11b — aggregate cost accounting: what does each strategy cost to answer 300 questions?

This is the table that decides whether "spend the extra context only where the system failed" is a
real advantage or just a nicer story. Every arm is charged for everything it consumes across the
WHOLE question set, not per triggered question, because that is what a deployment pays.

Reported per arm:
  accuracy          macro F1 and exact match
  tokens            prompt, completion, total, summed over all questions
  compute           generation calls, cross-encoder pairs, retrieval calls
  time              measured wall-clock, and prefill time predicted from the micro-benchmark
  memory            reranker peak (torch) and the context window the arm requires
  efficiency        tokens per correct answer, and tokens per additional correct answer over a
                    common reference arm — the marginal figure that matters

    python score_e11_aggregate_cost.py --root . --e1 reports/exp_e1_efficiency \
        --e9 reports/exp_e9_why_context_fails --e10 reports/exp_e10_fair_comparison \
        [--micro reports/exp_e11_cost_profile/e11a_micro_benchmark.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def nf(v):
    return str(v or "").strip().upper() == "NOT_FOUND"


def macro(m):
    by = defaultdict(list)
    for k, v in m.items():
        by[k[0]].append(v)
    return sum(sum(v) / len(v) for v in by.values()) / len(by) if by else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--e1", required=True, type=Path)
    ap.add_argument("--e9", required=True, type=Path)
    ap.add_argument("--e10", type=Path, default=None)
    ap.add_argument("--micro", type=Path, default=None)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark  # noqa: F401
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1

    E1, E9 = a.e1, a.e9
    E10 = a.e10
    gold = {}
    for ds, idk in (("hotpotqa", "id"), ("2wiki", "_id"), ("musique", "id")):
        f = E1 / "cohort" / f"{ds}_e1.jsonl"
        for line in f.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
                gold[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]

    def sc(pred, k):
        if pred is None or nf(pred) or k not in gold:
            return 0.0, 0.0
        return (max(exact_match(pred, g) for g in gold[k]),
                max(token_f1(pred, g) for g in gold[k]))

    us_per_prompt_token = None
    if a.micro and Path(a.micro).exists():
        m = json.loads(Path(a.micro).read_text(encoding="utf-8"))
        ls = m.get("length_sweep") or []
        if len(ls) >= 2:
            dtok = ls[-1]["prompt_tokens"] - ls[0]["prompt_tokens"]
            dpf = ls[-1]["prefill_s"] - ls[0]["prefill_s"]
            if dtok > 0:
                us_per_prompt_token = dpf / dtok * 1e6

    def jl(p):
        p = Path(p)
        return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []

    def peak_mb(d):
        p = Path(d) / "cost_summary.json"
        if not p.exists():
            return None
        return (json.loads(p.read_text(encoding="utf-8")).get("gpu") or {}).get("torch_peak_alloc_mb")

    ARMS = []
    def single(label, d, ctx_needed):
        ARMS.append(("single", label, Path(d), None, ctx_needed))
    def cond(label, bb, casc, ctx_needed):
        ARMS.append(("cond", label, Path(bb), Path(casc), ctx_needed))

    # as-shipped reader (8-document cap)
    single("rerank K=4  (shipped)", E1 / "ctx_top4", 8)
    single("rerank K=8  (shipped)", E1 / "ctx_top8", 8)
    single("no rerank, whole pool (shipped)", E1 / "ctx_all", 8)
    cond("LER k=2     (shipped)", E1 / "ctx_top4", E1 / "ler_k2", 8)
    # unconstrained reader
    single("rerank K=4  (unconstrained)", E9 / "d_K4_unconstrained", 25)
    single("rerank K=8  (unconstrained)", E9 / "d_K8_unconstrained", 25)
    single("rerank K=16 (unconstrained)", E9 / "d_K16_unconstrained", 25)
    single("whole pool  (unconstrained)", E9 / "b4_all_constraints", 25)
    if E10:
        cond("LER k=2     (unconstrained)", E10 / "bb_k4_unconstrained",
             E10 / "ler_k2_unconstrained", 25)
        cond("LER k=4     (unconstrained)", E10 / "bb_k4_unconstrained",
             E10 / "ler_k4_unconstrained", 25)

    rows = []
    for kind, label, p1, p2, ctxn in ARMS:
        bb = jl(p1 / "backbone_rows.jsonl")
        if not bb:
            continue
        casc = {}
        if kind == "cond":
            casc = {(r["dataset"], r["example_id"]): r for r in jl(p2 / "cascade_rows.jsonl")}
            if not casc:
                continue
        F1, EM = {}, {}
        pt = ct = gen = ce = rc = lat = 0.0
        repaired = 0
        for r in bb:
            k = (r["dataset"], r["example_id"])
            if k not in gold:
                continue
            ans = r["predicted_answer"]
            if kind == "cond" and nf(ans) and k in casc:
                ans = casc[k]["final_answer"]
                repaired += 1
            EM[k], F1[k] = sc(ans, k)
            pt += r["prompt_tokens"]; ct += r["completion_tokens"]
            gen += r["generation_calls"]; ce += r["cross_encoder_pairs"]
            rc += r["retrieval_calls"]; lat += r["latency_ms"]
            if kind == "cond" and k in casc:
                c = casc[k]
                pt += c.get("total_prompt_tokens", 0); ct += c.get("total_completion_tokens", 0)
                gen += c.get("total_generation_calls", 0)
                ce += c.get("total_cross_encoder_pairs", 0)
                rc += c.get("total_retrieval_calls", 0); lat += c.get("total_latency_ms", 0)
        n = len(F1)
        correct = sum(EM.values())
        rows.append({"arm": label, "n": n, "f1": macro(F1), "em": macro(EM),
                     "correct": correct, "repaired": repaired,
                     "prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct,
                     "gen_calls": gen, "ce_pairs": ce, "retrieval_calls": rc,
                     "latency_s": lat / 1000, "ctx_needed": ctxn,
                     "reranker_peak_mb": peak_mb(p1),
                     "predicted_prefill_s": (pt * us_per_prompt_token / 1e6
                                             if us_per_prompt_token else None)})

    print(f"AGGREGATE COST TO ANSWER {rows[0]['n'] if rows else 0} QUESTIONS\n")
    hdr = (f"{'arm':34} {'F1':>6} {'EM':>6} {'correct':>8} {'tokens':>9} {'gen':>6} "
           f"{'CE':>6} {'wall s':>8} {'tok/correct':>12}")
    print(hdr); print("-" * len(hdr))
    for r in sorted(rows, key=lambda x: -x["f1"]):
        tpc = r["total_tokens"] / max(r["correct"], 1)
        print(f"{r['arm']:34} {r['f1']:6.4f} {r['em']:6.4f} {r['correct']:8.0f} "
              f"{r['total_tokens']:9.0f} {r['gen_calls']:6.0f} {r['ce_pairs']:6.0f} "
              f"{r['latency_s']:8.1f} {tpc:12.0f}")

    # marginal cost against the cheapest arm that any deployment would consider
    ref = min(rows, key=lambda r: r["total_tokens"]) if rows else None
    if ref:
        print(f"\nMARGINAL COST over {ref['arm']} ({ref['correct']:.0f} correct, "
              f"{ref['total_tokens']:.0f} tokens)")
        print(f"  {'arm':34} {'+correct':>9} {'+tokens':>9} {'tokens per extra correct':>26}")
        for r in sorted(rows, key=lambda x: -x["f1"]):
            dc = r["correct"] - ref["correct"]
            dt = r["total_tokens"] - ref["total_tokens"]
            if dc > 0:
                print(f"  {r['arm']:34} {dc:9.0f} {dt:9.0f} {dt / dc:26.0f}")

    # the conditional-spending argument, stated numerically
    conds = [r for r in rows if r["repaired"]]
    if conds:
        print("\nCONDITIONAL SPENDING — the argument for repairing only what failed")
        for r in conds:
            share = r["repaired"] / max(r["n"], 1)
            print(f"  {r['arm']:34} extra work on {r['repaired']}/{r['n']} questions "
                  f"({share:.1%}); a uniform strategy pays on 100%.")
    if us_per_prompt_token:
        print(f"\nprefill cost from the micro-benchmark: {us_per_prompt_token:.1f} microseconds "
              f"per prompt token")
    print("\nMEMORY")
    for r in sorted(rows, key=lambda x: -x["f1"]):
        mb = r["reranker_peak_mb"]
        mb_s = f"{mb:.0f} MiB" if mb else "n/a"
        print(f"  {r['arm']:34} reranker peak {mb_s:>12}"
              f"   documents the reader must hold: {r['ctx_needed']}")

    out = Path(a.e1).parent / "e11b_aggregate_cost.json"
    out.write_text(json.dumps({"arms": rows, "us_per_prompt_token": us_per_prompt_token},
                              indent=2), encoding="utf-8")
    print(f"\nwritten -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
