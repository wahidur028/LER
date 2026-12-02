#!/usr/bin/env python3
"""Accuracy and resources of the complete-policy evaluation (RAG baseline vs LER), from saved records only.

Records: AV2_AV3/cohort10{1,2,3} (backbone.jsonl = RAG baseline; repair.jsonl arm LER_MATCHED = LER repair).
Scores: project EM/F1 with variant-B references (2Wiki aliases). Resources from the logged counters:
  LLM input tokens = Ollama prompt_eval_count; output tokens = eval_count (includes hidden reasoning);
  calls = generation requests; CE pairs and CE seconds = cross-encoder scoring; latency = summed client request latency.
The POOL_MATCHED arm and duplicate probes are separate experimental arms/checks and are excluded from the LER policy.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/main_policy_resources.py
"""
import json
import sys
from pathlib import Path
from statistics import fmean, stdev

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
R = ROOT / "reports/ler_tkde_validation_v1"
OUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation")); sys.path.insert(0, str(ROOT))
from score_v2 import GoldV2, nf  # noqa: E402

DS = ("hotpotqa", "2wiki", "musique")
EXTRA = {str(k): [str(x) for x in v] for k, v in json.load(open(R / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


res = {}
for c in ("101", "102", "103"):
    gold = GoldV2([(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DS])
    for (ds, q), refs in gold.refs.items():
        if ds == "2wiki" and q in EXTRA:
            refs.extend(a for a in EXTRA[q] if a not in refs)
    bb = {(b["dataset"], b["example_id"]): b for b in jl(R / f"AV2_AV3/cohort{c}/backbone.jsonl")}
    rp = {(r["dataset"], r["example_id"]): r for r in jl(R / f"AV2_AV3/cohort{c}/repair.jsonl")}
    rows = []
    for k, b in bb.items():
        cb = b["cost"]
        base = {"in": cb["prompt_tokens"], "out": cb["completion_tokens"], "calls": cb["generation_calls"],
                "ce_pairs": cb["ce_pairs"], "ce_s": cb["ce_s"], "lat": cb["summed_request_latency_s"]}
        rep = {"in": 0, "out": 0, "calls": 0, "ce_pairs": 0, "ce_s": 0.0, "lat": 0.0, "wall": 0.0}
        final = b["answer"]
        if b["trigger"]:
            a = rp[k]["arms"]["LER_MATCHED"]; ca = a["cost"]
            rep = {"in": ca["prompt_tokens"], "out": ca["completion_tokens"], "calls": ca["generation_calls"],
                   "ce_pairs": a["ce_pairs"], "ce_s": a["ce_s"], "lat": ca["summed_request_latency_s"], "wall": a["arm_wall_s"]}
            final = a["answer"]
        e0, f0 = gold.score(k, b["answer"]); e1, f1 = gold.score(k, final)
        rows.append({"ds": k[0], "trig": b["trigger"], "base": base, "rep": rep, "em0": e0, "f10": f0, "em1": e1, "f11": f1,
                     "new_answer": b["trigger"] and not nf(final), "new_exact": b["trigger"] and e1 == 1})
    n = len(rows); T = [r for r in rows if r["trig"]]
    macro = lambda f: fmean(fmean(r[f] for r in rows if r["ds"] == d) for d in DS)
    S = lambda part, f, rs=rows: sum(r[part][f] for r in rs)
    d = {"n": n, "triggers": len(T), "new_answers": sum(r["new_answer"] for r in rows), "new_exact": sum(r["new_exact"] for r in rows),
         "f1_base": macro("f10"), "f1_ler": macro("f11"), "em_base": macro("em0"), "em_ler": macro("em1"),
         "f1_gain_by_dataset": {ds: fmean(r["f11"] - r["f10"] for r in rows if r["ds"] == ds) for ds in DS}}
    for part in ("base", "rep"):
        for f in ("in", "out", "calls", "ce_pairs", "ce_s", "lat"):
            d[f"{part}_{f}_total"] = S(part, f)
    d["rep_wall_total"] = S("rep", "wall")
    res[c] = d

# ---------------------------------------------------------------- summary
def per(c, key, denom):
    return res[c][key] / res[c][denom] if isinstance(denom, str) else res[c][key] / denom


lines = []
def row(label, vals, fmt):
    lines.append(f"| {label} | " + " | ".join(fmt.format(v) for v in vals) + f" | {fmt.format(fmean(vals))} ± {fmt.format(stdev(vals))} |")


C = ("101", "102", "103")
lines += ["| Quantity | Cohort 1 | Cohort 2 | Cohort 3 | Mean ± SD |", "|---|---:|---:|---:|---|"]
row("F1 baseline", [res[c]["f1_base"] for c in C], "{:.4f}"); row("F1 LER", [res[c]["f1_ler"] for c in C], "{:.4f}")
row("EM baseline", [res[c]["em_base"] for c in C], "{:.4f}"); row("EM LER", [res[c]["em_ler"] for c in C], "{:.4f}")
row("Initial abstentions (repair triggered)", [res[c]["triggers"] for c in C], "{:,.0f}")
row("New answers", [res[c]["new_answers"] for c in C], "{:,.0f}"); row("New exact answers", [res[c]["new_exact"] for c in C], "{:,.0f}")
for lab, f in (("LLM input tokens", "in"), ("LLM output tokens", "out"), ("LLM calls", "calls"), ("CE pairs", "ce_pairs"),
               ("CE seconds", "ce_s"), ("LLM request seconds", "lat")):
    row(f"Baseline {lab} / question", [res[c][f"base_{f}_total"] / res[c]["n"] for c in C], "{:,.2f}")
    row(f"Repair {lab} / question (all 1,500)", [res[c][f"rep_{f}_total"] / res[c]["n"] for c in C], "{:,.2f}")
    row(f"Repair {lab} / abstention", [res[c][f"rep_{f}_total"] / res[c]["triggers"] for c in C], "{:,.2f}")
    row(f"Increase vs baseline, {lab} (%)", [100 * res[c][f"rep_{f}_total"] / res[c][f"base_{f}_total"] for c in C], "{:.1f}")
tok = lambda c, p: res[c][f"{p}_in_total"] + res[c][f"{p}_out_total"]
row("Baseline LLM tokens / question", [tok(c, "base") / res[c]["n"] for c in C], "{:,.1f}")
row("LER LLM tokens / question", [(tok(c, "base") + tok(c, "rep")) / res[c]["n"] for c in C], "{:,.1f}")
row("Increase in LLM tokens (%)", [100 * tok(c, "rep") / tok(c, "base") for c in C], "{:.1f}")
row("Repair LLM tokens per new answer", [tok(c, "rep") / res[c]["new_answers"] for c in C], "{:,.0f}")
row("Repair LLM tokens per new exact answer", [tok(c, "rep") / res[c]["new_exact"] for c in C], "{:,.0f}")
row("Repair calls per new exact answer", [res[c]["rep_calls_total"] / res[c]["new_exact"] for c in C], "{:.2f}")
row("Repair time (CE + LLM s) per new exact answer", [(res[c]["rep_ce_s_total"] + res[c]["rep_lat_total"]) / res[c]["new_exact"] for c in C], "{:.1f}")
tb = lambda c: res[c]["base_ce_s_total"] + res[c]["base_lat_total"]; tr = lambda c: res[c]["rep_ce_s_total"] + res[c]["rep_lat_total"]
row("Baseline time (CE + LLM s) / question", [tb(c) / res[c]["n"] for c in C], "{:.2f}")
row("LER time (CE + LLM s) / question", [(tb(c) + tr(c)) / res[c]["n"] for c in C], "{:.2f}")
row("Increase in time (%)", [100 * tr(c) / tb(c) for c in C], "{:.1f}")
tot = {k: sum(res[c][k] for c in C) for k in res["101"] if k.endswith("_total") or k in ("n", "triggers", "new_answers", "new_exact")}
pooled = {"questions": tot["n"], "triggers": tot["triggers"], "new_answers": tot["new_answers"], "new_exact": tot["new_exact"],
          "baseline_tokens": tot["base_in_total"] + tot["base_out_total"], "repair_tokens": tot["rep_in_total"] + tot["rep_out_total"],
          "baseline_calls": tot["base_calls_total"], "repair_calls": tot["rep_calls_total"],
          "baseline_time_s": tot["base_ce_s_total"] + tot["base_lat_total"], "repair_time_s": tot["rep_ce_s_total"] + tot["rep_lat_total"],
          "repair_ce_pairs": tot["rep_ce_pairs_total"], "baseline_ce_pairs": tot["base_ce_pairs_total"],
          "f1_gain_by_dataset_mean": {ds: fmean(res[c]["f1_gain_by_dataset"][ds] for c in C) for ds in DS}}
(OUT / "outputs").mkdir(parents=True, exist_ok=True)
(OUT / "outputs/main_policy_resources.md").write_text("\n".join(lines) + "\n")
(OUT / "outputs/main_policy_resources.json").write_text(json.dumps({"per_cohort": res, "pooled": pooled}, indent=1))
print("\n".join(lines)); print(json.dumps(pooled, indent=1))
