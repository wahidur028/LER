#!/usr/bin/env python3
"""Cost analysis v2: assemble HANDOVER.md (2026-12-03).
HANDOVER.md = HANDOVER_MAIN.md (hand-written text) with these markers replaced by generated text (no hand-copied numbers):
  <<ALL_IN_ONE>>        the body of ALL_IN_ONE.md
  <<KEY_CONTRASTS>>     key paired contrasts from CONTRASTS_VS_C.csv (aggregate)
  <<C_P2_BY_DATASET>>   C, P2 and C - P2 by dataset from DATASET_LEVELS.csv and CONTRASTS_VS_C.csv
  <<WP_ESTIMATE>>       the v1 whole-pool estimate against the measured WP-v1 values (WHOLE_POOL_ESTIMATE.json, LEVELS.csv)
  <<DECODE_CHECK>>      the session decode check (DECODE_SESSION_CHECK.csv)
followed by Appendix A-H, generated from the delivered CSV/JSON files and the saved rows. CPU only; read-only on every
input except HANDOVER.md.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v2/build_handover.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import V, jl   # noqa: E402

S = V / "cost_analysis_v2"
POL = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "P1", "P2", "C")
NAME = {"TOP4": "Top-4", "TOP6": "Top-6", "TOP8": "Top-8", "TOP4_1": "Top-4_1", "TOP6_1": "Top-6_1", "TOP8_1": "Top-8_1",
        "U1": "U1", "U2": "U2", "P1": "P1", "P2": "P2", "C": "C"}
ci = lambda r, k=1.0, d=2: f"{k * float(r['delta']):+,.{d}f} [{k * float(r['ci95_lo']):+,.{d}f}, {k * float(r['ci95_hi']):+,.{d}f}]"


def generated_sections():
    CO = {(r["population"], r["contrast"], r["metric"]): r for r in csv.DictReader((S / "CONTRASTS_VS_C.csv").open())}
    nm = lambda c: " − ".join(NAME[x] for x in c.split(" - "))
    key = ["C - P2", "C - P1", "P2 - U2", "P2 - TOP8", "P1 - U1", "P1 - TOP8_1", "P2 - P1", "C - U2", "C - TOP8", "C - U1"]
    k = ["| Contrast | ΔF1 (points) | ΔEM (points) | ΔAnswered (points) | ΔScore c=1 | ΔTokens | ΔPolicy time (s) |", "|---|---|---|---|---|---|---|"]
    for c in key:
        g = lambda m: CO[("aggregate", c, m)]
        k.append(f"| {nm(c)} | {ci(g('f1'), 100)} | {ci(g('em'), 100)} | {ci(g('coverage'), 100)} | {ci(g('utility_c1'), 1, 3)} | {ci(g('total_tokens'), 1, 0)} | {ci(g('policy_s'))} |")
    DL = {(r["policy"], r["dataset"]): r for r in csv.DictReader((S / "DATASET_LEVELS.csv").open())}
    pc = lambda x: f"{100 * float(x):.2f}%"
    b = ["| Dataset | F1: C / P2 | C − P2 F1 (points) | Tokens: C / P2 | C − P2 tokens | Policy time: C / P2 (s) | C − P2 policy time (s) | Passages in final read: C / P2 |",
         "|---|---|---|---|---|---|---|---|"]
    for ds in ("hotpotqa", "2wiki", "musique"):
        c_, p_ = DL[("C", ds)], DL[("P2", ds)]; g = lambda m: CO[(f"dataset_{ds}", "C - P2", m)]
        b.append(f"| {ds} | {pc(c_['f1'])} / {pc(p_['f1'])} | {ci(g('f1'), 100)} | {float(c_['total_tokens']):,.0f} / {float(p_['total_tokens']):,.0f} | {ci(g('total_tokens'), 1, 0)} | "
                 f"{float(c_['policy_s']):.2f} / {float(p_['policy_s']):.2f} | {ci(g('policy_s'))} | {float(c_['passages_final']):.2f} / {float(p_['passages_final']):.2f} |")
    W = json.loads((S / "WHOLE_POOL_ESTIMATE.json").read_text()); L = {r["policy"]: r for r in csv.DictReader((S / "LEVELS.csv").open())}
    fit = W["input_tokens_per_call_fit"]
    w = [f"The v1 estimate used a linear fit of input tokens for each reader call: {fit['intercept']:.2f} + {fit['per_passage']:.2f} × passages.", "",
         "| Dataset | Passages read (pool size) | v1 fit: input tokens of one call | Measured: input tokens of the first P2 request |", "|---|---|---|---|"]
    for ds, v in W["actual_whole_pool_WP_v1"].items():
        w.append(f"| {ds} | {v['passages_read']:.2f} | {v['v1_fit_at_pool_size']:,.0f} | {v['first_request_input_tokens']:,.0f} |")
    p2 = L["P2"]
    w += ["", "| Value for each question | v1 estimate (assumptions) | Measured P2 (WP-v1) |", "|---|---|---|",
          f"| Total tokens | about 3,300 | {float(p2['total_tokens']):,.0f} |",
          f"| Reader calls | about 1.25 | {float(p2['reader_calls']):.3f} |",
          f"| Output tokens | about 935 | {float(p2['output_tokens']):,.0f} |",
          f"| Policy time | 8.0–8.5 s | {float(p2['policy_s']):.2f} s |"]
    DC = list(csv.DictReader((S / "DECODE_SESSION_CHECK.csv").open()))
    d = ["| Prompt tokens of the request | CR-v1: ms for each output token (requests) | WP-v1: ms for each output token (requests) | WP-v1 − CR-v1 (ms) |", "|---|---|---|---|"]
    for r in DC:
        if r["scope"] != "prompt_tokens_bin": continue
        f_ = lambda x: f"{float(x):.3f}" if x else "—"
        d.append(f"| {r['label']} | {f_(r['cr_v1_ms_per_output_token'])} ({int(r['cr_v1_requests']):,}) | {f_(r['wp_v1_ms_per_output_token'])} ({int(r['wp_v1_requests']):,}) | {f_(r['wp_minus_cr_ms'])} |")
    d += ["", "| WP-v1 execution | ms for each output token (all requests) |", "|---|---|"]
    d += [f"| {r['label']} | {float(r['wp_v1_ms_per_output_token']):.3f} |" for r in DC if r["scope"] == "wp_v1_execution"]
    return {"<<KEY_CONTRASTS>>": "\n".join(k), "<<C_P2_BY_DATASET>>": "\n".join(b), "<<WP_ESTIMATE>>": "\n".join(w), "<<DECODE_CHECK>>": "\n".join(d)}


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
    # worked example 2: one WP-v1 question-execution with a retry that gave an answer (P1 = NOT_FOUND, P2 answered)
    wrows = jl(V / "whole_pool_v1/runs/P/c101_e1/rows.jsonl"); wreq = {q["request_id"]: q for q in jl(V / "whole_pool_v1/runs/P/c101_e1/requests.jsonl")}
    w = next(r for r in wrows if r["P2"]["recovered_by_retry"] and r["dataset"] == "musique"); ws = w["steps"]["P"]; ids = ws["cost"]["request_ids"]
    q0, q1 = wreq[ids[0]], wreq[ids[1]]
    o += ["## Appendix G. Worked example for P1 and P2 (trace one WP-v1 question-execution)", "",
          f"Cohort 101, execution 1, {w['dataset']} `{w['example_id']}` (shuffled position {w['position']}). Source: `whole_pool_v1/runs/P/c101_e1/rows.jsonl` "
          "and `requests.jsonl` of the same folder (both are in the ZIP under `whole_pool_v1/`).", "",
          "| Field | Value | How the analysis uses it |", "|---|---|---|",
          f"| Pool size / passages shown (`shared.pool_size`, `steps.P.displayed_passages`) | {w['shared']['pool_size']} / {ws['displayed_passages']} | P reads every pool passage, in the question-only ranking order |",
          f"| Passages cut at 1,800 characters (`steps.P.any_clipped`) | {ws['any_clipped']} | |",
          f"| Prompt characters (`steps.P.prompt_chars`) | {ws['prompt_chars']:,} | |",
          f"| Requests (`steps.P.cost.request_ids`) | {ids} | first + retry |",
          f"| First request: answer line / tokens / wall time | `{w['P1']['first_raw'].splitlines()[-1] if w['P1']['first_raw'] else ''}` / {q0['prompt_eval_count']} + {q0['eval_count']} / {q0['wall_s']:.4f} s | P1 = this request only |",
          f"| Retry request ({q1['req_kind']}): tokens / wall time | {q1['prompt_eval_count']} + {q1['eval_count']} / {q1['wall_s']:.4f} s | added for P2 |",
          f"| P1 answer / tokens / time | `{w['P1']['answer']}` / {w['P1']['prompt_tokens']} + {w['P1']['completion_tokens']} / {w['P1']['policy_time_s']:.4f} s | P2 retried, so P1 = NOT_FOUND; time = first-request wall time |",
          f"| P2 answer / calls / tokens | `{w['P2']['answer']}` / {w['P2']['generation_calls']} / {w['P2']['prompt_tokens']} + {w['P2']['completion_tokens']} | the retry gave the answer (`recovered_by_retry`) |",
          f"| P2 time (`P2.policy_time_s` = `unit_wall_s.P`) | {w['P2']['policy_time_s']:.4f} s | P2 policy time |",
          f"| Ollama durations: prompt reading / generation (`steps.P`) | {ws['prompt_eval_s']:.4f} s / {ws['eval_s']:.4f} s | GPU time of P2 (plus the shared ranking) |",
          f"| Shared: prep / question ranking | {w['shared']['prep_s']:.6f} s / {w['shared']['qrank_s']:.4f} s ({w['shared']['qrank_ce_pairs']} CE pairs) | added for the end-to-end time |", ""]
    o += ["## Appendix H. Machine-generated WP-v1 tables (`E2E_CONTRASTS.csv`, `WP_RESOURCES.csv`, `DECODE_SESSION_CHECK.csv`)", ""]
    for fn in ("E2E_CONTRASTS.csv", "WP_RESOURCES.csv", "DECODE_SESSION_CHECK.csv"):
        R_ = list(csv.DictReader((S / fn).open())); o += [f"### H. `{fn}`", ""] + table(R_, list(R_[0].keys())) + [""]
    main_txt = (S / "HANDOVER_MAIN.md").read_text()
    body = (S / "ALL_IN_ONE.md").read_text().split("\n", 1)[1]           # drop the ALL_IN_ONE title line
    body = body.replace("\n## ", "\n### ")
    assert "<<ALL_IN_ONE>>" in main_txt
    txt = main_txt.replace("<<ALL_IN_ONE>>", body.strip())
    for mk, val in generated_sections().items():
        assert txt.count(mk) == 1, mk; txt = txt.replace(mk, val)
    assert "<<" not in txt, "unreplaced marker"
    (S / "HANDOVER.md").write_text(txt + "\n".join(o) + "\n")
    print("HANDOVER.md written", (S / "HANDOVER.md").stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
