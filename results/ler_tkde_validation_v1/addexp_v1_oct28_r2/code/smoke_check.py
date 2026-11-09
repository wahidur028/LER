"""Engineering checks on the development smoke run (no F1/EM, no gold). Writes work/smoke_check.json."""
from __future__ import annotations
import json, math
from collections import Counter
from pathlib import Path
from statistics import fmean
C = Path(__file__).resolve().parents[1]; S = C / "runs/smoke"
jl = lambda p: [json.loads(l) for l in Path(p).open() if l.strip()]
out = {}
bb = {(b["dataset"], b["example_id"]): b for b in jl(S / "backbone/backbone.jsonl")}
sel = jl(S / "selection/repair.jsonl"); req = jl(S / "selection/requests.jsonl")
arms = ["S_LER", "S_APPEND2", "S_ICR_Q", "T_COND", "T_QONLY"]
chk = {}
chk["selection_rows_eq_triggers"] = len(sel) == sum(b["trigger"] for b in bb.values())
chk["all_arms_present"] = all(set(r["arms"]) == set(arms) for r in sel)
icr_ok = []
for r in sel:
    b = bb[(r["dataset"], r["example_id"])]; e0 = set(b["e0"]); cand = [p["pid"] for p in b["pool"] if p["pid"] not in e0]
    ic = r["arms"]["S_ICR_Q"]
    icr_ok.append(sorted(x["pid"] for x in ic["icr_ranking"]) == sorted(cand) and all(math.isfinite(x["score"]) for x in ic["icr_ranking"]))
    for a in arms:
        ev = [x["pid"] for x in r["arms"][a]["evidence"]]
        assert ev[: len(b["e0"])] == b["e0"] and len(ev) <= len(b["e0"]) + 2 and set(ev[len(b["e0"]):]) <= set(cand)
chk["icr_all_candidates_finite"] = all(icr_ok)
chk["evidence_e0_plus_2_candidates"] = True
chk["title_free_rankings_cover_candidates"] = all(len(r["arms"][a]["ranking"]) == r["n_candidates"] for r in sel for a in ("T_COND", "T_QONLY"))
chk["no_request_errors"] = not any(x.get("error") for x in req)
chk["no_context_overflow_risk"] = not any(x.get("context_overflow_risk") for x in req)
out["checks"] = chk
out["selection"] = {a: {"selection_s_mean": fmean(r["arms"][a]["selection_s"] for r in sel),
                        "read_wall_s_mean": fmean(r["arms"][a]["read_wall_s"] for r in sel),
                        "reader_calls_mean": fmean(r["arms"][a]["cost"]["generation_calls"] for r in sel),
                        "prompt_tokens_mean": fmean(r["arms"][a]["cost"]["prompt_tokens"] for r in sel),
                        "answered": sum(1 for r in sel if r["arms"][a]["answer"].strip().upper() != "NOT_FOUND")} for a in arms}
out["icr"] = {"n_tokens_max": max(r["arms"]["S_ICR_Q"]["n_tokens"] for r in sel if r["n_candidates"]),
              "selector_forward_s_mean": fmean(r["arms"]["S_ICR_Q"]["selector_forward_s"] for r in sel),
              "n_candidates": dict(Counter(r["n_candidates"] for r in sel))}
irg = jl(S / "iterretgen/iterretgen.jsonl"); ireq = jl(S / "iterretgen/requests.jsonl")
its = [i for r in irg for i in r["iterations"]]
out["iterretgen"] = {"questions": len(irg), "iterations": len(its), "parse_status": dict(Counter(i["parse_status"] for i in its)),
                     "parse_status_by_t": {t: dict(Counter(i["parse_status"] for i in its if i["t"] == t)) for t in (1, 2, 3)},
                     "empty_answers": sum(1 for i in its if not i["answer"]),
                     "raw_chars_mean": fmean(len(i["raw"]) for i in its), "raw_chars_max": max(len(i["raw"]) for i in its),
                     "prompt_tokens_mean": fmean(i["request"]["prompt_tokens"] for i in its),
                     "prompt_tokens_max": max(i["request"]["prompt_tokens"] for i in its),
                     "ce_pairs_truncated_by_t": {t: sum(i["ce_pairs_truncated"] for i in its if i["t"] == t) for t in (1, 2, 3)},
                     "ce_pairs_total_by_t": {t: sum(i["ce_pairs"] for i in its if i["t"] == t) for t in (1, 2, 3)},
                     "wall_s_per_iteration_mean": fmean(i["wall_s"] for i in its),
                     "done_reasons": dict(Counter(d for x in ireq for d in [x.get("done_reason")])),
                     "errors": sum(1 for x in ireq if x.get("error")), "overflow": sum(1 for x in ireq if x.get("context_overflow_risk")),
                     "endpoint_prefix_ok": all(r["endpoints"][f"T{t}"]["answer"] == r["iterations"][t - 1]["answer"] for r in irg for t in (1, 2, 3))}
out["backbone"] = {"questions": len(bb), "triggers": sum(b["trigger"] for b in bb.values())}
gpu = [int(l.split(",")[1].split()[0]) for l in (C / "logs/smoke_gpu.csv").read_text().splitlines() if l.strip()]
out["gpu_mem_mib_max"] = max(gpu)
(C / "work/smoke_check.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out))
