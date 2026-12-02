#!/usr/bin/env python3
"""Accuracy and resources of the four-policy matched-selection study (Append 2, Append 4, Title only, LER).

Records: initial answers = AV2_AV3/cohort10x/backbone.jsonl (RAG baseline, reused by all arms);
repairs = review_closure_v1/four_policy/cohort10x/repair.jsonl, arms LER_k2, Q_NOLINK (Append 2),
Q_TOP8_CONDITIONAL (Append 4), LINK_ONLY (Title only); one fresh execution per cohort on the same 1,462 abstentions.
Whole pool (POOL_MATCHED) is the main-study execution AV2_AV3/cohort10x/repair.jsonl, a different execution. Same accounting as main_policy_resources.py: LLM input/output tokens (Ollama counters, output includes hidden
reasoning), calls, cross-encoder pairs and scoring seconds, summed LLM request latency. Append arms reuse the recorded
question-only order (no new CE pairs). Scores: project EM/F1, variant-B references.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/four_policy_resources.py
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

DS, C = ("hotpotqa", "2wiki", "musique"), ("101", "102", "103")
ARMS = {"Append 2": "Q_NOLINK", "Append 4": "Q_TOP8_CONDITIONAL", "Title only": "LINK_ONLY", "LER": "LER_k2",
        "Whole pool": "POOL_MATCHED"}   # Whole pool comes from the main-study execution (AV2_AV3 repair.jsonl), not four_policy
EXTRA = {str(k): [str(x) for x in v] for k, v in json.load(open(R / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


res = {}
for c in C:
    gold = GoldV2([(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DS])
    for (ds, q), refs in gold.refs.items():
        if ds == "2wiki" and q in EXTRA:
            refs.extend(a for a in EXTRA[q] if a not in refs)
    bb = {(b["dataset"], b["example_id"]): b for b in jl(R / f"AV2_AV3/cohort{c}/backbone.jsonl")}
    fp = {(r["dataset"], r["example_id"]): r for r in jl(R / f"review_closure_v1/four_policy/cohort{c}/repair.jsonl")}
    av = {(r["dataset"], r["example_id"]): r for r in jl(R / f"AV2_AV3/cohort{c}/repair.jsonl")}
    assert set(fp) == set(av) == {k for k, b in bb.items() if b["trigger"]}, c
    base = {"in": 0, "out": 0, "calls": 0, "ce_pairs": 0, "ce_s": 0.0, "lat": 0.0}
    for b in bb.values():
        cb = b["cost"]
        for f, v in (("in", cb["prompt_tokens"]), ("out", cb["completion_tokens"]), ("calls", cb["generation_calls"]),
                     ("ce_pairs", cb["ce_pairs"]), ("ce_s", cb["ce_s"]), ("lat", cb["summed_request_latency_s"])):
            base[f] += v
    sc0 = {k: gold.score(k, b["answer"]) for k, b in bb.items()}
    res[c] = {"n": len(bb), "triggers": len(fp), "base": base,
              "f1_base": fmean(fmean(sc0[k][1] for k in bb if k[0] == d) for d in DS),
              "em_base": fmean(fmean(sc0[k][0] for k in bb if k[0] == d) for d in DS), "arms": {}}
    for name, arm in ARMS.items():
        rep = {"in": 0, "out": 0, "calls": 0, "ce_pairs": 0, "ce_s": 0.0, "lat": 0.0}
        sc, new_ans, new_ex, passages = {}, 0, 0, []
        for k, b in bb.items():
            if not b["trigger"]:
                sc[k] = sc0[k]; continue
            a = (av if arm == "POOL_MATCHED" else fp)[k]["arms"][arm]; ca = a["cost"]
            rep["in"] += ca["prompt_tokens"]; rep["out"] += ca["completion_tokens"]; rep["calls"] += ca["generation_calls"]
            rep["ce_pairs"] += a.get("ce_pairs", 0) or 0
            rep["ce_s"] += (a["ce_score_s"] if a.get("ce_score_s") is not None else a.get("ce_s", 0.0)) or 0.0
            rep["lat"] += ca["summed_request_latency_s"]
            passages.append(a.get("displayed_passages") or len(a.get("evidence") or []))
            sc[k] = gold.score(k, a["answer"])
            new_ans += not nf(a["answer"]); new_ex += sc[k][0] == 1
        res[c]["arms"][name] = {"rep": rep, "new_answers": new_ans, "new_exact": new_ex, "mean_passages": fmean(passages),
                                "f1": fmean(fmean(sc[k][1] for k in bb if k[0] == d) for d in DS),
                                "em": fmean(fmean(sc[k][0] for k in bb if k[0] == d) for d in DS)}

# ---------------------------------------------------------------- tables
def ms(vals, fmt):
    return f"{fmt.format(fmean(vals))} ± {fmt.format(stdev(vals))}"


def arm_vals(name, fn):
    return [fn(res[c], res[c]["arms"][name]) for c in C]


tok = lambda d: d["in"] + d["out"]
tim = lambda d: d["ce_s"] + d["lat"]
L = ["## Per question, E2E over 1,500 questions per cohort (mean ± SD across 3 cohorts)", "",
     "| Policy | F1 | EM | LLM tokens | LLM calls | CE pairs | Time: LLM + CE (s) |", "|---|---|---|---|---|---|---|"]
L.append(f"| RAG baseline | {ms([res[c]['f1_base'] for c in C], '{:.4f}')} | {ms([res[c]['em_base'] for c in C], '{:.4f}')} | "
         f"{ms([tok(res[c]['base']) / res[c]['n'] for c in C], '{:,.0f}')} | {ms([res[c]['base']['calls'] / res[c]['n'] for c in C], '{:.2f}')} | "
         f"{ms([res[c]['base']['ce_pairs'] / res[c]['n'] for c in C], '{:.1f}')} | {ms([tim(res[c]['base']) / res[c]['n'] for c in C], '{:.2f}')} |")
for name in ARMS:
    L.append(f"| {name} | {ms(arm_vals(name, lambda r, a: a['f1']), '{:.4f}')} | {ms(arm_vals(name, lambda r, a: a['em']), '{:.4f}')} | "
             f"{ms(arm_vals(name, lambda r, a: (tok(r['base']) + tok(a['rep'])) / r['n']), '{:,.0f}')} | "
             f"{ms(arm_vals(name, lambda r, a: (r['base']['calls'] + a['rep']['calls']) / r['n']), '{:.2f}')} | "
             f"{ms(arm_vals(name, lambda r, a: (r['base']['ce_pairs'] + a['rep']['ce_pairs']) / r['n']), '{:.1f}')} | "
             f"{ms(arm_vals(name, lambda r, a: (tim(r['base']) + tim(a['rep'])) / r['n']), '{:.2f}')} |")
L += ["", "## Added by repair, and what it bought", "",
      "| Policy | Added tokens / question (%) | Added calls / question (%) | Added time / question (%) | Tokens / abstention | Calls / abstention | Passages read | New answers | New exact | Tokens / new exact | Calls / new exact | Time / new exact (s) |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
P = {}
for name in ARMS:
    T = lambda f: sum(f(res[c], res[c]["arms"][name]) for c in C)
    n = T(lambda r, a: r["n"]); trig = T(lambda r, a: r["triggers"]); btok = T(lambda r, a: tok(r["base"]))
    rt, rc, rtm = T(lambda r, a: tok(a["rep"])), T(lambda r, a: a["rep"]["calls"]), T(lambda r, a: tim(a["rep"]))
    bc, btm = T(lambda r, a: r["base"]["calls"]), T(lambda r, a: tim(r["base"]))
    na, ne = T(lambda r, a: a["new_answers"]), T(lambda r, a: a["new_exact"])
    P[name] = dict(questions=n, triggers=trig, repair_tokens=rt, repair_calls=rc, repair_time_s=rtm, new_answers=na, new_exact=ne,
                   baseline_tokens=btok, baseline_calls=bc, baseline_time_s=btm)
    L.append(f"| {name} | +{rt / n:,.0f} ({100 * rt / btok:.1f}%) | +{rc / n:.2f} ({100 * rc / bc:.1f}%) | +{rtm / n:.2f} s ({100 * rtm / btm:.1f}%) | "
             f"{rt / trig:,.0f} | {rc / trig:.2f} | {fmean(arm_vals(name, lambda r, a: a['mean_passages'])):.0f} | {na} ({100 * na / trig:.1f}%) | "
             f"{ne} ({100 * ne / trig:.1f}%) | {rt / ne:,.0f} | {rc / ne:.2f} | {rtm / ne:.1f} |")
L += ["", "Pooled over 4,500 questions (1,462 abstentions). Time = summed LLM request latency + cross-encoder scoring seconds; "
      "not wall clock; model loading excluded. Output tokens include hidden reasoning. One fresh execution per cohort."]
(OUT / "outputs").mkdir(parents=True, exist_ok=True)
(OUT / "outputs/four_policy_resources.md").write_text("\n".join(L) + "\n")
(OUT / "outputs/four_policy_resources.json").write_text(json.dumps({"per_cohort": res, "pooled": P}, indent=1))
print("\n".join(L))
