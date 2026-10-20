"""Review closure, section 2: mechanism breakdown from the saved ablation records (FULL_V2/ablations_c101, cohort 1,
473 triggers, one execution). CPU only; no model calls. EXPLORATORY: subgroup intervals are paired within-dataset
bootstraps with no multiplicity correction and no claim of consistent significance.

Arms: Q_NOLINK (question-only order), Q_LINK (link first, then question-only), COND_NOLINK (conditioned order),
LER_k2 (link first, then conditioned), LINK_ONLY (link first, pool order; ancillary). Answers come from this one
execution only (never compared with the AV2_AV3 LER execution).

Outputs: per-dataset and question-family trigger F1 per arm; the four simple factorial contrasts plus an explicitly
exploratory interaction contrast; discarded-candidate title-link counts (0/1/2/>2) by dataset, with linked-candidate
gold overlap kept separate; selected-set disagreement across arms; missing-support recovery per arm (gold read only
here, for offline scoring).

    python tkde_validation/review_closure_v1/analyze_factorial.py
"""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from rc_common import C101, DATASETS, OUT, V, boot, gold, jl, sha, write_csv, write_json

ARMS = ["Q_NOLINK", "Q_LINK", "COND_NOLINK", "LER_k2", "LINK_ONLY"]
CONTRASTS = {"link_alone (Q_LINK - Q_NOLINK)": ("Q_NOLINK", "Q_LINK"),
             "conditioning_alone (COND_NOLINK - Q_NOLINK)": ("Q_NOLINK", "COND_NOLINK"),
             "conditioning_given_link (LER_k2 - Q_LINK)": ("Q_LINK", "LER_k2"),
             "link_given_conditioning (LER_k2 - COND_NOLINK)": ("COND_NOLINK", "LER_k2"),
             "both (LER_k2 - Q_NOLINK)": ("Q_NOLINK", "LER_k2"),
             "ancillary: LER_k2 - LINK_ONLY": ("LINK_ONLY", "LER_k2")}


