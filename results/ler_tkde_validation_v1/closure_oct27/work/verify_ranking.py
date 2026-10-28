"""Closure item 1(c), earlier ranking executions: recompute supplement tab:ranking-three-cohort, tab:ranking-three-cohort-contrasts
and the completion counts in the following paragraph from the correct original executions: cohort 1 = the 17-arm ablation
execution FULL_V2/ablations_c101 (arms Q_NOLINK = Append 2, LINK_ONLY = Title only, LER_k2 = LER); cohorts 2-3 = the three
counterbalanced confirmation blocks review_closure_v1/confirm/cohort10{2,3}/block{1,2,3} (per-question scores averaged over the
three blocks before dataset macros; generations per trigger averaged over blocks). Scoring: variant B. Paired intervals:
campaign replica (20,000, seed 20261002, dataset strata) on block-averaged trigger F1 (cohorts 2-3) or the single execution
(cohort 1). Mean +/- SD: sample SD across the three cohort estimates. Annotated-support completion: Class-B triggers whose
selected evidence (recorded selection, identical across blocks) covers every annotated support group; counted once per question.

    python verify_ranking.py [--root ROOT] -> outputs/ranking.json, outputs/rows/ranking_rows.csv
"""
import statistics
from closure_common import *

POL = {"Q_NOLINK": "Append 2", "LINK_ONLY": "Title only", "LER_k2": "LER"}
P_TAB = {("1", "Append 2"): ("0.2759", "0.2252", "1.74"), ("1", "Title only"): ("0.3799", "0.3189", "1.66"), ("1", "LER"): ("0.4155", "0.3379", "1.62"),
         ("2", "Append 2"): ("0.2537", "0.2079", "1.71"), ("2", "Title only"): ("0.3565", "0.3044", "1.63"), ("2", "LER"): ("0.4005", "0.3432", "1.57"),
         ("3", "Append 2"): ("0.2782", "0.2368", "1.72"), ("3", "Title only"): ("0.3693", "0.3237", "1.62"), ("3", "LER"): ("0.4348", "0.3807", "1.55"),
         ("Mean", "Append 2"): ("0.2693", "0.2233", "1.72"), ("Mean", "Title only"): ("0.3686", "0.3157", "1.63"), ("Mean", "LER"): ("0.4169", "0.3539", "1.58"),
         ("SD", "Append 2"): ("0.0135", "0.0145", "0.01"), ("SD", "Title only"): ("0.0117", "0.0101", "0.02"), ("SD", "LER"): ("0.0172", "0.0233", "0.04")}
P_CI = {("1", "Append 2"): ("+0.1396", "+0.0974", "+0.1828"), ("2", "Append 2"): ("+0.1467", "+0.1088", "+0.1855"), ("3", "Append 2"): ("+0.1566", "+0.1163", "+0.1971"),
        ("1", "Title only"): ("+0.0357", "-0.0029", "+0.0749"), ("2", "Title only"): ("+0.0440", "+0.0116", "+0.0780"), ("3", "Title only"): ("+0.0655", "+0.0293", "+0.1035")}
P_COMP = {"Title only": ((159, 187, 186), 532, "50.4"), "Append 2": ((111, 112, 120), 343, "32.5"), "LER": ((190, 214, 242), 646, "61.2")}


