"""Frozen analysis of the four-policy campaign (review_closure_v1/four_policy/PROTOCOL.md). CPU only; reads the
three execution blocks and the frozen cohort backbones; writes the auditable package into four_policy/analysis/.

    python tkde_validation/review_closure_v1/analyze_four_policy.py [--allow-incomplete]
"""
from __future__ import annotations
import argparse, csv, json, os, random, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path
from rc_common import DATASETS, OUT, ROOT, V, gold, jl, macro, sha, write_csv, write_json
from common import mean

import os
CAMP = Path(os.environ["FOUR_POLICY_DIR"]) if os.environ.get("FOUR_POLICY_DIR") else OUT / "four_policy"; AN = CAMP / "analysis"   # env override for tests only
COH = {"101": "seed101", "102": "seed102", "103": "seed103"}
ARMS = ["LER_k2", "Q_NOLINK", "Q_TOP8_CONDITIONAL", "LINK_ONLY"]
NAME = {"LER_k2": "LER", "Q_NOLINK": "Append two", "Q_TOP8_CONDITIONAL": "Append four", "LINK_ONLY": "Title only"}
EXPECTED = {"101": 473, "102": 496, "103": 493}
REP, SEED = int(os.environ.get("FOUR_POLICY_REPLICATES", "20000")), 20261002   # env override for code tests only; protocol fixes 20,000


