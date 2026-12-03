#!/usr/bin/env python3
"""Standalone validation of cost analysis v2 (2026-12-03): v1 + the WP-v1 whole-pool policies P1 and P2.
Needs Python 3.8+ and numpy only; no project code, no model.

It reads the export (export/per_question.csv, export/references.jsonl, export/run_facts.json, export/wp_resources/,
export/wp_ui_log_offsets.txt), then:
  1. rescores every answer with a verbatim copy of the project scorer (cessa_phase1/evaluation/metrics_answer.py:
     normalize_answer, exact_match, token_f1; max over the variant-B references; NOT_FOUND = 0) and compares the F1/EM
     with the exported values;
  2. recomputes LEVELS.csv, DATASET_LEVELS.csv, EFFICIENCY_VS_TOP4.csv, COMPUTE_LEVELS.csv, COMPUTE_MEMORY.json,
     ALL_IN_ONE.csv and WP_RESOURCES.csv from the export alone, and the time sensitivity check (page-log offsets);
  3. recomputes every paired contrast in CONTRASTS_VS_C.csv and E2E_CONTRASTS.csv with the same stratified bootstrap draw stream
     (random.Random(20261002), one randrange per draw, strata in the order cohort 101..103 x hotpotqa, 2wiki, musique);
  4. compares each recomputed value with the delivered output files (tolerance 1e-9) and writes recompute_report.json.

    python3 recompute_from_export.py --root <folder that holds export/ and the output files (or outputs/)> [--reps 20000]
With --reps other than 20000, only the contrast deltas are compared (the intervals depend on the replicate count).
"""
from __future__ import annotations
import argparse, csv, datetime as dt, json, random, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

COHORTS, EXECS, DATASETS = ("101", "102", "103"), (1, 2, 3), ("hotpotqa", "2wiki", "musique")
POL = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "P1", "P2", "C")
POL_V1 = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "C")
PAIRS = [("C", p) for p in POL_V1 if p != "C"] + [("U1", "TOP4_1"), ("U1", "TOP6_1"), ("U1", "TOP8_1"), ("U2", "TOP4"), ("U2", "TOP6"), ("U2", "TOP8")] \
    + [("C", "P2"), ("C", "P1"), ("P2", "U2"), ("P2", "TOP8"), ("P1", "U1"), ("P1", "TOP8_1"), ("P2", "P1")]
EM_E2E = ("e2e_s", "gpu_s", "other_s", "policy_s")
PEN = (0.5, 1.0, 2.0)
ACC = ("f1", "em", "coverage", "exact", "nonexact", "wrong_zero_f1", "abstain") + tuple(f"utility_c{c:g}" for c in PEN)
RES = ("total_tokens", "input_tokens", "output_tokens", "reader_calls", "retries", "reads", "ce_pairs", "passages_final", "policy_s")
CONTRAST_METRICS = ("f1", "em", "coverage", "wrong_zero_f1", "utility_c0.5", "utility_c1", "utility_c2",
                    "total_tokens", "input_tokens", "output_tokens", "reader_calls", "policy_s")
SEED, TOL = 20261002, 1e-9
strata = [(c, ds) for c in COHORTS for ds in DATASETS]


# ---- verbatim copy of cessa_phase1/evaluation/metrics_answer.py (normalize_answer, exact_match, token_f1) ----
def normalize_answer(text: str) -> str:
    text = str(text).lower().strip()
    text = re.sub(r'\b(a|an|the)\b', ' ', text)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def exact_match(prediction: str, gold: str) -> float:
    return 1.0 if normalize_answer(prediction) == normalize_answer(gold) else 0.0


def token_f1(prediction: str, gold: str) -> float:
    pred_tokens = normalize_answer(prediction).split()
    gold_tokens = normalize_answer(gold).split()
    if not pred_tokens and not gold_tokens:
        return 1.0
    if not pred_tokens or not gold_tokens:
        return 0.0
    common = Counter(pred_tokens) & Counter(gold_tokens)
    num_same = sum(common.values())
    if num_same == 0:
        return 0.0
    precision = num_same / len(pred_tokens)
    recall = num_same / len(gold_tokens)
    return 2 * precision * recall / (precision + recall)
# ---- end of verbatim copy ----


