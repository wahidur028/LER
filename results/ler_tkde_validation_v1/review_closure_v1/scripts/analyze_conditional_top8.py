"""Analysis of the pre-registered conditional top-8 control (review_closure_v1/PROTOCOL_conditional_top8.md).
CPU only; reads the one supplementary execution review_closure_v1/conditional_top8 and the cohort-1 backbone.

Arms: A = LER_k2, B = Q_NOLINK (append 2, question-only order), C = Q_TOP8_CONDITIONAL (append the next 4 in
question-only order, 8 passages). Each policy = cohort-1 backbone answers with the trigger answers replaced by the arm.
Primary: A minus C, end-to-end macro F1 (project scorer), all 1,500 keys (non-triggers contribute 0), paired stratified
bootstrap (20,000, seed 20261002). Secondary: A minus B end to end; A minus C and A minus B on trigger macro F1;
per-dataset differences; EM; abstentions; exact/partial/zero; official-scorer sensitivity. Resources reported
separately: repair-only and full-policy tokens, generation calls, cross-encoder pairs, summed request latency.
Intent-to-run: all 473 triggers; incomplete coverage is reported, never dropped silently.

    python tkde_validation/review_closure_v1/analyze_conditional_top8.py
"""
from __future__ import annotations
import json
from collections import Counter
from rc_common import C101, DATASETS, OUT, V, boot, cost_sum, gold, jl, macro, score_all, sha, strip, write_csv, write_json

ARMS = {"A": "LER_k2", "B": "Q_NOLINK", "C": "Q_TOP8_CONDITIONAL"}


