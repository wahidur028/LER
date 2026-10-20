"""Review closure, section 1: LER (unconstrained top-4 backbone + LER k=2) versus uniform top-8 (unconstrained),
from the saved FULL_V2 context-study records (300 E1 questions). CPU only; no model calls.

Steps: verify inputs (manifest dataset hashes, unique keys, identical key sets); reproduce the published aggregates
at raw precision; primary estimand = macro F1(LER) - macro F1(top8), project scorer, paired stratified bootstrap
(20,000, seed 20261002), official scorer as sensitivity; per-dataset differences; committed-answer change
categories on the top-4 commitments; trigger outcomes; optional offline gated-top8 composition (top-4 commitments
+ saved top-8 answers on top-4 triggers), with its cost recomposed from recorded requests.

    python tkde_validation/review_closure_v1/analyze_context_policies.py
"""
from __future__ import annotations
import json
from collections import Counter
from rc_common import (DATASETS, E1, OUT, V, boot, cost_sum, gold, jl, nf, project_norm, score_all, sha, strip,
                       write_csv, write_json)

C = V / "FULL_V2" / "context"
PUBLISHED = {"ler_f1": 0.6118279461279461, "top8_f1": 0.6216482891310477, "ler_tokens": 768138, "top8_tokens": 721938,
             "ler_latency": 2504.1058476557955, "top8_latency": 1753.3622361160815}


