#!/usr/bin/env python3
"""GO-v1 supplement (added 2026-12-01 after the full analysis; cost only, no accuracy change).

analyze_go.py gives the "+ common reader" rows the cost of the common reader only (cost.reader). Its code comment says
that the method's retrieval-time calls are also kept; the code does not do this. This script gives the complete
query-time cost of the common-reader variants:
  tokens = the method's query calls except its own answer call (HippoRAG 2: the fact filter; OG-RAG: none) + the reader;
  time   = (query_wall - the wall time of the method's own answer call) + the reader wall time.
Inputs: runs/<run>/rows.jsonl and runs/<run>/calls.jsonl. Output: analysis/READER_VARIANT_FULL_COST.json. CPU only.
    python3 -B reader_variant_full_cost.py
"""
import json, collections
from pathlib import Path
from statistics import fmean
STUDY = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/graph_ontology_baselines_v1")
ANSWER = {"hipporag_N": "qa", "ograg_T": "answer"}
out = {}
for run, ans_purpose in ANSWER.items():
    calls = collections.defaultdict(list)
    for l in (STUDY / "runs" / run / "calls.jsonl").open():
        c = json.loads(l)
        if c["phase"] == "query": calls[tuple(c["key"])].append(c)
    rows = [json.loads(l) for l in (STUDY / "runs" / run / "rows.jsonl").open()]
    per = []
    for r in rows:
        k = (r["cohort"], r["dataset"], r["example_id"]); cs = calls[k]
        assert len(cs) == r["cost"]["query"]["calls"], (run, k)
        ret = [c for c in cs if c["purpose"] != ans_purpose]; own = [c for c in cs if c["purpose"] == ans_purpose]
        rd = r["cost"]["reader"]; cr = r["common_reader"] or {}
        ret_tok = sum(c["prompt_tokens"] + c["completion_tokens"] for c in ret)
        ret_time = r["result"]["time_s"]["query_wall"] - sum(c["wall_s"] for c in own)
        per.append({"reader_only_tokens": rd["prompt_tokens"] + rd["completion_tokens"], "retrieval_call_tokens": ret_tok,
                    "full_tokens": ret_tok + rd["prompt_tokens"] + rd["completion_tokens"],
                    "reader_only_calls": rd["calls"], "full_calls": len(ret) + rd["calls"],
                    "reader_only_time_s": cr.get("wall_s", 0.0), "retrieval_time_s": ret_time, "full_time_s": ret_time + cr.get("wall_s", 0.0)})
    out[run] = {"questions": len(per), **{f: fmean(p[f] for p in per) for f in per[0]}}
(STUDY / "analysis" / "READER_VARIANT_FULL_COST.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
