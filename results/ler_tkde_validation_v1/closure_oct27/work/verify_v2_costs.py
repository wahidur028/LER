"""Closure item 1(c), primary matched costs: recompute supplement tab:v2-costs, tab:v2-cost-totals, tab:v2-marginal and
their prose from the primary answer-recovery executions AV2_AV3/cohort{101,102,103}/{backbone,repair}.jsonl (arms
LER_MATCHED / POOL_MATCHED). Per-trigger means include retries; "request + scorer time" = summed request latency + the
arm's logged cross-encoder time (ce_s; zero extra pairs for whole pool); scorer total pairs = sum of LER ce_pairs.
Totals over 1,500 questions per cohort: tokens = prompt + completion; exact answers under variant B scoring (baseline,
baseline composed with LER, baseline composed with whole pool); extra tokens per question exclude the baseline.
Marginal tokens = repair tokens / (exact_policy - exact_baseline).

    python verify_v2_costs.py [--root ROOT] -> outputs/v2_costs.json, outputs/rows/v2_costs_rows.csv
"""
from closure_common import *

P_COSTS = {"101": (473, (1633, 3321), (2778, 4538), ("1.62", "1.54"), ("10.9", "11.8"), 5276), "102": (496, (1591, 3146), (2719, 4358), ("1.57", "1.52"), ("10.4", "11.4"), 5225),
           "103": (493, (1565, 3225), (2676, 4417), ("1.56", "1.50"), ("10.5", "11.5"), 5424)}
P_TOT = {"101": (2582649, 3896426, 4729140, (644, 797, 812), (876, 1431), "1.32"), "102": (2601911, 3950337, 4763678, (632, 800, 822), (899, 1441), "1.33"), "103": (2594889, 3914271, 4772491, (646, 826, 847), (880, 1452), "1.34")}
P_MARG = {"101": (8587, 12777), "102": (8026, 11378), "103": (7330, 10834)}
P_PROSE = {"pooled prompt L/W": (1596, 3229), "pooled total L/W": (2723, 4436), "pooled gen L/W": ("1.58", "1.52"), "pooled time L/W": ("10.6", "11.5"), "prompt saving %": "50.6", "total-token saving %": "38.6",
           "time lower %": "about 8", "RAG tokens per q": (1722, 1735, 1730), "sum RAG": 7779449, "sum RAG+LER": 11761034, "sum RAG+W": 14265309, "repair L": 3981585, "repair W": 6485860,
           "repair-stage reduction %": "38.6", "full-workload reduction %": "17.6", "macro F1 B/L/W": ("0.5114", "0.6357", "0.6499"), "retention %": "89.8", "marginal ratio %": "67-71"}
ARMS = {"L": "LER_MATCHED", "W": "POOL_MATCHED"}


