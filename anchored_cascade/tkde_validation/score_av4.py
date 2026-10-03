"""AV4 scorer: corrected open-domain runs (one pool size per call). The only AV4 code that reads gold.

Written and committed before it was run on the P=20 / P=50 outputs; tested only on the smoke run. Reuses the
AV2/AV3 definitions (score_v2): gold groups, project and official scorers, macro F1 with equal dataset weight,
paired stratified bootstrap (20,000 replicates, seed 20261002).

Gold groups are question-local passage ids (<ds>:<qid>:<i>); pid_map_<ds>.json maps them to corpus passages,
so a group is satisfied when the pool / evidence contains its corpus passage.
Classes per trigger, against the RETRIEVED pool: A = every gold group in E0; B = not A, every group in the
pool; C = some group missing from the pool. psi = (A+B)/triggers; psi_k = pool complete and <= k groups
missing from E0.

    python tkde_validation/score_av4.py --root . --run reports/ler_tkde_validation_v1/AV4/P20 --cohort-seed 101
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

DATASETS = ("hotpotqa", "2wiki", "musique")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True); ap.add_argument("--cohort-seed", type=int, default=101)
    ap.add_argument("--out", type=Path, default=None); ap.add_argument("--allow-partial", action="store_true")
    a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root))
    from common import stratified_bootstrap_delta as boot
    from score_v2 import GoldV2, jl, nf, macro
    run = a.run if a.run.is_absolute() else root / a.run
    status = (run / "status.txt").read_text() if (run / "status.txt").exists() else ""
    if "STATUS=COMPLETE" not in status and not a.allow_partial:
        raise SystemExit("run not complete")
    U = root / "reports/recover_untouched_test_v1"; s = a.cohort_seed
    gold = GoldV2([(ds, U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl") for ds in DATASETS])
    pmap = {ds: json.loads((run / f"pid_map_{ds}.json").read_text()) for ds in DATASETS if (run / f"pid_map_{ds}.json").exists()}
    B = {(r["dataset"], r["example_id"]): r for r in jl(run / "backbone.jsonl")}
    R = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")} if (run / "repair.jsonl").exists() else {}
    Q = {r["request_id"]: r for r in jl(run / "requests.jsonl")}
    trig = {k for k, b in B.items() if b["trigger"]}

    def cgroups(k):                       # gold groups as sets of corpus passage ids
        ds, qid = k; m = pmap[ds][qid]
        return [{m[int(p.rsplit(":", 1)[1])] for p in grp} for grp in gold.groups[k]]

    res = {"run": str(run), "pool_size_P": next(iter(B.values()))["pool_size_P"] if B else None,
           "complete": "STATUS=COMPLETE" in status, "questions": len(B), "triggers": len(trig), "repair_rows": len(R)}

    # ---------------- invariants
    inv = {"repair_rows_only_for_triggers": set(R) <= trig, "all_triggers_repaired": trig <= set(R),
           "e0_preserved": True, "appended_within_pool": True, "no_duplicate_passages": True, "repair_retrieval_calls": 0}
    for k, r in R.items():
        e0 = B[k]["e0"]; pool = {p["pid"] for p in B[k]["pool"]}; arm = r["arms"]["LER_MATCHED"]; ev = [p["pid"] for p in arm["evidence"]]
        inv["e0_preserved"] &= ev[: len(e0)] == e0
        inv["appended_within_pool"] &= set(ev[len(e0):]) <= pool
        inv["no_duplicate_passages"] &= len(ev) == len(set(ev))
        inv["repair_retrieval_calls"] += arm["cost"].get("retrieval_calls", 0)
    res["invariants"] = inv

    # ---------------- retrieval quality (all questions) and dense sanity
    comp, rec_pool, rec_e0, distinct = Counter(), Counter(), Counter(), []
    for k, b in B.items():
        for f, v in b.get("pool_from", {}).items(): comp[f] += v
        g = cgroups(k); pool = {p["pid"] for p in b["pool"]}; e0 = set(b["e0"])
        if g:
            rec_pool[k[0]] += int(all(grp & pool for grp in g)); rec_e0[k[0]] += int(all(grp & e0 for grp in g))
        distinct.append(len({round(sc, 4) for _, sc in b.get("dense", [])}))
    nq = Counter(k[0] for k in B)
    res["retrieval"] = {"pool_composition": dict(comp),
                        "pool_contains_all_gold": {ds: rec_pool[ds] / nq[ds] for ds in nq},
                        "e0_contains_all_gold": {ds: rec_e0[ds] / nq[ds] for ds in nq},
                        "dense_distinct_scores_per_query_median": sorted(distinct)[len(distinct) // 2] if distinct else None}

    # ---------------- end to end (non-triggers keep the backbone answer)
    def answers(policy):
        return {k: (R[k]["arms"]["LER_MATCHED"]["answer"] if policy == "LER" and k in R else b["answer"]) for k, b in B.items()}
    ans = {p: answers(p) for p in ("BACKBONE", "LER")}
    sc = {}
    for p, A in ans.items():
        for scorer in ("project", "official"):
            em, f1 = {}, {}
            for k, x in A.items(): em[k], f1[k] = gold.score(k, x, scorer)
            sc[(p, scorer)] = (em, f1)
    e2e = {}
    for (p, scorer), (em, f1) in sc.items():
        pf, mf = macro(f1); pe, me = macro(em)
        e2e[f"{p}/{scorer}"] = {"macro_f1": mf, "macro_em": me, "per_dataset_f1": pf, "per_dataset_em": pe,
                                "abstentions": sum(1 for x in ans[p].values() if nf(x))}
    res["end_to_end"] = e2e
    res["contrasts"] = {}
    for scorer in ("project", "official"):
        for metric, idx in (("f1", 1), ("em", 0)):
            bt = boot(sc[("BACKBONE", scorer)][idx], sc[("LER", scorer)][idx], replicates=20000, seed=20261002)
            res["contrasts"][f"LER_minus_BACKBONE/{scorer}/{metric}"] = {"delta": bt["delta_right_minus_left"], "ci95": bt["ci95"], "n": bt["n"]}

    # ---------------- triggers: classes, psi, outcomes
    tax, bycls, psi_k, out_cls = Counter(), {}, Counter(), {}
    cats, f1s, ems, strict_adm, f1_strict = Counter(), {}, {}, 0, {}
    for k in sorted(trig):
        b = B[k]; g = cgroups(k); pool = {p["pid"] for p in b["pool"]}; e0 = set(b["e0"])
        if not g: cls = "nogold"
        elif all(grp & e0 for grp in g): cls = "A"
        elif all(grp & pool for grp in g): cls = "B"
        else: cls = "C"
        tax[cls] += 1; bycls.setdefault(k[0], Counter())[cls] += 1
        missing = [grp for grp in g if not grp & e0]
        if g and all(grp & pool for grp in g):
            psi_k["k2"] += int(len(missing) <= 2); psi_k["k1"] += int(len(missing) <= 1)
        arm = R[k]["arms"]["LER_MATCHED"] if k in R else {"answer": "NOT_FOUND", "strict": {"strict_admit": False}}
        em, f1 = gold.score(k, arm["answer"]); f1s[k], ems[k] = f1, em
        st = (not nf(arm["answer"])) and arm.get("strict", {}).get("strict_admit", False)
        f1_strict[k] = f1 if st else 0.0
        if not nf(arm["answer"]):
            cats["exact" if em == 1 else ("partial" if f1 > 0 else "zero")] += 1; strict_adm += int(st)
        oc = out_cls.setdefault(cls, Counter()); oc["n"] += 1; oc["answered"] += int(not nf(arm["answer"])); oc["exact"] += int(em == 1)
    n = len(trig); adm = sum(cats.values())
    res["taxonomy"] = dict(tax); res["taxonomy_by_dataset"] = {d: dict(c) for d, c in bycls.items()}
    res["psi"] = {"psi_full": (tax["A"] + tax["B"]) / max(1, n), "psi_k2": psi_k["k2"] / max(1, n), "psi_k1": psi_k["k1"] / max(1, n)}
    res["trigger_conditional"] = {"admitted": adm, "exact": cats["exact"], "partial": cats["partial"], "zero_f1": cats["zero"],
                                  "error_rate_of_admitted": cats["zero"] / adm if adm else None,
                                  "trigger_macro_f1": macro(f1s)[1], "trigger_macro_em": macro(ems)[1],
                                  "P2_retrospective_admitted": strict_adm, "P2_retrospective_trigger_macro_f1": macro(f1_strict)[1],
                                  "reasons": dict(Counter(R[k]["arms"]["LER_MATCHED"]["reason"] for k in R))}
    res["outcome_by_class"] = {c: dict(v) for c, v in out_cls.items()}

    # ---------------- costs and request health
    cost = {"BACKBONE": Counter(), "LER": Counter()}
    for k, b in B.items():
        c = b["cost"]
        for f in ("prompt_tokens", "completion_tokens", "generation_calls", "ce_pairs", "retrieval_calls"): cost["BACKBONE"][f] += c.get(f, 0)
        cost["BACKBONE"]["summed_request_latency_s"] += c.get("summed_request_latency_s", 0.0) + c.get("ce_s", 0.0) + c.get("retrieval_s", 0.0)
    for k, r in R.items():
        arm = r["arms"]["LER_MATCHED"]; c = arm["cost"]
        for f in ("prompt_tokens", "completion_tokens", "generation_calls"): cost["LER"][f] += c.get(f, 0)
        cost["LER"]["ce_pairs"] += arm.get("ce_pairs", 0)
        cost["LER"]["summed_request_latency_s"] += c.get("summed_request_latency_s", 0.0) + arm.get("ce_s", 0.0)
    res["costs"] = {k: dict(v) for k, v in cost.items()}
    res["request_health"] = {"requests": len(Q), "done_reasons": dict(Counter(q.get("done_reason") for q in Q.values())),
                             "errors": sum(1 for q in Q.values() if q.get("error")),
                             "overflow_risk": sum(1 for q in Q.values() if q.get("context_overflow_risk")),
                             "max_prompt_tokens": max((q.get("prompt_eval_count") or 0) for q in Q.values()) if Q else 0}
    out = a.out or run / "scores"; out.mkdir(parents=True, exist_ok=True)
    (out / "scores.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: res[k] for k in ("questions", "triggers", "repair_rows", "complete", "invariants", "request_health")}, indent=1))
    print("written", out / "scores.json")


if __name__ == "__main__":
    main()
