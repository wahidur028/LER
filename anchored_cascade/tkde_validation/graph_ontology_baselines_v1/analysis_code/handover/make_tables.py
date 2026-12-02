#!/usr/bin/env python3
"""GO-v1: write all result tables (CSV and Markdown) from the verified result files of this package.
Standard library only. Run from the package root:

    python3 -B tables/make_tables.py            # writes tables/*.csv and tables/TABLES.md
    python3 -B tables/make_tables.py --check    # writes to a temporary folder and compares with the shipped tables

Inputs: study/analysis/RESULTS_GO.json, study/analysis/READER_VARIANT_FULL_COST.json, study/analysis/per_question_go.csv,
study/gate/GATE_DECISION.json, study/runs/*/status.txt. (recompute/recompute_go_from_export.py verifies these inputs.)
"""
import csv, filecmp, json, sys, tempfile
from pathlib import Path

P = Path(__file__).resolve().parent.parent
DS = ("hotpotqa", "2wiki", "musique"); DSN = ("HotpotQA", "2WikiMultihopQA", "MuSiQue")
PRIMARY = ["IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3", "ICR-Q",
           "LER", "HippoRAG 2", "OG-RAG"]
SECONDARY = ["HippoRAG 2 + common reader", "OG-RAG + common reader"]
NEW = {"HippoRAG 2": "hipporag_N", "OG-RAG": "ograg_T", "HippoRAG 2 + common reader": "hipporag_N", "OG-RAG + common reader": "ograg_T"}


def f4(x): return f"{x:.4f}"
def sgn(x): return f"{x:+.4f}"
def pct(x): return f"{100 * x:.1f}%"
def ci(v): return f"[{sgn(v[0])}, {sgn(v[1])}]"