def nf(x) -> bool: return str(x or "").strip().upper() == "NOT_FOUND"


def score(pred, refs):
    if pred is None or nf(pred): return 0.0, 0.0
    return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)


def quant(s, alpha):   # verbatim (common_reader_v1/analyze_common_reader.py)
    n = len(s); return [float(s[max(0, int(alpha / 2 * (n - 1)))]), float(s[min(n - 1, int((1 - alpha / 2) * (n - 1)))])]


def stratified_draws(groups, reps, seed):   # verbatim logic (common_reader_v1/analyze_common_reader.py)
    rng = random.Random(seed); out = np.empty((reps, len(groups), groups[0].shape[1]))
    for b in range(reps):
        for i, g in enumerate(groups):
            n = len(g); out[b, i] = g[[rng.randrange(n) for _ in range(n)]].mean(axis=0)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--reps", type=int, default=20000)
    ap.add_argument("--out", default=None); a = ap.parse_args()
    root = Path(a.root); ex = root / "export"; outd = root / "outputs" if (root / "outputs").is_dir() else root
    t0 = time.time(); checks = []
    def check(name, ok, detail=None): checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})}); return ok

    # ---------------------------------------------------------------- load the export
    refs = {(r["cohort"], r["dataset"], r["example_id"]): r["refs"] for r in map(json.loads, (ex / "references.jsonl").open(encoding="utf-8"))}
    D = {}; num = lambda v: float(v) if v != "" else None
    for r in csv.DictReader((ex / "per_question.csv").open(encoding="utf-8")):
        key = (r["policy"], r["cohort"], int(r["execution"]), (r["dataset"], r["example_id"]))
        D[key] = {k: (r[k] if k in ("policy", "cohort", "dataset", "example_id", "answer") else num(r[k])) for k in r}
    check("148,500 rows = 11 policies x 3 cohorts x 3 executions x 1,500 questions; 4,500 reference sets", len(D) == 148500 and len(refs) == 4500)
    QK = {c: sorted({k[3] for k in D if k[1] == c}) for c in COHORTS}
    check("1,500 questions per cohort, 500 per dataset, present for every policy and execution",
          all(len(QK[c]) == 1500 and all(sum(1 for k in QK[c] if k[0] == ds) == 500 for ds in DATASETS) for c in COHORTS)
          and all((p, c, e, k) in D for p in POL for c in COHORTS for e in EXECS for k in QK[c]))

    # ---------------------------------------------------------------- 1. independent rescoring
    mis = Counter()
    for (p, c, e, k), v in D.items():
        em, f1 = score(v["answer"], refs[(c, k[0], k[1])]); adm = 0.0 if nf(v["answer"]) else 1.0
        mis["em"] += abs(em - v["em"]) > TOL; mis["f1"] += abs(f1 - v["f1"]) > TOL; mis["answered"] += adm != v["answered"]
        mis["wrong_zero_f1"] += float(adm and f1 == 0) != v["wrong_zero_f1"]
    check("rescoring with the verbatim project scorer: 0 mismatches in EM, F1, answered, wrong_zero_f1", sum(mis.values()) == 0, dict(mis))
    for v in D.values():
        adm, em = v["answered"], v["em"]
        v.update({"coverage": adm, "exact": em, "nonexact": adm - em, "abstain": 1.0 - adm, **{f"utility_c{pc:g}": (1 + pc) * em - pc * adm for pc in PEN},
                  "total_tokens": v["input_tokens"] + v["output_tokens"], "e2e_s": v["prep_s"] + v["qrank_s"] + v["policy_s"],
                  "gpu_s": v["qrank_ce_s"] + v["selection_ce_s"] + v["reader_prompt_s"] + v["reader_gen_s"]})
        v["other_s"] = v["e2e_s"] - v["gpu_s"]
    check("internal consistency: retries = calls - reads; 1 <= reads <= 2; calls <= 2 x reads; GPU time <= end-to-end time",
          all(v["retries"] == v["reader_calls"] - v["reads"] and 1 <= v["reads"] <= 2 and v["reader_calls"] <= 2 * v["reads"] and v["gpu_s"] <= v["e2e_s"] + 1e-6 for v in D.values()))
    check("U1 = first request of U2: answer = U2 answer if U2 made 1 call, else NOT_FOUND; same selection; U1 tokens <= U2 tokens",
          all(D[("U1", c, e, k)]["answer"] == (D[("U2", c, e, k)]["answer"] if D[("U2", c, e, k)]["reader_calls"] == 1 else "NOT_FOUND")
              and D[("U1", c, e, k)]["selection_s"] == D[("U2", c, e, k)]["selection_s"] and D[("U1", c, e, k)]["total_tokens"] <= D[("U2", c, e, k)]["total_tokens"]
              for c in COHORTS for e in EXECS for k in QK[c]))
    check("Top-k_1 = first request of Top-k: same rule, tokens <= Top-k tokens",
          all(D[(f"{p}_1", c, e, k)]["answer"] == (D[(p, c, e, k)]["answer"] if D[(p, c, e, k)]["reader_calls"] == 1 else "NOT_FOUND")
              and D[(f"{p}_1", c, e, k)]["total_tokens"] <= D[(p, c, e, k)]["total_tokens"] for p in ("TOP4", "TOP6", "TOP8") for c in COHORTS for e in EXECS for k in QK[c]))
    check("P1 = first request of P2: answer = P2 answer if P2 made 1 call, else NOT_FOUND; P1 tokens <= P2 tokens; same passages; no CE in the policy",
          all(D[("P1", c, e, k)]["answer"] == (D[("P2", c, e, k)]["answer"] if D[("P2", c, e, k)]["reader_calls"] == 1 else "NOT_FOUND")
              and D[("P1", c, e, k)]["total_tokens"] <= D[("P2", c, e, k)]["total_tokens"] and D[("P1", c, e, k)]["passages_final"] == D[("P2", c, e, k)]["passages_final"]
              and D[("P2", c, e, k)]["ce_pairs"] == 0 and D[("P2", c, e, k)]["selection_s"] == 0 for c in COHORTS for e in EXECS for k in QK[c]))
    check("C = Top-4 answer when C made one read (no repair)", all(D[("C", c, e, k)]["answer"] == D[("TOP4", c, e, k)]["answer"]
                                                                  for c in COHORTS for e in EXECS for k in QK[c] if D[("C", c, e, k)]["reads"] == 1))

    # ---------------------------------------------------------------- 2. levels (same formulas as analyze_costs.py / analyze_compute.py)
    qm = lambda p, c, k, m: float(np.mean([D[(p, c, e, k)][m] for e in EXECS]))
    def agg(p, m, sel=None, ex_=None):
        f = (lambda c, k: D[(p, c, ex_, k)][m]) if ex_ else (lambda c, k: qm(p, c, k, m))
        return float(np.mean([np.mean([f(c, k) for k in QK[c] if k[0] == ds]) for c, ds in (sel or strata)]))
    allv = lambda p, m: [D[(p, c, e, k)][m] for c in COHORTS for e in EXECS for k in QK[c]]
    nq = 4500; LV, DL, CL = {}, [], {}
    for p in POL:
        L = {m: agg(p, m) for m in ACC + RES}
        L.update({"exact_per_execution": L["exact"] * nq, "wrong_zero_f1_per_execution": L["wrong_zero_f1"] * nq, "abstain_per_execution": L["abstain"] * nq,
                  "answer_precision_em": L["em"] / L["coverage"], "two_read_share": agg(p, "reads") - 1.0, "tokens_per_exact": L["total_tokens"] / L["em"],
                  "s_per_exact": L["policy_s"] / L["em"], "calls_per_exact": L["reader_calls"] / L["em"],
                  "f1_sd_exec": float(np.std([agg(p, "f1", ex_=e) for e in EXECS], ddof=1))})
        tt, ps = np.array(allv(p, "total_tokens")), np.array(allv(p, "policy_s"))
        for q in (50, 90, 99): L[f"tokens_p{q}"] = float(np.percentile(tt, q)); L[f"s_p{q}"] = float(np.percentile(ps, q))
        L["s_max"] = float(ps.max())
        if p != "U1": L["decode_ms_per_output_token"] = 1000 * sum(allv(p, "reader_gen_s")) / sum(allv(p, "output_tokens"))
        L["questions_per_hour"] = 3600 / L["policy_s"]; L["f1_by_exec"] = [round(agg(p, "f1", ex_=e), 4) for e in EXECS]
        LV[p] = L
        for ds in DATASETS:
            sel = [(c, ds) for c in COHORTS]
            DL.append({"policy": p, "dataset": ds, **{m: agg(p, m, sel) for m in ("f1", "em", "coverage", "wrong_zero_f1", "total_tokens", "reader_calls", "policy_s", "passages_final")}})
        A = {m: np.array(allv(p, m)) for m in ("prep_s", "qrank_s", "selection_s", "selection_ce_s", "reader_prompt_s", "reader_gen_s", "policy_s", "e2e_s", "gpu_s", "other_s")}
        C_ = {m: float(A[m].mean()) for m in A}; C_["gpu_share"] = float(A["gpu_s"].sum() / A["e2e_s"].sum())
        for q in (50, 90, 99): C_[f"e2e_p{q}"] = float(np.percentile(A["e2e_s"], q))
        C_["e2e_max"] = float(A["e2e_s"].max()); C_["questions_per_hour_e2e"] = 3600 / C_["e2e_s"]
        C_["gpu_s_per_exact"] = C_["gpu_s"] / L["em"]; C_["e2e_s_per_exact"] = C_["e2e_s"] / L["em"]; CL[p] = C_
    EF = {}
    for p in POL:
        if p == "TOP4": continue
        dE = (LV[p]["em"] - LV["TOP4"]["em"]) * nq; dF = (LV[p]["f1"] - LV["TOP4"]["f1"]) * 100
        dT = LV[p]["total_tokens"] - LV["TOP4"]["total_tokens"]; dS = LV[p]["policy_s"] - LV["TOP4"]["policy_s"]
        EF[p] = {"extra_exact_per_execution_vs_TOP4": dE, "extra_f1_points_vs_TOP4": dF, "extra_tokens_per_question_vs_TOP4": dT,
                 "extra_s_per_question_vs_TOP4": dS, "extra_tokens_per_extra_exact": dT * nq / dE, "extra_s_per_extra_exact": dS * nq / dE,
                 "extra_tokens_per_f1_point": dT / dF}

    def compare(name, mine: dict, delivered: dict):
        bad = []
        for k, v in mine.items():
            d = delivered.get(k)
            if isinstance(v, list): ok = json.loads(d) == v if isinstance(d, str) else d == v
            elif d in ("", None): ok = v is None
            else: ok = abs(float(d) - v) <= TOL * max(1.0, abs(v))
            if not ok: bad.append((k, v, d))
        return check(name, not bad, bad[:5] if bad else None)
    dl = {r["policy"]: r for r in csv.DictReader((outd / "LEVELS.csv").open())}
    for p in POL: compare(f"LEVELS.csv {p}: all {len(LV[p])} columns", LV[p], dl[p])
    dd = {(r["policy"], r["dataset"]): r for r in csv.DictReader((outd / "DATASET_LEVELS.csv").open())}
    check("DATASET_LEVELS.csv: 33 rows", len(dd) == 33)
    for r in DL: compare(f"DATASET_LEVELS.csv {r['policy']} {r['dataset']}", {k: v for k, v in r.items() if k not in ("policy", "dataset")}, dd[(r["policy"], r["dataset"])])
    de = {r["policy"]: r for r in csv.DictReader((outd / "EFFICIENCY_VS_TOP4.csv").open())}
    for p, v in EF.items(): compare(f"EFFICIENCY_VS_TOP4.csv {p}", v, de[p])
    dc = {r["policy"]: r for r in csv.DictReader((outd / "COMPUTE_LEVELS.csv").open())}
    for p in POL: compare(f"COMPUTE_LEVELS.csv {p}", CL[p], dc[p])

    # memory and the combined table
    mem = json.loads((outd / "COMPUTE_MEMORY.json").read_text()); facts = json.loads((ex / "run_facts.json").read_text())
    q = np.array([D[("TOP4", c, e, k)]["qrank_ce_extra_mb"] for c in COHORTS for e in EXECS for k in QK[c]])
    cx = [D[("C", c, e, k)]["selection_ce_extra_mb"] for c in COHORTS for e in EXECS for k in QK[c] if D[("C", c, e, k)]["reads"] == 2]
    ux = [D[("U2", c, e, k)]["selection_ce_extra_mb"] for c in COHORTS for e in EXECS for k in QK[c]]
    qp = float(np.mean([D[("TOP4", c, e, k)]["qrank_ce_pairs"] for c in COHORTS for e in EXECS for k in QK[c]]))
    ex_rows = [m for m in facts["cr_v1_memory_csv"] if m["label"].startswith("shared provisioning")]
    rng = lambda key: [min(float(m[key]) for m in ex_rows), max(float(m[key]) for m in ex_rows)]
    mine = {"qrank_ce_extra_mb_mean": float(q.mean()), "qrank_ce_extra_mb_max": float(q.max()), "C_mean": float(np.mean(cx)), "C_max": float(np.max(cx)), "C_calls": len(cx),
            "U_mean": float(np.mean(ux)), "U_max": float(np.max(ux)), "U_calls": len(ux), "qrank_ce_pairs_mean": qp,
            "ce_resident_mb": sorted({D[(p, c, e, k)]["ce_resident_mb"] for p in POL_V1 for c in COHORTS for e in EXECS for k in QK[c]}),
            "reader_vram_mb": facts["reader"]["size_vram_bytes"] / 2 ** 20}
    got = {"qrank_ce_extra_mb_mean": mem["qrank_ce_extra_mb_mean"], "qrank_ce_extra_mb_max": mem["qrank_ce_extra_mb_max"],
           "C_mean": mem["selection_ce_extra_mb"]["C"]["mean"], "C_max": mem["selection_ce_extra_mb"]["C"]["max"], "C_calls": mem["selection_ce_extra_mb"]["C"]["calls"],
           "U_mean": mem["selection_ce_extra_mb"]["U"]["mean"], "U_max": mem["selection_ce_extra_mb"]["U"]["max"], "U_calls": mem["selection_ce_extra_mb"]["U"]["calls"],
           "qrank_ce_pairs_mean": mem["qrank_ce_pairs_mean"], "ce_resident_mb": json.dumps(mem["ce_resident_mb"]), "reader_vram_mb": mem["reader_vram_mb"]}
    compare("COMPUTE_MEMORY.json: CE memory, CE pairs, reader size", mine, got)
    check("COMPUTE_MEMORY.json: GPU and RAM ranges = run_facts memory rows",
          all(abs(x - y) < TOL for key, mk in (("baseline_device_gpu_mb", "cr_device_gpu_mb_baseline"), ("peak_device_gpu_mb", "cr_device_gpu_mb_peak"),
                                                 ("peak_runner_rss_mb", "cr_runner_rss_mb_peak"), ("peak_ollama_rss_mb", "cr_ollama_rss_mb_peak"))
              for x, y in zip(rng(key), mem[mk])))
    NAME = {"TOP4": "Top-4", "TOP6": "Top-6", "TOP8": "Top-8", "TOP4_1": "Top-4, no retry", "TOP6_1": "Top-6, no retry",
            "TOP8_1": "Top-8, no retry", "U1": "U1", "U2": "U2", "P1": "P1 (whole pool, no retry)", "P2": "P2 (whole pool)", "C": "C (conditional LER)"}
    da = {r["policy"]: r for r in csv.DictReader((outd / "ALL_IN_ONE.csv").open())}
    for p in POL:
        L, C_ = LV[p], CL[p]
        compare(f"ALL_IN_ONE.csv {p}", {"passages_final_read": L["passages_final"], "f1": L["f1"], "em": L["em"], "answered": L["coverage"], "wrong_f1_zero": L["wrong_zero_f1"],
                                        "exact_per_run_of_4500": L["exact_per_execution"], "input_tokens": L["input_tokens"], "output_tokens": L["output_tokens"],
                                        "total_tokens": L["total_tokens"], "reader_calls": L["reader_calls"], "retries": L["retries"], "two_read_share": L["two_read_share"],
                                        "ce_pairs_total": qp + L["ce_pairs"], "tokens_per_exact": L["tokens_per_exact"], "utility_c1": L["utility_c1"], "utility_c2": L["utility_c2"],
                                        **{k: C_[k] for k in ("prep_s", "qrank_s", "selection_s", "selection_ce_s", "reader_prompt_s", "reader_gen_s", "other_s", "e2e_s",
                                                              "e2e_p50", "e2e_p90", "e2e_p99", "e2e_max", "gpu_s", "gpu_share", "gpu_s_per_exact", "e2e_s_per_exact", "questions_per_hour_e2e")}},
                da[NAME[p]])

    # ---------------------------------------------------------------- WP-v1: resources (section 7), CE memory, time sensitivity
    RS = {}
    for c in COHORTS:
        for e in EXECS:
            rr = list(csv.DictReader((ex / f"wp_resources/res_c{c}_e{e}.csv").open()))
            ts = [dt.datetime.fromisoformat(r["utc"].replace("Z", "+00:00")).timestamp() for r in rr]
            dts = np.array([min(b_ - a_, 10.0) for a_, b_ in zip(ts, ts[1:])] + [0.0])
            col = lambda key: np.array([float(r[key]) if r[key] not in ("", "NA", "nan", "None") else np.nan for r in rr])
            pw = col("gpu_power_w"); J = float(np.nansum(pw * dts))
            RS[f"c{c}_e{e}"] = {"samples": len(rr), "sampled_h": float(dts.sum() / 3600), "max_gap_s": float(max(b_ - a_ for a_, b_ in zip(ts, ts[1:]))),
                                "gpu_util_pct_mean": float(np.nanmean(col("gpu_util_pct"))), "gpu_power_w_mean": float(np.nanmean(pw)),
                                "energy_kwh": J / 3.6e6, "energy_kj_per_question": J / 1000 / 1500,
                                "gpu_mem_used_gb_peak": float(np.nanmax(col("gpu_mem_used_mib"))) / 1024, "runner_cpu_pct_mean": float(np.nanmean(col("runner_cpu_pct"))),
                                "runner_rss_gb_peak": float(np.nanmax(col("runner_rss_mib"))) / 1024, "ollama_cpu_pct_mean": float(np.nanmean(col("ollama_cpu_pct"))),
                                "ollama_rss_gb_peak": float(np.nanmax(col("ollama_rss_mib"))) / 1024, "system_cpu_pct_mean": float(np.nanmean(col("system_cpu_pct"))),
                                "p2_reader_gen_s_per_question": float(np.mean([D[("P2", c, e, k)]["reader_gen_s"] for k in QK[c]]))}
    dres = {r["execution"]: r for r in csv.DictReader((outd / "WP_RESOURCES.csv").open())}
    check("WP_RESOURCES.csv: 9 executions", len(dres) == 9 and set(dres) == set(RS))
    for x, v in RS.items(): compare(f"WP_RESOURCES.csv {x}", v, dres[x])
    keys = [k_ for k_ in next(iter(RS.values())) if k_ not in ("samples", "max_gap_s")]
    wq = np.array([D[("P2", c, e, k)]["qrank_ce_extra_mb"] for c in COHORTS for e in EXECS for k in QK[c]])
    compare("COMPUTE_MEMORY.json: WP-v1 CE memory and the mean and range of the 9 resource rows",
            {"wp_ce_resident_mb": sorted({D[(p, c, e, k)]["ce_resident_mb"] for p in ("P1", "P2") for c in COHORTS for e in EXECS for k in QK[c]}),
             "wp_qrank_ce_extra_mb_mean": float(wq.mean()), "wp_qrank_ce_extra_mb_max": float(wq.max()),
             **{f"mean_{k_}": float(np.mean([v[k_] for v in RS.values()])) for k_ in keys},
             **{f"min_{k_}": float(min(v[k_] for v in RS.values())) for k_ in keys}, **{f"max_{k_}": float(max(v[k_] for v in RS.values())) for k_ in keys}},
            {"wp_ce_resident_mb": json.dumps(mem["wp_ce_resident_mb"]), "wp_qrank_ce_extra_mb_mean": mem["wp_qrank_ce_extra_mb_mean"], "wp_qrank_ce_extra_mb_max": mem["wp_qrank_ce_extra_mb_max"],
             **{f"mean_{k_}": mem["wp_resources_mean_of_9"][k_] for k_ in keys},
             **{f"min_{k_}": mem["wp_resources_range_of_9"][k_][0] for k_ in keys}, **{f"max_{k_}": mem["wp_resources_range_of_9"][k_][1] for k_ in keys}})
    offs = {l.split("ui_server_log_offset=")[1] for l in (ex / "wp_ui_log_offsets.txt").read_text().split("\n") if "offset=" in l}
    check("time sensitivity: page-log offset the same at every WP-v1 execution start and at export (no page job; 0 questions flagged)",
          len(offs) == 1 and int(next(iter(offs))) == facts["wp_v1"]["ui_server_log_size_at_export"], sorted(offs))

    # ---------------------------------------------------------------- 3. paired contrasts
    labels = [(f"{x} - {y}", m) for x, y in PAIRS for m in CONTRAST_METRICS]
    groups = [np.asarray([[qm(x, c, k, m) - qm(y, c, k, m) for x, y in PAIRS for m in CONTRAST_METRICS] for k in QK[c] if k[0] == ds], float) for c, ds in strata]
    draws = stratified_draws(groups, a.reps, SEED)
    pops = [("aggregate", list(range(9)))] + [(f"dataset_{ds}", [i for i, s in enumerate(strata) if s[1] == ds]) for ds in DATASETS]
    dcon = {(r["population"], r["contrast"], r["metric"]): r for r in csv.DictReader((outd / "CONTRASTS_VS_C.csv").open())}
    bad, n = [], 0
    for pop, idx in pops:
        means = draws[:, idx, :].mean(axis=1)
        for j, (cn, m) in enumerate(labels):
            s = np.sort(means[:, j]); lo, hi = quant(s, 0.05); d = float(np.mean([groups[i][:, j].mean() for i in idx])); r = dcon[(pop, cn, m)]; n += 1
            sign = "positive" if lo > 0 else "negative" if hi < 0 else "includes 0"
            ok = abs(d - float(r["delta"])) <= TOL * max(1, abs(d))
            if a.reps == 20000: ok = ok and abs(lo - float(r["ci95_lo"])) <= TOL * max(1, abs(lo)) and abs(hi - float(r["ci95_hi"])) <= TOL * max(1, abs(hi)) and sign == r["sign"]
            if not ok: bad.append((pop, cn, m, d, lo, hi, r["delta"], r["ci95_lo"], r["ci95_hi"]))
    check(f"CONTRASTS_VS_C.csv: {n} rows recomputed ({'delta, 95% interval and sign' if a.reps == 20000 else 'delta only'}; {a.reps} replicates)",
          not bad and n == len(dcon), bad[:5] if bad else None)

    del draws
    g2 = [np.asarray([[qm("C", c, k, m) - qm("P2", c, k, m) for m in EM_E2E] for k in QK[c] if k[0] == ds], float) for c, ds in strata]
    draws = stratified_draws(g2, a.reps, SEED)
    de2 = {(r["population"], r["metric"]): r for r in csv.DictReader((outd / "E2E_CONTRASTS.csv").open())}; bad = []
    for pop, idx in pops:
        means = draws[:, idx, :].mean(axis=1)
        for j, m in enumerate(EM_E2E):
            s = np.sort(means[:, j]); lo, hi = quant(s, 0.05); d = float(np.mean([g2[i][:, j].mean() for i in idx])); r = de2[(pop, m)]
            ok = abs(d - float(r["delta"])) <= TOL * max(1, abs(d))
            if a.reps == 20000: ok = ok and abs(lo - float(r["ci95_lo"])) <= TOL * max(1, abs(lo)) and abs(hi - float(r["ci95_hi"])) <= TOL * max(1, abs(hi))
            if not ok: bad.append((pop, m, d, lo, hi, r["delta"], r["ci95_lo"], r["ci95_hi"]))
    check(f"E2E_CONTRASTS.csv: C - P2 end-to-end, GPU, CPU-side and policy time, {len(de2)} rows recomputed", not bad and len(de2) == 16, bad[:5] if bad else None)
    rep = {"all_pass": all(c["pass"] for c in checks), "n_checks": len(checks), "n_failed": sum(not c["pass"] for c in checks), "replicates": a.reps,
           "tolerance": TOL, "runtime_s": round(time.time() - t0, 1), "checks": checks}
    out = Path(a.out) if a.out else root / "recompute_report.json"; out.write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps({k: rep[k] for k in ("all_pass", "n_checks", "n_failed", "replicates", "runtime_s")}))
    for c in checks:
        if not c["pass"]: print("FAIL:", c["check"], json.dumps(c.get("detail"), default=str)[:400])
    return 0 if rep["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
