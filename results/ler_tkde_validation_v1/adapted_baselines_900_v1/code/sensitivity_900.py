#!/usr/bin/env python3
"""Sensitivity analysis (not the primary table): cohort-2 LER and ICR-Q replaced by the fresh executions.

Primary (PROTOCOL.md): cohort-2 LER = AV2_AV3/cohort102 (2026-10-02); ICR-Q = study12 exec1.
Sensitivity S1: cohort-2 LER = fresh study3 LER (2026-10-29; 3 executions, identical answers) and cohort-2 ICR-Q = the
post-hoc ICR-Q rerun on the fresh 89 triggers (baseline_consolidation_nov10, mean of 3 executions). Cohorts 101/103 and
every other method are unchanged. Same aggregation and bootstrap as analyze_900.py (seed 20261111, 9 strata, m = 8).

    /home/jovyan/anaconda3/envs/care/bin/python -I code/sensitivity_900.py
"""
import csv
import importlib.util
import json
from pathlib import Path
from statistics import fmean, stdev

X = Path(__file__).resolve().parents[1]
R = X.parent
_spec = importlib.util.spec_from_file_location("score_addexp", R / "addexp_v1_oct28/code/score_addexp.py")
_sa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_sa)
DS, COH = ("hotpotqa", "2wiki", "musique"), ("101", "102", "103")
ORDER = ["IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3", "ICR-Q", "LER"]

prim = {}
for r in csv.DictReader(open(X / "outputs/per_question.csv", encoding="utf-8")):
    prim.setdefault(r["method"], {})[(r["cohort"], r["dataset"], r["example_id"])] = {"f1": float(r["f1"]), "em": float(r["em"])}
fresh = {}
for r in csv.DictReader(open(R / "baseline_consolidation_nov10/outputs/per_question.csv", encoding="utf-8")):
    if r["method"] in ("LER", "ICR-Q"):
        fresh.setdefault(r["method"], {})[("102", r["dataset"], r["example_id"])] = {"f1": float(r["f1"]), "em": float(r["em"])}
sens = {m: dict(v) for m, v in prim.items()}
for m in ("LER", "ICR-Q"):
    keys102 = {k for k in sens[m] if k[0] == "102"}
    assert keys102 == set(fresh[m]), m
    sens[m].update(fresh[m])


def summarize(S):
    out = {}
    for m in ORDER:
        cm = [fmean(fmean(S[m][k]["f1"] for k in S[m] if k[0] == c and k[1] == d) for d in DS) for c in COH]
        em = [fmean(fmean(S[m][k]["em"] for k in S[m] if k[0] == c and k[1] == d) for d in DS) for c in COH]
        out[m] = {"f1_mean": fmean(cm), "f1_sd": stdev(cm), "f1_cohorts": cm, "em_mean": fmean(em), "em_sd": stdev(em)}
    f1s = {m: {(f"{k[0]}/{k[1]}", k[2]): v["f1"] for k, v in S[m].items()} for m in ORDER}
    con = {f"LER - {m}": {"LER": 1.0, m: -1.0} for m in ORDER if m != "LER"}
    b = _sa.boot(f1s, con, 8, replicates=20000, seed=20261111)
    return out, b


p_sum, p_boot = summarize(prim)
s_sum, s_boot = summarize(sens)
ref = json.loads((X / "outputs/RESULTS_900.json").read_text())
assert abs(p_sum["LER"]["f1_mean"] - ref["scores"]["LER"]["f1"]["mean"]) < 1e-12, "primary does not reproduce RESULTS_900"
assert all(abs(p_boot[n]["delta"] - ref["contrasts"]["f1"][n]["delta"]) < 1e-12 and p_boot[n]["ci_bonferroni"] == ref["contrasts"]["f1"][n]["ci_bonferroni"] for n in p_boot)
lines = ["| Method | Primary F1 | S1 F1 | Primary LER − method [99.375% CI] | S1 LER − method [99.375% CI] |", "|---|---|---|---|---|"]
for m in ORDER:
    a, b = p_sum[m], s_sum[m]
    pc = "—" if m == "LER" else f"{p_boot['LER - ' + m]['delta']:+.4f} [{p_boot['LER - ' + m]['ci_bonferroni'][0]:+.4f}, {p_boot['LER - ' + m]['ci_bonferroni'][1]:+.4f}]"
    sc = "—" if m == "LER" else f"{s_boot['LER - ' + m]['delta']:+.4f} [{s_boot['LER - ' + m]['ci_bonferroni'][0]:+.4f}, {s_boot['LER - ' + m]['ci_bonferroni'][1]:+.4f}]"
    lines.append(f"| {m} | {a['f1_mean']:.4f} ± {a['f1_sd']:.4f} | {b['f1_mean']:.4f} ± {b['f1_sd']:.4f} | {pc} | {sc} |")
(X / "outputs/SENSITIVITY_S1.md").write_text("\n".join(lines) + "\n")
(X / "outputs/SENSITIVITY_S1.json").write_text(json.dumps({"definition": __doc__, "primary": p_sum, "s1": s_sum,
                                                           "primary_contrasts": p_boot, "s1_contrasts": s_boot}, indent=1))
print("\n".join(lines))
print("primary reproduces RESULTS_900: yes")
