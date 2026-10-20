"""Review closure, section 3 (accounting) and AV6 item "duplicate-probe policy accounting": reconcile every request of
the main evaluation (AV2_AV3 cohorts 101/102/103) against the cost objects and the published totals. CPU only.

Checks (per cohort): unique request ids; every cost reference resolves; each request referenced exactly once; the
referencing row's key and role match the request's own key and role; policy partitions (backbone, LER_MATCHED,
POOL_MATCHED, duplicate_probe) are disjoint; no missing token counts. Recomputes calls, prompt/completion tokens and
summed request latency by role with v2_common.summarize_requests; adds cross-encoder pairs/time from the saved rows
(published latencies = request time + cross-encoder time, the campaign convention);
compares with scores.json (per arm and per policy). Policy cost = backbone (all questions) + one arm on the triggers;
probes are a separate execution-overhead category, never charged to a policy. Also counts probes, matched probe pairs
(probe prompt hash equal to an earlier non-probe request, the post_queue_analysis definition) and retries.

    python tkde_validation/review_closure_v1/reconcile_request_ledger.py
"""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from rc_common import OUT, V, jl, sha, write_csv, write_json


def main():
    from v2_common import summarize_requests
    ledger, report, problems = [], {}, []
    for c in ("cohort101", "cohort102", "cohort103"):
        d = V / "AV2_AV3" / c
        Q = jl(d / "requests.jsonl"); B = jl(d / "backbone.jsonl"); R = jl(d / "repair.jsonl")
        S = json.loads((d / "scores/scores.json").read_text())
        ids = [q["request_id"] for q in Q]; byid = {q["request_id"]: q for q in Q}
        p = []
        if len(ids) != len(set(ids)): p.append("duplicate request ids")
        refs = defaultdict(list)                       # request id -> [(category, key)]
        for b in B:
            for i in b["cost"]["request_ids"]: refs[i].append(("backbone", (b["dataset"], b["example_id"])))
        for r in R:
            k = (r["dataset"], r["example_id"])
            for arm in ("LER_MATCHED", "POOL_MATCHED"):
                for i in r["arms"][arm]["cost"]["request_ids"]: refs[i].append((arm, k))
            for i in (r.get("duplicate_probe") or {}).get("request_ids", []): refs[i].append(("duplicate_probe", k))
        unresolved = [i for i in refs if i not in byid]
        multi = {i: v for i, v in refs.items() if len(v) > 1}
        unassigned = [i for i in ids if i not in refs]
        mismatch = [i for i, v in refs.items() if i in byid and (byid[i].get("role") != v[0][0] or tuple(byid[i].get("key") or ()) != v[0][1])]
        missing_tok = [i for i in ids if byid[i].get("prompt_eval_count") is None or byid[i].get("eval_count") is None]
        for name, lst in (("unresolved references", unresolved), ("multiply referenced", list(multi)), ("unassigned requests", unassigned),
                          ("role/key mismatch", mismatch), ("missing token counts", missing_tok)):
            if lst: p.append(f"{name}: {len(lst)}")
        by_role = defaultdict(list)
        for q in Q: by_role[q.get("role")].append(q)
        role_tot = {}
        for role, qs in by_role.items():
            s = summarize_requests(qs)
            role_tot[role] = {"generation_calls": s["generation_calls"], "prompt_tokens": s["prompt_tokens"],
                              "completion_tokens": s["completion_tokens"], "summed_request_latency_s": s["summed_request_latency_s"]}
        ce = {"backbone": sum(b["cost"].get("ce_pairs", 0) for b in B), "backbone_ce_s": sum(b["cost"].get("ce_s", 0.0) for b in B),
              "LER_MATCHED": sum(r["arms"]["LER_MATCHED"].get("ce_pairs", 0) for r in R),
              "LER_MATCHED_ce_s": sum(r["arms"]["LER_MATCHED"].get("ce_s", 0.0) or 0.0 for r in R),
              "POOL_MATCHED": sum(r["arms"]["POOL_MATCHED"].get("ce_pairs", 0) for r in R)}
        pub = S["costs"]; cmp = {}
        for role, pubname in (("backbone", "BACKBONE"), ("LER_MATCHED", "LER_MATCHED"), ("POOL_MATCHED", "POOL_MATCHED")):
            mine, theirs = dict(role_tot.get(role, {})), pub["per_arm_on_triggers"][pubname]
            mine["summed_request_latency_s"] = mine.get("summed_request_latency_s", 0.0) + \
                {"backbone": ce["backbone_ce_s"], "LER_MATCHED": ce["LER_MATCHED_ce_s"]}.get(role, 0.0)   # published = requests + CE time
            cmp[pubname] = {f: {"published": theirs.get(f), "recomputed": mine.get(f),
                                "equal": (theirs.get(f) is not None and mine.get(f) is not None and abs(theirs[f] - mine[f]) < 1e-6)}
                            for f in ("generation_calls", "prompt_tokens", "completion_tokens", "summed_request_latency_s")}
            cmp[pubname]["ce_pairs"] = {"published": theirs.get("ce_pairs"), "recomputed": ce["backbone" if role == "backbone" else role],
                                        "equal": theirs.get("ce_pairs") == ce["backbone" if role == "backbone" else role]}
        pol = {}
        for name, arm in (("LER", "LER_MATCHED"), ("POOL", "POOL_MATCHED")):
            t = {f: role_tot["backbone"][f] + role_tot[arm][f] for f in ("generation_calls", "prompt_tokens", "completion_tokens")}
            t["total_tokens"] = t["prompt_tokens"] + t["completion_tokens"]
            pt = pub["per_policy_total"][name]
            pol[name] = {f: {"published": pt.get(f), "recomputed": t[f], "equal": pt.get(f) == t[f]} for f in t}
        for blk in list(cmp.values()) + list(pol.values()):
            for f, v in blk.items():
                if not v["equal"]: p.append(f"published total differs: {f} {v}")
        # probes
        probes = by_role.get("duplicate_probe", [])
        nonprobe_hash = {}
        for q in Q:
            if q.get("role") != "duplicate_probe": nonprobe_hash.setdefault(q["prompt_sha256"], q)
        matched = [q for q in probes if q["prompt_sha256"] in nonprobe_hash]
        same_raw = sum(1 for q in matched if q.get("raw") == nonprobe_hash[q["prompt_sha256"]].get("raw"))
        probe_rows = [r for r in R if (r.get("duplicate_probe") or {}).get("request_ids")]
        retries = Counter()
        for r in R:
            for arm in ("LER_MATCHED", "POOL_MATCHED"):
                retries[arm] += max(0, len(r["arms"][arm]["cost"]["request_ids"]) - 1)
        report[c] = {"requests": len(Q), "by_role_calls": {k: v["generation_calls"] for k, v in role_tot.items()},
                     "role_totals": role_tot, "cross_encoder": ce, "published_vs_recomputed_per_arm": cmp,
                     "published_vs_recomputed_per_policy": pol,
                     "probes": {"probe_requests": len(probes), "probe_questions": len(probe_rows),
                                "probe_requests_matching_an_earlier_nonprobe_prompt": len(matched),
                                "unmatched_probe_requests": len(probes) - len(matched), "matched_identical_raw": same_raw,
                                "published_determinism_probe": S.get("determinism_probe")},
                     "retries_beyond_first_call": dict(retries), "problems": p,
                     "inputs_sha256": {f: sha(d / f) for f in ("requests.jsonl", "backbone.jsonl", "repair.jsonl", "scores/scores.json")}}
        problems += [f"{c}: {x}" for x in p]
        for q in Q:
            cat = refs.get(q["request_id"], [("UNASSIGNED", None)])[0][0]
            ledger.append({"cohort": c, "request_id": q["request_id"], "dataset": (q.get("key") or [None, None])[0],
                           "example_id": (q.get("key") or [None, None])[1], "role": q.get("role"), "category": cat,
                           "in_policy": {"backbone": "LER+POOL", "LER_MATCHED": "LER", "POOL_MATCHED": "POOL"}.get(cat, "none (probe overhead)"),
                           "prompt_tokens": q.get("prompt_eval_count"), "completion_tokens": q.get("eval_count"),
                           "wall_s": q.get("wall_s"), "done_reason": q.get("done_reason"), "prompt_sha256": q.get("prompt_sha256")})
    total_probes = sum(r["probes"]["probe_requests"] for r in report.values())
    total_matched = sum(r["probes"]["probe_requests_matching_an_earlier_nonprobe_prompt"] for r in report.values())
    res = {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems, "cohorts": report,
           "probe_summary": {"probe_requests": total_probes, "matched_pairs": total_matched,
                             "note": "Probe requests are execution overhead outside every policy total; the published policy "
                                     "totals are backbone + one arm and exclude them."}}
    write_csv(OUT / "accounting" / "request_ledger.csv", ledger)
    write_json(OUT / "accounting" / "cost_reconciliation.json", res)
    print(json.dumps({"status": res["status"], "problems": problems[:10],
                      "per_cohort": {c: {"requests": r["requests"], "calls": r["by_role_calls"], "probes": r["probes"],
                                         "retries": r["retries_beyond_first_call"]} for c, r in report.items()}}, indent=1, default=str))


if __name__ == "__main__":
    main()
