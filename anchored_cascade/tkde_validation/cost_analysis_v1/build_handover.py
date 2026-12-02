#!/usr/bin/env python3
"""Cost analysis v1: assemble HANDOVER.md (2026-11-30).
HANDOVER.md = HANDOVER_MAIN.md (hand-written text) with the marker <<ALL_IN_ONE>> replaced by the body of ALL_IN_ONE.md,
followed by Appendix A-F, which this script generates from the delivered CSV/JSON files and the saved rows (no hand-copied
numbers). CPU only; read-only on every input except HANDOVER.md.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v1/build_handover.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import V, jl   # noqa: E402

S = V / "cost_analysis_v1"
POL = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "C")


def fmt(v):
    try: x = float(v)
    except (TypeError, ValueError): return str(v)
    if x == int(x) and abs(x) >= 100: return f"{int(x):,}"
    return f"{x:,.1f}" if abs(x) >= 100 else f"{x:.4f}" if abs(x) < 10 else f"{x:.2f}"


def table(rows, cols, head=None):
    o = ["| " + " | ".join(head or cols) + " |", "|" + "---|" * len(cols)]
    for r in rows: o.append("| " + " | ".join(fmt(r[c]) if r.get(c) not in ("", None) else "—" for c in cols) + " |")
    return o


def main() -> int:
    o = ["", "---", "", "## Appendix A. Machine-generated levels (`LEVELS.csv`, all columns; means for each question over 4,500 questions × 3 runs)", ""]
    L = list(csv.DictReader((S / "LEVELS.csv").open()))
    cols = [c for c in L[0] if c != "policy"]
    for i in range(0, len(cols), 9):
        o += table(L, ["policy"] + cols[i:i + 9]) + [""]
    o += ["## Appendix B. Machine-generated levels by dataset (`DATASET_LEVELS.csv`)", ""]
    DL = list(csv.DictReader((S / "DATASET_LEVELS.csv").open()))
    o += table(DL, list(DL[0].keys())) + [""]
    o += ["## Appendix C. Machine-generated efficiency against Top-4 (`EFFICIENCY_VS_TOP4.csv`)", ""]
    EF = list(csv.DictReader((S / "EFFICIENCY_VS_TOP4.csv").open()))
    o += table(EF, list(EF[0].keys())) + [""]
    o += ["## Appendix D. Machine-generated time and GPU levels (`COMPUTE_LEVELS.csv`) and memory (`COMPUTE_MEMORY.json`)", ""]
    CL = list(csv.DictReader((S / "COMPUTE_LEVELS.csv").open()))
    cc = [c for c in CL[0] if c != "policy"]
    for i in range(0, len(cc), 10):
        o += table(CL, ["policy"] + cc[i:i + 10]) + [""]
    o += ["```json", json.dumps(json.loads((S / "COMPUTE_MEMORY.json").read_text()), indent=1), "```", ""]
    o += ["## Appendix E. Machine-generated paired contrasts (`CONTRASTS_VS_C.csv`; Δ = first policy − second policy; 95% bootstrap interval)", ""]
    CO = list(csv.DictReader((S / "CONTRASTS_VS_C.csv").open()))
    for pop in ("aggregate", "dataset_hotpotqa", "dataset_2wiki", "dataset_musique"):
        rows = [r for r in CO if r["population"] == pop]
        o += [f"### E.{pop}", "", "| Contrast | Metric | Δ | 95% low | 95% high | Sign |", "|---|---|---|---|---|---|"]
        for r in rows: o.append(f"| {r['contrast']} | {r['metric']} | {float(r['delta']):+.6f} | {float(r['ci95_lo']):+.6f} | {float(r['ci95_hi']):+.6f} | {r['sign']} |")
        o.append("")
    # worked example: one triggered C question-execution, so a validator on the server can trace every number
    rows = jl(V / "common_reader_v1/c101_e1/rows.jsonl"); ur = {(r["dataset"], r["example_id"]): r for r in jl(V / "conditional_vs_always_on_v1/runs/U/c101_e1/rows.jsonl")}
    ex = next(r for r in rows if r["steps"]["LER_REPAIR"]["triggered"] and r["steps"]["TOP4"]["cost"]["generation_calls"] == 2 and r["dataset"] == "musique")
    st = ex["steps"]; t4, rp = st["TOP4"], st["LER_REPAIR"]; u = ur[(ex["dataset"], ex["example_id"])]
    o += ["## Appendix F. Worked example (trace one question-execution in the saved rows)", "",
          f"Cohort 101, execution 1, {ex['dataset']} `{ex['example_id']}`. Source rows: `common_reader_v1/c101_e1/rows.jsonl` and "
          "`conditional_vs_always_on_v1/runs/U/c101_e1/rows.jsonl`; requests: the matching `requests.jsonl` (look up each request id).", "",
          "| Field | Value | How the analysis uses it |", "|---|---|---|",
          f"| TOP4 answer / reason | `{t4['answer']}` / `{t4['reason']}` | NOT_FOUND, so C repairs |",
          f"| TOP4 requests | {t4['cost']['request_ids']} | 2 requests = first + retry |",
          f"| TOP4 tokens (prompt + completion) | {t4['cost']['prompt_tokens']} + {t4['cost']['completion_tokens']} | Top-4 tokens; also the first part of C |",
          f"| TOP4 policy time (`unit_wall_s.TOP4`) | {ex['unit_wall_s']['TOP4']:.4f} s | Top-4 policy time |",
          f"| Repair added passages | {rp['added']} | LER k = 2 |",
          f"| Repair requests | {rp['cost']['request_ids']} | |",
          f"| Repair tokens (prompt + completion) | {rp['cost']['prompt_tokens']} + {rp['cost']['completion_tokens']} | added to the TOP4 tokens for C |",
          f"| C tokens | {t4['cost']['prompt_tokens'] + rp['cost']['prompt_tokens']} + {t4['cost']['completion_tokens'] + rp['cost']['completion_tokens']} = "
          f"{t4['cost']['prompt_tokens'] + rp['cost']['prompt_tokens'] + t4['cost']['completion_tokens'] + rp['cost']['completion_tokens']} | `total_tokens` of C |",
          f"| C reader calls / reads / retries | {t4['cost']['generation_calls'] + rp['cost']['generation_calls']} / 2 / {t4['cost']['generation_calls'] + rp['cost']['generation_calls'] - 2} | |",
          f"| C answer (`LER.answer`) | `{ex['LER']['answer']}` | scored with variant B |",
          f"| C policy time (`unit_wall_s.LER`) | {ex['unit_wall_s']['LER']:.4f} s | contains TOP4 + selection {rp['selection_s']:.4f} s + repair read |",
          f"| Shared: prep / question ranking | {ex['shared']['prep_s']:.6f} s / {ex['shared']['qrank_s']:.4f} s ({ex['shared']['qrank_ce_pairs']} CE pairs) | added to every policy for the end-to-end time |",
          f"| Top-4_1 | answer NOT_FOUND (2 calls); first request id {t4['cost']['request_ids'][0]} gives its tokens; time = TOP4 time − wall time of {t4['cost']['request_ids'][1]} | |",
          f"| U2 answer / calls / tokens | `{u['U2']['answer']}` / {u['U2']['generation_calls']} / {u['U2']['prompt_tokens']} + {u['U2']['completion_tokens']} | |",
          f"| U1 answer / tokens / time | `{u['U1']['answer']}` / {u['U1']['prompt_tokens']} + {u['U1']['completion_tokens']} / {u['U1']['policy_time_s']:.4f} s | |",
          f"| U added passages (same as the C repair) | {u['steps']['U']['added']} | selector equality was checked in CAO-v1 |", ""]
    main_txt = (S / "HANDOVER_MAIN.md").read_text()
    body = (S / "ALL_IN_ONE.md").read_text().split("\n", 1)[1]           # drop the ALL_IN_ONE title line
    body = body.replace("\n## ", "\n### ")
    assert "<<ALL_IN_ONE>>" in main_txt
    (S / "HANDOVER.md").write_text(main_txt.replace("<<ALL_IN_ONE>>", body.strip()) + "\n".join(o) + "\n")
    print("HANDOVER.md written", (S / "HANDOVER.md").stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
