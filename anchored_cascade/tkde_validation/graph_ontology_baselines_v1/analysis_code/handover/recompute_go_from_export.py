#!/usr/bin/env python3
"""GO-v1: recompute every reported number from this package only (Python 3.10+, standard library, CPU, no GPU, no
network). Run from the package root:

    python3 -B recompute/recompute_go_from_export.py

Exactness: the analysis ran on Python 3.10. Python 3.12 changed the float algorithms of the built-in sum() and of
statistics.stdev (more exact), which can change the last bit of a sum or an SD. Thus the comparisons of aggregates and of
the dev gate are exact on Python <= 3.11 and use a tolerance of 1e-12 on Python >= 3.12 (TOL below). Per-question
values, the bootstrap contrasts and the diagnostics are compared exactly on every version.

It is an independent re-implementation of code/analysis_code/analyze_go.py, code/go_gate.py and
code/analysis_code/reader_variant_full_cost.py. It reuses only the project's scorer (deps/score_v2.py) and bootstrap
(deps/score_addexp.py), which define the method. It writes recompute_outputs/ and exits 0 only if every check passes. The package ships the outputs of a Python 3.10 run
in recompute_outputs/; check R1 compares the new outputs with them.
"""
from __future__ import annotations
import ast, csv, hashlib, importlib.util, io, json, sys
from pathlib import Path
from statistics import fmean, stdev

P = Path(__file__).resolve().parent.parent
OUT = P / "recompute_outputs"
SEED, COH, DATASETS = 20261111, ("101", "102", "103"), ("hotpotqa", "2wiki", "musique")
OLD = ["IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3", "ICR-Q", "LER"]
NEW = {"HippoRAG 2": ("hipporag_N", "native"), "OG-RAG": ("ograg_T", "native"),
       "HippoRAG 2 + common reader": ("hipporag_N", "reader"), "OG-RAG + common reader": ("ograg_T", "reader")}
checks = []
TOL = 0.0 if sys.version_info < (3, 12) else 1e-12


def check(name, ok, detail=None):
    checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})
    print(("PASS " if ok else "FAIL ") + name)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod; spec.loader.exec_module(mod); return mod


