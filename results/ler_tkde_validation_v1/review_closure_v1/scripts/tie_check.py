"""Review closure, section 4: impact of the tie rule in the selection-level mechanism diagnostic (score_v2.py).

score_v2's "conditioned/no_link" diagnostic orders by (-score, pid string); the answer-producing code (v2_common,
arms_v2_runner) breaks ties by numeric pool_index. For every diagnostic-eligible trigger of the main evaluation
(cohorts 101-103: some gold group missing from E0 and the pool contains every gold group), this recomputes the
selection under both rules from the saved conditioned rankings and counts exact score ties, ties that straddle the
k=2 boundary, changed selected sets, and changes in any/all missing-gold recovery. The published diagnostic counts
are reproduced first. Pool order comes from the pid suffix (ds:qid:index), checked against the backbone pool list.
No answer is regenerated (answers never used this diagnostic).

    python tkde_validation/review_closure_v1/tie_check.py
"""
from __future__ import annotations
import json
from collections import Counter
from rc_common import DATASETS, OUT, ROOT, V, gold, jl, sha, write_json

COH = {"cohort101": "seed101", "cohort102": "seed102", "cohort103": "seed103"}


def main():
    res, problems = {}, []
    for c, seed in COH.items():
        files = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/{seed}/{ds}_test500_{seed}.jsonl" for ds in DATASETS}
        g = gold(files); d = V / "AV2_AV3" / c
        B = {(b["dataset"], b["example_id"]): b for b in jl(d / "backbone.jsonl")}
        R = {(r["dataset"], r["example_id"]): r for r in jl(d / "repair.jsonl")}
        pub = json.loads((d / "scores/scores.json").read_text())["mechanism_selection_level"]
        cnt = Counter(); rec = {"pid_rule": Counter(), "pool_index_rule": Counter()}
        for k, r in R.items():
            b = B[k]; e0 = set(b["e0"]); pool_ids = [x["pid"] for x in b["pool"]]
            pidx = {pid: i for i, pid in enumerate(pool_ids)}
            if any(int(pid.rsplit(":", 1)[1]) != i for pid, i in pidx.items()): problems.append(f"{c} {k}: pid suffix != pool position")
            groups = g.groups[k]; missing = [grp for grp in groups if not grp & e0]
            in_pool = all(grp & set(pool_ids) for grp in groups)
            if not (missing and in_pool): continue
            ler = r["arms"]["LER_MATCHED"]["ranking"]
            a = [x["pid"] for x in sorted(ler, key=lambda x: (-x["score"], x["pid"]))][:2]
            bsel = [x["pid"] for x in sorted(ler, key=lambda x: (-x["score"], pidx[x["pid"]]))][:2]
            scores = [x["score"] for x in ler]
            ties = len(scores) - len(set(scores))
            srt = sorted(scores, reverse=True)
            boundary = len(srt) > 2 and srt[1] == srt[2]
            cnt["eligible"] += 1; cnt["triggers_with_any_exact_score_tie"] += ties > 0; cnt["boundary_affecting_ties"] += boundary
            cnt["selected_set_changed"] += set(a) != set(bsel)
            for rule, sel in (("pid_rule", a), ("pool_index_rule", bsel)):
                got = sum(1 for grp in missing if grp & set(sel))
                rec[rule]["triggers"] += 1; rec[rule]["any_missing_gold_added"] += int(got > 0)
                rec[rule]["all_missing_gold_added"] += int(got == len(missing))
            ga = sum(1 for grp in missing if grp & set(a)); gb = sum(1 for grp in missing if grp & set(bsel))
            cnt["any_recovery_changed"] += (ga > 0) != (gb > 0); cnt["all_recovery_changed"] += (ga == len(missing)) != (gb == len(missing))
        pub_c = pub.get("conditioned/no_link", {})
        repro = {f: {"published": pub_c.get(f), "recomputed_pid_rule": rec["pid_rule"][f], "equal": pub_c.get(f) == rec["pid_rule"][f]}
                 for f in ("triggers", "any_missing_gold_added", "all_missing_gold_added")}
        for f, v in repro.items():
            if not v["equal"]: problems.append(f"{c}: published diagnostic not reproduced: {f} {v}")
        res[c] = {"counts": dict(cnt), "recovery_by_rule": {k: dict(v) for k, v in rec.items()}, "reproduction": repro,
                  "inputs_sha256": {f: sha(d / f) for f in ("backbone.jsonl", "repair.jsonl", "scores/scores.json")}}
    affected = sum(v["counts"].get("selected_set_changed", 0) for v in res.values())
    out = {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems, "cohorts": res,
           "conclusion": ("No diagnostic-eligible trigger changes its selected set under the numeric pool-index rule; the "
                          "documented rule difference has no numerical effect." if affected == 0 else
                          f"{affected} diagnostic-eligible triggers change their selected set; regenerate only the affected "
                          "diagnostic summaries under the numeric rule (answers are unaffected).")}
    write_json(OUT / "tie_impact.json", out)
    print(json.dumps({"status": out["status"], "problems": problems, "conclusion": out["conclusion"],
                      "counts": {c: v["counts"] for c, v in res.items()},
                      "recovery": {c: v["recovery_by_rule"] for c, v in res.items()}}, indent=1))


if __name__ == "__main__":
    main()
