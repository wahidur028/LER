#!/usr/bin/env python3
"""Cost analysis v1, part 2 (2026-11-30): time from query to final answer, GPU time, other (CPU-side) time and memory for
the nine policies of analyze_costs.py, then ONE combined table (ALL_IN_ONE.md / ALL_IN_ONE.csv) with the accuracy and
token values of LEVELS.csv. CPU only; saved data only; read-only on every input. Run analyze_costs.py first.

Time per question-execution:
  prep (shared) + question ranking (shared; cross-encoder) + policy time (CR-v1 / CAO-v1 policy clock)
  policy time contains: LER selection (C, U only; includes its cross-encoder scoring) + reader requests + other overhead
GPU time = question-ranking CE + selection CE + reader prompt evaluation + reader generation (Ollama durations).
Other time = end-to-end time - GPU time (Python, HTTP, parsing, admission, scheduling): CPU-side work and waits.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v1/analyze_compute.py
"""
from __future__ import annotations
import csv, json, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import V, jl, sha, write_csv, write_json   # noqa: E402

OUT = V / "cost_analysis_v1"; CR = V / "common_reader_v1"; RUNS = V / "conditional_vs_always_on_v1/runs/U"
COHORTS, EXECS = ("101", "102", "103"), (1, 2, 3)
POL = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "C")
NAME = {"TOP4": "Top-4", "TOP6": "Top-6", "TOP8": "Top-8", "TOP4_1": "Top-4, no retry", "TOP6_1": "Top-6, no retry",
        "TOP8_1": "Top-8, no retry", "U1": "U1", "U2": "U2", "C": "C (conditional LER)"}
MB = 2 ** 20
r_k = lambda r: (r["dataset"], r["example_id"])