def main(out: Path) -> None:
    J = json.loads((P / "study/analysis/RESULTS_GO.json").read_text())
    FC = json.loads((P / "study/analysis/READER_VARIANT_FULL_COST.json").read_text())
    G = json.loads((P / "study/gate/GATE_DECISION.json").read_text())
    A = J["aggregates"]
    pq = {}
    for r in csv.DictReader((P / "study/analysis/per_question_go.csv").open(encoding="utf-8")):
        pq.setdefault(r["method"], {})[(r["cohort"], r["dataset"], r["example_id"])] = r
    out.mkdir(parents=True, exist_ok=True); md = []

    def table(name, title, header, rows, note=None):
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as h:
            w = csv.writer(h); w.writerow(header); w.writerows(rows)
        md.extend([f"### {title}", "", "| " + " | ".join(header) + " |", "|" + "---|" * len(header)])
        md.extend("| " + " | ".join(str(c) for c in r) + " |" for r in rows)
        md.extend(([""] + note if note else []) + [""])

    def cost(m):
        a = A[m]
        if m in SECONDARY:   # complete query cost (retrieval-time calls + reader), section 6.3 of HANDOVER.md
            fc = FC[NEW[m]]; q_tok, q_calls, q_time = fc["full_tokens"], fc["full_calls"], fc["full_time_s"]
        else:
            q_tok, q_calls, q_time = a["tokens"], a["calls"], a["time"]
        i_tok, i_calls, i_time = a.get("index_tokens", 0), a.get("index_calls", 0), a.get("index_time", 0.0)
        return q_tok, q_calls, q_time, i_tok, i_calls, i_time

    # T1 main table
    order = sorted(PRIMARY, key=lambda m: -A[m]["f1"]["mean"]) + SECONDARY
    rows = []
    for i, m in enumerate(order, 1):
        a = A[m]; q_tok, q_calls, q_time, i_tok, i_calls, i_time = cost(m)
        rows.append([i if m in PRIMARY else "secondary", m, f"{f4(a['f1']['mean'])} ± {f4(a['f1']['sd'])}", f"{f4(a['em']['mean'])} ± {f4(a['em']['sd'])}",
                     pct(a["answered"]["mean"]), f"{q_tok:,.0f}", f"{i_tok:,.0f}", f"{q_tok + i_tok:,.0f}", f"{q_calls:.2f}", f"{i_calls:.2f}",
                     f"{q_time:.2f}", f"{i_time:.2f}", f"{q_time + i_time:.2f}"])
    table("T01_main", "T1. All methods on the 900 questions (mean ± SD over the 3 cohort macros; cost = mean per question)",
          ["Rank (F1)", "Method", "F1", "EM", "Answered", "Query tokens", "Indexing tokens (real)", "Total tokens", "Query calls",
           "Indexing calls", "Query time (s)", "Indexing time (s)", "Total time (s)"], rows,
          ["- Common-reader rows: the query cost is the complete cost (retrieval-time model calls + reader), from "
           "READER_VARIANT_FULL_COST.json. RESULTS_GO.json gives the reader cost only (HippoRAG 2: "
           f"{FC['hipporag_N']['reader_only_tokens']:,.0f} tokens, {FC['hipporag_N']['reader_only_time_s']:.2f} s).",
           "- 'Answered' counts every answer that is not empty and not NOT_FOUND. Some methods write 'no answer' as free text instead of "
           "NOT_FOUND (Iter-RetGen, HippoRAG 2, OG-RAG, THOR, Search-o1; see T14), so their 'Answered' rates are too high and are not "
           "comparable with the rates of LER, IRCoT, ICR-Q and Adaptive-RAG-style."])
    # T2-T4 by dataset
    for name, f, title, fmt in (("T02_f1_by_dataset", "f1", "T2. F1 by dataset (mean over the 3 cohorts)", f4),
                                ("T03_em_by_dataset", "em", "T3. EM by dataset", f4),
                                ("T04_answered_by_dataset", "answered", "T4. Answer rate by dataset (non-empty, non-NOT_FOUND answers)", pct)):
        table(name, title, ["Method", *DSN], [[m, *(fmt(A[m][f + "_by_dataset"][d]) for d in DS)] for m in order])
    # T5-T6 by cohort
    for name, f, title in (("T05_f1_by_cohort", "f1", "T5. F1 by cohort (macro over the 3 datasets)"), ("T06_em_by_cohort", "em", "T6. EM by cohort")):
        table(name, title, ["Method", "Cohort 101", "Cohort 102", "Cohort 103"], [[m, *(f4(x) for x in A[m][f]["cohort_values"])] for m in order])
    # T7 contrasts (family of 10)
    rows = []
    for n in J["contrasts"]["f1_family10"]:
        f, e = J["contrasts"]["f1_family10"][n], J["contrasts"]["em_family10"][n]
        res = "LER higher" if f["ci_bonferroni"][0] > 0 else ("LER lower" if f["ci_bonferroni"][1] < 0 else "no difference")
        rows.append([n, sgn(f["delta"]), ci(f["ci95"]), ci(f["ci_bonferroni"]), f"{f['p_two_sided_boot']:.4f}", f"{f['p_bonferroni']:.4f}", res,
                     sgn(e["delta"]), ci(e["ci95"]), ci(e["ci_bonferroni"])])
    table("T07_contrasts_family10", "T7. LER minus each method: family of 10 contrasts (paired stratified bootstrap, 9 strata, 20,000 replicates, seed 20261111; Bonferroni 99.5%)",
          ["Contrast", "F1 delta", "F1 95% CI", "F1 99.5% CI", "F1 p (bootstrap, two-sided)", "F1 p (Bonferroni)", "F1 result at 99.5%",
           "EM delta", "EM 95% CI", "EM 99.5% CI"], rows,
          ["- The decision rule of the protocol is the 99.5% interval. The p-values are given as data only."])
    # T8 secondary
    table("T08_contrasts_secondary", "T8. Secondary contrasts (F1, 95% only, not in the family)",
          ["Contrast", "F1 delta", "F1 95% CI"], [[n, sgn(v["delta"]), ci(v["ci95"])] for n, v in J["contrasts"]["f1_secondary_95"].items()])
    # T9 per-question comparison with LER
    L = pq["LER"]; rows = []
    for m in order:
        if m == "LER": continue
        hi = sum(1 for k in L if float(L[k]["f1"]) > float(pq[m][k]["f1"])); lo = sum(1 for k in L if float(L[k]["f1"]) < float(pq[m][k]["f1"]))
        rows.append([m, hi, len(L) - hi - lo, lo])
    table("T09_per_question_vs_LER", "T9. Per-question F1, LER against each method (descriptive)", ["Method", "LER higher", "Equal", "LER lower"], rows)
    # T10 split by LER answered / NOT_FOUND
    ans = [k for k in L if L[k]["answered"] == "1.0"]; nf = [k for k in L if L[k]["answered"] != "1.0"]
    rows = [[m, f4(sum(float(pq[m][k]["f1"]) for k in ans) / len(ans)), f4(sum(float(pq[m][k]["f1"]) for k in nf) / len(nf)),
             f4(sum(float(pq[m][k]["em"]) for k in nf) / len(nf))] for m in order]
    table("T10_split_by_LER_answer", f"T10. F1 on the {len(ans)} questions that LER answers and on the {len(nf)} questions where LER outputs NOT_FOUND (descriptive, post hoc)",
          ["Method", f"F1 on LER-answered ({len(ans)})", f"F1 on LER NOT_FOUND ({len(nf)})", f"EM on LER NOT_FOUND ({len(nf)})"], rows)
    # T11 GO cost detail
    wall = {}
    for run in ("hipporag_N", "ograg_T"):
        st = dict(l.split("=", 1) for l in (P / "study/runs" / run / "status.txt").read_text().splitlines() if "=" in l); wall[run] = float(st["JOB_WALL_S_THIS_INVOCATION"])
    rows = []
    for m, run in (("HippoRAG 2", "hipporag_N"), ("OG-RAG", "ograg_T")):
        a = A[m]
        rows.append([m, f"{a['tokens']:,.0f}", f"{a['calls']:.2f}", f"{a['time']:.2f}", f"{a['index_tokens']:,.0f}", f"{a['index_calls']:.2f}", f"{a['index_time']:.2f}",
                     f"{a['index_tokens_nosharing']:,.0f}", f"{a['index_calls_nosharing']:.2f}", f"{a['index_model_s_nosharing']:.2f}", f"{wall[run]:,.0f}"])
    a = A["LER"]; rows.append(["LER", f"{a['tokens']:,.0f}", f"{a['calls']:.2f}", f"{a['time']:.2f}", "0", "0", "0", "0", "0", "0", "—"])
    table("T11_cost_detail", "T11. Cost detail of the new baselines (mean per question)",
          ["Method", "Query tokens", "Query calls", "Query time (s)", "Indexing tokens (real)", "Indexing calls (real)", "Indexing wall time (s)",
           "Indexing tokens (no sharing)", "Indexing calls (no sharing)", "Indexing model time, no sharing (s)", "Test run wall time, 900 questions (s)"], rows,
          ["- Real indexing cost: each unique extraction prompt once (cache by prompt SHA-256). No sharing: each reuse counted at its first cost."])
    # T12 gate
    rows = [[k, f4(v["macro_f1"]), *(f4(v["f1_by_dataset"][d]) for d in DS), f"{v['total_tokens']:,}", G["mode"][k.split("_")[0]] == k.split("_")[1]]
            for k, v in G["results"].items()]
    table("T12_dev_gate", "T12. Dev gate: reasoning mode, 30 dev questions (rule: higher macro F1; if |difference| < 0.02, fewer total tokens)",
          ["Run", "Dev macro F1", *(f"F1 {d}" for d in DSN), "Total tokens", "Chosen"], rows)
    # T13 diagnostics
    D = J["diagnostics"]; h, o = D["HippoRAG 2"], D["OG-RAG"]
    rows = [["Pipeline errors (safety rule)", h["pipeline_errors"], o["pipeline_errors"]],
            ["Length stops", h["length_stops"], o["length_stops"]],
            ["Empty model contents", h["empty_contents"], o["empty_contents"]],
            ["Fact filter kept no fact (library fallback), questions", h["filter_fallback_questions"], "—"],
            ["OpenIE outputs replaced (Amendments 1-2)", h["openie_outputs_replaced"], "—"],
            ["Gold-passage recall of the top 5 (mean share of gold groups)", f4(h["gold_group_recall_at_5"]), "—"],
            *[[f"Mean {k}", f"{v:.2f}", "—"] for k, v in h["mean_graph"].items()],
            ["Chunks / invalid JSON / no graph", "—", f"{o['chunks']} / {o['invalid_json_chunks']} / {o['no_graph_chunks']}"],
            ["Questions with an empty context", "—", o["empty_context_questions"]],
            ["Null values removed", "—", o["null_values_removed"]],
            *[[f"Mean hypergraph {k}", "—", f"{v:.2f}"] for k, v in o["mean_hypergraph"].items()]]
    table("T13_diagnostics", "T13. Diagnostics of the new baselines (900 questions)", ["Diagnostic", "HippoRAG 2", "OG-RAG"], rows)
    # T14 answer form (post hoc, descriptive)
    import re, statistics
    pat = re.compile(r"not (provided|mentioned|specified|available|stated|given|found|contain|include)|does not|do not|no information|cannot|can't|unknown|insufficient|none of the|not enough", re.I)
    rows = []
    for m in order:
        a = [r["answer"] for r in pq[m].values()]; wl = sorted(len(x.split()) for x in a)
        rows.append([m, sum(1 for x in a if not x.strip()), sum(1 for x in a if x.strip().upper() == "NOT_FOUND"),
                     sum(1 for x in a if x.strip() and x.strip().upper() != "NOT_FOUND" and pat.search(x)),
                     f"{statistics.median(wl):g}", wl[int(0.9 * len(wl))], f"{sum(wl) / len(wl):.1f}"])
    table("T14_answer_form", "T14. Answer form (post hoc, descriptive; does not change any score)",
          ["Method", "Empty", "NOT_FOUND", "Other text that matches a no-answer phrase", "Median words", "90th percentile words", "Mean words"], rows,
          ["- No-answer phrase pattern (case-insensitive): " + pat.pattern.replace("|", " \\| ")])
    (out / "TABLES.md").write_text("# GO-v1 result tables (generated by tables/make_tables.py)\n\n" + "\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    if "--check" in sys.argv:
        with tempfile.TemporaryDirectory() as t:
            main(Path(t)); names = sorted(p.name for p in Path(t).iterdir())
            bad = [n for n in names if not (P / "tables" / n).exists() or not filecmp.cmp(Path(t) / n, P / "tables" / n, shallow=False)]
            print(f"tables check: {len(names) - len(bad)}/{len(names)} files identical" + (f"; different: {bad}" if bad else ""))
            raise SystemExit(1 if bad else 0)
    main(P / "tables"); print("tables written to", P / "tables")