def boot(left, right, levels=(0.05, 1 / 60, 1 / 180)):
    """right minus left; strata = key[0]; equal stratum weight; index-based quantiles from one replicate set."""
    common = sorted(set(left) & set(right)); by = {}
    for k in common: by.setdefault(k[0], []).append((float(left[k]), float(right[k])))
    observed = mean([mean(r - l for l, r in v) for v in by.values()])
    rng = random.Random(SEED); s = []
    for _ in range(REP):
        s.append(mean(mean(r - l for l, r in [v[rng.randrange(len(v))] for _ in v]) for v in by.values()))
    s.sort(); n = len(s)
    out = {"delta": observed, "n": len(common), "strata": len(by)}
    for a in levels:
        lo, hi = s[max(0, int(a / 2 * (n - 1)))], s[min(n - 1, int((1 - a / 2) * (n - 1)))]
        out[f"ci_{round((1 - a) * 100, 4)}"] = [lo, hi]
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--allow-incomplete", action="store_true"); a = ap.parse_args()
    AN.mkdir(parents=True, exist_ok=True)
    problems, validation = [], {}
    G = {c: gold({ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/{s}/{ds}_test500_{s}.jsonl" for ds in DATASETS}) for c, s in COH.items()}
    BB = {c: {(b["dataset"], b["example_id"]): b for b in jl(V / "AV2_AV3" / f"cohort{c}" / "backbone.jsonl")} for c in COH}
    R, Q, man = {}, {}, {}
    for c in COH:
        d = CAMP / f"cohort{c}"
        if not (d / "repair.jsonl").exists(): problems.append(f"cohort {c}: no records"); R[c], Q[c] = {}, []; continue
        man[c] = json.loads((d / "run_manifest.json").read_text())
        if man[c]["inputs"]["backbone"] != sha(V / "AV2_AV3" / f"cohort{c}" / "backbone.jsonl"): problems.append(f"cohort {c}: backbone hash differs from manifest")
        R[c] = {(r["dataset"], r["example_id"]): r for r in jl(d / "repair.jsonl")}; Q[c] = jl(d / "requests.jsonl")
    # ---- validation
    for c in COH:
        trig = {k for k, b in BB[c].items() if b["trigger"]}
        v = {"expected_triggers": EXPECTED[c], "backbone_triggers": len(trig), "rows": len(R[c]), "rows_are_triggers": set(R[c]) <= trig,
             "complete": set(R[c]) == trig and len(trig) == EXPECTED[c]}
        v["arms_present_on_every_row"] = all(all(x in r["arms"] for x in ARMS) for r in R[c].values())
        v["e0_unchanged"] = all(r["e0"] == BB[c][k]["e0"] for k, r in R[c].items())
        pool_ok = add_ok = ev_ok = True
        for k, r in R[c].items():
            pool = {p["pid"] for p in BB[c][k]["pool"]}; e0 = BB[c][k]["e0"]
            for x in ARMS:
                arm = r["arms"][x]; ev = [e["pid"] for e in arm["evidence"]]
                if ev[:len(e0)] != e0: ev_ok = False
                if not set(arm["added"]) <= (pool - set(e0)): add_ok = False
                if not set(ev) <= pool: pool_ok = False
        v.update({"evidence_starts_with_e0": ev_ok, "additions_pool_confined_and_outside_e0": add_ok, "evidence_pool_confined": pool_ok})
        ids = [q["request_id"] for q in Q[c]]; v["requests"] = len(ids); v["unique_request_ids"] = len(ids) == len(set(ids))
        byid = {q["request_id"]: q for q in Q[c]}; tok_ok = calls_ok = True; refs = Counter()
        for k, r in R[c].items():
            for x in ARMS:
                cost = r["arms"][x]["cost"]; rq = [byid[i] for i in cost["request_ids"] if i in byid]
                for i in cost["request_ids"]: refs[i] += 1
                if len(rq) != cost["generation_calls"]: calls_ok = False
                if sum(q.get("prompt_eval_count") or 0 for q in rq) != cost["prompt_tokens"] or sum(q.get("eval_count") or 0 for q in rq) != cost["completion_tokens"]: tok_ok = False
        v.update({"tokens_reconcile_with_ledger": tok_ok, "calls_reconcile_with_ledger": calls_ok, "every_request_referenced_once": all(n == 1 for n in refs.values()) and len(refs) == len(ids),
                  "errors": sum(1 for q in Q[c] if q.get("error")), "non_stop_finishes": sum(1 for q in Q[c] if q.get("done_reason") != "stop"),
                  "max_generations_per_arm": max((r["arms"][x]["cost"]["generation_calls"] for r in R[c].values() for x in ARMS), default=0),
                  "schedule_rotations": dict(Counter(r.get("schedule_rotation") for r in R[c].values()))})
        validation[c] = v
        for key, val in v.items():
            if val is False: problems.append(f"cohort {c}: {key} failed")
            if key == "complete" and not val: problems.append(f"cohort {c}: incomplete ({len(R[c])}/{EXPECTED[c]})")
    if problems and not a.allow_incomplete:
        write_json(AN / "validation.json", {"status": "FAIL", "problems": problems, "per_cohort": validation}); print(json.dumps({"status": "FAIL", "problems": problems}, indent=1)); return 1
    # ---- scoring
    S = {}; scores_rows = []; repair_out = AN / "repair_outputs.jsonl"
    with open(repair_out, "w") as fo:
        for c in COH:
            for x in ARMS:
                f1, em, f1o, emo = {}, {}, {}, {}
                for k, b in BB[c].items():
                    new = k in R[c]; ans = R[c][k]["arms"][x]["answer"] if new else b["answer"]
                    em[k], f1[k] = G[c].score(k, ans, "project"); emo[k], f1o[k] = G[c].score(k, ans, "official")
                    scores_rows.append({"cohort": c, "dataset": k[0], "example_id": k[1], "policy": NAME[x], "source": "new_repair_output" if new else "recorded_backbone_answer",
                                        "answer": ans, "f1": f1[k], "em": em[k], "f1_official": f1o[k], "em_official": emo[k]})
                S[(c, x)] = {"f1": f1, "em": em, "f1o": f1o, "emo": emo}
            for k, r in R[c].items():
                for x in ARMS:
                    arm = r["arms"][x]
                    fo.write(json.dumps({"cohort": c, "dataset": k[0], "example_id": k[1], "policy": NAME[x], "arm": x, "trigger_index": r["trigger_index"],
                                         "arm_order": r["arm_order"], "schedule_rotation": r.get("schedule_rotation"), "answer": arm["answer"],
                                         "added_pids": arm["added"], "evidence": arm["evidence"], "selected_passages": arm.get("selected_passages"),
                                         "displayed_passages": arm.get("displayed_passages"), "final_stage": arm.get("final_stage"), "grounded": arm.get("grounded"),
                                         "quote_found": arm.get("quote_found"), "notes": arm.get("notes"), "strict": arm.get("strict"),
                                         "request_ids": arm["cost"]["request_ids"], "retry_used": arm["cost"]["generation_calls"] > 1,
                                         "cost": {k2: v2 for k2, v2 in arm["cost"].items() if k2 != "request_ids"},
                                         "timing": {t: arm.get(t) for t in ("selection_s", "ce_score_s", "reader_s", "arm_wall_s", "total_repair_latency_s", "shared_prep_s")}}) + "\n")
    write_csv(AN / "policy_scores.csv", scores_rows)
    ledger = []
    for c in COH:
        for q in Q[c]:
            k = tuple(q.get("key") or (None, None)); x = q.get("role")
            idx = R[c].get(k, {}).get("arms", {}).get(x, {}).get("cost", {}).get("request_ids", [])
            ledger.append({"cohort": c, "policy": NAME.get(x, x), "arm": x, "dataset": k[0], "example_id": k[1], "request_id": q["request_id"],
                           "call_index_within_arm": idx.index(q["request_id"]) if q["request_id"] in idx else "", "is_retry": (idx.index(q["request_id"]) > 0) if q["request_id"] in idx else "",
                           "prompt_tokens": q.get("prompt_eval_count"), "completion_tokens": q.get("eval_count"), "wall_s": q.get("wall_s"), "done_reason": q.get("done_reason"),
                           "prompt_eval_duration_ns": q.get("prompt_eval_duration_ns"), "eval_duration_ns": q.get("eval_duration_ns"), "error": q.get("error", "")})
    write_csv(AN / "request_ledger.csv", ledger)
    # ---- accuracy tables
    cohort_acc, ds_acc = [], []
    trig_level = {}
    for c in COH:
        trig = set(R[c])
        for x in ARMS:
            s = S[(c, x)]; tf = {k: s["f1"][k] for k in trig}; te = {k: s["em"][k] for k in trig}
            cnt = Counter("abstained" if str(R[c][k]["arms"][x]["answer"]).strip().upper() == "NOT_FOUND" else "exact" if te[k] == 1 else "partial" if tf[k] > 0 else "zero" for k in trig)
            trig_level[(c, x)] = {"tf": tf, "te": te}
            cohort_acc.append({"cohort": c, "policy": NAME[x], "e2e_macro_f1": macro(s["f1"])[1], "e2e_macro_em": macro(s["em"])[1],
                               "e2e_macro_f1_official": macro(s["f1o"])[1], "e2e_macro_em_official": macro(s["emo"])[1],
                               "trigger_macro_f1": macro(tf)[1], "trigger_macro_em": macro(te)[1], "triggers": len(trig),
                               "exact": cnt["exact"], "partial": cnt["partial"], "zero": cnt["zero"], "abstained": cnt["abstained"], "questions": len(s["f1"])})
            for ds in DATASETS:
                ds_acc.append({"cohort": c, "dataset": ds, "policy": NAME[x], "e2e_f1": macro(s["f1"])[0][ds], "e2e_em": macro(s["em"])[0][ds],
                               "e2e_f1_official": macro(s["f1o"])[0][ds], "e2e_em_official": macro(s["emo"])[0][ds], "questions": 500,
                               "triggers": sum(1 for k in trig if k[0] == ds)})
    write_csv(AN / "cohort_accuracy.csv", cohort_acc); write_csv(AN / "dataset_accuracy.csv", ds_acc)
    # ---- across-cohort summary
    summ = []
    L = {x: [next(r for r in cohort_acc if r["cohort"] == c and r["policy"] == NAME[x]) for c in COH] for x in ARMS}
    for x in ARMS:
        f1s = [r["e2e_macro_f1"] for r in L[x]]; ems = [r["e2e_macro_em"] for r in L[x]]
        row = {"policy": NAME[x], "cohort1_f1": f1s[0], "cohort2_f1": f1s[1], "cohort3_f1": f1s[2], "mean_f1": statistics.fmean(f1s), "sd_f1_ddof1_across_cohorts": statistics.stdev(f1s),
               "cohort1_em": ems[0], "cohort2_em": ems[1], "cohort3_em": ems[2], "mean_em": statistics.fmean(ems), "sd_em_ddof1_across_cohorts": statistics.stdev(ems)}
        if x != "LER_k2":
            lf = [r["e2e_macro_f1"] for r in L["LER_k2"]]; le = [r["e2e_macro_em"] for r in L["LER_k2"]]
            absd = [lf[i] - f1s[i] for i in range(3)]; rel = [absd[i] / f1s[i] for i in range(3)]
            row.update({"LER_minus_control_f1_per_cohort": absd, "LER_relative_improvement_f1_per_cohort": rel, "mean_of_cohort_relative_improvements_f1": statistics.fmean(rel),
                        "relative_improvement_from_aggregate_means_f1": (statistics.fmean(lf) - statistics.fmean(f1s)) / statistics.fmean(f1s),
                        "LER_minus_control_em_per_cohort": [le[i] - ems[i] for i in range(3)]})
        summ.append(row)
    write_csv(AN / "across_cohort_summary.csv", summ)
    # ---- paired contrasts
    pairs = [(b_, a_) for i, a_ in enumerate(ARMS) for b_ in ARMS[i + 1:]]           # (left, right) -> right minus left
    pairs = [("Q_NOLINK", "LER_k2"), ("Q_TOP8_CONDITIONAL", "LER_k2"), ("LINK_ONLY", "LER_k2"), ("Q_NOLINK", "Q_TOP8_CONDITIONAL"), ("Q_NOLINK", "LINK_ONLY"), ("LINK_ONLY", "Q_TOP8_CONDITIONAL")]
    ct = []
    def agg(x, m): return {(f"{c}|{k[0]}", k[1]): v for c in COH for k, v in S[(c, x)][m].items()}
    for l, r_ in pairs:
        fam = "A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)" if r_ == "LER_k2" else "C: control-vs-control, exploratory"
        for m, mname in (("f1", "e2e_macro_f1"), ("em", "e2e_macro_em"), ("f1o", "e2e_macro_f1_official")):
            b = boot(agg(l, m), agg(r_, m))
            lv = mean([macro(S[(c, l)][m])[1] for c in COH])
            ct.append({"family": fam, "population": "aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)", "contrast": f"{NAME[r_]} minus {NAME[l]}", "metric": mname,
                       "delta": b["delta"], "relative_to_control": b["delta"] / lv if lv else "", "ci95_lo": b["ci_95.0"][0], "ci95_hi": b["ci_95.0"][1],
                       "ci_adj_lo": b["ci_98.3333"][0], "ci_adj_hi": b["ci_98.3333"][1], "adjusted_level": "98.3333% (3-family)", "n": b["n"]})
        for c in COH:
            fam_c = "B: cohort-specific LER-vs-control (9 contrasts; Bonferroni 99.4444%)" if r_ == "LER_k2" else "C: control-vs-control, exploratory"
            for m, mname in (("f1", "e2e_macro_f1"), ("em", "e2e_macro_em"), ("f1o", "e2e_macro_f1_official")):
                b = boot(S[(c, l)][m], S[(c, r_)][m]); lv = macro(S[(c, l)][m])[1]
                ct.append({"family": fam_c, "population": f"cohort {c}, 1,500 questions (strata = dataset)", "contrast": f"{NAME[r_]} minus {NAME[l]}", "metric": mname,
                           "delta": b["delta"], "relative_to_control": b["delta"] / lv if lv else "", "ci95_lo": b["ci_95.0"][0], "ci95_hi": b["ci_95.0"][1],
                           "ci_adj_lo": b["ci_99.4444"][0], "ci_adj_hi": b["ci_99.4444"][1], "adjusted_level": "99.4444% (9-family)", "n": b["n"]})
            if r_ == "LER_k2":
                b = boot(trig_level[(c, l)]["tf"], trig_level[(c, r_)]["tf"])
                ct.append({"family": "secondary: trigger-level", "population": f"cohort {c}, {len(R[c])} triggers (strata = dataset)", "contrast": f"{NAME[r_]} minus {NAME[l]}", "metric": "trigger_macro_f1",
                           "delta": b["delta"], "relative_to_control": "", "ci95_lo": b["ci_95.0"][0], "ci95_hi": b["ci_95.0"][1], "ci_adj_lo": "", "ci_adj_hi": "", "adjusted_level": "", "n": b["n"]})
            for ds in DATASETS:
                sub = lambda d_: {k: v for k, v in d_.items() if k[0] == ds}
                b = boot(sub(S[(c, l)]["f1"]), sub(S[(c, r_)]["f1"]))
                ct.append({"family": "D: per-dataset, exploratory", "population": f"cohort {c}, {ds}, 500 questions", "contrast": f"{NAME[r_]} minus {NAME[l]}", "metric": "e2e_f1",
                           "delta": b["delta"], "relative_to_control": "", "ci95_lo": b["ci_95.0"][0], "ci95_hi": b["ci_95.0"][1], "ci_adj_lo": "", "ci_adj_hi": "", "adjusted_level": "", "n": b["n"]})
    write_csv(AN / "paired_contrasts.csv", ct)
    # ---- resources
    res = []
    for c in COH:
        n = len(R[c]); bbc = [b["cost"] for b in BB[c].values()]
        if n == 0: continue                                   # incomplete-run guard (tests only)
        bb = {"prompt_tokens": sum(x["prompt_tokens"] for x in bbc), "completion_tokens": sum(x["completion_tokens"] for x in bbc), "generation_calls": sum(x["generation_calls"] for x in bbc),
              "ce_pairs": sum(x.get("ce_pairs", 0) for x in bbc), "ce_s": sum(x.get("ce_s", 0.0) for x in bbc), "request_latency_s": sum(x["summed_request_latency_s"] for x in bbc)}
        for x in ARMS:
            A = [R[c][k]["arms"][x] for k in R[c]]
            tot = {"prompt_tokens": sum(y["cost"]["prompt_tokens"] for y in A), "completion_tokens": sum(y["cost"]["completion_tokens"] for y in A),
                   "generation_calls": sum(y["cost"]["generation_calls"] for y in A), "ce_pairs": sum(y.get("ce_pairs", 0) for y in A),
                   "selection_s": sum(y.get("selection_s", 0.0) for y in A), "ce_score_s": sum(y.get("ce_score_s", 0.0) for y in A), "reader_s": sum(y.get("reader_s", 0.0) for y in A),
                   "arm_wall_s": sum(y.get("arm_wall_s", 0.0) for y in A), "total_repair_latency_s": sum(y.get("total_repair_latency_s", 0.0) for y in A),
                   "shared_prep_s_unattributed": sum(y.get("shared_prep_s", 0.0) for y in A), "displayed_passages": sum(y.get("displayed_passages", 0) for y in A),
                   "selected_passages": sum(y.get("selected_passages", 0) for y in A), "retries": sum(1 for y in A if y["cost"]["generation_calls"] > 1)}
            tot["total_tokens"] = tot["prompt_tokens"] + tot["completion_tokens"]
            res.append({"cohort": c, "policy": NAME[x], "scope": "repair only (new measurement)", "denominator": f"{n} triggers", **{k: v for k, v in tot.items()},
                        **{f"{k}_per_trigger": v / n for k, v in tot.items()}})
            full = {"prompt_tokens": bb["prompt_tokens"] + tot["prompt_tokens"], "completion_tokens": bb["completion_tokens"] + tot["completion_tokens"],
                    "total_tokens": bb["prompt_tokens"] + bb["completion_tokens"] + tot["total_tokens"], "generation_calls": bb["generation_calls"] + tot["generation_calls"],
                    "ce_pairs": bb["ce_pairs"] + tot["ce_pairs"], "request_latency_s": bb["request_latency_s"] + tot["reader_s"],
                    "latency_incl_selection_and_backbone_ce_s": bb["request_latency_s"] + bb["ce_s"] + tot["total_repair_latency_s"]}
            res.append({"cohort": c, "policy": NAME[x], "scope": "full policy (RECONSTRUCTED: recorded backbone cost added once)", "denominator": f"{len(BB[c])} questions",
                        **full, **{f"{k}_per_question": v / len(BB[c]) for k, v in full.items()}})
    for x in ARMS:   # pooled trigger-weighted means across cohorts
        rows = [r for r in res if r["policy"] == NAME[x] and r["scope"].startswith("repair")]
        N = sum(int(r["denominator"].split()[0]) for r in rows)
        if N == 0: continue
        pooled = {k: sum(r[k] for r in rows) / N for k in ("prompt_tokens", "completion_tokens", "total_tokens", "generation_calls", "ce_pairs", "selection_s", "ce_score_s", "reader_s", "total_repair_latency_s")}
        res.append({"cohort": "pooled", "policy": NAME[x], "scope": "repair only, trigger-weighted mean per trigger", "denominator": f"{N} triggers", **{f"{k}_per_trigger": v for k, v in pooled.items()}})
    write_csv(AN / "resources.csv", res)
    prof = []
    for p in sorted((CAMP / "profile").glob("*_resources.json")):
        j = json.loads(p.read_text()); prof.append({"label": j.get("label"), "elapsed_s": j.get("elapsed_s"), "interval_s": j.get("interval_s"), "samples": j.get("samples"),
                                                     "baseline_device_gpu_mb": j.get("baseline_device_gpu_mb"), **{f"peak_{k}": v for k, v in (j.get("peak") or {}).items()},
                                                     "peak_gpu_above_baseline_mb": j.get("peak_gpu_above_baseline_mb"), "method": "nvidia-smi + psutil sampling around the whole block; runner and Ollama attributed separately; system RAM is shared-host and not attributable"})
    write_csv(AN / "memory_profile.csv", prof)
    # ---- LaTeX tables
    def fmt(v): return f"{v:.4f}"
    lines = ["\\begin{tabular}{@{}l cc cc cc cc@{}}", "\\toprule", "Policy & \\multicolumn{2}{c}{Cohort 1} & \\multicolumn{2}{c}{Cohort 2} & \\multicolumn{2}{c}{Cohort 3} & \\multicolumn{2}{c}{Mean $\\pm$ SD} \\\\",
             "& $F_1$ & EM & $F_1$ & EM & $F_1$ & EM & $F_1$ & EM \\\\", "\\midrule"]
    for x in ["Q_NOLINK", "Q_TOP8_CONDITIONAL", "LINK_ONLY", "LER_k2"]:
        r = next(s for s in summ if s["policy"] == NAME[x])
        lines.append(f"{NAME[x]} & {fmt(r['cohort1_f1'])} & {fmt(r['cohort1_em'])} & {fmt(r['cohort2_f1'])} & {fmt(r['cohort2_em'])} & {fmt(r['cohort3_f1'])} & {fmt(r['cohort3_em'])} & "
                     f"{fmt(r['mean_f1'])} $\\pm$ {fmt(r['sd_f1_ddof1_across_cohorts'])} & {fmt(r['mean_em'])} $\\pm$ {fmt(r['sd_em_ddof1_across_cohorts'])} \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (AN / "table_accuracy.tex").write_text("\n".join(lines) + "\n")
    rl = ["\\begin{tabular}{@{}l rrrrr@{}}", "\\toprule", "Policy & Reader tokens / trigger & Generations / trigger & CE pairs / trigger & Selection s / trigger & Repair latency s / trigger \\\\", "\\midrule"]
    for x in ["Q_NOLINK", "Q_TOP8_CONDITIONAL", "LINK_ONLY", "LER_k2"]:
        r = next((s for s in res if s["policy"] == NAME[x] and s["cohort"] == "pooled"), None)
        if r is None: continue
        rl.append(f"{NAME[x]} & {r['total_tokens_per_trigger']:,.0f} & {r['generation_calls_per_trigger']:.3f} & {r['ce_pairs_per_trigger']:.1f} & {r['selection_s_per_trigger']:.3f} & {r['total_repair_latency_s_per_trigger']:.2f} \\\\")
    rl += ["\\bottomrule", "\\end{tabular}"]
    (AN / "table_resources.tex").write_text("\n".join(rl) + "\n")
    write_json(AN / "validation.json", {"status": "PASS" if not problems else "INCOMPLETE", "problems": problems, "per_cohort": validation,
                                        "manifests": {c: {"fingerprint": m.get("fingerprint"), "model_digest": m.get("model_digest"), "code": m.get("code"), "inputs": m.get("inputs")} for c, m in man.items()},
                                        "protocol_sha256": sha(CAMP / "PROTOCOL.md"), "bootstrap": {"replicates": REP, "seed": SEED, "quantile": "index-based on the sorted replicate set"}})
    brief = {"status": "PASS" if not problems else "INCOMPLETE", "problems": problems,
             "cohort_f1": {NAME[x]: [round(r["e2e_macro_f1"], 4) for r in L[x]] for x in ARMS},
             "aggregate": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k in ("contrast", "metric", "delta", "ci95_lo", "ci95_hi", "ci_adj_lo", "ci_adj_hi")}
                           for r in ct if r["family"].startswith("A") and r["metric"] == "e2e_macro_f1"]}
    print(json.dumps(brief, indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
