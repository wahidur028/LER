#!/usr/bin/env python3
"""Cost analysis v1, export step (2026-11-30). Writes the per-question validation export:
  cost_analysis_v1/export/per_question.csv   one row per (policy, cohort, execution, dataset, example_id): 9 x 13,500 = 121,500 rows
  cost_analysis_v1/export/references.jsonl   variant-B reference answers per (cohort, dataset, example_id): 4,500 rows
  cost_analysis_v1/export/run_facts.json     memory records and reader facts used by ALL_IN_ONE.md Table 5
  cost_analysis_v1/export/INPUT_HASHES.sha256  SHA-256 of every server input file read by the three analysis scripts
The field logic is the same as analyze_costs.py and analyze_compute.py. recompute_from_export.py recomputes every
output table from these files alone and compares it with the server outputs, so any difference in logic is detected.
CPU only; saved data only; read-only on every input.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v1/export_per_question.py
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import ROOT, V, gold, jl, sha, write_json, nf   # noqa: E402

OUT = V / "cost_analysis_v1/export"; CR = V / "common_reader_v1"; RUNS = V / "conditional_vs_always_on_v1/runs/U"
ALIAS = V / "alias_sensitivity_v1/mapping/alias_refs.json"
COHORTS, EXECS, DATASETS = ("101", "102", "103"), (1, 2, 3), ("hotpotqa", "2wiki", "musique")
POL = ("TOP4", "TOP6", "TOP8", "TOP4_1", "TOP6_1", "TOP8_1", "U1", "U2", "C")
COLS = ("policy", "cohort", "execution", "dataset", "example_id", "answer", "f1", "em", "answered", "wrong_zero_f1",
        "input_tokens", "output_tokens", "reader_calls", "retries", "reads", "ce_pairs", "passages_final", "policy_s",
        "prep_s", "qrank_s", "qrank_ce_s", "selection_s", "selection_ce_s", "reader_prompt_s", "reader_gen_s",
        "qrank_ce_extra_mb", "selection_ce_extra_mb", "ce_resident_mb", "qrank_ce_pairs")
MB = 2 ** 20
r_k = lambda r: (r["dataset"], r["example_id"])


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = []
    extra = {str(k): [str(a) for a in v] for k, v in json.loads(ALIAS.read_text()).items()}; inputs.append(ALIAS)
    G = {}
    for c in COHORTS:
        files = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DATASETS}
        inputs += list(files.values()); g = gold(files)
        for (ds, q), refs in g.refs.items():
            if ds == "2wiki" and q in extra: refs.extend(a for a in extra[q] if a not in refs)
        G[c] = g
    rows, refs_out = [], []
    for c in COHORTS:
        for e in EXECS:
            pths = [CR / f"c{c}_e{e}/rows.jsonl", CR / f"c{c}_e{e}/requests.jsonl", RUNS / f"c{c}_e{e}/rows.jsonl", RUNS / f"c{c}_e{e}/requests.jsonl"]
            inputs += pths
            CRr = {r_k(r): r for r in jl(pths[0])}; RQ = {q["request_id"]: q for q in jl(pths[1]) if q.get("role") != "warmup"}
            Ur = {r_k(r): r for r in jl(pths[2])}; UQ = {q["request_id"]: q for q in jl(pths[3]) if q.get("role") != "warmup"}
            assert set(CRr) == set(Ur) and len(CRr) == 1500
            for k in sorted(CRr):
                cr, u = CRr[k], Ur[k]; st = cr["steps"]; rp = st["LER_REPAIR"]; us = u["steps"]["U"]; shc, shu = cr["shared"], u["shared"]
                if e == 1: refs_out.append({"cohort": c, "dataset": k[0], "example_id": k[1], "refs": G[c].refs[k]})
                def add(p, ans, sh, it, ot, calls, retries, reads, cep, pf, pol, sel, selce, pe, gen, selmb):
                    em, f1 = G[c].score(k, ans, "project"); adm = 0.0 if nf(ans) else 1.0
                    rows.append({"policy": p, "cohort": c, "execution": e, "dataset": k[0], "example_id": k[1], "answer": ans,
                                 "f1": f1, "em": em, "answered": adm, "wrong_zero_f1": float(adm and f1 == 0),
                                 "input_tokens": it, "output_tokens": ot, "reader_calls": calls, "retries": retries, "reads": reads,
                                 "ce_pairs": cep, "passages_final": pf, "policy_s": pol, "prep_s": sh["prep_s"], "qrank_s": sh["qrank_s"],
                                 "qrank_ce_s": sh["qrank_ce_s"], "selection_s": sel, "selection_ce_s": selce, "reader_prompt_s": pe,
                                 "reader_gen_s": gen, "qrank_ce_extra_mb": (sh["qrank_ce_mem_peak"] - sh["qrank_ce_mem_base"]) / MB,
                                 "selection_ce_extra_mb": selmb, "ce_resident_mb": sh["qrank_ce_mem_base"] / MB,
                                 "qrank_ce_pairs": sh["qrank_ce_pairs"]})
                for p in ("TOP4", "TOP6", "TOP8"):
                    s = st[p]; n = s["cost"]["generation_calls"]; ids = s["cost"]["request_ids"]; f = RQ[ids[0]]
                    add(p, s["answer"], shc, s["cost"]["prompt_tokens"], s["cost"]["completion_tokens"], n, n - 1, 1, 0,
                        s["displayed_passages"], cr["unit_wall_s"][p], 0.0, 0.0, s["prompt_eval_s"], s["eval_s"], "")
                    add(f"{p}_1", s["answer"] if n == 1 else "NOT_FOUND", shc, f["prompt_eval_count"], f["eval_count"], 1, 0, 1, 0,
                        s["displayed_passages"], cr["unit_wall_s"][p] - (RQ[ids[1]]["wall_s"] if n == 2 else 0.0), 0.0, 0.0,
                        f["prompt_eval_duration_ns"] / 1e9, f["eval_duration_ns"] / 1e9, "")
                s4 = st["TOP4"]; n = s4["cost"]["generation_calls"]
                it, ot, rd, pe, gen, pf = s4["cost"]["prompt_tokens"], s4["cost"]["completion_tokens"], 1, s4["prompt_eval_s"], s4["eval_s"], s4["displayed_passages"]
                sel = selce = 0.0; cep = 0; selmb = ""
                if rp["triggered"]:
                    n += rp["cost"]["generation_calls"]; it += rp["cost"]["prompt_tokens"]; ot += rp["cost"]["completion_tokens"]; rd = 2
                    pe += rp["prompt_eval_s"]; gen += rp["eval_s"]; pf = rp["displayed_passages"]
                    sel, selce, cep = rp["selection_s"], rp["ce_score_s"], rp["ce_pairs"]; selmb = (rp["ce_mem_peak"] - rp["ce_mem_base"]) / MB
                add("C", cr["LER"]["answer"], shc, it, ot, n, n - rd, rd, cep, pf, cr["unit_wall_s"]["LER"], sel, selce, pe, gen, selmb)
                umb = (us["ce_mem_peak"] - us["ce_mem_base"]) / MB; f = UQ[us["cost"]["request_ids"][0]]; x = u["U1"]
                add("U1", x["answer"], shu, x["prompt_tokens"], x["completion_tokens"], x["generation_calls"], x["generation_calls"] - 1, 1,
                    us["ce_pairs"], us["displayed_passages"], x["policy_time_s"], us["selection_s"], us["ce_score_s"],
                    f["prompt_eval_duration_ns"] / 1e9, f["eval_duration_ns"] / 1e9, umb)
                x = u["U2"]
                add("U2", x["answer"], shu, x["prompt_tokens"], x["completion_tokens"], x["generation_calls"], x["generation_calls"] - 1, 1,
                    us["ce_pairs"], us["displayed_passages"], x["policy_time_s"], us["selection_s"], us["ce_score_s"],
                    us["prompt_eval_s"], us["eval_s"], umb)
    order = {p: i for i, p in enumerate(POL)}
    rows.sort(key=lambda r: (order[r["policy"]], r["cohort"], r["execution"], DATASETS.index(r["dataset"]), r["example_id"]))
    with (OUT / "per_question.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    with (OUT / "references.jsonl").open("w", encoding="utf-8") as h:
        for r in refs_out: h.write(json.dumps(r, ensure_ascii=False) + "\n")
    mem = CR / "analysis/memory.csv"; ol = V / "conditional_vs_always_on_v1/logs/ollama_settings.json"; inputs += [mem, ol]
    m0 = json.loads(ol.read_text())["loaded_models"]["models"][0]
    write_json(OUT / "run_facts.json", {"cr_v1_memory_csv": list(csv.DictReader(mem.open())),
                                        "reader": {"name": m0["name"], "parameter_size": m0["details"]["parameter_size"],
                                                   "quantization_level": m0["details"]["quantization_level"], "size_vram_bytes": m0["size_vram"],
                                                   "context_length": m0.get("context_length"), "digest": m0["digest"]},
                                        "ollama_env": json.loads(ol.read_text())["ollama_env"]})
    for p in ("common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_levels.csv", "common_reader_v1/analysis/resources.csv",
              "conditional_vs_always_on_v1/analysis/RESOURCE_COMPARISON.csv"):
        inputs.append(V / p)
    with (OUT / "INPUT_HASHES.sha256").open("w") as h:
        for p in sorted(set(inputs), key=str): h.write(f"{sha(p)}  {Path(p).relative_to(ROOT)}\n")
    print(json.dumps({"rows": len(rows), "references": len(refs_out), "inputs_hashed": len(set(inputs))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
