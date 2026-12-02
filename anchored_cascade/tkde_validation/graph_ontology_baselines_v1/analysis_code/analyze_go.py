#!/usr/bin/env python3
"""GO-v1 analysis (PROTOCOL_GO.md v1.2 section 8). CPU only, saved records only.

Inputs:
- the 900-question study: adapted_baselines_900_v1/outputs/per_question.csv (8 baselines and LER, scored) and
  RESULTS_900.json (published contrasts, for the reproduction check);
- the GO-v1 test runs: runs/ograg_T and runs/hipporag_N (rows.jsonl), with the native answers and the common-reader
  answers.

Method (the rules of analyze_900.py):
- scores: variant B;
- per method: dataset means for each cohort -> cohort macro -> mean and SD (ddof=1) of the 3 cohort macros;
- contrasts: LER minus each method, joint paired bootstrap over questions within the 9 cohort x dataset strata,
  20,000 replicates, seed 20261111 (score_addexp.boot);
- family: the 8 published contrasts plus LER - HippoRAG 2 and LER - OG-RAG (native) = 10, Bonferroni 99.5%; 95% also;
- common-reader variants: 95% intervals only (secondary).

Checks: the scorer gives the published LER EM/F1 for every question; boot() with m=8 gives the published 8 contrasts exactly.

    /home/jovyan/anaconda3/envs/graphrag/bin/python analyze_go.py [--partial]
"""
from __future__ import annotations
import csv, importlib.util, json, sys
from pathlib import Path
from statistics import fmean, stdev

HERE = Path(__file__).resolve().parent.parent   # the code folder (go_common.py)
sys.path.insert(0, str(HERE))
from go_common import ROOT, V, STUDY, DATASETS, scorer, sha_file  # noqa: E402

B900 = V / "adapted_baselines_900_v1"
_spec = importlib.util.spec_from_file_location("score_addexp", V / "addexp_v1_oct28/code/score_addexp.py")
_sa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_sa); boot = _sa.boot
SEED, COH = 20261111, ("101", "102", "103")
OLD = ["IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3", "ICR-Q", "LER"]
NEW = {"HippoRAG 2": ("hipporag_N", "native"), "OG-RAG": ("ograg_T", "native"),
       "HippoRAG 2 + common reader": ("hipporag_N", "reader"), "OG-RAG + common reader": ("ograg_T", "reader")}


