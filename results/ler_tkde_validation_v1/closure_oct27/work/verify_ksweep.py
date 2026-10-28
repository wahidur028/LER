"""Closure item 1(b): reproduce the separate k-sweep execution (supplement tab:ksweep and its prose) from that
execution's own rows: FULL_V2/ksweep_c102/{repair,requests}.jsonl (cohort 2, 496 RAG-baseline abstentions, arms
LER_k2/LER_k3/LER_k4 interleaved in one execution, 4 Oct 2026). Scoring: variant B (primary). End-to-end composes the
arm answer on triggers with the cohort-2 RAG baseline answers (AV2_AV3/cohort102/backbone.jsonl). Paired bootstraps:
campaign replica (20,000, seed 20261002, dataset strata, index quantiles). Distinct from the main campaign and from
the fresh four-policy study; nothing here is compared across executions except the cohort-1 k=2 vs k=4 row, which is
recomputed from FULL_V2/ablations_c101 (its own execution).

    python verify_ksweep.py [--root ROOT] -> outputs/ksweep.json, outputs/rows/ksweep_rows.csv
"""
from collections import Counter
from closure_common import *

P = {"LER_k2": {"Answ": 214, "Exact": 165, "Partial": 36, "Zero": 13, "F1": "0.4039", "zero_rate": "0.061", "tokens": 2760},
     "LER_k3": {"Answ": 233, "Exact": 173, "Partial": 36, "Zero": 24, "F1": "0.4129", "zero_rate": "0.103", "tokens": 2850, "delta": ("+0.0089", "-0.0233", "+0.0415")},
     "LER_k4": {"Answ": 235, "Exact": 177, "Partial": 36, "Zero": 22, "F1": "0.4297", "zero_rate": "0.094", "tokens": 2992, "delta": ("+0.0257", "-0.0055", "+0.0585")}}
PROSE = {"requests": 2305, "baseline_e2e_f1": "0.5031", "e2e_f1": {"LER_k2": "0.6268", "LER_k3": "0.6321", "LER_k4": "0.6352"},
         "e2e_delta": {"LER_k3": ("+0.0053", "-0.0017", "+0.0125"), "LER_k4": ("+0.0084", "+0.0008", "+0.0163")},
         "cohort1_k2_minus_k4": ("-0.0317", "-0.0605", "-0.0031"), "extra_tokens_k4": 232}