def main():
    a = args(); V, GoldV2, nf, scorer = setup(a.root); need = [V / "alias_sensitivity_v1/mapping/alias_refs.json"]
    for c in ("101", "102", "103"): need += [V / f"AV2_AV3/cohort{c}/backbone.jsonl", V / f"AV2_AV3/cohort{c}/repair.jsonl", *cohort_files(a.root, c).values()]
    require(need); out = {"definition": __doc__, "cohorts": {}}; rows = []; pooled = {"L": [], "W": []}; sums = {"B": 0, "L": 0, "W": 0}; mac = {"B": [], "L": [], "W": []}
    for c in ("101", "102", "103"):
        g = gold(V, GoldV2, cohort_files(a.root, c)); B = {(b["dataset"], b["example_id"]): b for b in jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl")}
        R = {(r["dataset"], r["example_id"]): r for r in jl(V / f"AV2_AV3/cohort{c}/repair.jsonl")}; assert set(R) == {k for k, b in B.items() if b["trigger"]}
        per = {s: [] for s in ("L", "W")}
        for k in sorted(R):
            for s, arm in ARMS.items():
                ar = R[k]["arms"][arm]; cst = ar["cost"]
                rec = {"prompt": cst["prompt_tokens"], "total": cst["prompt_tokens"] + cst["completion_tokens"], "gen": cst["generation_calls"], "time": cst["summed_request_latency_s"] + ar.get("ce_s", 0.0),
                       "ce_pairs": ar.get("ce_pairs", 0), "latency": cst["summed_request_latency_s"], "ce_s": ar.get("ce_s", 0.0)}
                per[s].append(rec); pooled[s].append(rec)
                em, f1 = g.score(k, ar["answer"], "project")
                rows.append({"study": "AV2_AV3", "cohort": c, "dataset": k[0], "example_id": k[1], "arm": arm, "answered": int(not nf(ar["answer"])), "em": em, "f1": round(f1, 6), "prompt_tokens": cst["prompt_tokens"],
                             "completion_tokens": cst["completion_tokens"], "generation_calls": cst["generation_calls"], "ce_pairs": rec["ce_pairs"], "summed_request_latency_s": round(rec["latency"], 4), "ce_s": round(rec["ce_s"], 4)})
        n = len(R); cell = {s: {"prompt": mean(x["prompt"] for x in per[s]), "total": mean(x["total"] for x in per[s]), "gen": mean(x["gen"] for x in per[s]), "time": mean(x["time"] for x in per[s]), "ce_pairs": sum(x["ce_pairs"] for x in per[s])} for s in per}
        bt = sum(b["cost"]["prompt_tokens"] + b["cost"]["completion_tokens"] for b in B.values()); rt = {s: sum(x["total"] for x in per[s]) for s in per}; calls = sum(b["cost"]["generation_calls"] for b in B.values())
        ex, f1m = {}, {}
        for s in ("B", "L", "W"):
            sc = {k: g.score(k, (R[k]["arms"][ARMS[s]]["answer"] if (s != "B" and k in R) else b["answer"]), "project") for k, b in B.items()}
            ex[s] = sum(1 for v in sc.values() if v[0] == 1); f1m[s] = macro({k: v[1] for k, v in sc.items()})[1]; mac[s].append(f1m[s])
        sums["B"] += bt; sums["L"] += bt + rt["L"]; sums["W"] += bt + rt["W"]
        p1, p2, p3 = P_COSTS[c], P_TOT[c], P_MARG[c]
        out["cohorts"][c] = {"triggers": n, "cells": cell, "baseline_tokens": bt, "baseline_plus": {s: bt + rt[s] for s in rt}, "exact": ex, "extra_tokens_per_q": {s: rt[s] / len(B) for s in rt}, "baseline_calls_per_q": calls / len(B),
                             "macro_f1": f1m, "marginal": {s: rt[s] / (ex[s] - ex["B"]) for s in rt}, "RAG_tokens_per_q": bt / len(B),
                             "comparison": {"triggers": (p1[0], n), "prompt L/W": (p1[1], (round(cell["L"]["prompt"]), round(cell["W"]["prompt"]))), "total L/W": (p1[2], (round(cell["L"]["total"]), round(cell["W"]["total"]))),
                                            "gen L/W": (p1[3], (f"{cell['L']['gen']:.2f}", f"{cell['W']['gen']:.2f}")), "time L/W": (p1[4], (f"{cell['L']['time']:.1f}", f"{cell['W']['time']:.1f}")), "LER scorer pairs": (p1[5], cell["L"]["ce_pairs"]),
                                            "RAG tokens": (p2[0], bt), "RAG+LER": (p2[1], bt + rt["L"]), "RAG+W": (p2[2], bt + rt["W"]), "exact B/L/W": (p2[3], (ex["B"], ex["L"], ex["W"])), "extra tok/q L/W": (p2[4], (round(rt["L"] / 1500), round(rt["W"] / 1500))),
                                            "baseline calls/q": (p2[5], f"{calls / 1500:.2f}"), "marginal L/W": (p3, (round(rt["L"] / (ex["L"] - ex["B"])), round(rt["W"] / (ex["W"] - ex["B"])))), "RAG tokens/q": (P_PROSE["RAG tokens per q"][int(c) - 101], round(bt / 1500))}}
    pl = {s: {f: mean(x[f] for x in pooled[s]) for f in ("prompt", "total", "gen", "time")} for s in pooled}
    mB, mL, mW = (mean(mac[s]) for s in ("B", "L", "W")); margL = [out["cohorts"][c]["marginal"]["L"] / out["cohorts"][c]["marginal"]["W"] for c in out["cohorts"]]
    out["pooled"] = pl; out["sums"] = sums
    out["prose_comparison"] = {"pooled prompt L/W": (P_PROSE["pooled prompt L/W"], (round(pl["L"]["prompt"]), round(pl["W"]["prompt"]))), "pooled total L/W": (P_PROSE["pooled total L/W"], (round(pl["L"]["total"]), round(pl["W"]["total"]))),
                               "pooled gen L/W": (P_PROSE["pooled gen L/W"], (f"{pl['L']['gen']:.2f}", f"{pl['W']['gen']:.2f}")), "pooled time L/W": (P_PROSE["pooled time L/W"], (f"{pl['L']['time']:.1f}", f"{pl['W']['time']:.1f}")),
                               "prompt saving %": (P_PROSE["prompt saving %"], f"{100 * (1 - pl['L']['prompt'] / pl['W']['prompt']):.1f}"), "total-token saving %": (P_PROSE["total-token saving %"], f"{100 * (1 - pl['L']['total'] / pl['W']['total']):.1f}"),
                               "time lower %": (P_PROSE["time lower %"], f"{100 * (1 - pl['L']['time'] / pl['W']['time']):.1f}"), "sum RAG": (P_PROSE["sum RAG"], sums["B"]), "sum RAG+LER": (P_PROSE["sum RAG+LER"], sums["L"]), "sum RAG+W": (P_PROSE["sum RAG+W"], sums["W"]),
                               "repair L": (P_PROSE["repair L"], sums["L"] - sums["B"]), "repair W": (P_PROSE["repair W"], sums["W"] - sums["B"]), "repair-stage reduction %": (P_PROSE["repair-stage reduction %"], f"{100 * (1 - (sums['L'] - sums['B']) / (sums['W'] - sums['B'])):.1f}"),
                               "full-workload reduction %": (P_PROSE["full-workload reduction %"], f"{100 * (1 - sums['L'] / sums['W']):.1f}"), "macro F1 B/L/W": (P_PROSE["macro F1 B/L/W"], (f"{mB:.4f}", f"{mL:.4f}", f"{mW:.4f}")),
                               "retention %": (P_PROSE["retention %"], f"{100 * (mL - mB) / (mW - mB):.1f}"), "marginal ratio %": (P_PROSE["marginal ratio %"], [f"{100 * x:.1f}" for x in margL])}
    out["meta"] = meta(__file__, need + [scorer])
    (OUT / "rows").mkdir(exist_ok=True); write_csv(OUT / "rows/v2_costs_rows.csv", rows); write_json(OUT / "v2_costs.json", out)
    print(json.dumps({c: out["cohorts"][c]["comparison"] for c in out["cohorts"]}, indent=1)); print(json.dumps(out["prose_comparison"], indent=1))


if __name__ == "__main__": main()