def main():
    run = OUT / "conditional_top8"; out = OUT / "conditional_top8_analysis"; problems = []
    man = json.loads((run / "run_manifest.json").read_text())
    B = {(b["dataset"], b["example_id"]): b for b in jl(V / "AV2_AV3/cohort101/backbone.jsonl")}
    if man["inputs"]["backbone"] != sha(V / "AV2_AV3/cohort101/backbone.jsonl"): problems.append("backbone hash differs from the run manifest")
    R = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")}
    trig = {k for k, b in B.items() if b["trigger"]}
    coverage = {"intended_triggers": len(trig), "completed": len(set(R) & trig),
                "missing": sorted(map(list, trig - set(R)))}
    if coverage["completed"] != len(trig): problems.append(f"incomplete coverage: {coverage['completed']}/{len(trig)}")
    Q = jl(run / "requests.jsonl")
    health = {"requests": len(Q), "errors": sum(1 for q in Q if q.get("error")), "done_reasons": dict(Counter(q.get("done_reason") for q in Q)),
              "overflow_risk": sum(1 for q in Q if q.get("context_overflow_risk")),
              "max_prompt_tokens": max((q.get("prompt_eval_count") or 0) for q in Q) if Q else 0,
              "by_arm": dict(Counter(q.get("role") for q in Q))}
    g = gold(C101)
    pol, trig_scores = {}, {}
    for tag, arm in ARMS.items():
        ans = {k: (R[k]["arms"][arm]["answer"] if k in R else b["answer"]) for k, b in B.items()}
        pol[tag] = score_all(g, ans)
        tf = {k: pol[tag]["project"]["_f1"][k] for k in R}; te = {k: pol[tag]["project"]["_em"][k] for k in R}
        c = Counter("abstained" if str(R[k]["arms"][arm]["answer"]).strip().upper() == "NOT_FOUND" else
                    "exact" if te[k] == 1 else "partial" if tf[k] > 0 else "zero" for k in R)
        trig_scores[tag] = {"_f1": tf, "trigger_macro_f1": macro(tf)[1], "trigger_per_dataset_f1": macro(tf)[0],
                            "trigger_macro_em": macro(te)[1], "outcomes": dict(c)}
    contrasts = {
        "PRIMARY A_minus_C_e2e_macro_f1_project": boot(pol["C"]["project"]["_f1"], pol["A"]["project"]["_f1"]),
        "A_minus_B_e2e_macro_f1_project": boot(pol["B"]["project"]["_f1"], pol["A"]["project"]["_f1"]),
        "A_minus_C_e2e_macro_f1_official": boot(pol["C"]["official"]["_f1"], pol["A"]["official"]["_f1"]),
        "A_minus_B_e2e_macro_f1_official": boot(pol["B"]["official"]["_f1"], pol["A"]["official"]["_f1"]),
        "A_minus_C_e2e_macro_em_project": boot(pol["C"]["project"]["_em"], pol["A"]["project"]["_em"]),
        "A_minus_C_trigger_macro_f1": boot(trig_scores["C"]["_f1"], trig_scores["A"]["_f1"]),
        "A_minus_B_trigger_macro_f1": boot(trig_scores["B"]["_f1"], trig_scores["A"]["_f1"]),
        "C_minus_B_trigger_macro_f1": boot(trig_scores["B"]["_f1"], trig_scores["C"]["_f1"])}
    per_ds = {}
    for ds in DATASETS:
        sub = lambda d: {k: v for k, v in d.items() if k[0] == ds}
        per_ds[ds] = {"A_minus_C_e2e": boot(sub(pol["C"]["project"]["_f1"]), sub(pol["A"]["project"]["_f1"])),
                      "A_minus_B_e2e": boot(sub(pol["B"]["project"]["_f1"]), sub(pol["A"]["project"]["_f1"])),
                      "triggers": sum(1 for k in R if k[0] == ds)}
    bb_cost = cost_sum([b["cost"] for b in B.values()])
    res_cost = {}
    for tag, arm in ARMS.items():
        rep = cost_sum([dict(R[k]["arms"][arm]["cost"], ce_pairs=R[k]["arms"][arm].get("ce_pairs", 0)) for k in R])
        full = {f: bb_cost.get(f, 0) + rep.get(f, 0) for f in set(bb_cost) | set(rep)}
        res_cost[tag] = {"repair_only": rep, "repair_only_per_trigger": {f: v / max(1, len(R)) for f, v in rep.items()},
                         "full_policy": full}
    rows = []
    for k in sorted(R):
        row = {"dataset": k[0], "example_id": k[1], "arm_order": "|".join(R[k]["arm_order"])}
        for tag, arm in ARMS.items():
            row[f"{tag}_{arm}_answer"] = R[k]["arms"][arm]["answer"]; row[f"{tag}_f1"] = pol[tag]["project"]["_f1"][k]
            row[f"{tag}_em"] = pol[tag]["project"]["_em"][k]; row[f"{tag}_passages"] = len(R[k]["arms"][arm]["evidence"])
        rows.append(row)
    write_csv(out / "conditional_top8_trigger_scores.csv", rows)
    res = {"definition": __doc__, "protocol": "review_closure_v1/PROTOCOL_conditional_top8.md",
           "protocol_sha256": sha(OUT / "PROTOCOL_conditional_top8.md"), "status": "PASS" if not problems else "CHECK",
           "problems": problems, "run_manifest_fingerprint": man.get("fingerprint"), "model_digest": man.get("model_digest"),
           "coverage": coverage, "request_health": health,
           "end_to_end": {tag: strip(v) for tag, v in pol.items()},
           "trigger_level": {tag: {k: v for k, v in s.items() if not k.startswith("_")} for tag, s in trig_scores.items()},
           "contrasts": contrasts, "per_dataset": per_ds, "costs": {"backbone": bb_cost, **res_cost},
           "reporting_rules": ["An interval including zero establishes no difference (not a tie).",
                               "A positive accuracy difference at greater token cost is a trade-off, not dominance.",
                               "Supplementary execution on exposed cohort-1 triggers; not a new held-out test."]}
    write_json(out / "conditional_top8_comparison.json", res)
    print(json.dumps({"status": res["status"], "problems": problems, "coverage": {k: v for k, v in coverage.items() if k != "missing"},
                      "health": health, "e2e": {t: round(pol[t]["project"]["macro_f1"], 4) for t in ARMS},
                      "trigger": {t: round(trig_scores[t]["trigger_macro_f1"], 4) for t in ARMS},
                      "outcomes": {t: trig_scores[t]["outcomes"] for t in ARMS},
                      "contrasts": {n: (round(c["delta"], 4), [round(x, 4) for x in c["ci95"]]) for n, c in contrasts.items()},
                      "repair_tokens_per_trigger": {t: round(res_cost[t]["repair_only_per_trigger"]["total_tokens"], 1) for t in ARMS},
                      "repair_calls_per_trigger": {t: round(res_cost[t]["repair_only_per_trigger"]["generation_calls"], 3) for t in ARMS}}, indent=1))


if __name__ == "__main__":
    main()