def main():
    out = OUT / "mechanism"; problems = []
    src = V / "FULL_V2/ablations_c101"
    R = {(r["dataset"], r["example_id"]): r for r in jl(src / "repair.jsonl")}
    sc = json.loads((src / "scores_arms.json").read_text())
    g = gold(C101)
    if len(R) != 473: problems.append(f"{len(R)} triggers, expected 473")
    f1 = {a: {} for a in ARMS}; em = {a: {} for a in ARMS}
    for k, r in R.items():
        for a in ARMS:
            em[a][k], f1[a][k] = g.score(k, r["arms"][a]["answer"], "project")

    def dmean(d, ds): v = [x for k, x in d.items() if k[0] == ds]; return sum(v) / len(v) if v else None
    by_ds, verify = [], {}
    for a in ARMS:
        per = {ds: dmean(f1[a], ds) for ds in DATASETS}; mac = sum(per.values()) / 3
        verify[a] = {"recovered_trigger_macro_f1": mac, "published": sc["arms"][a]["trigger_macro_f1"],
                     "equal": abs(mac - sc["arms"][a]["trigger_macro_f1"]) < 1e-12}
        if not verify[a]["equal"]: problems.append(f"{a} trigger macro F1 not reproduced")
        for ds in DATASETS:
            by_ds.append({"source": "raw keyed records", "arm": a, "dataset": ds, "triggers": sum(1 for k in R if k[0] == ds),
                          "trigger_mean_f1": per[ds], "trigger_mean_em": dmean(em[a], ds)})

    contrasts = {}
    for name, (l, rgt) in CONTRASTS.items():
        row = {"macro": boot(f1[l], f1[rgt])}
        for ds in DATASETS:
            sub = lambda d: {k: v for k, v in d.items() if k[0] == ds}
            row[ds] = boot(sub(f1[l]), sub(f1[rgt]))
        contrasts[name] = row
    inter = {k: f1["LER_k2"][k] - f1["COND_NOLINK"][k] - f1["Q_LINK"][k] + f1["Q_NOLINK"][k] for k in R}
    zero = {k: 0.0 for k in R}
    contrasts["EXPLORATORY interaction (LER_k2 - COND_NOLINK - Q_LINK + Q_NOLINK)"] = {
        "macro": boot(zero, inter), **{ds: boot({k: 0.0 for k in R if k[0] == ds}, {k: v for k, v in inter.items() if k[0] == ds})
                                       for ds in DATASETS}}

    fam = defaultdict(list)
    for k, r in R.items(): fam[(k[0], r["signature"].get("question_family", "unknown"))].append(k)
    fam_rows = [{"dataset": ds, "question_family": f, "triggers": len(ks),
                 **{f"{a}_trigger_mean_f1": sum(f1[a][k] for k in ks) / len(ks) for a in ARMS}}
                for (ds, f), ks in sorted(fam.items())]

    link_rows, sel = [], Counter()
    link_tab = {ds: Counter() for ds in DATASETS}; gold_tab = {ds: Counter() for ds in DATASETS}
    recover = {a: Counter() for a in ARMS}
    for k, r in R.items():
        rank = r["ler_ranking"] or []
        nlinked = sum(1 for x in rank if x["linked"]); bucket = str(nlinked) if nlinked <= 2 else ">2"
        link_tab[k[0]][bucket] += 1
        gold_pids = set().union(*g.groups[k]) if g.groups[k] else set()
        linked_gold = sum(1 for x in rank if x["linked"] and x["pid"] in gold_pids)
        gold_tab[k[0]]["linked_candidates"] += nlinked; gold_tab[k[0]]["linked_candidates_that_are_gold"] += linked_gold
        e0 = set(r["e0"]); missing = [grp for grp in g.groups[k] if not grp & e0]
        added = {a: set(r["arms"][a]["added"]) for a in ARMS}
        four = [frozenset(added[a]) for a in ("Q_NOLINK", "Q_LINK", "COND_NOLINK", "LER_k2")]
        sel["all_four_identical" if len(set(four)) == 1 else "differ"] += 1
        for a, b in (("LER_k2", "Q_LINK"), ("LER_k2", "COND_NOLINK"), ("LER_k2", "Q_NOLINK"), ("Q_LINK", "Q_NOLINK"), ("COND_NOLINK", "Q_NOLINK")):
            sel[f"{a}_vs_{b}_differ"] += added[a] != added[b]
        for a in ARMS:
            fixed = sum(1 for grp in missing if grp & added[a])
            recover[a]["triggers_with_missing_support"] += bool(missing)
            recover[a]["any_missing_group_added"] += bool(missing) and fixed > 0
            recover[a]["all_missing_groups_added"] += bool(missing) and fixed == len(missing)
        link_rows.append({"dataset": k[0], "example_id": k[1], "discarded_candidates": len(rank), "linked_candidates": nlinked,
                          "linked_bucket": bucket, "linked_candidates_that_are_gold": linked_gold,
                          "missing_gold_groups": len(missing), "all_four_arms_same_selection": len(set(four)) == 1,
                          **{f"{a}_added": "|".join(r["arms"][a]["added"]) for a in ARMS}})

    agg = [{"source": "verified aggregate decomposition (review package)", "arm": a, "dataset": ds,
            "triggers": sum(1 for k in R if k[0] == ds),
            "trigger_mean_f1": 500 * (sc["arms"][a]["end_to_end"]["project"]["per_dataset_f1"][ds]
                                      - sc["backbone_end_to_end"]["project"]["per_dataset_f1"][ds]) / sum(1 for k in R if k[0] == ds),
            "trigger_mean_em": ""} for a in ARMS for ds in DATASETS]
    for x, y in zip(agg, [r for r in by_ds]):
        if abs(x["trigger_mean_f1"] - y["trigger_mean_f1"]) > 1e-9: problems.append(f"aggregate vs raw mismatch {x['arm']} {x['dataset']}")
    write_csv(out / "mechanism_by_dataset.csv", agg + by_ds)
    write_csv(out / "mechanism_by_question_family.csv", fam_rows)
    write_csv(out / "title_link_diagnostics.csv", link_rows)
    res = {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems,
           "inputs": {"repair_jsonl_sha256": sha(src / "repair.jsonl"), "scores_arms_sha256": sha(src / "scores_arms.json"),
                      "dataset_files_sha256": {ds: sha(C101[ds]) for ds in DATASETS}},
           "trigger_macro_verification": verify, "contrasts_trigger_f1": contrasts,
           "title_link_counts_by_dataset": {ds: dict(c) for ds, c in link_tab.items()},
           "linked_candidate_gold_overlap_by_dataset": {ds: dict(c) for ds, c in gold_tab.items()},
           "selected_set_disagreement": dict(sel), "missing_support_recovery": {a: dict(c) for a, c in recover.items()},
           "limitations": ["Exploratory subgroup analysis; per-dataset intervals are not adjusted for multiplicity.",
                           "Title-link prevalence shows whether the selector has a choice; it does not establish why the reader "
                           "answered.", "Gold is used only to score answers and missing-support recovery offline."]}
    write_json(out / "factorial_raw.json", res)
    print(json.dumps({"status": res["status"], "problems": problems,
                      "contrasts": {n: {d: (round(v["delta"], 4), [round(x, 4) for x in v["ci95"]]) for d, v in c.items()} for n, c in contrasts.items()},
                      "links": res["title_link_counts_by_dataset"], "gold_overlap": res["linked_candidate_gold_overlap_by_dataset"],
                      "selection": dict(sel), "recovery": res["missing_support_recovery"]}, indent=1))


if __name__ == "__main__":
    main()
