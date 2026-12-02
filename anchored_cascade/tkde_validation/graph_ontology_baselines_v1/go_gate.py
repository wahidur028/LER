#!/usr/bin/env python3
"""GO-v1 dev gate (PROTOCOL_GO.md section 6). For each method: compare mode N and mode T on the 30 dev questions.
Rule: the mode with the higher dev macro F1 (variant-B scorer, mean of the 3 dataset means); if the difference is smaller
than 0.02 F1, the mode with fewer total tokens (indexing + query, real cost). Writes gate/GATE_DECISION.json and
gate/GATE_REPORT.md. Reads gate/{method}_{mode}/rows.jsonl; refuses if a run is incomplete or was not frozen.

    /home/jovyan/anaconda3/envs/graphrag/bin/python go_gate.py
"""
from __future__ import annotations
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from go_common import STUDY, DATASETS, scorer, sha_file  # noqa: E402

G = STUDY / "gate"


def main() -> int:
    score = scorer("dev30"); res = {}
    for m in ("hipporag", "ograg"):
        for mode in ("N", "T"):
            d = G / f"{m}_{mode}"
            st = dict(l.split("=", 1) for l in (d / "status.txt").read_text().splitlines() if "=" in l)
            man = json.loads((d / "run_manifest.json").read_text())
            assert st["STATUS"] == "COMPLETE" and st["QUESTIONS"] == "30" and not man["plumbing_before_freeze"] and man["limit"] == 0, f"{d} not a complete frozen gate run"
            rows = [json.loads(l) for l in (d / "rows.jsonl").open()]
            per = {ds: [] for ds in DATASETS}; tok = 0; fails = {"errors": 0, "empty_contents": 0, "length_stops": 0}
            for r in rows:
                em, f1 = score("dev", r["dataset"], r["example_id"], r["answer"]); per[r["dataset"]].append(f1)
                for ph in ("index", "query"):
                    c = r["cost"][ph]; tok += c["prompt_tokens"] + c["completion_tokens"]
                    for k in fails: fails[k] += c[k]
            extra = {"pipeline_error_questions": sum(1 for r in rows if r["result"].get("pipeline_error"))}
            if m == "hipporag":
                extra["filter_fallback_questions"] = sum(1 for r in rows if r["result"]["graph_seeds_empty"])
                extra["openie_outputs_replaced_chunks"] = sum(len(r["result"].get("openie_outputs_replaced", [])) for r in rows)
            else:
                extra["empty_context_questions"] = sum(1 for r in rows if r["result"]["empty_context"])
                extra["invalid_json_chunks"] = sum(s["invalid_json"] for r in rows for s in r["result"]["map_stats"])
            res[(m, mode)] = {"macro_f1": sum(sum(v) / len(v) for v in per.values()) / 3, "f1_by_dataset": {k: sum(v) / len(v) for k, v in per.items()},
                              "total_tokens": tok, "failures": fails, **extra, "manifest_protocol_sha256": man["protocol_sha256"]}
    decision, why = {}, {}
    for m in ("hipporag", "ograg"):
        n, t = res[(m, "N")], res[(m, "T")]
        if abs(n["macro_f1"] - t["macro_f1"]) >= 0.02:
            decision[m] = "N" if n["macro_f1"] > t["macro_f1"] else "T"; why[m] = "higher dev macro F1 (difference >= 0.02)"
        else:
            decision[m] = "N" if n["total_tokens"] <= t["total_tokens"] else "T"; why[m] = "F1 difference < 0.02: fewer total tokens"
    out = {"mode": decision, "reason": why, "results": {f"{m}_{mo}": v for (m, mo), v in res.items()},
           "protocol_sha256": sha_file(STUDY / "PROTOCOL_GO.md"), "script_sha256": sha_file(Path(__file__))}
    (G / "GATE_DECISION.json").write_text(json.dumps(out, indent=1))
    L = ["# GO-v1 dev gate (30 dev questions; PROTOCOL_GO.md section 6)", "",
         "| Method | Mode | Dev macro F1 | F1 HotpotQA / 2Wiki / MuSiQue | Total tokens | Errors / empty / length stops | Other |", "|---|---|---|---|---|---|---|"]
    for (m, mo), v in res.items():
        oth = ", ".join(f"{k}={v[k]}" for k in v if k.endswith(("questions", "chunks")))
        f1s = " / ".join(format(v["f1_by_dataset"][d], ".3f") for d in DATASETS)
        L.append(f"| {m} | {mo} | {v['macro_f1']:.4f} | {f1s} | {v['total_tokens']:,} | "
                 f"{v['failures']['errors']} / {v['failures']['empty_contents']} / {v['failures']['length_stops']} | {oth} |")
    L += ["", "**Decision:** " + "; ".join(f"{m}: mode {decision[m]} ({why[m]})" for m in decision)]
    (G / "GATE_REPORT.md").write_text("\n".join(L) + "\n"); print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