def main():
    out = OUT / "context_policies"; problems = []
    inputs = {n: C / n for n in ("top4_unconstrained", "top8_unconstrained", "ler_on_top4_unconstrained")}
    manif = {n: json.loads((d / "run_manifest.json").read_text()) for n, d in inputs.items()}
    ds_hash = {n: {ds: m["inputs"][ds] for ds in DATASETS} for n, m in manif.items()}
    cur = {ds: sha(E1[ds]) for ds in DATASETS}
    if len({json.dumps(h, sort_keys=True) for h in ds_hash.values()}) != 1: problems.append("dataset hashes differ across manifests")
    if ds_hash["top4_unconstrained"] != cur: problems.append("current E1 files differ from the manifests' hashes")
    B4 = {(b["dataset"], b["example_id"]): b for b in jl(inputs["top4_unconstrained"] / "backbone.jsonl")}
    B8 = {(b["dataset"], b["example_id"]): b for b in jl(inputs["top8_unconstrained"] / "backbone.jsonl")}
    RP = {(r["dataset"], r["example_id"]): r for r in jl(inputs["ler_on_top4_unconstrained"] / "repair.jsonl")}
    if manif["ler_on_top4_unconstrained"]["inputs"]["backbone"] != sha(inputs["top4_unconstrained"] / "backbone.jsonl"):
        problems.append("LER repair run was not built from this top-4 backbone file")
    n4 = len(jl(inputs["top4_unconstrained"] / "backbone.jsonl")); n8 = len(jl(inputs["top8_unconstrained"] / "backbone.jsonl"))
    if n4 != len(B4) or n8 != len(B8): problems.append("duplicate keys in a backbone file")
    if set(B4) != set(B8): problems.append("top-4 and top-8 key sets differ")
    trig = {k for k, b in B4.items() if b["trigger"]}
    if set(RP) != trig: problems.append("repair keys != top-4 triggers")
    g = gold(E1)

    ler = {k: (RP[k]["arms"]["LER_k2"]["answer"] if k in RP else b["answer"]) for k, b in B4.items()}
    top8 = {k: b["answer"] for k, b in B8.items()}
    top4 = {k: b["answer"] for k, b in B4.items()}
    S = {"LER": score_all(g, ler), "top8": score_all(g, top8), "top4": score_all(g, top4)}
    cost = {"LER": cost_sum([b["cost"] for b in B4.values()] +
                            [dict(r["arms"]["LER_k2"]["cost"], ce_pairs=r["arms"]["LER_k2"].get("ce_pairs", 0)) for r in RP.values()]),
            "top8": cost_sum([b["cost"] for b in B8.values()]), "top4": cost_sum([b["cost"] for b in B4.values()])}
    repro = {"ler_f1": S["LER"]["project"]["macro_f1"], "top8_f1": S["top8"]["project"]["macro_f1"],
             "ler_tokens": cost["LER"]["total_tokens"], "top8_tokens": cost["top8"]["total_tokens"],
             "ler_latency": cost["LER"]["summed_request_latency_s"], "top8_latency": cost["top8"]["summed_request_latency_s"]}
    repro_check = {k: {"published": PUBLISHED[k], "reproduced": v, "equal": abs(v - PUBLISHED[k]) < 1e-9} for k, v in repro.items()}
    for k, v in repro_check.items():
        if not v["equal"]: problems.append(f"aggregate {k} not reproduced: {v}")

    # primary and secondary contrasts (right minus left -> left = top8, right = LER)
    primary = boot(S["top8"]["project"]["_f1"], S["LER"]["project"]["_f1"])
    official = boot(S["top8"]["official"]["_f1"], S["LER"]["official"]["_f1"])
    em = boot(S["top8"]["project"]["_em"], S["LER"]["project"]["_em"])
    per_ds = {}
    for ds in DATASETS:
        sub = lambda d: {k: v for k, v in d.items() if k[0] == ds}
        per_ds[ds] = {"LER_f1": S["LER"]["project"]["per_dataset_f1"][ds], "top8_f1": S["top8"]["project"]["per_dataset_f1"][ds],
                      "LER_minus_top8": boot(sub(S["top8"]["project"]["_f1"]), sub(S["LER"]["project"]["_f1"])),
                      "LER_abstentions": S["LER"]["per_dataset_abstentions"][ds], "top8_abstentions": S["top8"]["per_dataset_abstentions"][ds]}

    # committed-answer changes: the top-4 commitments (LER keeps them by construction)
    committed = sorted(k for k in B4 if k not in trig)
    cat = Counter(); rows = []
    for k in sorted(B4):
        a4, a8, al = top4[k], top8[k], ler[k]
        f4, f8, fl = (S[n]["project"]["_f1"][k] for n in ("top4", "top8", "LER"))
        e4, e8, el = (S[n]["project"]["_em"][k] for n in ("top4", "top8", "LER"))
        row = {"dataset": k[0], "example_id": k[1], "top4_trigger": k in trig, "top4_answer": a4, "LER_answer": al, "top8_answer": a8,
               "top4_f1": f4, "LER_f1": fl, "top8_f1": f8, "top4_em": e4, "LER_em": el, "top8_em": e8,
               "LER_f1_official": S["LER"]["official"]["_f1"][k], "top8_f1_official": S["top8"]["official"]["_f1"][k]}
        if k not in trig:
            raw_changed = a4.strip() != a8.strip(); norm_changed = project_norm(a4) != project_norm(a8)
            c = ("unchanged" if not raw_changed else "style_only" if not norm_changed else
                 "newly_abstained" if nf(a8) else "exact_to_nonexact" if e4 == 1 and e8 < 1 else
                 "nonexact_to_exact" if e4 < 1 and e8 == 1 else "f1_up" if f8 > f4 else "f1_down" if f8 < f4 else "changed_same_f1")
            cat[c] += 1; row["commitment_change_under_top8"] = c
        else:
            row["commitment_change_under_top8"] = ""
        rows.append(row)
    trig_out = {}
    for n in ("LER", "top8"):
        c = Counter()
        for k in trig:
            a = ler[k] if n == "LER" else top8[k]
            c["abstained" if nf(a) else "exact" if S[n]["project"]["_em"][k] == 1 else "partial" if S[n]["project"]["_f1"][k] > 0 else "zero"] += 1
        trig_out[n] = dict(c)

    # optional offline composition: gated top-8 (top-4 commitments kept; saved top-8 answers on top-4 triggers)
    rank_equal = all([(r["pid"], r["score"]) for r in B4[k]["ranking"]] == [(r["pid"], r["score"]) for r in B8[k]["ranking"]] for k in B4)
    gated = {k: (top8[k] if k in trig else top4[k]) for k in B4}
    S["gated_top8"] = score_all(g, gated)
    req8 = {q["request_id"]: q for q in jl(inputs["top8_unconstrained"] / "requests.jsonl")}
    gcost = cost_sum([b["cost"] for b in B4.values()] +
                     [{"prompt_tokens": sum(req8[i].get("prompt_eval_count") or 0 for i in B8[k]["cost"]["request_ids"]),
                       "completion_tokens": sum(req8[i].get("eval_count") or 0 for i in B8[k]["cost"]["request_ids"]),
                       "generation_calls": len(B8[k]["cost"]["request_ids"]),
                       "summed_request_latency_s": sum(req8[i].get("wall_s") or 0.0 for i in B8[k]["cost"]["request_ids"]),
                       "ce_pairs": 0 if rank_equal else B8[k]["cost"].get("ce_pairs", 0), "ce_s": 0.0 if rank_equal else B8[k]["cost"].get("ce_s", 0.0)}
                      for k in trig])
    missing_req = [i for k in trig for i in B8[k]["cost"]["request_ids"] if i not in req8]
    if missing_req: problems.append(f"{len(missing_req)} top-8 request ids not found")
    gated_vs = {"LER_minus_gated_top8": boot(S["gated_top8"]["project"]["_f1"], S["LER"]["project"]["_f1"]),
                "gated_top8_minus_top8": boot(S["top8"]["project"]["_f1"], S["gated_top8"]["project"]["_f1"])}

    for r in rows: r["gated_top8_f1"] = S["gated_top8"]["project"]["_f1"][(r["dataset"], r["example_id"])]
    write_csv(out / "context_policy_scores.csv", rows)
    res = {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems,
           "inputs": {n: {"dir": str(d), "backbone_or_repair_sha256": sha(d / ("repair.jsonl" if "ler_on" in n else "backbone.jsonl")),
                          "requests_sha256": sha(d / "requests.jsonl"), "manifest_fingerprint": manif[n].get("fingerprint")}
                      for n, d in inputs.items()},
           "dataset_files_sha256": cur, "questions": len(B4), "top4_triggers": len(trig), "top4_commitments": len(committed),
           "aggregate_reproduction": repro_check,
           "scores": {n: strip(s) for n, s in S.items()}, "costs": cost | {"gated_top8": gcost},
           "primary_LER_minus_top8_project_f1": primary, "sensitivity_official_f1": official, "LER_minus_top8_project_em": em,
           "per_dataset": per_ds, "commitment_changes_under_top8": dict(cat), "trigger_outcomes": trig_out,
           "gated_top8": {"ranking_identical_in_top4_and_top8_runs": rank_equal,
                          "cost_rule": "all top-4 costs + recorded top-8 reader requests on top-4 trigger keys; top-8 CE cost excluded "
                                       "because the rankings are identical (reuse)" if rank_equal else "top-8 CE cost charged on trigger keys",
                          "contrasts": gated_vs},
           "limitations": ["Intervals measure question-sampling uncertainty conditional on the saved outputs; the policies ran in "
                           "separate executions, so serving variation is not included (FULL_V2 serving-variation study: 6.6-9.3% of "
                           "answers differ between executions of one configuration).",
                           "Latency and token totals are single-run descriptive quantities; no latency significance is computed.",
                           "The gated top-8 policy is an offline composition from separate recorded executions; it uses the "
                           "unconstrained AnswerAgent, not LER's GroundedReader, so it is not a matched-reader selection experiment, "
                           "and its recomposed latency is not a measured deployment wall time.",
                           "An interval that includes zero establishes neither a difference nor equality."]}
    write_json(out / "context_policy_comparison.json", res)
    print(json.dumps({"status": res["status"], "problems": problems, "primary": primary, "official": official,
                      "per_dataset": {d: v["LER_minus_top8"] for d, v in per_ds.items()}, "commitments": dict(cat),
                      "triggers": trig_out, "rank_equal": rank_equal, "gated": {k: v for k, v in gated_vs.items()},
                      "gated_f1": S["gated_top8"]["project"]["macro_f1"], "gated_tokens": gcost["total_tokens"],
                      "gated_latency": gcost["summed_request_latency_s"]}, indent=1))


if __name__ == "__main__":
    main()
