#!/usr/bin/env python3
"""Cost analysis v2, session check (2026-12-03): reader decode speed (ms for each output token) of the WP-v1 session
against the CR-v1 session, at the same prompt length, and for each WP-v1 execution. PROTOCOL_P.md section 9 asks to
report the decode speed as a check of the third session period. Reads the saved requests.jsonl files (warm-up requests
excluded); writes cost_analysis_v2/DECODE_SESSION_CHECK.csv. CPU only; read-only on every input.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v2/session_decode_check.py
"""
from __future__ import annotations
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]; V = ROOT / "reports/ler_tkde_validation_v1"
COHORTS, EXECS = ("101", "102", "103"), (1, 2, 3)
BINS = [(0, 600), (600, 900), (900, 1200), (1200, 1500), (1500, 1800), (1800, 2200), (2200, 2800), (2800, 4000), (4000, 10 ** 9)]


def reqs(path):
    for line in open(path, encoding="utf-8"):
        q = json.loads(line)
        if q.get("role") == "warmup" or not q.get("eval_count"): continue
        yield q["prompt_eval_count"], q["eval_duration_ns"] / 1e6, q["eval_count"]


def acc(paths):
    a = {b: [0.0, 0, 0] for b in BINS}
    for p in paths:
        for pt, ms, n in reqs(p):
            for b in BINS:
                if b[0] <= pt < b[1]: a[b][0] += ms; a[b][1] += n; a[b][2] += 1
    return a


def main() -> int:
    cr = acc([V / f"common_reader_v1/c{c}_e{e}/requests.jsonl" for c in COHORTS for e in EXECS])
    wp = acc([V / f"whole_pool_v1/runs/P/c{c}_e{e}/requests.jsonl" for c in COHORTS for e in EXECS])
    rows = []
    for b in BINS:
        r = {"scope": "prompt_tokens_bin", "label": f"{b[0]}-{b[1] if b[1] < 10 ** 9 else 'max'}",
             "cr_v1_ms_per_output_token": cr[b][0] / cr[b][1] if cr[b][1] else "", "cr_v1_requests": cr[b][2], "cr_v1_output_tokens": cr[b][1],
             "wp_v1_ms_per_output_token": wp[b][0] / wp[b][1] if wp[b][1] else "", "wp_v1_requests": wp[b][2], "wp_v1_output_tokens": wp[b][1]}
        r["wp_minus_cr_ms"] = (r["wp_v1_ms_per_output_token"] - r["cr_v1_ms_per_output_token"]) if cr[b][1] and wp[b][1] else ""
        rows.append(r)
    for c in COHORTS:
        for e in EXECS:
            t = list(reqs(V / f"whole_pool_v1/runs/P/c{c}_e{e}/requests.jsonl"))
            rows.append({"scope": "wp_v1_execution", "label": f"c{c}_e{e}", "wp_v1_ms_per_output_token": sum(x[1] for x in t) / sum(x[2] for x in t),
                         "wp_v1_requests": len(t), "wp_v1_output_tokens": sum(x[2] for x in t)})
    out = V / "cost_analysis_v2/DECODE_SESSION_CHECK.csv"
    with out.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), restval=""); w.writeheader(); w.writerows(rows)
    print("written", out, len(rows), "rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