def main():
    a = args(); V, GoldV2, nf, scorer = setup(a.root); need = [V / "alias_sensitivity_v1/mapping/alias_refs.json", V / "FULL_V2/ablations_c101/repair.jsonl"]
    for c in ("101", "102", "103"): need += [V / f"AV2_AV3/cohort{c}/backbone.jsonl", *cohort_files(a.root, c).values()]
    for c in ("102", "103"):
        for b in (1, 2, 3): need.append(V / f"review_closure_v1/confirm/cohort{c}/block{b}/repair.jsonl")
    require(need); out = {"definition": __doc__, "cohorts": {}}; rows = []; est = {p: {"f1": [], "em": [], "gen": []} for p in POL.values()}; comp = {p: [] for p in POL.values()}; classB_n = []
    for c in ("101", "102", "103"):
        g = gold(V, GoldV2, cohort_files(a.root, c)); B = {(b["dataset"], b["example_id"]): b for b in jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl")}; trig = {k for k, b in B.items() if b["trigger"]}
        blocks = [jl(V / "FULL_V2/ablations_c101/repair.jsonl")] if c == "101" else [jl(V / f"review_closure_v1/confirm/cohort{c}/block{b}/repair.jsonl") for b in (1, 2, 3)]
        blocks = [{(r["dataset"], r["example_id"]): r for r in bl} for bl in blocks]
        for bl in blocks: assert set(bl) == trig, c
        clsB = {k for k in trig if g.cov_class(k, B[k]["e0"]) != "full" and g.cov_class(k, [x["pid"] for x in B[k]["pool"]]) == "full"}; classB_n.append(len(clsB))
        cohort = {"triggers": len(trig), "blocks": len(blocks), "class_B": len(clsB), "policies": {}}; F = {}
        for arm, p in POL.items():
            f1b, emb, genb, done = [], [], [], []
            for i, bl in enumerate(blocks):
                f1 = {}; em = {}; gen = 0
                for k in sorted(trig):
                    ar = bl[k]["arms"][arm]; e, f = g.score(k, ar["answer"], "project"); f1[k], em[k] = f, e; gen += ar["cost"]["generation_calls"]
                    rows.append({"study": "ablations_c101" if c == "101" else f"confirm/cohort{c}/block{i + 1}", "cohort": c, "block": i + 1, "dataset": k[0], "example_id": k[1], "arm": arm, "policy": p,
                                 "answered": int(not nf(ar["answer"])), "em": e, "f1": round(f, 6), "generation_calls": ar["cost"]["generation_calls"], "prompt_tokens": ar["cost"]["prompt_tokens"],
                                 "completion_tokens": ar["cost"]["completion_tokens"], "support_complete": int(g.cov_class(k, [x["pid"] for x in ar["evidence"]]) == "full"), "class_B": int(k in clsB)})
                f1b.append(f1); emb.append(em); genb.append(gen / len(trig))
                done.append(sum(1 for k in clsB if g.cov_class(k, [x["pid"] for x in bl[k]["arms"][arm]["evidence"]]) == "full"))
            avgf = {k: mean(f[k] for f in f1b) for k in trig}; avge = {k: mean(e[k] for e in emb) for k in trig}; F[p] = avgf
            assert len(set(done)) == 1, (c, arm, done)
            per, mf = macro(avgf); me = macro(avge)[1]; mg = mean(genb)
            cohort["policies"][p] = {"trigger_macro_f1": mf, "trigger_macro_em": me, "gen_per_trigger": mg, "per_block_macro_f1": [macro(f)[1] for f in f1b], "completion_class_B": done[0]}
            est[p]["f1"].append(mf); est[p]["em"].append(me); est[p]["gen"].append(mg); comp[p].append(done[0])
        cohort["contrasts"] = {f"LER - {p}": boot(F[p], F["LER"], reps=a.reps) for p in ("Append 2", "Title only")}
        out["cohorts"][c] = cohort
    out["mean_sd"] = {p: {m: (mean(est[p][m]), statistics.stdev(est[p][m])) for m in ("f1", "em", "gen")} for p in est}
    out["completion"] = {p: {"per_cohort": comp[p], "pooled": sum(comp[p]), "class_B_total": sum(classB_n), "pct": 100 * sum(comp[p]) / sum(classB_n)} for p in comp}
    cmpv = {"tab:ranking-three-cohort": {}, "tab:ranking-three-cohort-contrasts": {}, "completion": {}}
    for (c, p), pr in P_TAB.items():
        if c in ("1", "2", "3"):
            x = out["cohorts"]["10" + c]["policies"][p]; v = (f"{x['trigger_macro_f1']:.4f}", f"{x['trigger_macro_em']:.4f}", f"{x['gen_per_trigger']:.2f}")
        elif c == "Mean": v = (f"{out['mean_sd'][p]['f1'][0]:.4f}", f"{out['mean_sd'][p]['em'][0]:.4f}", f"{out['mean_sd'][p]['gen'][0]:.2f}")
        else: v = (f"{out['mean_sd'][p]['f1'][1]:.4f}", f"{out['mean_sd'][p]['em'][1]:.4f}", f"{out['mean_sd'][p]['gen'][1]:.2f}")
        cmpv["tab:ranking-three-cohort"][f"{c} | {p}"] = (pr, v, pr == v)
    for (c, p), pr in P_CI.items():
        x = out["cohorts"]["10" + c]["contrasts"][f"LER - {p}"]; v = (f"{x['delta']:+.4f}", f"{x['ci95'][0]:+.4f}", f"{x['ci95'][1]:+.4f}"); cmpv["tab:ranking-three-cohort-contrasts"][f"{c} | LER - {p}"] = (pr, v, pr == v)
    for p, pr in P_COMP.items():
        x = out["completion"][p]; v = (tuple(x["per_cohort"]), x["pooled"], f"{x['pct']:.1f}"); cmpv["completion"][p] = (pr, v, pr == v)
    cmpv["class_B_per_cohort (334/351/371)"] = classB_n
    out["comparison_with_printed"] = cmpv; out["settings"] = {"replicates": a.reps, "seed": SEED, "scoring": "variant B", "strata": "dataset", "question_key_order": "sorted"}; out["meta"] = meta(__file__, need + [scorer])
    (OUT / "rows").mkdir(exist_ok=True); write_csv(OUT / "rows/ranking_rows.csv", rows); write_json(OUT / "ranking.json", out); print(json.dumps(cmpv, indent=1))


if __name__ == "__main__": main()
