"""Supplement audit, part 3: explicit mappings for score-derived numbers the automatic matcher could not resolve
(sums, ratios, ranges and differences written in running text or derived table cells), plus design constants and
scoring-independent values. Each RESULT is a function of named stored values returning (A, B); applying it requires
that A, rounded to the printed precision, reproduces the printed number (otherwise it is flagged, never applied).
Line numbers refer to LER_supplementary_oct-26.tex.
"""
from __future__ import annotations

E1 = "existing:E1/cohort{}/scores.json"
FP = "existing:E2/four_policy/analysis/paired_contrasts.csv"
ACS = "existing:E2/four_policy/analysis/across_cohort_summary.csv"
AB = "existing:E5/ablations_c101/scores_arms.json"
KS = "existing:E5/ksweep_c102/scores_arms.json"
E4 = "existing:E5/e4/ircot/scores_e4.json"
E4B = "existing:E5/e4/ours_backbone/scores_uniform.json"
QW = "existing:E5/qwen_c103/ler/scores_compose_LER_k2.json"
E6 = "existing:E6/P{}/scores.json"
JU = "existing:E5/judge/c101/scores_judge.json"
CP = "existing:E7/review_closure_v1/context_policies/context_policy_comparison.json"
C8 = "existing:E7/review_closure_v1/conditional_top8_analysis/conditional_top8_comparison.json"
MD = "existing:E7/review_closure_v1/mechanism/mechanism_by_dataset.csv"
FR = "existing:E7/review_closure_v1/mechanism/factorial_raw.json"
PD = "existing:E3a/root/reports/ler_tkde_validation_v1/AV6/post_queue/ler_minus_pool_per_dataset.json"
SF = "tables_A:s17_results/strict_filter.csv"
CTX = "existing:E5/context/{}/scores_uniform.json"
CMP = "existing:E5/context/ler_on_top4_{}/scores_compose_LER_k{}.json"


def S(g, key): return tuple(sum(g(E1.format(c), key)[i] for c in (101, 102, 103)) for i in (0, 1))
def M(g, key): return tuple(S(g, key)[i] / 3 for i in (0, 1))
def op(f, *xs): return tuple(f(*[x[i] for x in xs]) for i in (0, 1))
def pct(a, b): return op(lambda x, y: 100 * x / y, a, b)
def fpd(cohort, ds, contrast, col): return (FP, f'family=D: per-dataset, exploratory|population=cohort {cohort}, {ds}, 500 questions|contrast={contrast}|metric=e2e_f1::{col}')


