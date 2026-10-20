"""Analysis of the pre-registered confirmation on cohorts 2 and 3 (review_closure_v1/confirm/PROTOCOL_confirmation_
cohorts_2_3.md). CPU only; reads the recorded execution blocks and the frozen cohort backbones.

Per cohort: arms LER (LER_k2), Append two (Q_NOLINK), Title only (LINK_ONLY); three counterbalanced execution blocks.
Policy = recorded backbone answers with trigger answers replaced by the arm's answers (all 1,500 keys).
C1 = LER - Append two (primary), C2 = LER - Title only (secondary), end-to-end dataset-macro F1 (project scorer;
official as sensitivity): (a) per block, paired stratified bootstrap (20,000, seed 20261002, the campaign procedure
re-implemented here with the sorted replicate set kept so 97.5% Bonferroni intervals come from the same draws);
(b) block-averaged: per-question scores averaged over the completed blocks, then the same bootstrap (question
sampling only; repeated outputs never count as extra questions); (c) execution variation: the block-level point
estimates (mean/min/max) and the number of blocks whose own 95% interval excludes zero. Replication criterion: the
block-averaged C1 95% interval excludes zero; across cohorts requires both. Secondary: EM, trigger macro F1,
per-dataset (exploratory), outcome counts, resources (separately), request health, coverage per block.

    python tkde_validation/review_closure_v1/analyze_confirmation.py
"""
from __future__ import annotations
import json, random
from collections import Counter
from rc_common import DATASETS, OUT, ROOT, V, cost_sum, gold, jl, macro, score_all, sha, strip, write_csv, write_json
from common import mean   # the campaign's own mean (bit-exact reproduction of its bootstrap)

ARMS = {"LER": "LER_k2", "Append two": "Q_NOLINK", "Title only": "LINK_ONLY"}
CONTRASTS = {"C1 LER minus Append two (primary)": ("Append two", "LER"), "C2 LER minus Title only": ("Title only", "LER")}
CONF = OUT / "confirm"


def boot_samples(left: dict, right: dict, replicates: int = 20000, seed: int = 20261002) -> dict:
    """common.stratified_bootstrap_delta, step for step, plus the sorted replicate set (right minus left)."""
    common = sorted(set(left) & set(right)); by = {}
    for k in common: by.setdefault(k[0], []).append((float(left[k]), float(right[k])))
    observed = mean([mean(r - l for l, r in v) for v in by.values()])
    rng = random.Random(seed); samples = []
    for _ in range(replicates):
        samples.append(mean(mean(r - l for l, r in [v[rng.randrange(len(v))] for _ in v]) for v in by.values()))
    samples.sort(); n = len(samples)
    def ci(a): return [samples[max(0, int(a * (n - 1)))], samples[min(n - 1, int((1 - a) * (n - 1)))]]
    return {"delta": observed, "ci95": ci(0.025), "ci97_5_bonferroni": ci(0.0125), "n": len(common)}