def main():
    a = args(); V, GoldV2, nf, scorer = setup(a.root)
    d = V / "FULL_V2/ksweep_c102"; files = cohort_files(a.root, "102"); bbp = V / "AV2_AV3/cohort102/backbone.jsonl"; abl = V / "FULL_V2/ablations_c101/repair.jsonl"
    require([d / "repair.jsonl", d / "requests.jsonl", d / "run_manifest.json", bbp, abl, *files.values()])
    g = gold(V, GoldV2, files); B = {(b["dataset"], b["example_id"]): b for b in jl(bbp)}; R = {(r["dataset"], r["example_id"]): r for r in jl(d / "repair.jsonl")}
    trig = {k for k, b in B.items() if b["trigger"]}
    out = {"definition": __doc__, "invariants": {"backbone_questions": len(B), "triggers": len(trig), "repair_rows": len(R), "repair_rows_equal_triggers": set(R) == trig}}
    Q = jl(d / "requests.jsonl"); ids = {q["request_id"] for q in Q}
    ref = [i for r in R.values() for x in r["arms"].values() for i in x["cost"]["request_ids"]]
    out["requests"] = {"count": len(Q), "unique_ids": len(ids), "done_reasons": dict(Counter(q["done_reason"] for q in Q)), "error_fields": sum(1 for q in Q if q.get("error")),
                       "overflow_risk": sum(1 for q in Q if q.get("context_overflow_risk")), "referenced_by_arms": len(ref), "referenced_unique": len(set(ref)),
                       "referenced_not_in_log": len(set(ref) - ids), "log_not_referenced": len(ids - set(ref)), "models": dict(Counter(q["model"] for q in Q)),
                       "options": dict(Counter(json.dumps(q["options"], sort_keys=True) for q in Q))}
    arms = ("LER_k2", "LER_k3", "LER_k4"); F = {x: {} for x in arms}; E = {x: {} for x in arms}; stats = {}; rows = []
    for x in arms:
        c = Counter(); tok = gen = 0.0
        for k, r in R.items():
            ar = r["arms"][x]; em, f1 = g.score(k, ar["answer"], "project"); F[x][k], E[x][k] = f1, em
            ans = not nf(ar["answer"])
            if ans: c["exact" if em == 1 else ("partial" if f1 > 0 else "zero")] += 1
            tok += ar["cost"]["prompt_tokens"] + ar["cost"]["completion_tokens"]; gen += ar["cost"]["generation_calls"]
            rows.append({"study": "ksweep_c102", "cohort": 102, "dataset": k[0], "example_id": k[1], "arm": x, "answered": int(ans), "em": em, "f1": round(f1, 6),
                         "prompt_tokens": ar["cost"]["prompt_tokens"], "completion_tokens": ar["cost"]["completion_tokens"], "generation_calls": ar["cost"]["generation_calls"],
                         "ce_pairs": ar.get("ce_pairs"), "summed_request_latency_s": round(ar["cost"]["summed_request_latency_s"], 4)})
        answ = sum(c.values()); per, mac = macro(F[x])
        stats[x] = {"Answ": answ, "Exact": c["exact"], "Partial": c["partial"], "Zero": c["zero"], "trigger_macro_f1": mac, "trigger_macro_em": macro(E[x])[1],
                    "per_dataset_f1": per, "zero_rate": c["zero"] / answ, "tokens_per_trigger": tok / len(R), "gen_per_trigger": gen / len(R)}
    for x in ("LER_k3", "LER_k4"): stats[x]["delta_trigger_f1_vs_k2"] = boot(F["LER_k2"], F[x], reps=a.reps)
    # end-to-end on 1,500 questions
    E2 = {}
    for x in ("BACKBONE",) + arms:
        sc = {k: g.score(k, (R[k]["arms"][x]["answer"] if (x != "BACKBONE" and k in R) else b["answer"]), "project")[1] for k, b in B.items()}
        E2[x] = {"macro_f1": macro(sc)[1], "_s": sc}
    for x in ("LER_k3", "LER_k4"): E2[x]["delta_vs_k2"] = boot(E2["LER_k2"]["_s"], E2[x]["_s"], reps=a.reps)
    for x in E2: E2[x].pop("_s")
    # cohort-1 k=2 vs k=4 from the ablation execution
    g1 = gold(V, GoldV2, cohort_files(a.root, "101")); A1 = {(r["dataset"], r["example_id"]): r for r in jl(abl)}
    f2 = {k: g1.score(k, r["arms"]["LER_k2"]["answer"], "project")[1] for k, r in A1.items()}; f4 = {k: g1.score(k, r["arms"]["LER_k4"]["answer"], "project")[1] for k, r in A1.items()}
    c1 = boot(f4, f2, reps=a.reps)
    out["arms"] = stats; out["end_to_end"] = E2; out["cohort1_k2_minus_k4"] = c1
    # comparison with printed values
    cmpv = {}
    for x in arms:
        s = stats[x]; p = P[x]
        cmpv[x] = {"Answ": (p["Answ"], s["Answ"], p["Answ"] == s["Answ"]), "Exact": (p["Exact"], s["Exact"], p["Exact"] == s["Exact"]), "Partial": (p["Partial"], s["Partial"], p["Partial"] == s["Partial"]),
                   "Zero": (p["Zero"], s["Zero"], p["Zero"] == s["Zero"]), "F1": (p["F1"], f"{s['trigger_macro_f1']:.4f}"), "zero_rate": (p["zero_rate"], f"{s['zero_rate']:.3f}"), "tokens": (p["tokens"], round(s["tokens_per_trigger"])),
                   "e2e_f1": (PROSE["e2e_f1"][x], f"{E2[x]['macro_f1']:.4f}")}
        if "delta" in p:
            dd = s["delta_trigger_f1_vs_k2"]; cmpv[x]["delta"] = (p["delta"], (f"{dd['delta']:+.4f}", f"{dd['ci95'][0]:+.4f}", f"{dd['ci95'][1]:+.4f}"))
            ee = E2[x]["delta_vs_k2"]; cmpv[x]["e2e_delta"] = (PROSE["e2e_delta"][x], (f"{ee['delta']:+.4f}", f"{ee['ci95'][0]:+.4f}", f"{ee['ci95'][1]:+.4f}"))
    cmpv["requests"] = (PROSE["requests"], len(Q)); cmpv["baseline_e2e_f1"] = (PROSE["baseline_e2e_f1"], f"{E2['BACKBONE']['macro_f1']:.4f}")
    cmpv["cohort1_k2_minus_k4"] = (PROSE["cohort1_k2_minus_k4"], (f"{c1['delta']:+.4f}", f"{c1['ci95'][0]:+.4f}", f"{c1['ci95'][1]:+.4f}"))
    cmpv["extra_tokens_k4"] = (PROSE["extra_tokens_k4"], round(stats["LER_k4"]["tokens_per_trigger"]) - round(stats["LER_k2"]["tokens_per_trigger"]))
    out["comparison_with_printed"] = cmpv
    m = json.load(open(d / "run_manifest.json")); out["manifest"] = {k: m.get(k) for k in ("started", "model_digest", "python", "platform", "fingerprint")}
    out["settings"] = {"replicates": a.reps, "seed": SEED, "scoring": "variant B (project normaliser + aliases)", "strata": "dataset (sorted-key order)", "question_key_order": "sorted"}
    out["meta"] = meta(__file__, [d / "repair.jsonl", d / "requests.jsonl", d / "run_manifest.json", bbp, abl, *files.values(), scorer, V / "alias_sensitivity_v1/mapping/alias_refs.json"])
    (OUT / "rows").mkdir(exist_ok=True); write_csv(OUT / "rows/ksweep_rows.csv", rows); write_json(OUT / "ksweep.json", out)
    print(json.dumps(cmpv, indent=1))


if __name__ == "__main__": main()
