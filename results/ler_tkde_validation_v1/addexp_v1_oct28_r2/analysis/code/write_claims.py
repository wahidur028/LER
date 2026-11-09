"""Top-level PRIMARY_CONTRASTS.csv and RESULT_TO_CLAIM.csv, built from saved analysis outputs."""
from __future__ import annotations
import csv, json
from pathlib import Path
C = Path(__file__).resolve().parents[2]
B = json.load(open(C / "analysis/B/results.json"))["contrasts"]["f1"]
SCORER_ROLE = {"B": "primary", "D": "sensitivity"}
FIVE = set(json.load(open(C / "analysis/B/results.json"))["primary_family"]["contrasts"])
with (C / "PRIMARY_CONTRASTS.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["variant", "contrast", "family", "metric", "delta", "ci95_lo", "ci95_hi", "bonf_lo", "bonf_hi", "bonf_level", "replicates_crossing_zero_p", "p_bonferroni", "n", "scorer_role", "bonf_status"])
    for v in "BD":
        r = json.load(open(C / f"analysis/{v}/results.json"))["contrasts"]
        for metric in ("f1", "em"):
            for n, x in r[metric].items():
                show = n in FIVE     # same cells as the original file; only variant B F1 rows are primary (x["family"])
                w.writerow([v, n, x["family"], metric, x["delta"], *x["ci95"], *(x["ci_bonferroni"] if show else ("", "")), x["bonferroni_level"] if show else "", x["p_two_sided_boot"], x["p_bonferroni"] if show else "", x["n"], SCORER_ROLE[v], x["bonferroni_status"] if show else "not_reported_nominal_only"])
def e(n): x = B[n]; return f"{x['delta']:+.4f}; 95% [{x['ci95'][0]:+.4f}, {x['ci95'][1]:+.4f}]; Bonferroni [{x['ci_bonferroni'][0]:+.4f}, {x['ci_bonferroni'][1]:+.4f}]"
def n(n_): x = B[n_]; return f"{x['delta']:+.4f}; 95% [{x['ci95'][0]:+.4f}, {x['ci95'][1]:+.4f}]"
P12, P3 = "4,500 questions; 1,462 abstentions repaired; 3 executions", "S5 300 questions; 3 executions (identical answers)"
SEC = "analysis/secondary"
rows = [
 ("LER has higher end-to-end macro F1 than the ICR-Q adaptation under the matched budget.", P12, "macro F1 difference", "S_LER - S_ICR_Q", "Bonferroni m=5", "PRIMARY_CONTRASTS.csv LER_minus_ICRQ: " + e("LER_minus_ICRQ"), "supported"),
 ("The result establishes that LER beats in-context reranking in general.", P12, "macro F1 difference", "S_LER - S_ICR_Q", "none", "ICR-Q is one adaptation on the Gemma 4 E4B reader model; ledger ICR-01..17", "uncertain"),
 ("ICR-Q differs from Append two.", P12, "macro F1 difference", "S_ICR_Q - S_APPEND2", "nominal (secondary)", "PRIMARY_CONTRASTS.csv ICRQ_minus_Append2: " + n("ICRQ_minus_Append2"), "uncertain"),
 ("LER exceeds Append two under the matched budget (replication of 0.0455).", P12, "macro F1 difference", "S_LER - S_APPEND2", "nominal (replication reference)", "PRIMARY_CONTRASTS.csv d_full_LER_minus_Append2: " + n("d_full_LER_minus_Append2"), "supported"),
 ("Evidence conditioning keeps a benefit when titles and metadata are removed from selector inputs.", P12, "macro F1 difference", "T_COND - T_QONLY", "Bonferroni m=5", "PRIMARY_CONTRASTS.csv d_removed: " + e("d_removed"), "supported"),
 ("LER's selection benefit does not depend on title metadata.", P12, "change in macro F1 difference", "d_removed - d_full", "Bonferroni m=5", "PRIMARY_CONTRASTS.csv change: " + e("change"), "contradicted"),
 ("The title sensitivity shows LER works on non-Wikipedia documents.", P12, "none", "none", "none", "All three benchmarks are Wikipedia-derived; not tested", "uncertain"),
 ("LER has higher macro F1 than Iter-RetGen T=2.", P3, "macro F1 difference", "LER - IRG_T2", "Bonferroni m=5", "PRIMARY_CONTRASTS.csv LER_minus_IRG_T2: " + e("LER_minus_IRG_T2"), "contradicted"),
 ("Iter-RetGen T=2 has higher macro F1 than LER.", P3, "macro F1 difference", "IRG_T2 - LER", "Bonferroni m=5", "Same contrast; nominal interval excludes zero, Bonferroni interval includes it", "uncertain"),
 ("LER and Iter-RetGen T=3 differ in macro F1.", P3, "macro F1 difference", "LER - IRG_T3", "Bonferroni m=5", "PRIMARY_CONTRASTS.csv LER_minus_IRG_T3: " + e("LER_minus_IRG_T3"), "uncertain"),
 ("LER and Iter-RetGen are equivalent in accuracy.", P3, "none", "none", "none", "Intervals including zero do not show equivalence", "uncertain"),
 ("LER exceeds Iter-RetGen T=1.", P3, "macro F1 difference", "LER - IRG_T1", "nominal (secondary)", "PRIMARY_CONTRASTS.csv LER_minus_IRG_T1: " + n("LER_minus_IRG_T1"), "uncertain"),
 ("A second iteration improves Iter-RetGen over the first.", P3, "macro F1 difference", "IRG_T2 - IRG_T1", "nominal (secondary)", "PRIMARY_CONTRASTS.csv IRG_T2_minus_T1: " + n("IRG_T2_minus_T1"), "supported"),
 ("A third iteration improves Iter-RetGen further.", P3, "macro F1 difference", "IRG_T3 - IRG_T2", "nominal (secondary)", "PRIMARY_CONTRASTS.csv IRG_T3_minus_T2: " + n("IRG_T3_minus_T2"), "contradicted"),
 ("LER uses fewer reader tokens per question than Iter-RetGen at T=1, 2 and 3.", P3, "mean tokens per question", "LER vs IRG endpoints", "descriptive", f"{SEC}/resources_study3.csv: LER 2,435; T1 3,428; T2 6,752; T3 10,091", "supported"),
 ("LER uses fewer reader calls than Iter-RetGen T=1.", P3, "mean calls per question", "LER - IRG_T1", "descriptive", f"{SEC}/resource_differences.csv: +0.77 [+0.63, +0.90]", "contradicted"),
 ("LER is faster than Iter-RetGen T=2 and T=3.", P3, "mean measured latency per question, warm service, including cross-encoder", "LER - IRG", "descriptive", f"{SEC}/resource_differences.csv: T2 -0.89 s [-1.62, -0.16]; T3 -5.61 s [-6.36, -4.86]", "supported"),
 ("LER is faster than Iter-RetGen T=1.", P3, "mean measured latency per question", "LER - IRG_T1", "descriptive", f"{SEC}/resource_differences.csv: +3.72 s [+2.98, +4.46]", "contradicted"),
 ("Among the matched selectors LER has the lowest repair latency and reader tokens per abstention.", "1,462 abstentions; 3 executions", "mean per abstention", "S_LER vs other arms", "descriptive", f"{SEC}/resources_study12.csv, resource_differences.csv; ICR-Q also needs a 16 GB selector model", "supported"),
 ("Class B carries the new selector and title contrasts.", "1,056 Class-B abstentions", "within-class macro F1", "3 class contrasts", "Bonferroni m=6, family enumerated after primary results", f"{SEC}/class_contrasts.csv; {SEC}/class_contributions.csv", "supported"),
 ("Selection has an effect in Class A.", "406 Class-A abstentions", "within-class macro F1", "3 class contrasts", "Bonferroni m=6, family enumerated after primary results", f"{SEC}/class_contrasts.csv: all Bonferroni intervals include zero", "uncertain"),
 ("LER's advantages persist after excluding 2Wiki bridge-comparison questions.", "4,171 of 4,500 questions", "macro F1 difference", "Study 1/2 contrasts", "Bonferroni m=5, sensitivity", f"{SEC}/bridge_exclusion.csv: LER-ICR-Q +0.0289; d_removed +0.0135; change -0.0098", "supported"),
 ("Three executions measure between-session variation in Study 3.", P3, "none", "fresh vs archived LER", "descriptive", f"{SEC}/determinism.csv, s5_archived_vs_fresh.txt, s5_runner_comparison.json: 31/300 answers differ from the archived run, F1 0.6262 vs 0.6104; runner equivalence is unverified, so the difference is not attributed to sessions", "uncertain"),
]
with (C / "RESULT_TO_CLAIM.csv").open("w", newline="") as f:
    w = csv.writer(f); w.writerow(["statement", "population", "estimand", "comparison", "adjustment", "source_field", "status"]); w.writerows(rows)
print(len(rows), "claims")