def main() -> int:
    t0 = time.time(); checks = []
    def check(n, ok, d=None): checks.append({"check": n, "pass": bool(ok), **({"detail": d} if d is not None else {})})
    T = {p: [] for p in POL}; CEX = {"C": [], "U": []}; QX = []; CERES = set(); QP, QPU = [], []
    for c in COHORTS:
        for e in EXECS:
            CRr = {r_k(r): r for r in jl(CR / f"c{c}_e{e}/rows.jsonl")}
            Ur = {r_k(r): r for r in jl(RUNS / f"c{c}_e{e}/rows.jsonl")}
            RQ = {q["request_id"]: q for q in jl(CR / f"c{c}_e{e}/requests.jsonl") if q.get("role") != "warmup"}
            UQ = {q["request_id"]: q for q in jl(RUNS / f"c{c}_e{e}/requests.jsonl") if q.get("role") != "warmup"}
            for k, cr in CRr.items():
                u = Ur[k]; st = cr["steps"]; rp = st["LER_REPAIR"]; us = u["steps"]["U"]
                shc, shu = cr["shared"], u["shared"]
                QX.append((shc["qrank_ce_mem_peak"] - shc["qrank_ce_mem_base"]) / MB); CERES.add(shc["qrank_ce_mem_base"]); QP.append(shc["qrank_ce_pairs"])
                QPU.append(shu["qrank_ce_pairs"])
                def rec(sh, sel, ce, pe, gen, pol):
                    e2e = sh["prep_s"] + sh["qrank_s"] + pol; gpu = sh["qrank_ce_s"] + ce + pe + gen
                    return {"prep_s": sh["prep_s"], "qrank_s": sh["qrank_s"], "selection_s": sel, "selection_ce_s": ce,
                            "reader_prompt_s": pe, "reader_gen_s": gen, "policy_s": pol, "e2e_s": e2e, "gpu_s": gpu, "other_s": e2e - gpu}
                for p in ("TOP4", "TOP6", "TOP8"):
                    s = st[p]; ids = s["cost"]["request_ids"]
                    T[p].append(rec(shc, 0.0, 0.0, s["prompt_eval_s"], s["eval_s"], cr["unit_wall_s"][p]))
                    f = RQ[ids[0]]
                    T[f"{p}_1"].append(rec(shc, 0.0, 0.0, f["prompt_eval_duration_ns"] / 1e9, f["eval_duration_ns"] / 1e9,
                                           cr["unit_wall_s"][p] - (RQ[ids[1]]["wall_s"] if len(ids) == 2 else 0.0)))
                s4 = st["TOP4"]; pe, gen, sel, ce = s4["prompt_eval_s"], s4["eval_s"], 0.0, 0.0
                if rp["triggered"]:
                    pe += rp["prompt_eval_s"]; gen += rp["eval_s"]; sel, ce = rp["selection_s"], rp["ce_score_s"]
                    CEX["C"].append((rp["ce_mem_peak"] - rp["ce_mem_base"]) / MB); CERES.add(rp["ce_mem_base"])
                T["C"].append(rec(shc, sel, ce, pe, gen, cr["unit_wall_s"]["LER"]))
                T["U2"].append(rec(shu, us["selection_s"], us["ce_score_s"], us["prompt_eval_s"], us["eval_s"], u["U2"]["policy_time_s"]))
                f = UQ[us["cost"]["request_ids"][0]]
                T["U1"].append(rec(shu, us["selection_s"], us["ce_score_s"], f["prompt_eval_duration_ns"] / 1e9, f["eval_duration_ns"] / 1e9,
                                   u["U1"]["policy_time_s"]))
                CEX["U"].append((us["ce_mem_peak"] - us["ce_mem_base"]) / MB); CERES.add(us["ce_mem_base"])
    check("13,500 question-executions per policy", all(len(v) == 13500 for v in T.values()))
    L = {r["policy"]: r for r in csv.DictReader((OUT / "LEVELS.csv").open())}
    pol_ok = {p: (float(np.mean([x["policy_s"] for x in T[p]])), float(L[p]["policy_s"])) for p in POL}
    check("policy time equals LEVELS.csv (analyze_costs.py) for every policy", all(abs(a - b) < 1e-9 for a, b in pol_ok.values()), pol_ok)
    check("GPU time <= end-to-end time on every question-execution", all(x["gpu_s"] <= x["e2e_s"] + 1e-6 for v in T.values() for x in v))

    comp = []
    for p in POL:
        A = {m: np.array([x[m] for x in T[p]]) for m in T[p][0]}
        row = {"policy": p, **{m: float(A[m].mean()) for m in A}, "gpu_share": float(A["gpu_s"].sum() / A["e2e_s"].sum())}
        for q in (50, 90, 99): row[f"e2e_p{q}"] = float(np.percentile(A["e2e_s"], q))
        row["e2e_max"] = float(A["e2e_s"].max()); row["questions_per_hour_e2e"] = 3600 / row["e2e_s"]
        row["gpu_s_per_exact"] = row["gpu_s"] / float(L[p]["em"]); row["e2e_s_per_exact"] = row["e2e_s"] / float(L[p]["em"])
        comp.append(row)
    write_csv(OUT / "COMPUTE_LEVELS.csv", comp)

    mem = list(csv.DictReader((CR / "analysis/memory.csv").open()))
    ex = [m for m in mem if m["label"].startswith("shared provisioning")]
    rng = lambda key: (min(float(m[key]) for m in ex), max(float(m[key]) for m in ex))
    ollama = json.loads((V / "conditional_vs_always_on_v1/logs/ollama_settings.json").read_text())["loaded_models"]["models"][0]
    M = {"ce_resident_mb": sorted(x / MB for x in CERES), "qrank_ce_extra_mb_mean": float(np.mean(QX)), "qrank_ce_extra_mb_max": float(np.max(QX)),
         "selection_ce_extra_mb": {g: {"calls": len(v), "mean": float(np.mean(v)), "max": float(np.max(v))} for g, v in CEX.items()},
         "cr_device_gpu_mb_baseline": rng("baseline_device_gpu_mb"), "cr_device_gpu_mb_peak": rng("peak_device_gpu_mb"),
         "cr_runner_rss_mb_peak": rng("peak_runner_rss_mb"), "cr_ollama_rss_mb_peak": rng("peak_ollama_rss_mb"),
         "reader_vram_mb": ollama["size_vram"] / MB, "reader": f'{ollama["name"]} {ollama["details"]["parameter_size"]} {ollama["details"]["quantization_level"]}',
         "reader_context": ollama.get("context_length")}
    check("one cross-encoder resident size", len(CERES) == 1, M["ce_resident_mb"])
    QPM = float(np.mean(QP)); M["qrank_ce_pairs_mean"] = QPM
    check("question-ranking CE pairs: same in the CR-v1 and U rows of every question-execution", QP == QPU, QPM)

    # ---------------------------------------------------------------- ONE combined table
    C = {r["policy"]: r for r in comp}; f = lambda x, d=1: f"{float(x):,.{d}f}"; pc = lambda x: f"{100 * float(x):.1f}%"
    rows_csv = []
    for p in POL:
        l, c = L[p], C[p]
        rows_csv.append({"policy": NAME[p], "passages_final_read": l["passages_final"], "f1": l["f1"], "em": l["em"], "answered": l["coverage"],
                         "wrong_f1_zero": l["wrong_zero_f1"], "exact_per_run_of_4500": l["exact_per_execution"],
                         "input_tokens": l["input_tokens"], "output_tokens": l["output_tokens"], "total_tokens": l["total_tokens"],
                         "reader_calls": l["reader_calls"], "retries": l["retries"], "two_read_share": l["two_read_share"],
                         "ce_pairs_total": QPM + float(l["ce_pairs"]), "tokens_per_exact": l["tokens_per_exact"],
                         **{k: c[k] for k in ("prep_s", "qrank_s", "selection_s", "selection_ce_s", "reader_prompt_s", "reader_gen_s", "other_s",
                                              "e2e_s", "e2e_p50", "e2e_p90", "e2e_p99", "e2e_max", "gpu_s", "gpu_share", "gpu_s_per_exact",
                                              "e2e_s_per_exact", "questions_per_hour_e2e")},
                         "utility_c1": l["utility_c1"], "utility_c2": l["utility_c2"]})
    write_csv(OUT / "ALL_IN_ONE.csv", rows_csv)

    o = ["# All results in one place: accuracy, tokens, time, GPU, CPU-side time and memory (2026-11-30)", "",
         "Same 4,500 questions, same reader (gemma4 8B Q4_K_M by Ollama 0.34.2, one request at a time), 3 runs for each question. "
         "Values are means for each question unless the column says otherwise. Generated by `analyze_compute.py` from `LEVELS.csv` and the saved rows.", "",
         "**Hardware:** 1 × NVIDIA A100-SXM4-40GB; Intel Xeon Gold 6330 (112 CPU threads). Cross-encoder bge-reranker-v2-m3 on the GPU.", "",
         "## Table 1. Accuracy", "",
         "| Policy | Passages in final read | F1 | EM | Answered | Wrong (F1 = 0) | Exact answers in each run (of 4,500) | Score c=1 | Score c=2 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for p in POL:
        l = L[p]; o.append(f"| {NAME[p]} | {f(l['passages_final'], 2)} | {pc(l['f1'])} | {pc(l['em'])} | {pc(l['coverage'])} | {pc(l['wrong_zero_f1'])} | "
                           f"{f(l['exact_per_execution'], 0)} | {f(l['utility_c1'], 3)} | {f(l['utility_c2'], 3)} |")
    o += ["", "## Table 2. Tokens and calls", "",
          "| Policy | Input tokens | Output tokens | Total tokens | Reader calls | Retries | Runs with 2 reads | Cross-encoder pairs (ranking + selection) | Tokens for each exact answer |",
          "|---|---|---|---|---|---|---|---|---|"]
    for p in POL:
        l = L[p]; o.append(f"| {NAME[p]} | {f(l['input_tokens'], 0)} | {f(l['output_tokens'], 0)} | {f(l['total_tokens'], 0)} | {f(l['reader_calls'], 2)} | "
                           f"{f(l['retries'], 2)} | {pc(l['two_read_share'])} | {f(QPM + float(l['ce_pairs']), 1)} | {f(l['tokens_per_exact'], 0)} |")
    o += ["", "## Table 3. Time from the query to the final answer (seconds)", "",
          "| Policy | Preparation | Question ranking (GPU) | LER selection (of which GPU) | Reader: prompt reading (GPU) | Reader: generation (GPU) | Other (CPU side) | **End to end** | p50 | p90 | p99 | Max |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in POL:
        c = C[p]; o.append(f"| {NAME[p]} | {f(c['prep_s'], 3)} | {f(c['qrank_s'], 2)} | {f(c['selection_s'], 2)} ({f(c['selection_ce_s'], 2)}) | {f(c['reader_prompt_s'], 2)} | "
                           f"{f(c['reader_gen_s'], 2)} | {f(c['other_s'], 2)} | **{f(c['e2e_s'], 2)}** | {f(c['e2e_p50'], 1)} | {f(c['e2e_p90'], 1)} | {f(c['e2e_p99'], 1)} | {f(c['e2e_max'], 1)} |")
    o += ["", "## Table 4. GPU and CPU use", "",
          "| Policy | GPU seconds for each question | GPU share of the end-to-end time | CPU-side seconds for each question | GPU seconds for each exact answer | End-to-end seconds for each exact answer | Questions for each hour (one GPU) |",
          "|---|---|---|---|---|---|---|"]
    for p in POL:
        c = C[p]; o.append(f"| {NAME[p]} | {f(c['gpu_s'], 2)} | {pc(c['gpu_share'])} | {f(c['other_s'], 2)} | {f(c['gpu_s_per_exact'], 1)} | {f(c['e2e_s_per_exact'], 1)} | {f(c['questions_per_hour_e2e'], 0)} |")
    sc = M["selection_ce_extra_mb"]
    o += ["", "## Table 5. Memory", "",
          "| Item | Value | Which policies |", "|---|---|---|",
          f"| Reader model in GPU memory ({M['reader']}, context {M['reader_context']:,} tokens) | {f(M['reader_vram_mb'] / 1024, 2)} GB | All |",
          f"| Cross-encoder weights in GPU memory | {f(M['ce_resident_mb'][0] / 1024, 2)} GB | All (question ranking) |",
          f"| Cross-encoder extra GPU memory, question ranking | mean {f(M['qrank_ce_extra_mb_mean'], 0)} MB, max {f(M['qrank_ce_extra_mb_max'], 0)} MB | All |",
          f"| Cross-encoder extra GPU memory, LER selection | C: mean {f(sc['C']['mean'], 0)} MB, max {f(sc['C']['max'], 0)} MB ({sc['C']['calls']:,} calls); U: mean {f(sc['U']['mean'], 0)} MB, max {f(sc['U']['max'], 0)} MB ({sc['U']['calls']:,} calls) | C (after NOT_FOUND only), U1, U2 |",
          f"| Whole-GPU memory in use, peak (CR-v1 runs; before the run {f(M['cr_device_gpu_mb_baseline'][0] / 1024, 1)} GB) | {f(M['cr_device_gpu_mb_peak'][0] / 1024, 1)}–{f(M['cr_device_gpu_mb_peak'][1] / 1024, 1)} GB | Top-k and C (one process pair for the 4 CR-v1 policies); not recorded for the U runs |",
          f"| Runner process RAM (CPU), peak | {f(M['cr_runner_rss_mb_peak'][0] / 1024, 1)}–{f(M['cr_runner_rss_mb_peak'][1] / 1024, 1)} GB | CR-v1 runs |",
          f"| Ollama process RAM (CPU), peak | {f(M['cr_ollama_rss_mb_peak'][0] / 1024, 1)}–{f(M['cr_ollama_rss_mb_peak'][1] / 1024, 1)} GB | CR-v1 runs |", "",
          "## Notes and limits",
          "- **GPU time** is the sum of the cross-encoder time and the reader prompt-reading and generation times that Ollama reports. "
          "**CPU-side time** is the end-to-end time minus the GPU time: Python code, HTTP calls, answer parsing, admission and waits.",
          "- **GPU share** is the part of the end-to-end time in which the GPU works for this question. It is not the GPU use in percent. "
          "The runs sent one request at a time (OLLAMA_NUM_PARALLEL = 1) and used less than 10 GB of the 40 GB GPU, so the questions-for-each-hour values are for one request at a time.",
          "- **Memory units:** 1 GB = 1,024 MB. The reader size is the Ollama `size_vram` value; the other GPU values are the nvidia-smi and torch values that the runs recorded.",
          "- **Not recorded in any run:** CPU use in percent, GPU use in percent, power and energy. A short profile run with the reader can measure them (needs approval).",
          "- **Not included in the end-to-end time:** the retrieval that builds the passage pool (the pools are fixed inputs of these closed-pool studies) and model loading (models stay loaded).",
          "- **Memory for each policy:** the four CR-v1 policies ran in one process pair, so the whole-GPU peak cannot be divided by policy. "
          "The only memory that changes by policy is the extra cross-encoder memory for the LER selection (C and U). The reader uses the same 32,768-token context for all policies.",
          "- **Top-k, no retry:** the time is the step time minus the wall time of the retry request (a reconstruction). U1 time is the CAO-v1 reconstruction.",
          "- **Runs:** CR-v1 in October and CAO-v1 in November. The GPU model and driver are the same, and the decode speed is the same (8.0 ms for each output token).",
          "- **Whole pool for every question:** not run with this reader; see `RESULTS.md` section 8.", ""]
    (OUT / "ALL_IN_ONE.md").write_text("\n".join(o))
    write_json(OUT / "COMPUTE_MEMORY.json", M)
    write_json(OUT / "validation_compute.json", {"checks": checks, "all_pass": all(x["pass"] for x in checks), "script_sha256": sha(Path(__file__)), "runtime_s": time.time() - t0})
    print(json.dumps({"all_pass": all(x["pass"] for x in checks), "failed": [x["check"] for x in checks if not x["pass"]], "runtime_s": round(time.time() - t0, 1)}))
    return 0 if all(x["pass"] for x in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
