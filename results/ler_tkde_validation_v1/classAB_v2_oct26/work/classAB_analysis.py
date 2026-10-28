"""Class-A / Class-B analysis of LER from saved outputs only (v2: deterministic key order; per-question rows; run metadata) (variant-B scoring: project normaliser + official 2Wiki aliases).

Studies kept separate:
  * recovery  = original answer-recovery study  (AV2_AV3/cohort*/{backbone,repair,requests}.jsonl; arms LER_MATCHED, POOL_MATCHED)
  * fourpol   = fresh four-policy study          (review_closure_v1/four_policy/cohort*/{repair,requests}.jsonl;
                                                  LER=LER_k2, Append two=Q_NOLINK, Append four=Q_TOP8_CONDITIONAL, Title only=LINK_ONLY)
Class labels come from the recorded initial Top-4 evidence (backbone e0) and the pool of the recovery backbone, with the
annotated support groups of GoldV2 (A: e0 covers every gold group; B: pool covers every group but e0 does not).
Weights: overall = 1/4500 per question (3 cohorts x 3 datasets x 500); within-class macro = equal-weighted mean over the nine
cohort x dataset strata of the stratum mean over class triggers; pooled = trigger-weighted mean (denominator = class triggers).
Bootstrap: paired question bootstrap within strata, random.Random(20261002), 20,000 replicates, one shared index-draw stream per
class applied to every contrast/metric column, index quantiles; nominal 95% and Bonferroni-6 99.1667% (six F1 contrasts).
CPU only; writes only into classAB_v1_oct26/.
"""
from __future__ import annotations
import csv, hashlib, json, os, platform, random, statistics, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"); V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
for p in (str(TV), str(TV.parent), str(ROOT)):
    if p not in sys.path: sys.path.insert(0, p)
from score_v2 import GoldV2, nf, rnorm  # noqa: E402

