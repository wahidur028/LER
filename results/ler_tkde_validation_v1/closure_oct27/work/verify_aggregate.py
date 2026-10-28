"""Closure item 1(c), U/S reader totals: recompute supplement tab:aggregate (policy totals over the same 300 questions),
its prose, and tab:e1 (shipped-reader context study) from the original context-study executions in FULL_V2/context/*:
uniform rows from each run's backbone.jsonl; LER rows compose the run's K=4 backbone (manifest backbone_run) with the
repair arm of ler_on_top4_{unconstrained,shipped}. Cohort: the 300-question E4 set (exp_e1_efficiency/cohort/*_e1.jsonl).
Scoring: variant B. Totals: tokens = prompt + completion; Gen = generation calls; CE = cross-encoder pairs; Lat. = summed
request latency plus the logged cross-encoder time of the run (LER: backbone + repair request time; the additional
conditioned-selection time of the LER repair was not retained in these executions). Marginal tokens use
the unconstrained K=4 reference. Paired CIs: campaign replica (20,000, seed 20261002, dataset strata).

    python verify_aggregate.py [--root ROOT] -> outputs/aggregate.json, outputs/rows/aggregate_rows.csv
"""
from closure_common import *

ROWS = [("Whole pool, U", "all_unconstrained", None), ("K=16, U", "top16_unconstrained", None), ("LER k=4, U", "ler_on_top4_unconstrained", "LER_k4"),
        ("K=8, U", "top8_unconstrained", None), ("LER k=2, U", "ler_on_top4_unconstrained", "LER_k2"), ("LER k=2, S", "ler_on_top4_shipped", "LER_k2"),
        ("K=8, S", "top8_shipped", None), ("K=4, S", "top4_shipped", None), ("K=4, U (ref.)", "top4_unconstrained", None), ("Whole pool, S", "all_shipped", None),
        ("Rerank K=2 (S)", "top2_shipped", None), ("Rerank K=6 (S)", "top6_shipped", None), ("Rerank K=10 (S)", "top10_shipped", None), ("LER k=4, S", "ler_on_top4_shipped", "LER_k4")]
P_AGG = {"Whole pool, U": ("0.6337", "0.5467", 164, 967262, 353, 0, "1877.7", 5898, 13870), "K=16, U": ("0.6337", "0.5467", 164, 908753, 355, 3999, "1795.0", 5541, 12097),
         "LER k=4, U": ("0.6305", "0.5400", 162, 788943, 538, 4981, "2521.5", 4870, 9013), "K=8, U": ("0.6264", "0.5400", 162, 721938, 367, 3999, "1753.4", 4456, 6851),
         "LER k=2, U": ("0.6204", "0.5300", 159, 768138, 544, 4981, "2504.1", 4831, 9235), "LER k=2, S": ("0.6087", "0.5067", 152, 740083, 534, 4955, "2586.1", 4869, None),
         "K=8, S": ("0.5915", "0.5100", 153, 633989, 358, 3999, "1814.1", 4144, None), "K=4, S": ("0.5209", "0.4267", 128, 485414, 386, 3999, "1721.9", 3792, None),
         "K=4, U (ref.)": ("0.5200", "0.4367", 131, 509547, 393, 3999, "1637.1", 3890, None), "Whole pool, S": ("0.3633", "0.3000", 90, 796887, 441, 0, "2424.7", 8854, None)}
P_E1 = {"Whole pool, S": ("0.3633", "0.3000", "0.477", 2656, "1.47", "0.0", "8.1"), "Rerank K=2 (S)": ("0.4121", "0.3467", "0.437", 1286, "1.43", "13.3", "5.3"),
        "K=4, S": ("0.5209", "0.4267", "0.303", 1618, "1.29", "13.3", "5.7"), "Rerank K=6 (S)": ("0.5601", "0.4800", "0.283", 1965, "1.27", "13.3", "6.2"),
        "K=8, S": ("0.5915", "0.5100", "0.213", 2113, "1.19", "13.3", "6.0"), "Rerank K=10 (S)": ("0.5915", "0.5100", "0.213", 2113, "1.19", "13.3", "6.0"),
        "LER k=2, S": ("0.6087", "0.5067", "0.190", 2467, "1.78", "16.5", "8.6"), "LER k=4, S": ("0.6269", "0.5267", "0.177", 2517, "1.76", "16.5", "8.6")}