def main():
    res, rows, problems = {}, [], []
    for c in ("102", "103"):
        seed = f"seed{c}"
        files = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/{seed}/{ds}_test500_{seed}.jsonl" for ds in DATASETS}
        g = gold(files); bbp = V / "AV2_AV3" / f"cohort{c}" / "backbone.jsonl"
        B = {(b["dataset"], b["example_id"]): b for b in jl(bbp)}; trig = {k for k, b in B.items() if b["trigger"]}
        blocks = {}
        for b in (1, 2, 3):
            d = CONF / f"cohort{c}" / f"block{b}"
            if not (d / "repair.jsonl").exists(): problems.append(f"cohort{c} block{b}: no records"); continue
            man = json.loads((d / "run_manifest.json").read_text())
            if man["inputs"]["backbone"] != sha(bbp): problems.append(f"cohort{c} block{b}: backbone hash differs")
            R = {(r["dataset"], r["example_id"]): r for r in jl(d / "repair.jsonl")}
            Q = jl(d / "requests.jsonl")
            done = (CONF / f"cohort{c}_block{b}.done").exists()
            blocks[b] = {"R": R, "complete": done and set(R) == trig, "coverage": len(set(R) & trig),
                         "health": {"requests": len(Q), "errors": sum(1 for q in Q if q.get("error")),
                                    "done_reasons": dict(Counter(q.get("done_reason") for q in Q)),
                                    "overflow_risk": sum(1 for q in Q if q.get("context_overflow_risk")),
                                    "max_prompt_tokens": max((q.get("prompt_eval_count") or 0) for q in Q) if Q else 0},
                         "arm_order_counts": dict(Counter("|".join(r["arm_order"]) for r in R.values()))}
            if not blocks[b]["complete"]: problems.append(f"cohort{c} block{b}: incomplete ({len(set(R) & trig)}/{len(trig)})")
        use = [b for b, v in blocks.items() if v["complete"]]
        per_block, avg_f1, avg_em, avg_tf1 = {}, {a: {} for a in ARMS}, {a: {} for a in ARMS}, {a: {} for a in ARMS}
        for b in use:
            R = blocks[b]["R"]; S = {}; T = {}
            for a, arm in ARMS.items():
                ans = {k: (R[k]["arms"][arm]["answer"] if k in R else bb["answer"]) for k, bb in B.items()}
                S[a] = score_all(g, ans)
                tf = {k: S[a]["project"]["_f1"][k] for k in R}
                c_ = Counter("abstained" if str(R[k]["arms"][arm]["answer"]).strip().upper() == "NOT_FOUND" else
                             "exact" if S[a]["project"]["_em"][k] == 1 else "partial" if tf[k] > 0 else "zero" for k in R)
                T[a] = {"trigger_macro_f1": macro(tf)[1], "outcomes": dict(c_), "_tf1": tf,
                        "repair_cost": cost_sum([dict(R[k]["arms"][arm]["cost"], ce_pairs=R[k]["arms"][arm].get("ce_pairs", 0)) for k in R])}
                for k in B:
                    avg_f1[a].setdefault(k, []).append(S[a]["project"]["_f1"][k]); avg_em[a].setdefault(k, []).append(S[a]["project"]["_em"][k])
                for k in R: avg_tf1[a].setdefault(k, []).append(tf[k])
                for k in R:
                    rows.append({"cohort": c, "block": b, "arm": a, "dataset": k[0], "example_id": k[1], "answer": R[k]["arms"][arm]["answer"],
                                 "f1": S[a]["project"]["_f1"][k], "em": S[a]["project"]["_em"][k], "f1_official": S[a]["official"]["_f1"][k]})
            pb = {"end_to_end": {a: strip(S[a]) for a in ARMS}, "trigger_level": {a: {k: v for k, v in T[a].items() if k != "_tf1"} for a in ARMS},
                  "contrasts": {}}
            for name, (l, r) in CONTRASTS.items():
                pb["contrasts"][name] = {"e2e_f1_project": boot_samples(S[l]["project"]["_f1"], S[r]["project"]["_f1"]),
                                        "e2e_f1_official": boot_samples(S[l]["official"]["_f1"], S[r]["official"]["_f1"]),
                                        "e2e_em_project": boot_samples(S[l]["project"]["_em"], S[r]["project"]["_em"]),
                                        "trigger_f1": boot_samples(T[l]["_tf1"], T[r]["_tf1"])}
            per_block[b] = pb
        cohort = {"triggers": len(trig), "blocks_found": sorted(blocks), "blocks_complete": use,
                  "block_health": {b: {k: v for k, v in blocks[b].items() if k != "R"} for b in blocks}, "per_block": per_block}
        if use:
            A = {a: {k: mean(v) for k, v in avg_f1[a].items()} for a in ARMS}; E = {a: {k: mean(v) for k, v in avg_em[a].items()} for a in ARMS}
            TF = {a: {k: mean(v) for k, v in avg_tf1[a].items()} for a in ARMS}
            ba = {}
            for name, (l, r) in CONTRASTS.items():
                deltas = [per_block[b]["contrasts"][name]["e2e_f1_project"]["delta"] for b in use]
                sig = sum(1 for b in use if per_block[b]["contrasts"][name]["e2e_f1_project"]["ci95"][0] > 0 or
                          per_block[b]["contrasts"][name]["e2e_f1_project"]["ci95"][1] < 0)
                ba[name] = {"block_averaged_e2e_f1_project": boot_samples(A[l], A[r]), "block_averaged_e2e_em_project": boot_samples(E[l], E[r]),
                            "block_averaged_trigger_f1": boot_samples(TF[l], TF[r]),
                            "per_dataset_block_averaged_e2e_f1 (exploratory)": {
                                ds: boot_samples({k: v for k, v in A[l].items() if k[0] == ds}, {k: v for k, v in A[r].items() if k[0] == ds}) for ds in DATASETS},
                            "execution_variation": {"block_deltas_e2e_f1": deltas, "mean": mean(deltas), "min": min(deltas), "max": max(deltas),
                                                    "blocks_with_95ci_excluding_zero": sig, "blocks": len(use)}}
            c1 = ba["C1 LER minus Append two (primary)"]["block_averaged_e2e_f1_project"]["ci95"]
            cohort.update({"block_averaged": ba, "block_averaged_macro_f1": {a: macro(A[a])[1] for a in ARMS},
                           "block_averaged_macro_em": {a: macro(E[a])[1] for a in ARMS},
                           "replicated_C1": bool(len(use) == 3 and (c1[0] > 0 or c1[1] < 0) and c1[0] > 0),
                           "note": "replicated_C1 requires all three blocks complete and the block-averaged C1 95% interval above zero"})
        res[f"cohort{c}"] = cohort
    both = all(res[f"cohort{c}"].get("replicated_C1") for c in ("102", "103"))
    out = {"definition": __doc__, "protocol": "review_closure_v1/confirm/PROTOCOL_confirmation_cohorts_2_3.md",
           "protocol_sha256": sha(CONF / "PROTOCOL_confirmation_cohorts_2_3.md"), "status": "PASS" if not problems else "CHECK",
           "problems": problems, "cohorts": res, "replicated_across_cohorts": both,
           "reporting_rules": ["An interval including zero establishes no difference (not a tie).",
                               "Blocks are repeated executions, not independent question samples.",
                               "Supplementary executions on exposed cohorts; cohort 1 remains exploratory."]}
    write_json(CONF / "confirmation_comparison.json", out); write_csv(CONF / "confirmation_scores.csv", rows)
    brief = {c: {"blocks": v.get("blocks_complete"), "macro_f1": {a: round(x, 4) for a, x in v.get("block_averaged_macro_f1", {}).items()},
                 "contrasts": {n: (round(b["block_averaged_e2e_f1_project"]["delta"], 4), [round(x, 4) for x in b["block_averaged_e2e_f1_project"]["ci95"]],
                                   [round(x, 4) for x in b["block_averaged_e2e_f1_project"]["ci97_5_bonferroni"]], b["execution_variation"]["block_deltas_e2e_f1"])
                               for n, b in v.get("block_averaged", {}).items()}, "replicated_C1": v.get("replicated_C1")} for c, v in res.items()}
    print(json.dumps({"status": out["status"], "problems": problems, "replicated_across_cohorts": both, "cohorts": brief}, indent=1))


if __name__ == "__main__":
    main()