OUT = Path(os.environ.get("CLASSAB_OUT", Path(__file__).resolve().parent.parent)); TAB = OUT / "tables"; TAB.mkdir(parents=True, exist_ok=True)
DS = ("hotpotqa", "2wiki", "musique"); COH = ("101", "102", "103"); STRATA = [(c, ds) for c in COH for ds in DS]
REC = {"LER": "LER_MATCHED", "Whole pool": "POOL_MATCHED"}
FP = {"LER": "LER_k2", "Append two": "Q_NOLINK", "Append four": "Q_TOP8_CONDITIONAL", "Title only": "LINK_ONLY"}
CTL = ("Append two", "Append four", "Title only")
EXTRA = {str(k): [str(x) for x in v] for k, v in json.load(open(V / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
INPUTS = [V / "alias_sensitivity_v1/mapping/alias_refs.json", TV / "score_v2.py"]

def jl(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
def mean(x): x = list(x); return statistics.fmean(x) if x else float("nan")
def sha(p): h = hashlib.sha256(); h.update(open(p, "rb").read()); return h.hexdigest()

def gold(c):
    files = [(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DS]
    INPUTS.extend(f for _, f in files); g = GoldV2(files)
    for (ds, qid), refs in g.refs.items():
        if ds == "2wiki":
            for a in EXTRA.get(qid, []):
                if a not in refs: refs.append(a)
    return g

def outcome(em, f1, ans): return "abstain" if nf(ans) else ("exact" if em == 1 else "partial" if f1 > 0 else "zero")

def main():
    val = {}; G = {c: gold(c) for c in COH}
    # ---------------- class labels from the recovery backbone (initial Top-4 = e0, pool)
    cls, bb = {}, {}
    for c in COH:
        p = V / f"AV2_AV3/cohort{c}/backbone.jsonl"; INPUTS.append(p)
        for b in jl(p):
            k = (c, b["dataset"], b["example_id"]); bb[k] = b
            if not b.get("trigger") and not nf(b["answer"]): continue
            e0 = b["e0"]; pool = [x["pid"] for x in b["pool"]]; g = G[c]
            c0, cp = g.cov_class((b["dataset"], b["example_id"]), e0), g.cov_class((b["dataset"], b["example_id"]), pool)
            cls[k] = "nogold" if c0 == "nogold" else ("A" if c0 == "full" else ("B" if cp == "full" else "C"))
    cnt = Counter(cls.values()); val["class_counts"] = dict(cnt)
    val["class_by_cohort_dataset"] = {f"{c}|{ds}": dict(Counter(v for (cc, d, _), v in cls.items() if cc == c and d == ds)) for c, ds in STRATA}
    val["class_by_cohort"] = {c: dict(Counter(v for (cc, _, _), v in cls.items() if cc == c)) for c in COH}
    val["class_by_dataset"] = {ds: dict(Counter(v for (_, d, _), v in cls.items() if d == ds)) for ds in DS}
    val["check_406_1056"] = (cnt["A"] == 406 and cnt["B"] == 1056 and cnt["C"] == 0 and cnt["nogold"] == 0)
    # agreement with the campaign's class column
    agree = 0; tot = 0
    for c in COH:
        p = V / f"AV2_AV3/cohort{c}/scores/evidence_transitions.csv"; INPUTS.append(p)
        for r in csv.DictReader(open(p)):
            tot += 1; agree += int(cls[(c, r["dataset"], r["example_id"])] == r["class"])
    val["class_agrees_with_campaign_csv"] = f"{agree}/{tot}"
    triggers = sorted(cls); val["triggers"] = len(triggers)  # v2: deterministic order for every stratum

    # ---------------- per-trigger records for both studies
    def load_study(name, arms_map, repair_rel, req_rel):
        S = {}; check = {"same_triggers": True, "e0_identical": True, "additions_in_pool": True}
        for c in COH:
            rp = V / repair_rel.format(c=c); rq = V / req_rel.format(c=c); INPUTS.extend([rp, rq])
            Q = {q["request_id"]: q for q in jl(rq)}
            R = {(c, r["dataset"], r["example_id"]): r for r in jl(rp)}
            if set(R) != {k for k in triggers if k[0] == c}: check["same_triggers"] = False
            for k in sorted(R):
                r = R[k]
                b = bb[k]; g = G[c]; kk = (k[1], k[2])
                if list(r["e0"]) != list(b["e0"]): check["e0_identical"] = False
                pool = {x["pid"] for x in b["pool"]}
                for pol, arm in arms_map.items():
                    a = r["arms"][arm]; ans = a["answer"]; em, f1 = g.score(kk, ans, "project")
                    ev = [x["pid"] for x in a["evidence"]]
                    if any(pid not in pool for pid in a.get("added", [])): check["additions_in_pool"] = False
                    reqs = [Q[i] for i in a["cost"]["request_ids"] if i in Q]
                    prompt = rnorm(" ".join(q["prompt"] for q in reqs)); sents = g.sents[kk]
                    vis = sum(1 for _, s in sents if rnorm(s) and rnorm(s) in prompt)
                    S[(k, pol)] = {"ans": ans, "em": em, "f1": f1, "out": outcome(em, f1, ans), "cov_after": g.cov_class(kk, ev),
                                   "L3": bool(sents) and vis == len(sents), "n_req": len(reqs)}
        val[f"{name}_checks"] = check; return S
    REC_S = load_study("recovery", REC, "AV2_AV3/cohort{c}/repair.jsonl", "AV2_AV3/cohort{c}/requests.jsonl")
    FP_S = load_study("fourpol", FP, "review_closure_v1/four_policy/cohort{c}/repair.jsonl", "review_closure_v1/four_policy/cohort{c}/requests.jsonl")
    # cross-check recovery L3/cov_after against the campaign csv
    agree = Counter()
    for c in COH:
        for r in csv.DictReader(open(V / f"AV2_AV3/cohort{c}/scores/evidence_transitions.csv")):
            k = (c, r["dataset"], r["example_id"])
            for pol, arm in REC.items():
                agree["L3_" + ("agree" if int(r[f"{arm}_support_rendered"]) == int(REC_S[(k, pol)]["L3"]) else "differ")] += 1
                agree["cov_" + ("agree" if r[f"{arm}_cov_after"] == REC_S[(k, pol)]["cov_after"] else "differ")] += 1
    val["recovery_L3_cov_vs_campaign_csv"] = dict(agree)

    # ---------------- 3. outcomes by class, study, policy
    def outcomes(S, pols, study):
        rows = []
        for X in ("A", "B"):
            for pol in pols:
                ks = [k for k in triggers if cls[k] == X]
                oc = Counter(S[(k, pol)]["out"] for k in ks)
                pooled_f1 = mean(S[(k, pol)]["f1"] for k in ks); pooled_em = mean(S[(k, pol)]["em"] for k in ks)
                strat = {}
                for c, ds in STRATA:
                    kk_ = [k for k in ks if k[0] == c and k[1] == ds]
                    strat[f"{c}|{ds}"] = {"n": len(kk_), "f1": mean(S[(k, pol)]["f1"] for k in kk_), "em": mean(S[(k, pol)]["em"] for k in kk_)}
                rows.append({"study": study, "class": X, "policy": pol, "initial_abstentions": len(ks), "new_answers": len(ks) - oc["abstain"],
                             "remaining_abstentions": oc["abstain"], "exact": oc["exact"], "partial": oc["partial"], "zero": oc["zero"],
                             "F1_pooled": round(pooled_f1, 4), "EM_pooled": round(pooled_em, 4),
                             "F1_macro9": round(mean(v["f1"] for v in strat.values()), 4), "EM_macro9": round(mean(v["em"] for v in strat.values()), 4),
                             "denominators": "pooled: class triggers; macro9: equal-weighted mean of 9 cohort x dataset stratum means (sizes " + ",".join(str(v["n"]) for v in strat.values()) + ")",
                             "_strata": strat})
                for c in COH:  # per-cohort cells (reconciliation with supp tab:v2-class-outcomes)
                    kc = [k for k in ks if k[0] == c]; occ = Counter(S[(k, pol)]["out"] for k in kc)
                    rows[-1][f"cohort{c}_n/answered/exact"] = f"{len(kc)}/{len(kc) - occ['abstain']}/{occ['exact']}"
        return rows
    rec_rows = outcomes(REC_S, list(REC), "recovery"); fp_rows = outcomes(FP_S, list(FP), "fourpol")
    def cell(rows, X, pol, f): return next(r for r in rows if r["class"] == X and r["policy"] == pol)[f]
    val["recovery_reconciliation"] = {
        "A_new_answers_143": cell(rec_rows, "A", "LER", "new_answers"), "A_exact_86": cell(rec_rows, "A", "LER", "exact"),
        "B_new_answers_515": cell(rec_rows, "B", "LER", "new_answers"), "B_exact_415": cell(rec_rows, "B", "LER", "exact"),
        "cohort2_A_LER_cell_expected_53/27": cell(rec_rows, "A", "LER", "cohort102_n/answered/exact"),
        "remaining_abstentions_A_263": cell(rec_rows, "A", "LER", "remaining_abstentions"), "remaining_abstentions_B_541": cell(rec_rows, "B", "LER", "remaining_abstentions")}
    rem = [k for k in triggers if REC_S[(k, "LER")]["out"] == "abstain"]
    val["recovery_LER_remaining_abstentions_804"] = {"total": len(rem), "L3_visible_400": sum(REC_S[(k, "LER")]["L3"] for k in rem), "not_visible_404": sum(not REC_S[(k, "LER")]["L3"] for k in rem),
                                                   "by_class": dict(Counter(cls[k] for k in rem)), "by_class_x_visible": dict(Counter(f"{cls[k]}|{'visible' if REC_S[(k, 'LER')]['L3'] else 'not'}" for k in rem))}

    # ---------------- 4. within-class paired contrasts (fresh four-policy study)
    def quant(s, alpha): n = len(s); return [float(s[max(0, int(alpha / 2 * (n - 1)))]), float(s[min(n - 1, int((1 - alpha / 2) * (n - 1)))])]
    cols = [(ctl, m) for ctl in CTL for m in ("f1", "em")]
    contrasts = []; reps = 20000
    for X in ("A", "B"):
        groups, sizes = [], {}
        for c, ds in STRATA:
            ks = [k for k in triggers if cls[k] == X and k[0] == c and k[1] == ds]; sizes[f"{c}|{ds}"] = len(ks)
            groups.append(np.asarray([[FP_S[(k, "LER")][m] - FP_S[(k, ctl)][m] for ctl, m in cols] for k in ks]))
        val[f"fourpol_class_{X}_strata_sizes"] = sizes; val[f"fourpol_class_{X}_empty_strata"] = [s for s, n in sizes.items() if n == 0]
        rng = random.Random(20261002); draws = np.empty((reps, len(groups), len(cols)))
        for b in range(reps):
            for i, g in enumerate(groups):
                n = len(g); draws[b, i] = g[[rng.randrange(n) for _ in range(n)]].mean(axis=0)
        agg = draws.mean(axis=1)
        allk = [k for k in triggers if cls[k] == X]
        for j, (ctl, m) in enumerate(cols):
            s = np.sort(agg[:, j]); macro = float(np.mean([g[:, j].mean() for g in groups])); pooled = mean(FP_S[(k, "LER")][m] - FP_S[(k, ctl)][m] for k in allk)
            contrasts.append({"class": X, "contrast": f"LER - {ctl}", "metric": m.upper(), "role": "exploratory family (6 F1 contrasts)" if m == "f1" else "secondary",
                              "delta_macro9": round(macro, 4), "ci95": [round(x, 4) for x in quant(s, 0.05)], "ci99.1667_bonferroni6": [round(x, 4) for x in quant(s, 0.05 / 6)],
                              "delta_pooled": round(pooled, 4), "n_triggers": len(allk), "LER_level_macro9": round(float(np.mean([mean(FP_S[(k, 'LER')][m] for k in allk if k[0] == c and k[1] == ds) for c, ds in STRATA])), 4),
                              "control_level_macro9": round(float(np.mean([mean(FP_S[(k, ctl)][m] for k in allk if k[0] == c and k[1] == ds) for c, ds in STRATA])), 4)})

    # ---------------- 5. contributions to overall gains (weight 1/4500 per question; non-triggers unchanged)
    contrib = []
    def add_contrib(study, label, diff_fn, overall_expected=None):
        for m in ("f1", "em"):
            parts = {X: sum(diff_fn(k, m) for k in triggers if cls[k] == X) / 4500 for X in ("A", "B")}
            total = sum(diff_fn(k, m) for k in triggers) / 4500
            wc = {}
            for X in ("A", "B"):
                kx = [k for k in triggers if cls[k] == X]
                wc[f"within_class_mean_diff_{X}_pooled"] = round(mean(diff_fn(k, m) for k in kx), 4)
                wc[f"within_class_mean_diff_{X}_macro9"] = round(mean(mean(diff_fn(k, m) for k in kx if k[0] == c and k[1] == ds) for c, ds in STRATA), 4)
            contrib.append({"study": study, "contrast": label, "metric": m.upper(), "contribution_A": round(parts["A"], 5), "contribution_B": round(parts["B"], 5), **wc,
                            "sum_A_plus_B": round(parts["A"] + parts["B"], 5), "overall_gain_from_rows": round(total, 5), "share_B_pct": round(100 * parts["B"] / total, 1) if total else None,
                            "weights": "1/4500 per question (3 cohorts x 3 datasets x 500); non-triggers contribute 0"})
    add_contrib("recovery", "LER - RAG baseline", lambda k, m: REC_S[(k, "LER")][m])
    add_contrib("recovery", "Whole pool - RAG baseline", lambda k, m: REC_S[(k, "Whole pool")][m])
    add_contrib("recovery", "LER - Whole pool", lambda k, m: REC_S[(k, "LER")][m] - REC_S[(k, "Whole pool")][m])
    for ctl in CTL: add_contrib("fourpol", f"LER - {ctl}", lambda k, m, ctl=ctl: FP_S[(k, "LER")][m] - FP_S[(k, ctl)][m])
    # overall levels for reconciliation with the published overall gains (all 4,500 questions; non-trigger answers from the backbone)
    def overall(S, pol, m):
        per = {}
        for c in COH:
            for ds in DS:
                vals = []
                for k in sorted(bb):
                    b = bb[k]
                    if k[0] != c or k[1] != ds: continue
                    vals.append(S[(k, pol)][m] if k in triggers else G[c].score((k[1], k[2]), b["answer"], "project")[0 if m == "em" else 1])
                per[(c, ds)] = mean(vals)
        return mean(per.values())
    base = {m: mean(mean(G[c].score((k[1], k[2]), b["answer"], "project")[0 if m == "em" else 1] for k, b in sorted(bb.items()) if k[0] == c and k[1] == ds) for c, ds in STRATA) for m in ("f1", "em")}
    val["overall_levels"] = {"RAG baseline": base, "recovery LER": {m: overall(REC_S, "LER", m) for m in ("f1", "em")}, "recovery Whole pool": {m: overall(REC_S, "Whole pool", m) for m in ("f1", "em")},
                             **{f"fourpol {p}": {m: overall(FP_S, p, m) for m in ("f1", "em")} for p in FP}}

    # ---------------- 6. Class B: support completion / visibility x outcome
    xt = []
    for study, S, pols in (("recovery", REC_S, list(REC)), ("fourpol", FP_S, list(FP))):
        ks = [k for k in triggers if cls[k] == "B"]
        for pol in pols:
            for key, lab in (("cov_after", "support completed after augmentation (all gold groups among passages shown)"), ("L3", "all annotated supporting text found in the rendered prompt")):
                tab = Counter()
                for k in ks:
                    v = S[(k, pol)][key]; v = ("complete" if v == "full" else "incomplete") if key == "cov_after" else ("visible" if v else "not visible")
                    tab[(v, S[(k, pol)]["out"])] += 1
                for v in (("complete", "incomplete") if key == "cov_after" else ("visible", "not visible")):
                    n = sum(tab[(v, o)] for o in ("exact", "partial", "zero", "abstain"))
                    xt.append({"study": study, "policy": pol, "criterion": lab, "level": v, "n": n, "exact": tab[(v, "exact")], "partial": tab[(v, "partial")], "zero": tab[(v, "zero")], "abstain": tab[(v, "abstain")],
                               "answer_rate_pct": round(100 * (n - tab[(v, "abstain")]) / n, 1) if n else None, "exact_rate_pct": round(100 * tab[(v, "exact")] / n, 1) if n else None})
            # selected-but-not-rendered: support complete among passages but not all text visible
            sel_not_vis = sum(1 for k in ks if S[(k, pol)]["cov_after"] == "full" and not S[(k, pol)]["L3"])
            val[f"{study}_{pol}_classB_complete_but_not_fully_rendered"] = sel_not_vis

    # ---------------- write
    def wcsv(name, rows):
        rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
        with open(TAB / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for name, S, pols in (("rows_recovery.csv", REC_S, list(REC)), ("rows_fourpolicy.csv", FP_S, list(FP))):
        wcsv(name, [{"study": name[5:-4], "cohort": k[0], "dataset": k[1], "example_id": k[2], "initial_class": cls[k], "policy": pol, "answered": int(S[(k, pol)]["out"] != "abstain"),
                     "outcome": S[(k, pol)]["out"], "EM": S[(k, pol)]["em"], "F1": round(S[(k, pol)]["f1"], 6), "support_complete_after": int(S[(k, pol)]["cov_after"] == "full"), "support_visible_L3": int(S[(k, pol)]["L3"])}
                    for k in triggers for pol in pols])
    val["run_metadata"] = {"PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED", "unset"), "python": platform.python_version(), "numpy": np.__version__, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "script_sha256": sha(__file__), "out_dir": str(OUT)}
    wcsv("T1_class_outcomes_recovery.csv", rec_rows); wcsv("T2_class_outcomes_fourpolicy.csv", fp_rows)
    wcsv("T3_within_class_contrasts_fourpolicy.csv", contrasts); wcsv("T4_contributions_to_overall_gains.csv", contrib); wcsv("T5_classB_support_visibility_outcomes.csv", xt)
    json.dump({"class_outcomes_recovery": rec_rows, "class_outcomes_fourpolicy": fp_rows, "within_class_contrasts": contrasts, "contributions": contrib, "classB_support_visibility": xt},
              open(OUT / "values.json", "w"), indent=1, default=float)
    json.dump(val, open(OUT / "validation.json", "w"), indent=1, default=float)
    with open(OUT / "INPUT_HASHES.sha256", "w") as f:
        for p in sorted(set(map(str, INPUTS))): f.write(f"{sha(p)}  {p}\n")
    print(json.dumps(val, indent=1, default=float)); return 0

if __name__ == "__main__": sys.exit(main())