TC, OC = "/trigger_conditional/{}/{}", "/outcome_by_class/{}|{}/exact"
R = "RESULT"
OVERRIDES = [
    # --- study registry text
    (257, "0.6268", R, lambda g: M(g, "/end_to_end/LER/project/macro_f1"), "answer-recovery mean LER F1"),
    (258, "0.6243", R, lambda g: g(ACS, "policy=LER::mean_f1"), "four-policy mean LER F1"),
    (708, "0.6000", R, lambda g: g(E1.format(101), "/end_to_end/POOL/project/per_dataset_em/hotpotqa"), "HotpotQA EM (LER and whole pool both 0.6000)"),
    (2726, "+0.0020", R, lambda g: g(FP, "family=B: cohort-specific LER-vs-control (9 contrasts; Bonferroni 99.4444%)|population=cohort 102, 1,500 questions (strata = dataset)|contrast=LER minus Title only|metric=e2e_macro_f1::ci_adj_lo"), "99.44% lower bound"),
    # --- passage-faithful re-evaluation text
    (749, "+0.1235", R, lambda g: M(g, "/contrasts/LER_minus_BACKBONE/project/f1/delta"), "mean L-B over cohorts"),
    (749, "+0.123", R, lambda g: M(g, "/contrasts/LER_minus_BACKBONE/project/f1/delta"), "same, three decimals"),
    (750, "-0.0139", R, lambda g: M(g, "/contrasts/LER_minus_POOL/project/f1/delta"), "mean L-W, project"),
    (750, "-0.0137", R, lambda g: M(g, "/contrasts/LER_minus_POOL/official/f1/delta"), "mean L-W, alternative"),
    (772, "0.0000", "TEXT_CHANGE", lambda g: g(PD, "/101|2wiki/ci95[1]"),
     "Cohort-1 2Wiki L-W upper endpoint is -0.0020 under B, so the interval excludes zero (against LER). Revise L769-772: "
     "'The whole-pool advantage is clearest in MuSiQue (cohorts 2 and 3) and also excludes zero for cohort-1 2WikiMultihopQA "
     "(-0.0170 [-0.0330, -0.0020]); the other HotpotQA and 2WikiMultihopQA intervals include zero.'"),
    # --- visibility-outcome totals and admission text
    (866, "195", R, lambda g: op(lambda a, e: a - e, S(g, TC.format("POOL_MATCHED", "admitted")), S(g, TC.format("POOL_MATCHED", "exact"))), "whole pool answered, not exact"),
    (868, "496", R, lambda g: S(g, TC.format("LER_MATCHED", "exact")), "LER exact total"),
    (869, "162", R, lambda g: op(lambda a, e: a - e, S(g, TC.format("LER_MATCHED", "admitted")), S(g, TC.format("LER_MATCHED", "exact"))), "LER answered, not exact"),
    (904, "496", R, lambda g: S(g, TC.format("LER_MATCHED", "exact")), ""),
    (904, "75.4", R, lambda g: pct(S(g, TC.format("LER_MATCHED", "exact")), S(g, TC.format("LER_MATCHED", "admitted"))), ""),
    (904, "98", R, lambda g: S(g, TC.format("LER_MATCHED", "partial")), ""),
    (904, "14.9", R, lambda g: pct(S(g, TC.format("LER_MATCHED", "partial")), S(g, TC.format("LER_MATCHED", "admitted"))), ""),
    (905, "64", R, lambda g: S(g, TC.format("LER_MATCHED", "zero_f1")), ""),
    (905, "9.7", R, lambda g: pct(S(g, TC.format("LER_MATCHED", "zero_f1")), S(g, TC.format("LER_MATCHED", "admitted"))), ""),
    (905, "552", R, lambda g: S(g, TC.format("POOL_MATCHED", "exact")), ""),
    (905, "88", R, lambda g: S(g, TC.format("POOL_MATCHED", "zero_f1")), ""),
    (906, "11.8", R, lambda g: pct(S(g, TC.format("POOL_MATCHED", "zero_f1")), S(g, TC.format("POOL_MATCHED", "admitted"))), ""),
    (906, "0.417", R, lambda g: M(g, TC.format("LER_MATCHED", "trigger_macro_f1")), "mean trigger macro F1"),
    (906, "0.448", R, lambda g: M(g, TC.format("POOL_MATCHED", "trigger_macro_f1")), ""),
    (933, "83", R, lambda g: S(g, OC.format("LER_MATCHED", "A")), "Class A exact, LER"),
    (933, "71", R, lambda g: S(g, OC.format("POOL_MATCHED", "A")), "Class A exact, whole pool"),
    (934, "481", R, lambda g: S(g, OC.format("POOL_MATCHED", "B")), "Class B exact, whole pool"),
    (934, "413", R, lambda g: S(g, OC.format("LER_MATCHED", "B")), "Class B exact, LER"),
    # --- factorial by dataset (rescored raw keyed records) and ablation text
    *[(line, p2w, R, (lambda arm: lambda g: g(MD, f"source=raw keyed records|arm={arm}|dataset=2wiki::trigger_mean_f1"))(arm), f"{arm} 2Wiki trigger mean")
      for line, arm, p2w in ((1372, "Q_NOLINK", "0.3311"), (1373, "Q_LINK", "0.5407"), (1374, "COND_NOLINK", "0.4285"), (1375, "LER_k2", "0.5347"))],
    *[(line, pm, R, (lambda arm: lambda g: g(AB, f"/arms/{arm}/trigger_macro_f1"))(arm), f"{arm} trigger macro F1")
      for line, arm, pm in ((1372, "Q_NOLINK", "0.2751"), (1373, "Q_LINK", "0.3745"), (1374, "COND_NOLINK", "0.3536"), (1375, "LER_k2", "0.4147"))],
    (1441, "0.1396", R, lambda g: g(FR, "/contrasts_trigger_f1/both (LER_k2 - Q_NOLINK)/macro/delta"), "joint gain"),
    (1441, "0.1779", R, lambda g: op(lambda a, b: a + b, g(FR, "/contrasts_trigger_f1/link_alone (Q_LINK - Q_NOLINK)/macro/delta"),
                                      g(FR, "/contrasts_trigger_f1/conditioning_alone (COND_NOLINK - Q_NOLINK)/macro/delta")), "sum of single-signal gains"),
    (1462, "0.126", R, lambda g: g(AB, "/arms/STAGES12/zero_f1_share_of_admitted"), "preliminary re-reading arm"),
    # --- budget sweep and serving variation
    (1753, "37", R, lambda g: g(KS, "/arms/LER_k4/partial"), ""),
    (1759, "0.4936", R, lambda g: g(KS, "/backbone_end_to_end/project/macro_f1"), ""),
    (1759, "0.6170", R, lambda g: g(KS, "/arms/LER_k2/end_to_end/project/macro_f1"), ""),
    (1759, "0.6220", R, lambda g: g(KS, "/arms/LER_k3/end_to_end/project/macro_f1"), ""),
    (1759, "0.6253", R, lambda g: g(KS, "/arms/LER_k4/end_to_end/project/macro_f1"), ""),
    (1760, "+0.0051", R, lambda g: g(KS, "/arms/LER_k3/e2e_f1_vs_reference/delta"), ""),
    (1761, "-0.0019", R, lambda g: g(KS, "/arms/LER_k3/e2e_f1_vs_reference/ci95[0]"), ""),
    (1761, "+0.0123", R, lambda g: g(KS, "/arms/LER_k3/e2e_f1_vs_reference/ci95[1]"), ""),
    (1761, "+0.0083", R, lambda g: g(KS, "/arms/LER_k4/e2e_f1_vs_reference/delta"), ""),
    (1761, "+0.0006", R, lambda g: g(KS, "/arms/LER_k4/e2e_f1_vs_reference/ci95[0]"), ""),
    (1761, "+0.0162", R, lambda g: g(KS, "/arms/LER_k4/e2e_f1_vs_reference/ci95[1]"), ""),
    (1763, "-0.0306", R, lambda g: g(AB, "/arms/LER_k4/reference_minus_arm_trigger_f1/delta"), "cohort-1 k=2 - k=4"),
    (1763, "-0.0592", R, lambda g: g(AB, "/arms/LER_k4/reference_minus_arm_trigger_f1/ci95[0]"), ""),
    (1763, "-0.0023", R, lambda g: g(AB, "/arms/LER_k4/reference_minus_arm_trigger_f1/ci95[1]"), ""),
    (1765, "0.094", R, lambda g: g(KS, "/arms/LER_k4/zero_f1_share_of_admitted"), ""),
    (1765, "0.061", R, lambda g: g(KS, "/arms/LER_k2/zero_f1_share_of_admitted"), ""),
    (1773, "0.6189", R, lambda g: g(E1.format(102), "/end_to_end/LER/project/macro_f1"), "main evaluation, cohort 2"),
    (1773, "0.6170", R, lambda g: g(KS, "/arms/LER_k2/end_to_end/project/macro_f1"), "sweep k=2, cohort 2"),
    (1773, "0.6219", R, lambda g: g(E1.format(101), "/end_to_end/LER/project/macro_f1"), "main evaluation, cohort 1"),
    (1773, "0.6224", R, lambda g: g(AB, "/arms/LER_k2/end_to_end/project/macro_f1"), "ablation k=2, cohort 1"),
    # --- adapted baselines text
    *[(1901 + i // 2, v, R, (lambda sysk, m: lambda g: g(E4, f"/{sysk}/end_to_end/project/macro_{m}"))(sysk, m), f"{sysk} {m}")
      for i, (sysk, m, v) in enumerate((("ircot", "f1", "0.5943"), ("ircot", "em", "0.5033"), ("adaptive_rag", "f1", "0.5735"), ("adaptive_rag", "em", "0.4800")))],
    (1902, "0.6098", R, lambda g: g(E4, "/search_o1/end_to_end/project/macro_f1"), ""),
    (1902, "0.4767", R, lambda g: g(E4, "/search_o1/end_to_end/project/macro_em"), ""),
    (1903, "0.5420", R, lambda g: g(E4, "/thor/end_to_end/project/macro_f1"), ""),
    (1903, "0.4533", R, lambda g: g(E4, "/thor/end_to_end/project/macro_em"), ""),
    (1903, "0.5161", R, lambda g: g(E4B, "/end_to_end/project/macro_f1"), "RAG baseline (300)"),
    (1903, "0.4200", R, lambda g: g(E4B, "/end_to_end/project/macro_em"), ""),
    (1904, "0.6058", R, lambda g: g(E4, "/ours/end_to_end/project/macro_f1"), ""),
    (1904, "0.5000", R, lambda g: g(E4, "/ours/end_to_end/project/macro_em"), ""),
    *[(1905, v, R, (lambda k: lambda g: g(E4B if k == "bb" else E4, "/end_to_end/official/macro_f1" if k == "bb" else f"/{k}/end_to_end/official/macro_f1"))(k), f"{k} official F1")
      for k, v in (("ircot", "0.5901"), ("adaptive_rag", "0.5694"), ("search_o1", "0.5996"), ("thor", "0.5439"), ("bb", "0.5124"), ("ours", "0.5989"))],
    # --- second reader and open retrieval text
    (2196, "+0.1100", R, lambda g: g(QW, "/e2e_f1_vs_backbone/delta"), "Qwen gain"),
    (2196, "+0.0952", R, lambda g: g(QW, "/e2e_f1_vs_backbone/ci95[0]"), ""),
    (2196, "+0.1250", R, lambda g: g(QW, "/e2e_f1_vs_backbone/ci95[1]"), ""),
    (2198, "+0.1330", R, lambda g: g(E1.format(103), "/contrasts/LER_minus_BACKBONE/project/f1/delta"), "Gemma gain, cohort 3"),
    (2198, "+0.1169", R, lambda g: g(E1.format(103), "/contrasts/LER_minus_BACKBONE/project/f1/ci95[0]"), ""),
    (2198, "+0.1494", R, lambda g: g(E1.format(103), "/contrasts/LER_minus_BACKBONE/project/f1/ci95[1]"), ""),
    *[(2327, v, R, (lambda P, k: lambda g: g(E6.format(P), f"/trigger_conditional/{k}"))(P, k), f"P={P} {k}")
      for P, k, v in (("20", "exact", "41"), ("20", "partial", "17"), ("20", "zero_f1", "21"), ("50", "exact", "60"), ("50", "partial", "31"), ("50", "zero_f1", "25"))],
    *[(2330, v, R, (lambda P, k: lambda g: g(E6.format(P), f"/trigger_conditional/{k}"))(P, k), f"P={P} {k}")
      for P, k, v in (("20", "trigger_macro_f1", "0.1089"), ("20", "trigger_macro_em", "0.0850"), ("50", "trigger_macro_f1", "0.1568"), ("50", "trigger_macro_em", "0.1179"))],
    (2331, "0.1009", R, lambda g: g(E6.format(20), "/trigger_conditional/P2_retrospective_trigger_macro_f1"), ""),
    (2331, "0.1394", R, lambda g: g(E6.format(50), "/trigger_conditional/P2_retrospective_trigger_macro_f1"), ""),
    *[(2333 + (P == "50"), v, R, (lambda P, c: lambda g: g(E6.format(P), f"/outcome_by_class/{c}/exact"))(P, c), f"P={P} class {c} exact")
      for P, c, v in (("20", "A", "12"), ("20", "B", "28"), ("20", "C", "1"), ("50", "A", "11"), ("50", "B", "48"), ("50", "C", "1"))],
    (2340, "152", R, lambda g: g(E1.format(101), TC.format("LER_MATCHED", "exact")), "closed cohort 1"),
    (2340, "25", R, lambda g: g(E1.format(101), TC.format("LER_MATCHED", "partial")), ""),
    (2340, "15", R, lambda g: g(E1.format(101), TC.format("LER_MATCHED", "zero_f1")), ""),
    (2340, "7.8", R, lambda g: pct(g(E1.format(101), TC.format("LER_MATCHED", "zero_f1")), g(E1.format(101), TC.format("LER_MATCHED", "admitted"))), ""),
    (2340, "0.4081", R, lambda g: g(E1.format(101), TC.format("LER_MATCHED", "trigger_macro_f1")), ""),
    (2341, "+0.1121", R, lambda g: g(E1.format(101), "/contrasts/LER_minus_BACKBONE/project/f1/delta"), ""),
    # --- model-judge matrix (benchmark categories change; judge verdicts do not)
    (2474, "145", R, lambda g: g(JU, "/matrix_benchmark_by_judge/exact|yes"), ""),
    (2474, "152", R, lambda g: op(lambda a, b: a + b, g(JU, "/matrix_benchmark_by_judge/exact|yes"), g(JU, "/matrix_benchmark_by_judge/exact|no")), "exact row total (no unclear)"),
    (2475, "23", R, lambda g: g(JU, "/matrix_benchmark_by_judge/partial|yes"), ""),
    (2475, "25", R, lambda g: op(lambda a, b: a + b, g(JU, "/matrix_benchmark_by_judge/partial|yes"), g(JU, "/matrix_benchmark_by_judge/partial|no")), "partial row total"),
    # --- four-policy text
    (2733, "7.84", R, lambda g: op(lambda x: 100 * x, g(FP, "family=A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)|population=aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)|contrast=LER minus Append two|metric=e2e_macro_f1::relative_to_control")), ""),
    (2734, "2.60", R, lambda g: op(lambda x: 100 * x, g(FP, "family=A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)|population=aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)|contrast=LER minus Title only|metric=e2e_macro_f1::relative_to_control")), ""),
    (2734, "1.43", R, lambda g: op(lambda x: 100 * x, g(FP, "family=A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)|population=aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)|contrast=LER minus Append four|metric=e2e_macro_f1::relative_to_control")), ""),
    (2740, "7.85", R, lambda g: op(lambda x: 100 * x, g(ACS, "policy=Append two::mean_of_cohort_relative_improvements_f1")), "mean of cohort relative improvements"),
    (2741, "7.84", R, lambda g: op(lambda x: 100 * x, g(ACS, "policy=Append two::relative_improvement_from_aggregate_means_f1")), "main-paper value; now 7.75 in the main text"),
    (2742, "8.79", R, lambda g: op(lambda x: 100 * x, g(FP, "family=A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)|population=aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)|contrast=LER minus Append two|metric=e2e_macro_em::relative_to_control")), ""),
    (2787, "+0.0211", R, lambda g: g(*fpd(101, "musique", "LER minus Title only", "delta")), ""),
    (2789, "-0.0020", R, lambda g: g(*fpd(102, "hotpotqa", "LER minus Append four", "delta")), ""),
    (2790, "+0.0223", R, lambda g: g(*fpd(102, "2wiki", "LER minus Title only", "ci95_hi")), ""),
    (3015, "+0.0158", R, lambda g: g(FP, "family=A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)|population=aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)|contrast=LER minus Title only|metric=e2e_macro_f1::delta"), "full-sample value"),
    # --- uniform context study text
    (3149, "0.0027", R, lambda g: op(lambda *x: max(x) - min(x), *[g(CTX.format(n), "/end_to_end/project/macro_f1") for n in ("top4_ctx4096", "top4_shipped", "top4_ctx131072")]), "F1 span of the three served windows"),
    (3151, "0.5845", R, lambda g: g(CTX.format("top8_shipped"), "/end_to_end/project/macro_f1"), "also top10_shipped"),
    (3152, "0.5827", R, lambda g: g(CTX.format("top10_cap25"), "/end_to_end/project/macro_f1"), ""),
    (3153, "0.3602", R, lambda g: g(CTX.format("all_shipped"), "/end_to_end/project/macro_f1"), ""),
    (3153, "0.6093", R, lambda g: g(CTX.format("all_cap25"), "/end_to_end/project/macro_f1"), ""),
    (3153, "+0.2491", R, lambda g: op(lambda a, b: a - b, g(CTX.format("all_cap25"), "/end_to_end/project/macro_f1"), g(CTX.format("all_shipped"), "/end_to_end/project/macro_f1")), ""),
    (3154, "0.6267", R, lambda g: g(CTX.format("all_unconstrained"), "/end_to_end/project/macro_f1"), ""),
    (3154, "+0.2665", R, lambda g: op(lambda a, b: a - b, g(CTX.format("all_unconstrained"), "/end_to_end/project/macro_f1"), g(CTX.format("all_shipped"), "/end_to_end/project/macro_f1")), ""),
    (3158, "0.5986", R, lambda g: op(lambda *x: min(x), *[g(CTX.format(n), "/end_to_end/project/macro_f1") for n in ("all_cap25", "all_cap25_gold_first", "all_cap25_gold_last", "all_cap25_random")]), "position range, low"),
    (3159, "-0.6093", R, lambda g: op(lambda *x: -max(x), *[g(CTX.format(n), "/end_to_end/project/macro_f1") for n in ("all_cap25", "all_cap25_gold_first", "all_cap25_gold_last", "all_cap25_random")]), "position range, high"),
    # --- paired uniform top-eight comparison
    (3171, "-0.0098", R, lambda g: g(CP, "/primary_LER_minus_top8_project_f1/delta"), ""),
    (3171, "-0.0433", R, lambda g: g(CP, "/primary_LER_minus_top8_project_f1/ci95[0]"), ""),
    (3172, "+0.0233", R, lambda g: g(CP, "/primary_LER_minus_top8_project_f1/ci95[1]"), ""),
    (3172, "-0.0090", R, lambda g: g(CP, "/sensitivity_official_f1/delta"), ""),
    (3172, "-0.0418", R, lambda g: g(CP, "/sensitivity_official_f1/ci95[0]"), ""),
    (3172, "+0.0235", R, lambda g: g(CP, "/sensitivity_official_f1/ci95[1]"), ""),
    (3173, "-0.0100", R, lambda g: g(CP, "/LER_minus_top8_project_em/delta"), "EM"),
    *[(3182 + (ds != "hotpotqa"), v, R, (lambda ds, k: lambda g: g(CP, f"/per_dataset/{ds}/LER_minus_top8/{k}"))(ds, k), f"{ds}")
      for ds, k, v in (("hotpotqa", "delta", "-0.0229"), ("hotpotqa", "ci95[0]", "-0.0688"), ("hotpotqa", "ci95[1]", "+0.0198"),
                       ("2wiki", "delta", "+0.0063"), ("2wiki", "ci95[0]", "-0.0353"), ("2wiki", "ci95[1]", "+0.0500"))],
    (3189, "four", "TEXT_CHANGE", lambda g: g(CP, "/commitment_changes_under_top8/f1_up"),
     "Commitment changes under uniform K=8: 'four other answers gain F1' becomes three, and 'one other loses F1' becomes two (L3188-3189)."),
    (3197, "0.6124", R, lambda g: g(CP, "/scores/gated_top8/project/macro_f1"), "offline composition"),
    # --- conditional top-8 control formula (supplementary conditional-expansion table note)
    (3282, "0.6248749476", R, lambda g: g(C8, "/end_to_end/A/project/macro_f1"), ""),
    (3282, "0.6103464982", R, lambda g: g(C8, "/end_to_end/C/project/macro_f1"), ""),
    (3283, "2.38", R, lambda g: op(lambda a, c: 100 * (a - c) / c, g(C8, "/end_to_end/A/project/macro_f1"), g(C8, "/end_to_end/C/project/macro_f1")), "relative F1 gain A over C"),
    # --- marginal-token share and aggregate-cost text
    (3549, "67", R, lambda g: op(lambda *x: 100 * min(x), *[op(lambda l, w: l / w, g(E1.format(c), "/costs/per_policy_total/LER/marginal_tokens_per_extra_exact_vs_backbone"),
                                                                 g(E1.format(c), "/costs/per_policy_total/POOL/marginal_tokens_per_extra_exact_vs_backbone")) for c in (101, 102, 103)]), "range low"),
    (3549, "-70", R, lambda g: op(lambda *x: -100 * max(x), *[op(lambda l, w: l / w, g(E1.format(c), "/costs/per_policy_total/LER/marginal_tokens_per_extra_exact_vs_backbone"),
                                                                   g(E1.format(c), "/costs/per_policy_total/POOL/marginal_tokens_per_extra_exact_vs_backbone")) for c in (101, 102, 103)]), "range high (printed '--70')"),
    (3668, "+0.1003", R, lambda g: g(CMP.format("unconstrained", 2), "/e2e_f1_vs_backbone/delta"), ""),
    (3669, "+0.0687", R, lambda g: g(CMP.format("unconstrained", 2), "/e2e_f1_vs_backbone/ci95[0]"), ""),
    (3669, "+0.1343", R, lambda g: g(CMP.format("unconstrained", 2), "/e2e_f1_vs_backbone/ci95[1]"), ""),
    (3669, "+0.1104", R, lambda g: g(CMP.format("unconstrained", 4), "/e2e_f1_vs_backbone/delta"), ""),
    (3670, "+0.0769", R, lambda g: g(CMP.format("unconstrained", 4), "/e2e_f1_vs_backbone/ci95[0]"), ""),
    (3670, "+0.1458", R, lambda g: g(CMP.format("unconstrained", 4), "/e2e_f1_vs_backbone/ci95[1]"), ""),
    (3671, "0.6267", R, lambda g: g(CTX.format("top16_unconstrained"), "/end_to_end/project/macro_f1"), "also whole pool U"),
    (3671, "0.6118", R, lambda g: g(CMP.format("unconstrained", 2), "/end_to_end/project/macro_f1"), ""),
    (3680, "0.6216", R, lambda g: g(CTX.format("top8_unconstrained"), "/end_to_end/project/macro_f1"), ""),
    (3681, "0.6118", R, lambda g: g(CMP.format("unconstrained", 2), "/end_to_end/project/macro_f1"), ""),
    (3683, "-0.0098", R, lambda g: g(CP, "/primary_LER_minus_top8_project_f1/delta"), ""),
    (3684, "-0.0433", R, lambda g: g(CP, "/primary_LER_minus_top8_project_f1/ci95[0]"), ""),
    (3684, "+0.0233", R, lambda g: g(CP, "/primary_LER_minus_top8_project_f1/ci95[1]"), ""),
    # --- retrospective acceptance (P2) text
    (5089, "485", R, lambda g: g(SF, "population=full|policy=LER::p1_new_exact"), ""),
    (5089, "75.08", R, lambda g: op(lambda x: 100 * x, g(SF, "population=full|policy=LER::p1_new_exact_precision_pooled")), ""),
    (5090, "448", R, lambda g: g(SF, "population=full|policy=LER::p2_kept_new_exact"), ""),
    (5090, "75.68", R, lambda g: op(lambda x: 100 * x, g(SF, "population=full|policy=LER::p2_new_exact_precision_pooled")), ""),
    (5091, "0.6243", R, lambda g: g(SF, "population=full|policy=LER::p1_macro_f1"), ""),
    (5091, "0.6149", R, lambda g: g(SF, "population=full|policy=LER::p2_macro_f1"), ""),
    (5092, "37", R, lambda g: g(SF, "population=full|policy=LER::dropped_exact"), ""),
    (5092, "17", R, lambda g: g(SF, "population=full|policy=LER::dropped_nonexact"), ""),
]

# aggregate-cost table rows: Exact, Tok./exact and Tok./extra exact (U rows; reference = unconstrained K=4)
_AGG = {3654: CTX.format("all_unconstrained"), 3655: CTX.format("top16_unconstrained"), 3656: CMP.format("unconstrained", 4),
        3657: CTX.format("top8_unconstrained"), 3658: CMP.format("unconstrained", 2), 3659: CMP.format("shipped", 2),
        3660: CTX.format("top8_shipped"), 3661: CTX.format("top4_shipped"), 3662: CTX.format("top4_unconstrained"), 3663: CTX.format("all_shipped")}
_REF = CTX.format("top4_unconstrained")


def agg_rows(cells_by_line: dict) -> list:
    """cells_by_line: line -> {cell index: printed}. Columns: 3 Exact, 8 Tok./exact, 9 Tok./extra exact."""
    out = []
    for line, f in _AGG.items():
        c = cells_by_line.get(line, {})
        ex = lambda g, f=f: g(f, "/end_to_end/exact_answers"); tok = lambda g, f=f: g(f, "/costs/total_tokens")
        tpe = lambda g, ex=ex, tok=tok: op(lambda t, e: t / e, tok(g), ex(g))
        tpx = lambda g, ex=ex, tok=tok: op(lambda t, e, tr, er: (t - tr) / (e - er), tok(g), ex(g), g(_REF, "/costs/total_tokens"), g(_REF, "/end_to_end/exact_answers"))
        if 3 in c: out.append((line, c[3], R, ex, "aggregate table: Exact"))
        if 8 in c: out.append((line, c[8], R, tpe, "aggregate table: tokens per exact"))
        if 9 in c: out.append((line, c[9], R, tpx, "aggregate table: tokens per extra exact (reference: unconstrained K=4)"))
    return out


# design constants and scoring-independent values that the matcher could not resolve (no replacement)
CONSTANT_VALUES = {"20,000", "95", "99.7917", "500", "1,500", "4,500", "300", "329", "100", "8,192", "6,000", "3.5", "4,096", "32,768", "131,072",
                   "0.5", "1,800", "2,838", "60", "483", "529", "1,056", "1,462", "24", "45", "61"}
INDEPENDENT_LINES = {3512, 3513, 3514, 909, 961, 963, 1771, 1772, 1774, 1775, 1776, 1777, 1778, 1906, 1917, 1919, 1928, 1999, 2002, 2004, 2009, 2011, 2054, 2055, 2057,
                     2065, 2066, 2202, 2203, 2205, 2326, 2329, 2331, 2335, 2339, 2345, 2346, 2347, 2913, 3163, 3478, 3479, 3492, 3519, 3522, 3672, 3673, 3693}
INDEPENDENT_TABLES = {"tab:v2-taxonomy", "tab:v2-taxonomy-ds", "tab:v2-costs", "tab:v2-mechanism", "tab:v2-visibility", "tab:resources", "tab:four-policy-profiles",
                      "tab:four-policy-resources", "tab:four-policy-timing", "tab:four-policy-full-cost", "tab:e4cost",
                      "tab:v2-trace", "tab:four-policy-trace", "tab:four-policy-raw-trace", "tab:reader-contract", "tab:components", "tab:study-registry",
                      "tab:supp-dataset-statistics", "tab:baseline-contract", "tab:related", "tab:evidence-guide", "tab:microlen", "tab:microctx",
                      "tab:judgefn", "tab:judgeexact", "tab:e3tax"}

# reviewed after matching: these strings are design levels wherever they occur (coincidental matches overruled)
ALWAYS_CONSTANT = {"98.3333", "98.33", "99.4444", "99.44", "97.5", "99.7917", "20,000", "20261002", "20261021", "20261022", "20260923"}
# reviewed lines whose numbers are metadata, constants, or scoring-independent counts/resources (overrule coincidental matches;
# explicit overrides on the same line still apply)
FORCE_LINES = {
    **{l: "UNCHANGED_INDEPENDENT" for l in (142, 145, 152, 153, 155, 161, 162, 167, 171, 180, 186, 191, 216, 217, 218, 219, 224, 238, 239, 240, 242,
                                           353, 368, 374, 396, 417, 420, 424, 425, 435, 443, 444, 447, 467, 468, 488, 489, 490, 516, 517, 545, 595, 596,
                                           616, 622, 623, 1201, 1202, 1203, 1204, 1207, 1764, 1906, 1928, 1929, 1972, 1977, 2312, 2313, 2314, 2316, 2317,
                                           2318, 2327, 1778, 1780, 3193, 3287, 3290, 3479, 3481, 3492, 3493, 3496, 3524, 3776, 3794, 3795, 3874, 3908, 3916, 3936,
                                           3939, 4228, 4229, 4262, 4280, 4289, 4340, 4341, 4475, 4488, 4491, 4495, 4499, 4500, 4508, 4511, 4519)},
    **{l: "CONSTANT" for l in (356, 357, 527, 529, 535, 540, 1189, 1354, 2659, 2700, 2718, 2924, 2976, 3047, 3174, 3284, 3301, 3319, 3571, 4932)},
}
FORCE_CELLS = {"tab:v2-cost-totals": {1, 2, 3, 5, 6}}     # tokens, extra tokens per question, baseline calls (exact counts are cell 4)


# ---- explicit per-cell mappings for tables where several records share the same A value
CTX_ROWS = {
    "tab:window": [("4{,}096", "top4_ctx4096"), ("32{,}768", "top4_shipped"), ("131{,}072", "top4_ctx131072")],
    "tab:constraints": [("As shipped", "all_shipped"), ("Document cap", "all_cap25"), ("no sentence filter", "all_cap25_nofilter"),
                        ("candidate spans", "all_cap25_spans200"), ("simple prompt", "all_cap25_simpleprompt"), ("All constraints removed", "all_unconstrained")],
    "tab:position": [("Pool order", "all_cap25"), ("Gold documents first", "all_cap25_gold_first"), ("Gold documents last", "all_cap25_gold_last"),
                     ("Random order", "all_cap25_random")],
    "tab:ksweepclean": [("$K=4$, unconstrained", "top4_unconstrained"), ("$K=8$, unconstrained", "top8_unconstrained"), ("$K=16$, unconstrained", "top16_unconstrained"),
                        ("Whole pool, unconstrained", "all_unconstrained"), ("$K=10$, cap 25", "top10_cap25"), ("$K=4$ as shipped", "top4_shipped"), ("$K=8$ as shipped", "top8_shipped")],
    "tab:e1": [("Whole pool, pool order", "all_shipped"), ("Rerank $K=2$", "top2_shipped"), ("RAG baseline ($K=4$)", "top4_shipped"), ("Rerank $K=6$", "top6_shipped"),
               ("Rerank $K=8$", "top8_shipped"), ("Rerank $K=10$", "top10_shipped"), ("\\LER{} $k=2$", ("shipped", 2)), ("\\LER{} $k=4$", ("shipped", 4))],
}
FAM_A = "family=A: aggregate LER-vs-control (3 contrasts; Bonferroni 98.3333%)|population=aggregate 4,500 questions (strata = cohort x dataset, 9, equal weight)"
FAM_B = "family=B: cohort-specific LER-vs-control (9 contrasts; Bonferroni 99.4444%)|population=cohort {}, 1,500 questions (strata = dataset)"
FAM_T = "family=secondary: trigger-level|population=cohort {}, {} triggers (strata = dataset)"
CTRL = {"Append 2": "Append two", "Append 4": "Append four", "Title only": "Title only"}
DSK = {"HotpotQA": "hotpotqa", "2WikiMultihopQA": "2wiki", "MuSiQue": "musique"}
NTRIG = {101: 473, 102: 496, 103: 493}


def _cells(N, label):
    rows = {}
    for n in N:
        if n["label"] == label and not n["historical"]: rows.setdefault(n["line"], {"text": n["text"], "cells": {}})["cells"].setdefault(n["cell"], []).append(n["printed"])
    return rows


def table_rows(N) -> list:
    out = []
    for label, pats in CTX_ROWS.items():
        for line, r in _cells(N, label).items():
            hit = [f for p_, f in pats if r["text"].startswith(p_) or p_ in r["text"].split("&")[0]]
            if len(hit) != 1: continue
            f = CMP.format(*hit[0]) if isinstance(hit[0], tuple) else CTX.format(hit[0])
            for cell, m in ((1, "macro_f1"), (2, "macro_em")):
                for p_ in r["cells"].get(cell, [])[:1]:
                    out.append((line, p_, R, (lambda f, m: lambda g: g(f, f"/end_to_end/project/{m}"))(f, m), f"{label}: {f.split('/')[-2]} {m}"))
    for line, r in _cells(N, "tab:four-policy-aggregate").items():
        ctl = next((v for k, v in CTRL.items() if r["text"].startswith(k)), None)
        if not ctl: continue
        key = lambda col, met="e2e_macro_f1", ctl=ctl: f"{FAM_A}|contrast=LER minus {ctl}|metric={met}::{col}"
        spec = {1: [key("delta"), key("ci95_lo"), key("ci95_hi")], 2: [key("ci_adj_lo"), key("ci_adj_hi")], 3: ["REL"],
                4: [key("delta", "e2e_macro_em"), key("ci95_lo", "e2e_macro_em"), key("ci95_hi", "e2e_macro_em")]}
        for cell, ks in spec.items():
            for p_, k in zip(r["cells"].get(cell, []), ks):
                fn = (lambda k: lambda g: g(FP, k))(k) if k != "REL" else (lambda ctl: lambda g: op(lambda x: 100 * x, g(FP, f"{FAM_A}|contrast=LER minus {ctl}|metric=e2e_macro_f1::relative_to_control")))(ctl)
                out.append((line, p_, R, fn, f"four-policy aggregate, LER minus {ctl}"))
    for line, r in _cells(N, "tab:four-policy-cohort-contrasts").items():
        parts = [x.strip() for x in r["text"].split("&")]
        if len(parts) < 3 or parts[0] not in ("1", "2", "3") or parts[1] not in CTRL: continue
        c, ctl = 100 + int(parts[0]), CTRL[parts[1]]
        fb = lambda col, c=c, ctl=ctl: f"{FAM_B.format(c)}|contrast=LER minus {ctl}|metric=e2e_macro_f1::{col}"
        ft = lambda col, c=c, ctl=ctl: f"{FAM_T.format(c, NTRIG[c])}|contrast=LER minus {ctl}|metric=trigger_macro_f1::{col}"
        spec = {2: [fb("delta"), fb("ci95_lo"), fb("ci95_hi")], 3: [fb("ci_adj_lo"), fb("ci_adj_hi")], 4: [ft("delta"), ft("ci95_lo"), ft("ci95_hi")]}
        for cell, ks in spec.items():
            for p_, k in zip(r["cells"].get(cell, []), ks):
                out.append((line, p_, R, (lambda k: lambda g: g(FP, k))(k), f"four-policy cohort {c}, LER minus {ctl}"))
    for line, r in _cells(N, "tab:four-policy-dataset-contrasts").items():
        parts = [x.strip() for x in r["text"].split("&")]
        if len(parts) < 3 or parts[0] not in ("1", "2", "3") or parts[1] not in DSK: continue
        c, ds = 100 + int(parts[0]), DSK[parts[1]]
        for cell, ctl in ((2, "Append two"), (3, "Append four"), (4, "Title only")):
            for p_, col in zip(r["cells"].get(cell, []), ("delta", "ci95_lo", "ci95_hi")):
                out.append((line, p_, R, (lambda a: lambda g: g(*a))(fpd(c, ds, f"LER minus {ctl}", col)), f"four-policy cohort {c} {ds}, LER minus {ctl}"))
    return out