P_CI = {"LER k=2, U - K=4, U (ref.)": ("+0.1004", "+0.0689", "+0.1344"), "LER k=4, U - K=4, U (ref.)": ("+0.1105", "+0.0771", "+0.1460"), "LER k=2, U - K=8, U": ("-0.0059", "-0.0392", "+0.0270"),
        "LER k=2, S - K=4, S": ("+0.0878", "+0.0582", "+0.1193"), "LER k=4, S - K=4, S": ("+0.1060", "+0.0733", "+0.1400")}


def main():
    a = args(); V, GoldV2, nf, scorer = setup(a.root); F = V / "FULL_V2/context"; files = e4_files(a.root)
    need = [*files.values(), V / "alias_sensitivity_v1/mapping/alias_refs.json"]
    for _, d, arm in ROWS: need += [F / d / ("repair.jsonl" if arm else "backbone.jsonl"), F / d / "run_manifest.json"]
    require(need); g = gold(V, GoldV2, files)
    BB = {}
    def backbone(d):
        if d not in BB: BB[d] = {(b["dataset"], b["example_id"]): b for b in jl(F / d / "backbone.jsonl")}
        return BB[d]
    res, scores, rows = {}, {}, []
    for label, d, arm in ROWS:
        if arm:
            m = json.load(open(F / d / "run_manifest.json")); bd = Path(m["config"]["backbone_run"]).name; B = backbone(bd)
            R = {(r["dataset"], r["example_id"]): r for r in jl(F / d / "repair.jsonl")}
            assert set(R) == {k for k, b in B.items() if b["trigger"]}, label
        else:
            B = backbone(d); R = {}; bd = d
        tot = {"prompt_tokens": 0, "completion_tokens": 0, "generation_calls": 0, "ce_pairs": 0, "summed_request_latency_s": 0.0, "ce_s": 0.0}; sc = {}; ex = abst = 0
        for k, b in B.items():
            ans = R[k]["arms"][arm]["answer"] if k in R else b["answer"]; em, f1 = g.score(k, ans, "project"); sc[k] = f1; ex += em == 1; abst += nf(ans)
            c = dict(b["cost"]); c["ce_pairs"] = b["cost"].get("ce_pairs", 0); c["ce_s"] = b["cost"].get("ce_s", 0.0)
            if k in R:
                ar = R[k]["arms"][arm]
                for f in ("prompt_tokens", "completion_tokens", "generation_calls", "summed_request_latency_s"): c[f] += ar["cost"][f]
                c["ce_pairs"] += ar.get("ce_pairs", 0); c["ce_s"] += ar.get("ce_s", 0.0)
            for f in tot: tot[f] += c[f]
            rows.append({"study": "FULL_V2/context", "row": label, "run": d, "backbone_run": bd, "arm": arm or "", "dataset": k[0], "example_id": k[1], "answered": int(not nf(ans)), "em": em, "f1": round(f1, 6),
                         "prompt_tokens": c["prompt_tokens"], "completion_tokens": c["completion_tokens"], "generation_calls": c["generation_calls"], "ce_pairs": c["ce_pairs"],
                         "summed_request_latency_s": round(c["summed_request_latency_s"], 4), "ce_s": round(c["ce_s"], 4)})
        per, mac = macro(sc); em_mac = mean([mean(g.score(k, (R[k]["arms"][arm]["answer"] if k in R else b["answer"]), "project")[0] for k, b in B.items() if k[0] == ds) for ds in DS])
        tokens = tot["prompt_tokens"] + tot["completion_tokens"]
        res[label] = {"run": d, "backbone_run": bd, "arm": arm, "questions": len(B), "macro_f1": mac, "macro_em": em_mac, "exact": ex, "abstentions": abst, "tokens": tokens, "gen": tot["generation_calls"],
                      "ce_pairs": tot["ce_pairs"], "request_latency_s": tot["summed_request_latency_s"], "ce_s": tot["ce_s"], "latency_s": tot["summed_request_latency_s"] + tot["ce_s"], "tok_per_exact": tokens / ex}
        scores[label] = sc
    T0, C0 = res["K=4, U (ref.)"]["tokens"], res["K=4, U (ref.)"]["exact"]
    for label in res:
        r = res[label]; r["tok_per_extra_exact"] = (r["tokens"] - T0) / (r["exact"] - C0) if r["exact"] > C0 else None
    cis = {name: boot(scores[name.split(" - ")[1]], scores[name.split(" - ")[0]], reps=a.reps) for name in P_CI}
    cmpv = {"tab:aggregate": {}, "tab:e1": {}, "contrasts": {}, "prose": {}}
    for label, p in P_AGG.items():
        r = res[label]
        cmpv["tab:aggregate"][label] = {"F1": (p[0], f"{r['macro_f1']:.4f}"), "EM": (p[1], f"{r['macro_em']:.4f}"), "Exact": (p[2], r["exact"]), "Tokens": (p[3], r["tokens"]), "Gen": (p[4], r["gen"]),
                                        "CE": (p[5], r["ce_pairs"]), "Lat": (p[6], f"{r['latency_s']:.1f}"), "Tok/exact": (p[7], round(r["tok_per_exact"])),
                                        "Tok/extra": (p[8], (round(r["tok_per_extra_exact"]) if (r["tok_per_extra_exact"] and p[8] is not None) else None))}
    for label, p in P_E1.items():
        r = res[label]; n = r["questions"]
        cmpv["tab:e1"][label] = {"F1": (p[0], f"{r['macro_f1']:.4f}"), "EM": (p[1], f"{r['macro_em']:.4f}"), "Abst": (p[2], f"{r['abstentions'] / n:.3f}"), "Tokens/q": (p[3], round(r["tokens"] / n)),
                                 "Gen/q": (p[4], f"{r['gen'] / n:.2f}"), "CE/q": (p[5], f"{r['ce_pairs'] / n:.1f}"), "time/q (latency+ce_s)": (p[6], f"{r['latency_s'] / n:.1f}"), "time/q request latency only": f"{r['request_latency_s'] / n:.1f}"}
    for name, p in P_CI.items(): cmpv["contrasts"][name] = (p, (f"{cis[name]['delta']:+.4f}", f"{cis[name]['ci95'][0]:+.4f}", f"{cis[name]['ci95'][1]:+.4f}"))
    L2, K16, WP, K8 = res["LER k=2, U"], res["K=16, U"], res["Whole pool, U"], res["K=8, U"]
    cmpv["prose"] = {"fewer tokens vs K16 % (15.5)": f"{100 * (1 - L2['tokens'] / K16['tokens']):.1f}", "fewer tokens vs whole pool % (20.6)": f"{100 * (1 - L2['tokens'] / WP['tokens']):.1f}",
                     "more latency vs K16 % (39.5)": f"{100 * (L2['latency_s'] / K16['latency_s'] - 1):.1f}", "more latency vs whole pool % (33.4)": f"{100 * (L2['latency_s'] / WP['latency_s'] - 1):.1f}",
                     "gen calls 544/355/353": (L2["gen"], K16["gen"], WP["gen"]), "K8 U 0.6264 / 721,938 / 1,753.4": (f"{K8['macro_f1']:.4f}", K8["tokens"], f"{K8['latency_s']:.1f}"),
                     "k4 S 0.6269 vs k2 S 0.6087": (f"{res['LER k=4, S']['macro_f1']:.4f}", f"{res['LER k=2, S']['macro_f1']:.4f}")}
    out = {"definition": __doc__, "rows": res, "contrasts": cis, "comparison_with_printed": cmpv, "settings": {"replicates": a.reps, "seed": SEED, "scoring": "variant B"}, "meta": meta(__file__, need + [scorer])}
    (OUT / "rows").mkdir(exist_ok=True); write_csv(OUT / "rows/aggregate_rows.csv", rows); write_json(OUT / "aggregate.json", out); print(json.dumps(cmpv, indent=1))


if __name__ == "__main__": main()
