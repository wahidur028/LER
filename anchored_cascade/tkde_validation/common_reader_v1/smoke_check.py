"""CR-v1 smoke gate: engineering checks and a runtime estimate. Never scores an answer.

    python tkde_validation/common_reader_v1/smoke_check.py --smoke <study>/_smoke --max-hours 140
Exit 0 = gate passed; 1 = an engineering check failed; 6 = runtime estimate above --max-hours (budget stop).
Writes <smoke>/smoke_check.json.
"""
from __future__ import annotations
import argparse, json, statistics, sys
from pathlib import Path

SCORED = ("TOP4", "TOP6", "TOP8", "LER_REPAIR")
ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"); V = ROOT / "reports/ler_tkde_validation_v1"


def jl(p): return [json.loads(l) for l in p.open() if l.strip()] if p.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--smoke", type=Path, required=True)
    ap.add_argument("--max-hours", type=float, default=140.0); ap.add_argument("--question-executions", type=int, default=13500)
    a = ap.parse_args()
    rows, reqs = jl(a.smoke / "rows.jsonl"), jl(a.smoke / "requests.jsonl")
    ids = {tuple(x) for x in json.loads((V / "common_reader_v1/smoke_questions.json").read_text())}
    bb = {(b["dataset"], b["example_id"]): b for b in jl(V / "AV2_AV3/cohort101/backbone.jsonl")}
    checks = {}
    checks["status COMPLETE"] = "STATUS=COMPLETE" in (a.smoke / "status.txt").read_text()
    checks["rows = fixed smoke list"] = {(r["dataset"], r["example_id"]) for r in rows} == ids and len(rows) == len(ids)
    ok = {"displayed": True, "trigger": True, "e0": True, "preserve": True}
    for r in rows:
        b = bb[(r["dataset"], r["example_id"])]; rk = [x["pid"] for x in b["ranking"]]; st = r["steps"]
        for s, K in (("TOP4", 4), ("TOP6", 6), ("TOP8", 8)):
            ok["displayed"] &= [e["pid"] for e in st[s]["evidence"]] == rk[:K] and st[s]["displayed_passages"] == min(K, len(rk))
        rp = st["LER_REPAIR"]; ok["trigger"] &= rp["triggered"] == (st["TOP4"]["answer"] == "NOT_FOUND")
        if rp["triggered"]:
            ev = [e["pid"] for e in rp["evidence"]]
            ok["e0"] &= ev[:len(b["e0"])] == b["e0"] and not set(rp["added"]) & set(b["e0"]) and len(rp["added"]) <= 2
        ok["preserve"] &= r["LER"]["answer"] == (rp["answer"] if rp["triggered"] else st["TOP4"]["answer"])
    checks["displayed passages = recorded ranking[:K]"] = ok["displayed"]
    checks["repair iff TOP4 final NOT_FOUND"] = ok["trigger"]
    checks["repair evidence = E0 + <=2 added"] = ok["e0"]
    checks["LER preserves TOP4 answers"] = ok["preserve"]
    sc = [q for q in reqs if q.get("role") in SCORED]
    ref = {rid for r in rows for s in r["steps"].values() if "cost" in s for rid in s["cost"]["request_ids"]}
    checks["every scored request referenced once"] = ref == {q["request_id"] for q in sc} and len(ref) == len(sc)
    checks["no request error"] = not any("error" in q for q in reqs)
    checks["every scored request done_reason stop"] = all(q.get("done_reason") == "stop" for q in sc)
    checks["no context-overflow risk"] = not any(q.get("context_overflow_risk") for q in sc)
    checks["no flush request (protocol v1.1)"] = not (a.smoke / "flush.jsonl").exists()
    checks["server metadata recorded on every scored request"] = all("response_meta" in q for q in sc)
    checks["warm-up requests logged"] = sum(q.get("role") == "warmup" for q in reqs) >= 1
    per_q = [sum(r["unit_wall_s"][u] for u in ("LER", "TOP6", "TOP8")) + r["shared"]["prep_s"] + r["shared"]["qrank_s"]
             for r in rows]
    calls = [sum(r["steps"][s]["cost"]["generation_calls"] for s in SCORED if "cost" in r["steps"].get(s, {})) for r in rows]
    est_h = statistics.mean(per_q) * a.question_executions / 3600 if per_q else None
    sc_ = [q for q in sc if q.get("wall_s")]
    cached = [q.get("prompt_eval_cached_count") for q in sc]
    cache = {"note": "shared-server timings with prompt caching enabled; descriptive only, no bound is derived",
             "prompt_eval_s_mean": statistics.mean((q.get("prompt_eval_duration_ns") or 0) / 1e9 for q in sc_) if sc_ else None,
             "generation_s_mean": statistics.mean((q.get("eval_duration_ns") or 0) / 1e9 for q in sc_) if sc_ else None,
             "wall_s_mean": statistics.mean(q["wall_s"] for q in sc_) if sc_ else None,
             "cached_token_field_returned": sum(c is not None for c in cached), "scored_requests": len(sc),
             "cached_tokens_mean_where_returned": statistics.mean(c for c in cached if c is not None) if any(c is not None for c in cached) else None}
    allok = all(checks.values())
    out = {"checks": checks, "all_engineering_checks_pass": allok, "questions": len(rows),
           "seconds_per_question_mean": statistics.mean(per_q) if per_q else None, "reader_calls_per_question_mean": statistics.mean(calls) if calls else None,
           "estimated_hours_for_campaign": est_h, "question_executions": a.question_executions, "max_hours": a.max_hours,
           "cache_and_timing": cache, "note": "engineering record only; no answer is scored"}
    (a.smoke / "smoke_check.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("all_engineering_checks_pass", "estimated_hours_for_campaign", "reader_calls_per_question_mean")}))
    for k, v in checks.items():
        if not v: print("FAILED:", k)
    if not allok: return 1
    if est_h is not None and est_h > a.max_hours: print(f"BUDGET STOP: estimate {est_h:.1f} h > {a.max_hours} h"); return 6
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
