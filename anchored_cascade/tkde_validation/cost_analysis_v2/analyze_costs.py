#!/usr/bin/env python3
"""Cost analysis v2 (2026-12-03): the cost analysis v1 pipeline extended with the WP-v1 whole-pool policies P1 and P2
(whole_pool_v1/PROTOCOL_P.md section 8, sha 6f4c9152). Eleven policies on the same 4,500 questions (cohorts 101/102/103,
3 executions each), one reader contract (GroundedReader, P1 admission, one retry on NOT_FOUND).

  TOP4, TOP6, TOP8, C (conditional LER)  <- CR-v1 rows   (common_reader_v1/c10x_ey/rows.jsonl, October 2026)
  U1, U2 (always-on LER selection)       <- CAO-v1 rows  (conditional_vs_always_on_v1/runs/U/c10x_ey/rows.jsonl, November 2026)
  P1, P2 (whole pool, every question)    <- WP-v1 rows   (whole_pool_v1/runs/P/c10x_ey/rows.jsonl, 2026-11-30 to 2026-12-02)

Everything else is the v1 pipeline unchanged: variant-B scoring, abstention = 0; mean of 3 executions per question; mean
of the 9 cohort x dataset strata; paired stratified bootstrap, 20,000 replicates, seed 20261002 (the CR-v1 draw stream;
the draws depend only on the stratum sizes, so the v1 levels and intervals must be reproduced exactly: checked).
Primary contrast: C - P2 F1. Descriptive analysis of saved data; no model is run. Read-only on every input; writes
reports/.../cost_analysis_v2/.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v2/analyze_costs.py
"""
from __future__ import annotations
import csv, json, os, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "common_reader_v1"), str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import ROOT, V, gold, jl, sha, write_csv, write_json, nf   # noqa: E402
from analyze_common_reader import stratified_draws, quant                  # noqa: E402

OUT = V / "cost_analysis_v2"; V1 = V / "cost_analysis_v1"; CR = V / "common_reader_v1"; RUNS = V / "conditional_vs_always_on_v1/runs/U"
WPD = V / "whole_pool_v1"; WP = WPD / "runs/P"; WP_PROTOCOL_SHA = "6f4c9152a86c93d60b88ccac648528e5b14b133b09be1f7b8d6007a32af79757"
ALIAS = V / "alias_sensitivity_v1/mapping/alias_refs.json"
CR_ALIAS_LEVELS = V / "common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_levels.csv"
CR_RES = CR / "analysis/resources.csv"; CAO_RES = V / "conditional_vs_always_on_v1/analysis/RESOURCE_COMPARISON.csv"
REP, SEED = int(os.environ.get("COST_REPLICATES", "20000")), 20261002
COHORTS, EXECS, DATASETS = ("101", "102", "103"), (1, 2, 3), ("hotpotqa", "2wiki", "musique")
POL_V1 = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "C")   # TOPk_1 = first request only (the U1 rule)
POL = POL_V1[:-1] + ("P1", "P2", "C")                                                # P1 = first request of P2 (the U1 rule)
PAIRS_V1 = [("C", p) for p in POL_V1 if p != "C"] + [("U1", "TOP4_1"), ("U1", "TOP6_1"), ("U1", "TOP8_1"), ("U2", "TOP4"), ("U2", "TOP6"), ("U2", "TOP8")]
PAIRS = PAIRS_V1 + [("C", "P2"), ("C", "P1"), ("P2", "U2"), ("P2", "TOP8"), ("P1", "U1"), ("P1", "TOP8_1"), ("P2", "P1")]   # C - P2 = primary
PEN = (0.5, 1.0, 2.0)
ACC = ("f1", "em", "coverage", "exact", "nonexact", "wrong_zero_f1", "abstain") + tuple(f"utility_c{c:g}" for c in PEN)
RES = ("total_tokens", "input_tokens", "output_tokens", "reader_calls", "retries", "reads", "ce_pairs", "passages_final", "policy_s")
CONTRAST_METRICS = ("f1", "em", "coverage", "wrong_zero_f1", "utility_c0.5", "utility_c1", "utility_c2",
                    "total_tokens", "input_tokens", "output_tokens", "reader_calls", "policy_s")
strata = [(c, ds) for c in COHORTS for ds in DATASETS]
r_k = lambda r: (r["dataset"], r["example_id"])