def same(a, b, tol=0.0):
    """Deep equality; floats equal within tol (0 = exact)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= tol
    return a == b


def first_diff(a, b, tol=0.0, path="$"):
    """Path and values of the first difference, or None."""
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys(): return {"path": path, "keys_only_left": sorted(set(a) - set(b)), "keys_only_right": sorted(set(b) - set(a))}
        for k in a:
            d = first_diff(a[k], b[k], tol, f"{path}.{k}")
            if d: return d
        return None
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b): return {"path": path, "len": [len(a), len(b)]}
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, tol, f"{path}[{i}]")
            if d: return d
        return None
    return None if same(a, b, tol) else {"path": path, "recomputed": a, "recorded": b}


def main() -> int:
    OUT.mkdir(exist_ok=True)
    # ---- A. package integrity
    man = P / "MANIFEST.sha256"
    shipped = {}
    if man.exists():
        ent = [l.split("  ", 1) for l in man.read_text().splitlines() if l.strip()]
        shipped = {f[len("recompute_outputs/"):]: h for h, f in ent if f.startswith("recompute_outputs/")}
        inputs = [(h, f) for h, f in ent if not f.startswith("recompute_outputs/")]   # outputs of this script are checked in R1
        missing = [f for h, f in inputs if not (P / f).is_file()]
        bad = [f for h, f in inputs if (P / f).is_file() and sha(P / f) != h]
        check("A1 MANIFEST.sha256: every listed package file (except recompute_outputs/) exists and has its recorded SHA-256",
              not bad and not missing, {"files": len(inputs), "missing": missing, "bad": bad})
    S = P / "study"
    prot = [l.split("  ", 1) for l in (S / "PROTOCOL_GO.sha256").read_text().splitlines() if l.strip()]
    check("A2 PROTOCOL_GO.sha256 verifies (protocol v1.2 and ontology)", all(sha(S / f) == h for h, f in prot))

    # score_v2 imports cessa_phase1.evaluation.metrics_answer. That file also imports other project modules that the
    # scorer does not use, so only its 3 scoring functions are taken, verbatim (AST source segments), from deps/.
    import ast, types
    msrc = (P / "deps/metrics_answer.py").read_text(encoding="utf-8")
    seg = "\n\n".join(ast.get_source_segment(msrc, n) for n in ast.parse(msrc).body
                      if isinstance(n, ast.FunctionDef) and n.name in ("normalize_answer", "exact_match", "token_f1"))
    mm = types.ModuleType("cessa_phase1.evaluation.metrics_answer")
    exec("import re\nfrom collections import Counter\n" + seg, mm.__dict__)
    for nm in ("cessa_phase1", "cessa_phase1.evaluation"): sys.modules.setdefault(nm, types.ModuleType(nm))
    sys.modules["cessa_phase1.evaluation.metrics_answer"] = mm
    check("A3 metrics_answer: the 3 scoring functions are loaded verbatim from deps/metrics_answer.py",
          all(hasattr(mm, f) for f in ("normalize_answer", "exact_match", "token_f1")), {"source_sha256": sha(P / "deps/metrics_answer.py")})
    gold_mod = load("score_v2", P / "deps/score_v2.py"); sa = load("score_addexp", P / "deps/score_addexp.py")
    extra = {str(k): [str(a) for a in v] for k, v in json.loads((P / "deps/alias_refs.json").read_text()).items()}
    def scorer(files_by_group):
        g = {grp: gold_mod.GoldV2(files) for grp, files in files_by_group.items()}
        for gg in g.values():
            for (ds, q), refs in gg.refs.items():
                if ds == "2wiki" and q in extra: refs.extend(a for a in extra[q] if a not in refs)
        def score(group, ds, qid, ans):
            if ans is None or not str(ans).strip() or gold_mod.nf(ans): return 0.0, 0.0
            em, f1 = g[group].score((ds, qid), str(ans), "project"); return float(em), float(f1)
        return score, g
    score, gold = scorer({c: [(ds, P / f"deps/gold/test900/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DATASETS] for c in COH})

    # ---- B. records
    rec = {m: {} for m in OLD + list(NEW)}
    for r in csv.DictReader((P / "deps/study_900/per_question.csv").open(encoding="utf-8")):
        rec[r["method"]][(r["cohort"], r["dataset"], r["example_id"])] = {
            "answer": r["answer"], "em": float(r["em"]), "f1": float(r["f1"]), "answered": float(r["answered"]),
            "tokens": int(r["prompt_tokens"]) + int(r["completion_tokens"]), "calls": int(r["calls"]), "time": float(r["policy_time_s"])}
    rows = {run: [json.loads(l) for l in (S / "runs" / run / "rows.jsonl").open(encoding="utf-8")] for run in ("hipporag_N", "ograg_T")}
    for name, (run, kind) in NEW.items():
        for r in rows[run]:
            k = (r["cohort"], r["dataset"], r["example_id"]); c = r["cost"]
            ans = r["answer"] if kind == "native" else (r["common_reader"] or {}).get("answer", "")
            em, f1 = score(k[0], k[1], k[2], ans)
            rec[name][k] = {"answer": ans, "em": em, "f1": f1,
                            "answered": 0.0 if (not str(ans).strip() or str(ans).strip().upper() == "NOT_FOUND") else 1.0,
                            "tokens": (c["query"]["prompt_tokens"] + c["query"]["completion_tokens"]) if kind == "native" else (c["reader"]["prompt_tokens"] + c["reader"]["completion_tokens"]),
                            "calls": c["query"]["calls"] if kind == "native" else c["reader"]["calls"],
                            "time": r["result"].get("time_s", {}).get("query_wall", 0.0) if kind == "native" else (r["common_reader"] or {}).get("wall_s", 0.0),
                            "index_tokens": c["index"]["prompt_tokens"] + c["index"]["completion_tokens"],
                            "index_tokens_nosharing": c["index"]["nosharing_prompt_tokens"] + c["index"]["nosharing_completion_tokens"],
                            "index_calls": c["index"]["calls"], "index_calls_nosharing": c["index"]["calls"] + c["index"]["cache_hits"],
                            "index_time": r["result"].get("time_s", {}).get("index_wall", 0.0), "index_model_s_nosharing": c["index"]["nosharing_model_wall_s"]}
    manifest_keys = {(r["cohort"], r["dataset"], r["example_id"]) for r in csv.DictReader((P / "deps/study_900/manifest_900.csv").open(encoding="utf-8"))} \
        if "cohort" in next(csv.DictReader((P / "deps/study_900/manifest_900.csv").open(encoding="utf-8"))) else None
    keys = set(rec["LER"])
    check("B1 coverage: 13 methods x the same 900 questions, each once", all(len(rec[m]) == 900 and set(rec[m]) == keys for m in rec),
          {m: len(rec[m]) for m in rec})
    if manifest_keys is not None:
        check("B2 the 900 questions are the questions of manifest_900.csv", keys == manifest_keys, {"manifest": len(manifest_keys)})
    for run in rows:
        st = dict(l.split("=", 1) for l in (S / "runs" / run / "status.txt").read_text().splitlines() if "=" in l)
        rm = json.loads((S / "runs" / run / "run_manifest.json").read_text())
        check(f"B3 {run}: status COMPLETE, 900 rows, protocol v1.2, code files equal the run-manifest hashes, 0 pipeline errors",
              st["STATUS"] == "COMPLETE" and st["ROWS"] == "900" and rm["protocol_sha256"] == sha(S / "PROTOCOL_GO.md")
              and all(sha(P / "code" / f) == h for f, h in rm["code"].items()) and not any(r["result"].get("pipeline_error") for r in rows[run]),
              {"mode": rm["mode"], "started": rm["started"], "finished": st.get("FINISHED")})

    # ---- C. scoring
    bad = [k for k, v in rec["LER"].items() if score(*k, v["answer"]) != (v["em"], v["f1"])]
    check("C1 the scorer reproduces the published LER EM/F1 on all 900 questions", not bad, {"mismatches": len(bad)})
    pq = {(r["method"], r["cohort"], r["dataset"], r["example_id"]): r for r in csv.DictReader((S / "analysis/per_question_go.csv").open(encoding="utf-8"))}
    bad = [(m, *k) for m in NEW for k, v in rec[m].items() if (float(pq[(m, *k)]["em"]), float(pq[(m, *k)]["f1"])) != (v["em"], v["f1"])]
    check("C2 rescoring of all 3,600 GO answers (native and common reader) equals per_question_go.csv", not bad, {"mismatches": len(bad)})

    # ---- D. per-question file, byte for byte
    buf = io.StringIO(newline="")
    w = csv.writer(buf); w.writerow(["method", "cohort", "dataset", "example_id", "answer", "em", "f1", "answered", "tokens", "calls", "time_s",
                                     "index_tokens", "index_tokens_nosharing", "index_calls", "index_time_s"])
    for m in OLD + list(NEW):
        for k in sorted(rec[m]):
            v = rec[m][k]; w.writerow([m, *k, v["answer"], v["em"], repr(v["f1"]), v["answered"], v["tokens"], v["calls"], repr(v["time"]),
                                       v.get("index_tokens", 0), v.get("index_tokens_nosharing", 0), v.get("index_calls", 0), repr(v.get("index_time", 0.0))])
    (OUT / "per_question_go.csv").write_text(buf.getvalue(), encoding="utf-8", newline="")
    check("D1 regenerated per_question_go.csv is byte-identical to study/analysis/per_question_go.csv",
          sha(OUT / "per_question_go.csv") == sha(S / "analysis/per_question_go.csv"))

    # ---- E. aggregates
    J = json.loads((S / "analysis/RESULTS_GO.json").read_text())
    agg = {}
    for m in OLD + list(NEW):
        o = {}
        for f in ("f1", "em", "answered"):
            vals = [fmean(fmean(v[f] for k, v in rec[m].items() if k[0] == c and k[1] == ds) for ds in DATASETS) for c in COH]
            o[f] = {"mean": fmean(vals), "sd": stdev(vals), "cohort_values": vals}
            o[f + "_by_dataset"] = {ds: fmean(v[f] for k, v in rec[m].items() if k[1] == ds) for ds in DATASETS}
        for f in ("tokens", "calls", "time") + (("index_tokens", "index_tokens_nosharing", "index_calls", "index_calls_nosharing", "index_time", "index_model_s_nosharing") if m in NEW else ()):
            o[f] = fmean(v[f] for v in rec[m].values())
        agg[m] = o
    check(f"E1 accuracy and cost aggregates of all 13 rows equal RESULTS_GO.json (tolerance {TOL})", same(agg, J["aggregates"], TOL),
          {"first_difference": first_diff(agg, J["aggregates"], TOL), "first_difference_exact": first_diff(agg, J["aggregates"]), "f1": {m: round(agg[m]["f1"]["mean"], 4) for m in agg}})
    with (OUT / "aggregates.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["method", "f1_mean", "f1_sd", "em_mean", "em_sd", "answered_mean", "f1_hotpotqa", "f1_2wiki", "f1_musique",
                                       "f1_c101", "f1_c102", "f1_c103", "tokens", "calls", "time_s", "index_tokens", "index_tokens_nosharing",
                                       "index_calls", "index_calls_nosharing", "index_time_s", "index_model_s_nosharing"])
        for m, o in agg.items():
            w.writerow([m, o["f1"]["mean"], o["f1"]["sd"], o["em"]["mean"], o["em"]["sd"], o["answered"]["mean"], *o["f1_by_dataset"].values(),
                        *o["f1"]["cohort_values"], o["tokens"], o["calls"], o["time"], *(o.get(f, 0) for f in ("index_tokens", "index_tokens_nosharing",
                        "index_calls", "index_calls_nosharing", "index_time", "index_model_s_nosharing"))])

    # ---- F/G. contrasts
    f1s = {m: {(f"{k[0]}/{k[1]}", k[2]): v["f1"] for k, v in rec[m].items()} for m in rec}
    ems = {m: {(f"{k[0]}/{k[1]}", k[2]): v["em"] for k, v in rec[m].items()} for m in rec}
    old_con = {f"LER - {m}": {"LER": 1.0, m: -1.0} for m in OLD if m != "LER"}
    pub = json.loads((P / "deps/study_900/RESULTS_900.json").read_text())["contrasts"]
    rep = sa.boot(f1s, old_con, 8, replicates=20000, seed=SEED)
    check("G1 m=8: the 8 published F1 contrasts of RESULTS_900.json are reproduced exactly (delta, 95%, 99.375%)",
          all(same([rep[n][x] for x in ("delta", "ci95", "ci_bonferroni")], [pub["f1"][n][x] for x in ("delta", "ci95", "ci_bonferroni")]) for n in old_con))
    fam = {**old_con, "LER - HippoRAG 2": {"LER": 1.0, "HippoRAG 2": -1.0}, "LER - OG-RAG": {"LER": 1.0, "OG-RAG": -1.0}}
    sec = {"LER - HippoRAG 2 + common reader": {"LER": 1.0, "HippoRAG 2 + common reader": -1.0},
           "LER - OG-RAG + common reader": {"LER": 1.0, "OG-RAG + common reader": -1.0},
           "HippoRAG 2 + common reader - HippoRAG 2": {"HippoRAG 2 + common reader": 1.0, "HippoRAG 2": -1.0},
           "OG-RAG + common reader - OG-RAG": {"OG-RAG + common reader": 1.0, "OG-RAG": -1.0}}
    contr = {"f1_family10": sa.boot(f1s, fam, 10, replicates=20000, seed=SEED), "em_family10": sa.boot(ems, fam, 10, replicates=20000, seed=SEED),
             "f1_secondary_95": sa.boot(f1s, sec, 1, replicates=20000, seed=SEED)}
    check("F1 the 10-contrast F1 and EM families (99.5%) and the 4 secondary F1 contrasts equal RESULTS_GO.json (exact, all fields)",
          same(json.loads(json.dumps(contr)), J["contrasts"]), {"first_difference": first_diff(json.loads(json.dumps(contr)), J["contrasts"])})
    with (OUT / "contrasts.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["family", "contrast", "delta", "ci95_lo", "ci95_hi", "ci_bonferroni_lo", "ci_bonferroni_hi", "bonferroni_level", "p_two_sided_boot", "n"])
        for fam_name, d in contr.items():
            for n, v in d.items(): w.writerow([fam_name, n, v["delta"], *v["ci95"], *v["ci_bonferroni"], v["bonferroni_level"], v["p_two_sided_boot"], v["n"]])

    # ---- H. diagnostics
    diag = {}
    for name, run in (("HippoRAG 2", "hipporag_N"), ("OG-RAG", "ograg_T")):
        rs = rows[run]; res = [r["result"] for r in rs]
        d = {"rows": len(rs), "pipeline_errors": sum(1 for x in res if x.get("pipeline_error")),
             "length_stops": sum(r["cost"]["index"]["length_stops"] + r["cost"]["query"]["length_stops"] for r in rs),
             "empty_contents": sum(r["cost"]["index"]["empty_contents"] + r["cost"]["query"]["empty_contents"] for r in rs)}
        if run.startswith("hipporag"):
            rc = []
            for r in rs:
                grp = gold[r["cohort"]].groups.get((r["dataset"], r["example_id"]), [])
                if grp: rc.append(sum(1 for gg in grp if set(gg) & set(r["result"]["top5_pids"])) / len(grp))
            d.update({"filter_fallback_questions": sum(1 for x in res if x.get("graph_seeds_empty")),
                      "openie_outputs_replaced": sum(len(x.get("openie_outputs_replaced", [])) for x in res), "gold_group_recall_at_5": fmean(rc),
                      "mean_graph": {kk: fmean(x["graph_info"].get(kk, 0) for x in res if x.get("graph_info"))
                                     for kk in ("num_phrase_nodes", "num_passage_nodes", "num_extracted_triples", "num_synonymy_triples")}})
        else:
            ms = [s for x in res for s in x.get("map_stats", [])]
            d.update({"empty_context_questions": sum(1 for x in res if x.get("empty_context")), "chunks": len(ms),
                      "invalid_json_chunks": sum(s["invalid_json"] for s in ms), "no_graph_chunks": sum(s["no_graph"] for s in ms),
                      "items_dropped": sum(s["items_dropped"] for s in ms), "null_values_removed": sum(s["null_values_removed"] for s in ms),
                      "mean_hypergraph": {kk: fmean(x["hypergraph"][kk] for x in res if x.get("hypergraph")) for kk in ("nodes", "hyperedges")}})
        diag[name] = d
    check("H1 diagnostics (failures, fallbacks, replaced OpenIE outputs, gold recall@5, graph sizes) equal RESULTS_GO.json", same(diag, J["diagnostics"]),
          {"first_difference": first_diff(diag, J["diagnostics"])})

    # ---- I. cost fields of every row against the call-level metadata
    def b(x): return x == "True"
    def num(x, f=float): return f(x) if x not in ("", None) else 0
    mism = {}
    calls_by = {}
    for run in rows:
        calls = list(csv.DictReader((S / "runs" / run / "calls_meta.csv").open(encoding="utf-8")))
        reader = list(csv.DictReader((S / "runs" / run / "reader_meta.csv").open(encoding="utf-8")))
        by, rby = {}, {}
        for c in calls: by.setdefault(tuple(c["key"].split("|")), []).append(c)
        for q in reader: rby.setdefault(tuple(ast.literal_eval(q["key"])), []).append(q)
        calls_by[run] = by; n_bad = 0
        for r in rows[run]:
            k = (r["cohort"], r["dataset"], r["example_id"]); es = by.get(k, []); cost = r["cost"]
            for ph in ("index", "query"):
                e = [x for x in es if x["phase"] == ph]; c = cost[ph]
                want = {"calls": sum(1 for x in e if not b(x["cache_hit"])), "cache_hits": sum(1 for x in e if b(x["cache_hit"])),
                        "prompt_tokens": sum(num(x["prompt_tokens"], int) for x in e), "completion_tokens": sum(num(x["completion_tokens"], int) for x in e),
                        "nosharing_prompt_tokens": sum(num(x["orig_prompt_tokens"] if b(x["cache_hit"]) else x["prompt_tokens"], int) for x in e),
                        "nosharing_completion_tokens": sum(num(x["orig_completion_tokens"] if b(x["cache_hit"]) else x["completion_tokens"], int) for x in e),
                        "errors": sum(1 for x in e if x["error"] not in ("", "None")), "empty_contents": sum(1 for x in e if b(x["empty_content"])),
                        "length_stops": sum(1 for x in e if x["done_reason"] == "length")}
                if any(c[f] != v for f, v in want.items()) or abs(c["model_wall_s"] - sum(num(x["wall_s"]) for x in e)) > 1e-6: n_bad += 1
            rq = rby.get(k, []); c = cost["reader"]
            if (c["calls"], c["prompt_tokens"], c["completion_tokens"]) != (len(rq), sum(num(x["prompt_eval_count"], int) for x in rq),
                                                                           sum(num(x["eval_count"], int) for x in rq)) or abs(c["model_wall_s"] - sum(num(x["wall_s"]) for x in rq)) > 1e-6:
                n_bad += 1
        mism[run] = {"rows_with_mismatch": n_bad, "calls_meta_rows": len(calls), "reader_meta_rows": len(reader),
                     "keys_without_rows": len(set(by) - {(r["cohort"], r["dataset"], r["example_id"]) for r in rows[run]})}
    check("I1 every row's index, query and reader cost equals the sums of calls_meta.csv and reader_meta.csv",
          all(v["rows_with_mismatch"] == 0 and v["keys_without_rows"] == 0 for v in mism.values()), mism)

    # ---- J. complete query cost of the common-reader variants
    ans_purpose = {"hipporag_N": "qa", "ograg_T": "answer"}; full = {}
    for run in rows:
        per = []
        for r in rows[run]:
            k = (r["cohort"], r["dataset"], r["example_id"]); cs = [c for c in calls_by[run].get(k, []) if c["phase"] == "query"]
            ret = [c for c in cs if c["purpose"] != ans_purpose[run]]; own = [c for c in cs if c["purpose"] == ans_purpose[run]]
            rd = r["cost"]["reader"]; cr = r["common_reader"] or {}
            ret_tok = sum(int(c["prompt_tokens"]) + int(c["completion_tokens"]) for c in ret)
            ret_time = r["result"]["time_s"]["query_wall"] - sum(float(c["wall_s"]) for c in own)
            per.append({"reader_only_tokens": rd["prompt_tokens"] + rd["completion_tokens"], "retrieval_call_tokens": ret_tok,
                        "full_tokens": ret_tok + rd["prompt_tokens"] + rd["completion_tokens"], "reader_only_calls": rd["calls"],
                        "full_calls": len(ret) + rd["calls"], "reader_only_time_s": cr.get("wall_s", 0.0), "retrieval_time_s": ret_time,
                        "full_time_s": ret_time + cr.get("wall_s", 0.0)})
        full[run] = {"questions": len(per), **{f: fmean(p[f] for p in per) for f in per[0]}}
    check("J1 READER_VARIANT_FULL_COST.json is reproduced from calls_meta.csv (tolerance 1e-9)",
          same(full, json.loads((S / "analysis/READER_VARIANT_FULL_COST.json").read_text()), 1e-9), full)

    # ---- K. dev gate
    dscore, _ = scorer({"dev": [(ds, P / f"deps/gold/dev30/{ds}_validation.jsonl") for ds in DATASETS]})
    G = json.loads((S / "gate/GATE_DECISION.json").read_text()); res = {}
    for m in ("hipporag", "ograg"):
        for mode in ("N", "T"):
            d = S / "gate" / f"{m}_{mode}"; rs = [json.loads(l) for l in (d / "rows.jsonl").open(encoding="utf-8")]
            per = {ds: [] for ds in DATASETS}; tok = 0; fails = {"errors": 0, "empty_contents": 0, "length_stops": 0}
            for r in rs:
                per[r["dataset"]].append(dscore("dev", r["dataset"], r["example_id"], r["answer"])[1])
                for ph in ("index", "query"):
                    c = r["cost"][ph]; tok += c["prompt_tokens"] + c["completion_tokens"]
                    for kk in fails: fails[kk] += c[kk]
            res[f"{m}_{mode}"] = {"n": len(rs), "macro_f1": sum(sum(v) / len(v) for v in per.values()) / 3,
                                  "f1_by_dataset": {kk: sum(v) / len(v) for kk, v in per.items()}, "total_tokens": tok, "failures": fails}
    ok = all(res[x]["n"] == 30 and same({kk: res[x][kk] for kk in ("macro_f1", "f1_by_dataset", "total_tokens", "failures")},
                                        {kk: G["results"][x][kk] for kk in ("macro_f1", "f1_by_dataset", "total_tokens", "failures")}, TOL) for x in res)
    dec = {}
    for m in ("hipporag", "ograg"):
        n, t = res[f"{m}_N"], res[f"{m}_T"]
        dec[m] = ("N" if n["macro_f1"] > t["macro_f1"] else "T") if abs(n["macro_f1"] - t["macro_f1"]) >= 0.02 else ("N" if n["total_tokens"] <= t["total_tokens"] else "T")
    check(f"K1 dev gate: 4 x 30 rows rescored; macro F1, tokens and failures equal GATE_DECISION.json (tolerance {TOL})", ok,
          {"first_difference_exact": first_diff({x: {kk: res[x][kk] for kk in ("macro_f1", "f1_by_dataset", "total_tokens", "failures")} for x in res},
                                          {x: {kk: G["results"][x][kk] for kk in ("macro_f1", "f1_by_dataset", "total_tokens", "failures")} for x in res}),
           "runs": {x: (round(v["macro_f1"], 4), v["total_tokens"]) for x, v in res.items()}})
    check("K2 dev gate: the protocol rule gives the recorded decision (HippoRAG 2 mode N, OG-RAG mode T)", dec == G["mode"] == {"hipporag": "N", "ograg": "T"}, dec)
    with (OUT / "gate.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["run", "n", "macro_f1", "f1_hotpotqa", "f1_2wiki", "f1_musique", "total_tokens"])
        for x, v in res.items(): w.writerow([x, v["n"], v["macro_f1"], *v["f1_by_dataset"].values(), v["total_tokens"]])

    if shipped:
        names = ["per_question_go.csv", "contrasts.csv"] + (["aggregates.csv", "gate.csv"] if TOL == 0.0 else [])
        diff = [n for n in names if sha(OUT / n) != shipped.get(n)]
        check("R1 the regenerated recompute_outputs files equal the shipped ones (" + ", ".join(names) + ")", not diff,
              {"different": diff, "note": "on Python >= 3.12, aggregates.csv and gate.csv can differ in the last bit (see E1, K1)" if TOL else None})
    ok_all = all(c["pass"] for c in checks)
    (OUT / "recompute_report.json").write_text(json.dumps({"all_pass": ok_all, "n_checks": len(checks), "python": sys.version.split()[0],
                                                           "float_tolerance_aggregates_and_gate": TOL, "checks": checks}, indent=1))
    print(f"recompute: {sum(c['pass'] for c in checks)}/{len(checks)} checks pass (Python {sys.version.split()[0]}, tolerance {TOL})")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
