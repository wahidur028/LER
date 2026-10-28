"""Closure item 1(a): recompute the exploratory factorial interaction contrast and its 2WikiMultihopQA subgroup
from the original factorial population (FULL_V2/ablations_c101: cohort 1, 473 RAG-baseline abstentions, one interleaved
execution; arms Q_NOLINK, Q_LINK, COND_NOLINK, LER_k2), the original response records, the original contrast definition
    I_q = F1(LER_k2) - F1(COND_NOLINK) - F1(Q_LINK) + F1(Q_NOLINK)      (trigger F1; NOT_FOUND scores 0)
and the original bootstrap settings (paired question bootstrap, 20,000 replicates, random.Random(20261002), index quantiles).
Macro: equal weights over the three dataset strata (2wiki, hotpotqa, musique in sorted-key order). Subgroup: one stratum.
Scoring: variant B (project normaliser + official 2Wiki aliases/demonyms) = the primary manuscript scoring; variant A for reference.

    python verify_interaction_2wiki.py [--root ROOT]  -> outputs/interaction_2wiki.json, outputs/rows/interaction_rows.csv
"""
from closure_common import *

PRINTED = {"macro": ("-0.0383", "-0.0815", "+0.0058"), "2wiki": ("-0.1033", "-0.1789", "-0.0289")}
ARMS = ("Q_NOLINK", "Q_LINK", "COND_NOLINK", "LER_k2")


def main():
    a = args(); V, GoldV2, nf, scorer = setup(a.root)
    src = V / "FULL_V2/ablations_c101/repair.jsonl"; files = cohort_files(a.root, "101")
    require([src, V / "alias_sensitivity_v1/mapping/alias_refs.json", *files.values()])
    R = {(r["dataset"], r["example_id"]): r for r in jl(src)}
    assert len(R) == 473, len(R)
    out = {"definition": __doc__, "triggers": len(R), "per_dataset_n": {ds: sum(1 for k in R if k[0] == ds) for ds in DS}, "variants": {}}
    rows = []
    for variant, al in (("B", True), ("A", False)):
        g = gold(V, GoldV2, files, aliases=al)
        f1 = {x: {} for x in ARMS}
        for k, r in R.items():
            for x in ARMS: f1[x][k] = g.score(k, r["arms"][x]["answer"], "project")[1]
        inter = {k: f1["LER_k2"][k] - f1["COND_NOLINK"][k] - f1["Q_LINK"][k] + f1["Q_NOLINK"][k] for k in R}
        res = {"macro": boot({k: 0.0 for k in R}, inter, reps=a.reps)}
        for ds in DS: res[ds] = boot({k: 0.0 for k in R if k[0] == ds}, {k: v for k, v in inter.items() if k[0] == ds}, reps=a.reps)
        res["arm_trigger_macro_f1"] = {x: macro(f1[x])[1] for x in ARMS}
        res["arm_2wiki_mean_f1"] = {x: mean(v for k, v in f1[x].items() if k[0] == "2wiki") for x in ARMS}
        out["variants"][variant] = res
        for k in sorted(R):
            rows.append({"variant": variant, "cohort": 101, "dataset": k[0], "example_id": k[1], **{f"f1_{x}": round(f1[x][k], 6) for x in ARMS}, "interaction": round(inter[k], 6)})
    B = out["variants"]["B"]
    out["comparison_with_supplement_L1467_1469"] = {
        "macro": {"printed": PRINTED["macro"], "recomputed_B": [f"{B['macro']['delta']:+.4f}", f"{B['macro']['ci95'][0]:+.4f}", f"{B['macro']['ci95'][1]:+.4f}"]},
        "2wiki": {"printed": PRINTED["2wiki"], "recomputed_B": [f"{B['2wiki']['delta']:+.4f}", f"{B['2wiki']['ci95'][0]:+.4f}", f"{B['2wiki']['ci95'][1]:+.4f}"]}}
    out["A_equals_B"] = {s: abs(out["variants"]["A"][s]["delta"] - B[s]["delta"]) < 1e-12 and out["variants"]["A"][s]["ci95"] == B[s]["ci95"] for s in ("macro", "2wiki", "hotpotqa", "musique")}
    chg = [r for r in rows if r["variant"] == "B" and r["dataset"] == "2wiki"]
    A2 = {(r["example_id"]): r for r in rows if r["variant"] == "A" and r["dataset"] == "2wiki"}
    out["2wiki_questions_with_any_arm_score_change_A_to_B"] = sum(1 for r in chg if any(abs(r[f"f1_{x}"] - A2[r["example_id"]][f"f1_{x}"]) > 1e-9 for x in ARMS))
    out["2wiki_questions_with_interaction_change_A_to_B"] = sum(1 for r in chg if abs(r["interaction"] - A2[r["example_id"]]["interaction"]) > 1e-9)
    out["settings"] = {"replicates": a.reps, "seed": SEED, "confidence": "95% (unadjusted, exploratory)", "quantile_rule": "index int(0.025*(n-1)), int(0.975*(n-1)) on sorted replicates",
                       "question_key_order": "sorted (dataset, example_id)", "stratum_weights": {"macro": "equal over 3 datasets", "2wiki": "single stratum"}, "scoring": "score_v2.GoldV2.score(project) + alias_refs.json (variant B)"}
    out["meta"] = meta(__file__, [src, V / "alias_sensitivity_v1/mapping/alias_refs.json", *files.values(), scorer])
    (OUT / "rows").mkdir(exist_ok=True); write_csv(OUT / "rows/interaction_rows.csv", rows); write_json(OUT / "interaction_2wiki.json", out)
    print(json.dumps(out["comparison_with_supplement_L1467_1469"], indent=1)); print("A==B:", out["A_equals_B"])


if __name__ == "__main__": main()