def main() -> int:
    t0 = time.time(); checks = []
    def check(name, ok, detail=None): checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})

    # ------------------------------------------------------------ load
    CRr, Ur, REQ, Pr, PQ = {}, {}, {}, {}, {}
    for c in COHORTS:
        for e in EXECS:
            CRr[(c, e)] = {r_k(r): r for r in jl(CR / f"c{c}_e{e}/rows.jsonl")}
            REQ[(c, e)] = {q["request_id"]: q for q in jl(CR / f"c{c}_e{e}/requests.jsonl") if q.get("role") != "warmup"}
            Ur[(c, e)] = {r_k(r): r for r in jl(RUNS / f"c{c}_e{e}/rows.jsonl")}
            Pr[(c, e)] = {r_k(r): r for r in jl(WP / f"c{c}_e{e}/rows.jsonl")}
            PQ[(c, e)] = {q["request_id"]: q for q in jl(WP / f"c{c}_e{e}/requests.jsonl") if q.get("role") != "warmup"}
    check("9 x 1,500 CR-v1 rows and 9 x 1,500 U rows", all(len(x) == 1500 for x in list(CRr.values()) + list(Ur.values())))
    check("same question set per cohort and execution", all(set(CRr[k]) == set(Ur[k]) for k in CRr))
    check("9 x 1,500 WP-v1 rows, same question set as CR-v1 per cohort and execution",
          all(len(Pr[k]) == 1500 and set(Pr[k]) == set(CRr[k]) for k in CRr))
    st_ok = {f"c{c}_e{e}": dict(l.split("=", 1) for l in (WP / f"c{c}_e{e}/status.txt").read_text().split()) for c in COHORTS for e in EXECS}
    check("WP-v1: 9 status files COMPLETE, 1,500 rows, no gold use", all(v["STATUS"] == "COMPLETE" and v["ROWS"] == "1500" and v["GOLD_USED"] == "NONE" for v in st_ok.values()))
    man = [json.loads((WP / f"c{c}_e{e}/run_manifest.json").read_text()) for c in COHORTS for e in EXECS]
    check("WP-v1: frozen protocol sha 6f4c9152 (file and all 9 manifests); one model digest, Ollama version and code hash set in all 9 manifests",
          sha(WPD / "PROTOCOL_P.md") == WP_PROTOCOL_SHA and all(m["inputs"]["protocol"] == WP_PROTOCOL_SHA for m in man)
          and len({(m["model_digest"], m["ollama_version"], json.dumps(m["code"], sort_keys=True)) for m in man}) == 1,
          {"model_digest": man[0]["model_digest"], "ollama": man[0]["ollama_version"], "fingerprints_per_execution": len({m["fingerprint"] for m in man})})
    used = {(c, e): {i for r in Pr[(c, e)].values() for i in r["steps"]["P"]["cost"]["request_ids"]} for c in COHORTS for e in EXECS}
    check("WP-v1: every saved request belongs to a row (0 discarded requests)", all(set(PQ[k]) == used[k] for k in used),
          {f"c{c}_e{e}": len(set(PQ[(c, e)]) - used[(c, e)]) for c, e in used})
    QK = {c: sorted(CRr[(c, 1)]) for c in COHORTS}
    check("same question set in all 3 executions", all(set(CRr[(c, e)]) == set(QK[c]) == set(Ur[(c, e)]) for c in COHORTS for e in EXECS))

    # ------------------------------------------------------------ scoring (variant B, as analyze_cao_u.py)
    extra = {str(k): [str(a) for a in v] for k, v in json.loads(ALIAS.read_text()).items()}
    G = {}
    for c in COHORTS:
        g = gold({ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DATASETS})
        for (ds, q), refs in g.refs.items():
            if ds == "2wiki" and q in extra: refs.extend(a for a in extra[q] if a not in refs)
        G[c] = g

    S, R, DEC = {}, {}, {}   # scores, resources, decode time (s, output tokens) per (policy, c, e, k)
    from collections import Counter
    recon, reconP = Counter(), Counter()
    for (c, e), rows in CRr.items():
        for k, cr in rows.items():
            u = Ur[(c, e)][k]; st = cr["steps"]; rp = st["LER_REPAIR"]; us = u["steps"]["U"]
            ans = {p: st[p]["answer"] for p in ("TOP4", "TOP6", "TOP8")}
            ans.update({f"{p}_1": (st[p]["answer"] if st[p]["cost"]["generation_calls"] == 1 else "NOT_FOUND") for p in ("TOP4", "TOP6", "TOP8")})
            w = Pr[(c, e)][k]
            ans.update({"C": cr["LER"]["answer"], "U1": u["U1"]["answer"], "U2": u["U2"]["answer"], "P1": w["P1"]["answer"], "P2": w["P2"]["answer"]})
            for p, a in ans.items():
                em, f1 = G[c].score(k, a, "project"); adm = 0.0 if nf(a) else 1.0
                S[(p, c, e, k)] = {"f1": f1, "em": em, "coverage": adm, "exact": em, "nonexact": adm - em,
                                   "wrong_zero_f1": float(adm and f1 == 0), "abstain": 1.0 - adm,
                                   **{f"utility_c{pc:g}": (1 + pc) * em - pc * adm for pc in PEN}}
            for p in ("TOP4", "TOP6", "TOP8"):
                s = st[p]; n = s["cost"]["generation_calls"]
                R[(p, c, e, k)] = {"input_tokens": s["cost"]["prompt_tokens"], "output_tokens": s["cost"]["completion_tokens"],
                                   "reader_calls": n, "retries": n - 1, "reads": 1, "ce_pairs": 0, "passages_final": s["displayed_passages"],
                                   "policy_s": cr["unit_wall_s"][p]}
                DEC[(p, c, e, k)] = (s["eval_s"], s["cost"]["completion_tokens"])
                ids = s["cost"]["request_ids"]; f = REQ[(c, e)][ids[0]]
                if n == 1: recon["first request = step tokens when no retry"] += (f["prompt_eval_count"], f["eval_count"]) != (s["cost"]["prompt_tokens"], s["cost"]["completion_tokens"])
                else: recon["two requests when retried"] += len(ids) != 2 or REQ[(c, e)][ids[1]].get("req_kind") != "retry"
                R[(f"{p}_1", c, e, k)] = {"input_tokens": f["prompt_eval_count"], "output_tokens": f["eval_count"], "reader_calls": 1,
                                          "retries": 0, "reads": 1, "ce_pairs": 0, "passages_final": s["displayed_passages"],
                                          "policy_s": cr["unit_wall_s"][p] - (REQ[(c, e)][ids[1]]["wall_s"] if n == 2 else 0.0)}
                DEC[(f"{p}_1", c, e, k)] = (f["eval_duration_ns"] / 1e9, f["eval_count"])
            s4 = st["TOP4"]; n4 = s4["cost"]["generation_calls"]
            ci, co, n, rd = s4["cost"]["prompt_tokens"], s4["cost"]["completion_tokens"], n4, 1
            ev, ot, pf = s4["eval_s"], s4["cost"]["completion_tokens"], s4["displayed_passages"]
            if rp["triggered"]:
                nr = rp["cost"]["generation_calls"]; ci += rp["cost"]["prompt_tokens"]; co += rp["cost"]["completion_tokens"]
                n += nr; rd = 2; ev += rp["eval_s"]; ot += rp["cost"]["completion_tokens"]; pf = rp["displayed_passages"]
            R[("C", c, e, k)] = {"input_tokens": ci, "output_tokens": co, "reader_calls": n, "retries": n - rd, "reads": rd,
                                 "ce_pairs": rp["ce_pairs"] if rp["triggered"] else 0, "passages_final": pf, "policy_s": cr["unit_wall_s"]["LER"]}
            DEC[("C", c, e, k)] = (ev, ot)
            for p in ("U1", "U2"):
                x = u[p]; nn = x["generation_calls"]
                R[(p, c, e, k)] = {"input_tokens": x["prompt_tokens"], "output_tokens": x["completion_tokens"], "reader_calls": nn,
                                   "retries": nn - 1, "reads": 1, "ce_pairs": us["ce_pairs"], "passages_final": us["displayed_passages"],
                                   "policy_s": x["policy_time_s"]}
            DEC[("U2", c, e, k)] = (us["eval_s"], u["U2"]["completion_tokens"])
            ws = w["steps"]["P"]; wc = ws["cost"]; ids = wc["request_ids"]; n = wc["generation_calls"]; f = PQ[(c, e)][ids[0]]
            p2 = w["P2"]; p1 = w["P1"]
            reconP["P2 tokens and calls = step cost"] += (p2["prompt_tokens"], p2["completion_tokens"], p2["generation_calls"]) != (wc["prompt_tokens"], wc["completion_tokens"], n)
            reconP["P2 time = unit wall time"] += abs(p2["policy_time_s"] - w["unit_wall_s"]["P"]) > 1e-9
            reconP["P1 tokens = first request"] += (p1["prompt_tokens"], p1["completion_tokens"], p1["generation_calls"]) != (f["prompt_eval_count"], f["eval_count"], 1)
            reconP["P1 answer = P2 answer if no retry, else NOT_FOUND"] += p1["answer"] != (p2["answer"] if n == 1 else "NOT_FOUND")
            reconP["P1 time = P2 time if no retry, else first-request wall (protocol section 2)"] += abs(p1["policy_time_s"] - (p2["policy_time_s"] if n == 1 else f["wall_s"])) > 1e-9
            reconP["two requests (first, retry) when retried"] += n not in (1, 2) or (n == 2 and (len(ids) != 2 or PQ[(c, e)][ids[1]].get("req_kind") != "retry"))
            reconP["P reads every pool passage"] += ws["displayed_passages"] != w["shared"]["pool_size"]
            R[("P2", c, e, k)] = {"input_tokens": wc["prompt_tokens"], "output_tokens": wc["completion_tokens"], "reader_calls": n, "retries": n - 1,
                                  "reads": 1, "ce_pairs": 0, "passages_final": ws["displayed_passages"], "policy_s": p2["policy_time_s"]}
            R[("P1", c, e, k)] = {"input_tokens": f["prompt_eval_count"], "output_tokens": f["eval_count"], "reader_calls": 1, "retries": 0,
                                  "reads": 1, "ce_pairs": 0, "passages_final": ws["displayed_passages"], "policy_s": p1["policy_time_s"]}
            DEC[("P2", c, e, k)] = (ws["eval_s"], wc["completion_tokens"]); DEC[("P1", c, e, k)] = (f["eval_duration_ns"] / 1e9, f["eval_count"])
    for v in R.values(): v["total_tokens"] = v["input_tokens"] + v["output_tokens"]
    check("TOPk first-request records reconcile (0 mismatches)", sum(recon.values()) == 0, dict(recon))
    check("TOPk_1 time positive", all(R[(p, c, e, k)]["policy_s"] > 0 for p in ("TOP4_1", "TOP6_1", "TOP8_1") for (c, e) in CRr for k in CRr[(c, e)]))
    check("WP-v1 P1/P2 records reconcile (0 mismatches)", sum(reconP.values()) == 0, dict(reconP))
    check("P1 time positive", all(R[("P1", c, e, k)]["policy_s"] > 0 for (c, e) in CRr for k in CRr[(c, e)]))

    qm = lambda D, p, c, k, m: float(np.mean([D[(p, c, e, k)][m] for e in EXECS]))
    def agg(D, p, m, sel=None, ex=None):
        """mean of stratum means; ex = one execution only (per-execution variation)."""
        f = (lambda c, k: D[(p, c, ex, k)][m]) if ex else (lambda c, k: qm(D, p, c, k, m))
        return float(np.mean([np.mean([f(c, k) for k in QK[c] if k[0] == ds]) for c, ds in (sel or strata)]))

    # ------------------------------------------------------------ reproduction of the published values
    ref = {(r["policy"], r["metric"]): float(r["aggregate_execution_mean"]) for r in csv.DictReader(CR_ALIAS_LEVELS.open())}
    cao = {r["policy"]: r for r in csv.DictReader(CAO_RES.open()) if r.get("policy") in ("C", "U1", "U2")}
    crr = {r["policy"]: r for r in csv.DictReader(CR_RES.open()) if r["scope"] == "all"}
    rep = {}
    for p, rp_ in (("TOP4", "TOP4"), ("TOP6", "TOP6"), ("TOP8", "TOP8"), ("C", "LER")):
        for m in ("f1", "em"): rep[f"{p}_{m}"] = (agg(S, p, m), ref[(rp_, m)])
        rep[f"{p}_total_tokens"] = (agg(R, p, "total_tokens"), float(crr[rp_]["total_tokens_per_question"]))
        rep[f"{p}_policy_s"] = (agg(R, p, "policy_s"), float(crr[rp_]["measured_s_per_question"]))
    for p in ("U1", "U2", "C"):
        rep[f"{p}_f1_cao"] = (agg(S, p, "f1"), float(cao[p]["f1"]))
        rep[f"{p}_total_tokens_cao"] = (agg(R, p, "total_tokens"), float(cao[p]["total_tokens_per_question"]))
        rep[f"{p}_policy_s_cao"] = (agg(R, p, "policy_s"), float(cao[p]["policy_s_per_question"]))
    check("reproduces published F1/EM (alias CR-v1 levels, CAO-v1) and tokens/time (CR-v1 resources, CAO-v1)",
          all(abs(a - b) < 1e-6 for a, b in rep.values()), {k: [round(a, 6), round(b, 6)] for k, (a, b) in rep.items()})

    # ------------------------------------------------------------ levels
    levels, dlev = [], []
    nq = sum(len(v) for v in QK.values())
    for p in POL:
        L = {"policy": p}
        for m in ACC: L[m] = agg(S, p, m)
        for m in RES: L[m] = agg(R, p, m)
        L["exact_per_execution"] = L["exact"] * nq; L["wrong_zero_f1_per_execution"] = L["wrong_zero_f1"] * nq
        L["abstain_per_execution"] = L["abstain"] * nq
        L["answer_precision_em"] = L["em"] / L["coverage"]
        L["two_read_share"] = agg(R, p, "reads") - 1.0
        L["tokens_per_exact"] = L["total_tokens"] / L["em"]; L["s_per_exact"] = L["policy_s"] / L["em"]
        L["calls_per_exact"] = L["reader_calls"] / L["em"]
        L["f1_sd_exec"] = float(np.std([agg(S, p, "f1", ex=e) for e in EXECS], ddof=1))
        L["f1_by_exec"] = [round(agg(S, p, "f1", ex=e), 4) for e in EXECS]
        tt = np.array([R[(p, c, e, k)]["total_tokens"] for c in COHORTS for e in EXECS for k in QK[c]], float)
        ps = np.array([R[(p, c, e, k)]["policy_s"] for c in COHORTS for e in EXECS for k in QK[c]], float)
        for q in (50, 90, 99): L[f"tokens_p{q}"] = float(np.percentile(tt, q)); L[f"s_p{q}"] = float(np.percentile(ps, q))
        L["s_max"] = float(ps.max())
        if p != "U1":
            d = [DEC[(p, c, e, k)] for c in COHORTS for e in EXECS for k in QK[c]]
            L["decode_ms_per_output_token"] = 1000 * sum(a for a, _ in d) / sum(b for _, b in d)
        L["questions_per_hour"] = 3600 / L["policy_s"]
        levels.append(L)
        for ds in DATASETS:
            sel = [(c, ds) for c in COHORTS]
            dlev.append({"policy": p, "dataset": ds, **{m: agg(S, p, m, sel) for m in ("f1", "em", "coverage", "wrong_zero_f1")},
                         **{m: agg(R, p, m, sel) for m in ("total_tokens", "reader_calls", "policy_s", "passages_final")}})
    LV = {L["policy"]: L for L in levels}
    eff = []
    for p in POL:
        if p == "TOP4": continue
        dE = (LV[p]["em"] - LV["TOP4"]["em"]) * nq; dF = (LV[p]["f1"] - LV["TOP4"]["f1"]) * 100
        dT = LV[p]["total_tokens"] - LV["TOP4"]["total_tokens"]; dS = LV[p]["policy_s"] - LV["TOP4"]["policy_s"]
        eff.append({"policy": p, "extra_exact_per_execution_vs_TOP4": dE, "extra_f1_points_vs_TOP4": dF,
                    "extra_tokens_per_question_vs_TOP4": dT, "extra_s_per_question_vs_TOP4": dS,
                    "extra_tokens_per_extra_exact": dT * nq / dE if dE else None,
                    "extra_s_per_extra_exact": dS * nq / dE if dE else None,
                    "extra_tokens_per_f1_point": dT / dF if dF else None})

    # ------------------------------------------------------------ paired contrasts versus C (one shared bootstrap)
    labels = [(f"{a} - {b}", m) for a, b in PAIRS for m in CONTRAST_METRICS]
    def vals(c, k):
        return [qm(S if m in ACC else R, a, c, k, m) - qm(S if m in ACC else R, b, c, k, m) for a, b in PAIRS for m in CONTRAST_METRICS]
    groups = [np.asarray([vals(c, k) for k in QK[c] if k[0] == ds], float) for c, ds in strata]
    draws = stratified_draws(groups, REP, SEED)
    pops = [("aggregate", list(range(9)))] + [(f"dataset_{ds}", [i for i, s in enumerate(strata) if s[1] == ds]) for ds in DATASETS]
    con = []
    for pop, idx in pops:
        means = draws[:, idx, :].mean(axis=1)
        for j, (cn, m) in enumerate(labels):
            s = np.sort(means[:, j]); lo, hi = quant(s, 0.05)
            con.append({"population": pop, "contrast": cn, "metric": m, "delta": float(np.mean([groups[i][:, j].mean() for i in idx])),
                        "ci95_lo": lo, "ci95_hi": hi, "sign": "positive" if lo > 0 else "negative" if hi < 0 else "includes 0"})
    del draws

    # ------------------------------------------------------------ whole-pool read: not run; size estimate only
    psz = {ds: float(np.mean([CRr[(c, 1)][k]["shared"]["pool_size"] for c in COHORTS for k in QK[c] if k[0] == ds])) for ds in DATASETS}
    xs, ys = [], []
    for p in ("TOP4", "TOP6", "TOP8"):
        for c in COHORTS:
            for k in QK[c]:
                r = R[(p, c, 1, k)]; xs.append(r["passages_final"]); ys.append(r["input_tokens"] / r["reader_calls"])
    b1, b0 = np.polyfit(np.array(xs, float), np.array(ys, float), 1)
    est = {"input_tokens_per_call_fit": {"intercept": float(b0), "per_passage": float(b1)}, "pool_size_by_dataset_shared": psz,
           "note": "v1 estimate (unchanged): linear fit of input tokens per reader call on displayed passages (TOP4/6/8, execution 1). v2 adds the measured WP-v1 values; the WP-v1 prompts use the same 1,800-character cut as all policies"}

    # ------------------------------------------------------------ the 9 v1 policies must reproduce cost_analysis_v1 exactly
    close = lambda a, b: abs(a - b) <= 1e-12 * max(1.0, abs(b))
    v1L = {r["policy"]: r for r in csv.DictReader((V1 / "LEVELS.csv").open())}; badL = []
    for L in levels:
        if L["policy"] not in POL_V1: continue
        for m, v in L.items():
            if m == "policy": continue
            a = v1L[L["policy"]].get(m, "")
            if not (json.dumps(v) == a if isinstance(v, list) else close(float(v), float(a))): badL.append((L["policy"], m))
    check("v1 LEVELS.csv reproduced exactly for the 9 v1 policies", not badL and set(v1L) == set(POL_V1), badL[:10])
    v1C = {(r["population"], r["contrast"], r["metric"]): r for r in csv.DictReader((V1 / "CONTRASTS_VS_C.csv").open())}
    v2C = {(r["population"], r["contrast"], r["metric"]): r for r in con}
    badC = [k for k, r in v1C.items() if not (k in v2C and all(close(v2C[k][m], float(r[m])) for m in ("delta", "ci95_lo", "ci95_hi")) and v2C[k]["sign"] == r["sign"])]
    check("v1 CONTRASTS_VS_C.csv reproduced exactly (same draw stream)", not badC and len(v1C) == len(PAIRS_V1) * len(CONTRAST_METRICS) * len(pops), badC[:10])
    est["actual_whole_pool_WP_v1"] = {ds: {"passages_read": agg(R, "P2", "passages_final", [(c, ds) for c in COHORTS]),
                                           "first_request_input_tokens": agg(R, "P1", "input_tokens", [(c, ds) for c in COHORTS]),
                                           "v1_fit_at_pool_size": float(b0 + b1 * psz[ds])} for ds in DATASETS}
    write_csv(OUT / "LEVELS.csv", [{k: (json.dumps(v) if isinstance(v, list) else v) for k, v in L.items()} for L in levels])
    write_csv(OUT / "DATASET_LEVELS.csv", dlev); write_csv(OUT / "EFFICIENCY_VS_TOP4.csv", eff); write_csv(OUT / "CONTRASTS_VS_C.csv", con)
    write_json(OUT / "WHOLE_POOL_ESTIMATE.json", est)
    write_json(OUT / "validation.json", {"checks": checks, "all_pass": all(x["pass"] for x in checks), "replicates": REP, "seed": SEED,
                                         "script_sha256": sha(Path(__file__)), "runtime_s": time.time() - t0})
    print(json.dumps({"all_pass": all(x["pass"] for x in checks), "failed": [x["check"] for x in checks if not x["pass"]],
                      "runtime_s": round(time.time() - t0, 1)}, indent=1))
    return 0 if all(x["pass"] for x in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