def main() -> int:
    partial = "--partial" in sys.argv; checks = []
    def add(name, ok, detail=None): checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})
    score = scorer("test900")
    rec = {m: {} for m in OLD + list(NEW)}
    for r in csv.DictReader((B900 / "outputs/per_question.csv").open(encoding="utf-8")):
        rec[r["method"]][(r["cohort"], r["dataset"], r["example_id"])] = {
            "answer": r["answer"], "em": float(r["em"]), "f1": float(r["f1"]), "answered": float(r["answered"]),
            "tokens": int(r["prompt_tokens"]) + int(r["completion_tokens"]), "calls": int(r["calls"]), "time": float(r["policy_time_s"])}
    keys = sorted(rec["LER"]); add("900 study: 900 questions for every published method", all(len(rec[m]) == 900 for m in OLD))
    bad = sum(1 for k, v in rec["LER"].items() if score(k[0], k[1], k[2], v["answer"]) != (v["em"], v["f1"]))
    add("scorer reproduces the published LER EM/F1 on every question", bad == 0, {"mismatches": bad})
    diag = {}
    for name, (run, kind) in NEW.items():
        p = STUDY / "runs" / run / "rows.jsonl"
        rows = [json.loads(l) for l in p.open()] if p.exists() else []
        for r in rows:
            k = (r["cohort"], r["dataset"], r["example_id"]); c = r["cost"]
            ans = r["answer"] if kind == "native" else (r["common_reader"] or {}).get("answer", "")
            em, f1 = score(k[0], k[1], k[2], ans)
            q_tok = c["query"]["prompt_tokens"] + c["query"]["completion_tokens"]
            rd_tok = c["reader"]["prompt_tokens"] + c["reader"]["completion_tokens"]
            # query-time cost: native = the method's query calls; common reader = the method's retrieval-time calls
            # (all query calls except its own answer call are kept; HippoRAG: filter; OG-RAG: none) + the reader
            v = {"answer": ans, "em": em, "f1": f1, "answered": 0.0 if (not str(ans).strip() or str(ans).strip().upper() == "NOT_FOUND") else 1.0,
                 "tokens": q_tok if kind == "native" else rd_tok, "calls": c["query"]["calls"] if kind == "native" else c["reader"]["calls"],
                 "time": r["result"].get("time_s", {}).get("query_wall", 0.0) if kind == "native" else (r["common_reader"] or {}).get("wall_s", 0.0),
                 "index_tokens": c["index"]["prompt_tokens"] + c["index"]["completion_tokens"],
                 "index_tokens_nosharing": c["index"]["nosharing_prompt_tokens"] + c["index"]["nosharing_completion_tokens"],
                 "index_calls": c["index"]["calls"], "index_calls_nosharing": c["index"]["calls"] + c["index"]["cache_hits"],
                 "index_time": r["result"].get("time_s", {}).get("index_wall", 0.0), "index_model_s_nosharing": c["index"]["nosharing_model_wall_s"]}
            rec[name][k] = v
        if kind == "native":
            res = [r["result"] for r in rows]
            diag[name] = {"rows": len(rows), "pipeline_errors": sum(1 for x in res if x.get("pipeline_error")),
                          "length_stops": sum(r["cost"]["index"]["length_stops"] + r["cost"]["query"]["length_stops"] for r in rows),
                          "empty_contents": sum(r["cost"]["index"]["empty_contents"] + r["cost"]["query"]["empty_contents"] for r in rows)}
            if run.startswith("hipporag"):
                from score_v2 import GoldV2
                g = {c: GoldV2([(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DATASETS]) for c in COH}
                rc = []
                for r in rows:
                    grp = g[r["cohort"]].groups.get((r["dataset"], r["example_id"]), [])
                    if grp: rc.append(sum(1 for gg in grp if set(gg) & set(r["result"]["top5_pids"])) / len(grp))
                diag[name].update({"filter_fallback_questions": sum(1 for x in res if x.get("graph_seeds_empty")),
                                   "openie_outputs_replaced": sum(len(x.get("openie_outputs_replaced", [])) for x in res),
                                   "gold_group_recall_at_5": fmean(rc) if rc else None,
                                   "mean_graph": {kk: fmean(x["graph_info"].get(kk, 0) for x in res if x.get("graph_info")) for kk in
                                                  ("num_phrase_nodes", "num_passage_nodes", "num_extracted_triples", "num_synonymy_triples")} if res else {}})
            else:
                ms = [s for x in res for s in x.get("map_stats", [])]
                diag[name].update({"empty_context_questions": sum(1 for x in res if x.get("empty_context")),
                                   "chunks": len(ms), "invalid_json_chunks": sum(s["invalid_json"] for s in ms), "no_graph_chunks": sum(s["no_graph"] for s in ms),
                                   "items_dropped": sum(s["items_dropped"] for s in ms), "null_values_removed": sum(s["null_values_removed"] for s in ms),
                                   "mean_hypergraph": {kk: fmean(x["hypergraph"][kk] for x in res if x.get("hypergraph")) for kk in ("nodes", "hyperedges")} if res else {}})
    methods = [m for m in OLD + list(NEW) if len(rec[m]) == 900 or (partial and rec[m])]
    if not partial: add("every new method has all 900 questions", all(len(rec[m]) == 900 and set(rec[m]) == set(keys) for m in NEW), {m: len(rec[m]) for m in NEW})
    # aggregates (analyze_900 rules)
    agg = {}
    for m in methods:
        out = {}
        for f in ("f1", "em", "answered"):
            vals = [fmean(fmean(v[f] for k, v in rec[m].items() if k[0] == c and k[1] == ds) for ds in DATASETS) for c in COH
                    if all(any(k[0] == c and k[1] == ds for k in rec[m]) for ds in DATASETS)]
            out[f] = {"mean": fmean(vals) if vals else None, "sd": stdev(vals) if len(vals) > 1 else None, "cohort_values": vals}
            out[f + "_by_dataset"] = {ds: fmean(v[f] for k, v in rec[m].items() if k[1] == ds) for ds in DATASETS if any(k[1] == ds for k in rec[m])}
        for f in ("tokens", "calls", "time") + (("index_tokens", "index_tokens_nosharing", "index_calls", "index_calls_nosharing", "index_time", "index_model_s_nosharing") if m in NEW else ()):
            out[f] = fmean(v[f] for v in rec[m].values())
        agg[m] = out
    # contrasts
    f1s = {m: {(f"{k[0]}/{k[1]}", k[2]): v["f1"] for k, v in rec[m].items()} for m in methods}
    ems = {m: {(f"{k[0]}/{k[1]}", k[2]): v["em"] for k, v in rec[m].items()} for m in methods}
    pub = json.loads((B900 / "outputs/RESULTS_900.json").read_text())["contrasts"]
    old_con = {f"LER - {m}": {"LER": 1.0, m: -1.0} for m in OLD if m != "LER"}
    rep = boot(f1s, old_con, 8, replicates=20000, seed=SEED)
    same = all(abs(rep[n][x] - pub["f1"][n][x]) < 1e-12 if x == "delta" else all(abs(a - b) < 1e-12 for a, b in zip(rep[n][x], pub["f1"][n][x]))
               for n in old_con for x in ("delta", "ci95", "ci_bonferroni"))
    add("boot() with m=8 reproduces the 8 published F1 contrasts exactly (delta, 95%, 99.375%)", same)
    contr = {}
    if not partial or all(len(rec[m]) == 900 for m in ("HippoRAG 2", "OG-RAG")):
        fam = {**old_con, "LER - HippoRAG 2": {"LER": 1.0, "HippoRAG 2": -1.0}, "LER - OG-RAG": {"LER": 1.0, "OG-RAG": -1.0}}
        contr["f1_family10"] = boot(f1s, fam, 10, replicates=20000, seed=SEED)
        contr["em_family10"] = boot(ems, fam, 10, replicates=20000, seed=SEED)
        sec = {"LER - HippoRAG 2 + common reader": {"LER": 1.0, "HippoRAG 2 + common reader": -1.0},
               "LER - OG-RAG + common reader": {"LER": 1.0, "OG-RAG + common reader": -1.0},
               "HippoRAG 2 + common reader - HippoRAG 2": {"HippoRAG 2 + common reader": 1.0, "HippoRAG 2": -1.0},
               "OG-RAG + common reader - OG-RAG": {"OG-RAG + common reader": 1.0, "OG-RAG": -1.0}}
        contr["f1_secondary_95"] = boot(f1s, sec, 1, replicates=20000, seed=SEED)
        add("family10: the 8 old contrasts keep their published delta and 95% interval",
            all(abs(contr["f1_family10"][n]["delta"] - pub["f1"][n]["delta"]) < 1e-12 and all(abs(a - b) < 1e-12 for a, b in zip(contr["f1_family10"][n]["ci95"], pub["f1"][n]["ci95"])) for n in old_con))
    out = {"methods": methods, "aggregates": agg, "contrasts": contr, "diagnostics": diag, "checks": checks, "partial": partial,
           "inputs": {"per_question_900": sha_file(B900 / "outputs/per_question.csv"), "results_900": sha_file(B900 / "outputs/RESULTS_900.json"),
                      **{run: sha_file(STUDY / "runs" / run / "rows.jsonl") for run in ("hipporag_N", "ograg_T") if (STUDY / "runs" / run / "rows.jsonl").exists()}},
           "protocol_sha256": sha_file(STUDY / "PROTOCOL_GO.md"), "script_sha256": sha_file(Path(__file__))}
    (STUDY / "analysis").mkdir(exist_ok=True)
    (STUDY / "analysis" / ("RESULTS_GO_partial.json" if partial else "RESULTS_GO.json")).write_text(json.dumps(out, indent=1, default=str))
    with (STUDY / "analysis" / ("per_question_go_partial.csv" if partial else "per_question_go.csv")).open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["method", "cohort", "dataset", "example_id", "answer", "em", "f1", "answered", "tokens", "calls", "time_s",
                                       "index_tokens", "index_tokens_nosharing", "index_calls", "index_time_s"])
        for m in methods:
            for k in sorted(rec[m]):
                v = rec[m][k]; w.writerow([m, *k, v["answer"], v["em"], repr(v["f1"]), v["answered"], v["tokens"], v["calls"], repr(v["time"]),
                                           v.get("index_tokens", 0), v.get("index_tokens_nosharing", 0), v.get("index_calls", 0), repr(v.get("index_time", 0.0))])
    print(json.dumps({"checks_pass": all(c["pass"] for c in checks), "failed": [c["check"] for c in checks if not c["pass"]],
                      "f1": {m: (round(agg[m]["f1"]["mean"], 4) if agg[m]["f1"]["mean"] is not None else None) for m in methods},
                      "rows": {m: len(rec[m]) for m in methods}}, indent=1))
    return 0 if all(c["pass"] for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
