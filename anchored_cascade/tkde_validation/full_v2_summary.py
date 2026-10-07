"""Results summary of the full LER-v2.0 rerun campaign, built only from score files (no inference, no gold).

Writes FULL_V2/RESULTS_SUMMARY.md and FULL_V2/results_summary.json. Every number is copied from a score file
(score_full_v2.py, score_av4.py, score_v2.py, post_queue_analysis.py, profile_resources.py,
exp_e11_cost_profile.py) or is plain arithmetic on such numbers, named where it appears: rates (count / n),
per-question or per-trigger means (total / n), tokens per exact answer (T / X) and tokens per extra exact answer
((T - T_ref) / (X - X_ref), only on identical question keys and only when X > X_ref). Counts read from run files
(never gold): AV4 per-dataset abstentions (answer is NOT_FOUND), AV4 corpus sizes, rows of the profiling runs,
and question keys for the identical-keys check. Each section names the draft tables it replaces and lists its
sources with sha256. A stage that failed or did not run is reported as missing, never filled in.

    python tkde_validation/full_v2_summary.py --root .
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score_v2 import nf  # noqa: E402  (the NOT_FOUND test, for abstention counts only)

DATASETS = ("hotpotqa", "2wiki", "musique")
DS_NAME = {"hotpotqa": "HotpotQA", "2wiki": "2WikiMultihopQA", "musique": "MuSiQue"}
CTX = {  # the context-study runs, in the driver's order: name -> what the reader was given
    "top2_shipped": "CE top-2, reader as shipped",
    "top4_shipped": "CE top-4, reader as shipped (the backbone)",
    "top6_shipped": "CE top-6, reader as shipped",
    "top8_shipped": "CE top-8, reader as shipped",
    "top10_shipped": "CE top-10, reader as shipped (document cap 8)",
    "all_shipped": "whole pool, pool order, no CE, reader as shipped (document cap 8)",
    "top4_ctx4096": "CE top-4, as shipped, served window 4,096",
    "top4_ctx131072": "CE top-4, as shipped, served window 131,072",
    "all_cap25": "whole pool, pool order, document cap 25",
    "all_cap25_nofilter": "whole pool, cap 25, no sentence filter",
    "all_cap25_spans200": "whole pool, cap 25, candidate spans 200",
    "all_cap25_simpleprompt": "whole pool, cap 25, simple prompt (no span list)",
    "all_unconstrained": "whole pool, pool order, reader unconstrained",
    "all_cap25_gold_first": "whole pool, cap 25, gold passages first (DIAGNOSTIC, reads gold)",
    "all_cap25_gold_last": "whole pool, cap 25, gold passages last (DIAGNOSTIC, reads gold)",
    "all_cap25_random": "whole pool, cap 25, seeded random order",
    "top10_cap25": "CE top-10, document cap 25",
    "top4_unconstrained": "CE top-4, reader unconstrained (marginal-cost reference)",
    "top8_unconstrained": "CE top-8, reader unconstrained",
    "top16_unconstrained": "CE top-16, reader unconstrained",
}
DIAGNOSTIC = {"all_cap25_gold_first", "all_cap25_gold_last"}
PROF = {"top4_shipped": "CE top-4, as shipped; cross-encoder only", "top16_unconstrained": "CE top-16, unconstrained; cross-encoder only",
        "all_unconstrained": "whole pool, unconstrained; no scorer model", "ler_repair": "LER k=2 repair on the top-4 run's abstentions; cross-encoder only"}
ARMS = {  # arms_v2_runner.py definitions
    "LER_k2": "LER, k=2 (reference)", "LER_k1": "LER, k=1", "LER_k3": "LER, k=3", "LER_k4": "LER, k=4",
    "LER_k4_noretry": "LER, k=4, reader without retry", "Q_NOLINK": "plain reranker (question-only CE order)",
    "Q_LINK": "link first, then question-only CE order", "COND_NOLINK": "conditioned CE order, no link prior",
    "LINK_ONLY": "link first, then pool order; no cross-encoder", "RANDOM": "seeded random k=2",
    "ORACLE": "gold-prioritized k=2 (DIAGNOSTIC, reads gold)", "LEGACY": "LER k=2 read by the prior reader (AnswerAgent)",
    "NORETRY": "LER k=2, reader without retry", "VERIFY": "LER k=2 plus a yes/no verification call",
    "STAGE1": "re-read E0 only (no evidence added)", "STAGES12": "re-read E0 first, then LER k=2 if still unanswered",
    "K_ADAPTIVE": "LER with k from the historical requirement-counting rule (1..4)"}
STAGES = (["ksweep_c102", "e4_ours_bb", "e4_ours_ler", "e4_ircot", "e4_arag", "judge_c101", "ablations_c101"]
          + [f"ctx_{c}" for c in CTX] + ["ler_on_top4_shipped", "ler_on_top4_unconstrained", "qwen_c103_bb", "qwen_c103_ler"]
          + [f"prof_{p}" for p in PROF] + ["microbench", "e4_search_o1", "e4_thor"])


def g(d, *path):
    for p in path:
        if not isinstance(d, dict) or p not in d: return None
        d = d[p]
    return d


def div(a, b): return None if a is None or not b else a / b
def sub(a, b): return None if a is None or b is None else a - b
def f4(x): return "n/a" if x is None else f"{x:.4f}"
def sg(x): return "n/a" if x is None else f"{x:+.4f}"
def ci(c): return "n/a" if not c or c[0] is None else f"[{c[0]:+.4f}, {c[1]:+.4f}]"
def pc(x): return "n/a" if x is None else f"{100 * x:.1f}%"
def n0(x): return "n/a" if x is None else f"{x:,.0f}"
def n1(x): return "n/a" if x is None else f"{x:,.1f}"
def n2(x): return "n/a" if x is None else f"{x:.2f}"
def n3(x): return "n/a" if x is None else f"{x:.3f}"
def sec_(x): return "n/a" if x is None else f"{x:.1f} s"
def txt(x): return "n/a" if x is None else str(x)
def sig(c): return "n/a" if not c or c[0] is None else ("excludes 0" if c[0] > 0 or c[1] < 0 else "includes 0")
def f1rate(t): return "n/a" if t is None or t[0] is None else f"{t[0]:.4f} ({'n/a' if t[1] is None else f'{t[1]:.2f}'})"


class Doc:
    def __init__(self, root: Path, campaign: Path):
        self.root, self.F, self.md, self.data, self.sec = root, campaign, [], {}, None

    def status(self, stage):
        return "done" if (self.F / f"{stage}.done").exists() else "FAILED" if (self.F / f"{stage}.failed").exists() else "not run"

    def rel(self, p: Path) -> str:
        try: return str(p.resolve().relative_to(self.root))
        except ValueError: return str(p)

    def section(self, key, title, replaces, note=""):
        self.sec = self.data.setdefault(key, {"title": title, "replaces": replaces, "sources": {}, "tables": {}, "missing": []})
        self.md += ["", f"## {title}", ""]
        if replaces: self.md += [f"Replaces in the draft: {', '.join(replaces)}.", ""]
        if note: self.md += [note, ""]

    def load(self, path: Path, stage: str | None = None):
        """A JSON source, recorded with its sha256; None (and a visible MISSING line) when absent."""
        if not path.exists():
            st = f" (stage {stage}: {self.status(stage)})" if stage else ""
            self.sec["missing"].append(self.rel(path)); self.md += [f"**MISSING:** `{self.rel(path)}`{st}", ""]; return None
        b = path.read_bytes(); self.sec["sources"][self.rel(path)] = hashlib.sha256(b).hexdigest()
        return json.loads(b)

    def lines(self, path: Path):
        """A JSONL run file read for counts (never scores); recorded with its sha256."""
        if not path.exists(): return None
        b = path.read_bytes(); self.sec["sources"][self.rel(path)] = hashlib.sha256(b).hexdigest()
        return [json.loads(l) for l in b.decode().splitlines() if l.strip()]

    def p(self, text): self.md += [text, ""]

    def table(self, name, cols, rows, caption=""):
        self.sec["tables"][name] = rows
        self.md += [f"**{name}.** {caption}".rstrip(), ""] if caption or name else []
        self.md += ["| " + " | ".join(h for h, _, _ in cols) + " |", "|" + "---|" * len(cols)]
        for r in rows:
            self.md.append("| " + " | ".join(fmt(r.get(k)).replace("|", "\\|").replace("\n", " ") for _, k, fmt in cols) + " |")
        self.md.append("")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--campaign-dir", type=Path, help="default: reports/ler_tkde_validation_v1/FULL_V2 (tests point it elsewhere)")
    a = ap.parse_args(); root = a.root.resolve()
    V = root / "reports/ler_tkde_validation_v1"; F = a.campaign_dir.resolve() if a.campaign_dir else V / "FULL_V2"
    doc = Doc(root, F); now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    st = {s: doc.status(s) for s in STAGES}; complete = (F / "all.done").exists()
    doc.md += ["# Full LER-v2.0 rerun campaign: results summary", "",
               f"Generated {now} by `tkde_validation/full_v2_summary.py` from score files only. "
               f"Campaign {'COMPLETE' if complete else 'NOT complete'} (`FULL_V2/all.done` {'present' if complete else 'absent'}).", "",
               "Conventions:",
               "- Macro scores weight the three datasets equally; the project scorer is primary, and the official scorer is given where noted.",
               "- Intervals are 95% paired stratified bootstrap intervals (20,000 replicates, seed 20261002).",
               "- Δ is always the named difference, bootstrapped in that direction.",
               "- \"Trig.\" means over the trigger subset (backbone abstentions).",
               "- Costs are means per question or per trigger, as labelled, unless stated as totals.",
               "- Latency is summed request time plus cross-encoder time."]

    # ---- status -------------------------------------------------------------------------------------------
    doc.section("status", "Stage status", [])
    doc.table("Stages", [("Stage", "stage", txt), ("Status", "status", txt)], [{"stage": s, "status": v} for s, v in st.items()])

    # ---- main evaluation (already final; repeated for completeness) ---------------------------------------
    doc.section("main", "Main evaluation, three cohorts (AV2/AV3, already final)", ["tab:main", "tab:perdataset", "tab:v2-*"],
                "These runs are not part of the rerun queue; they are the corrected main evaluation, repeated here so this file is complete.")
    rows = []
    for s in (101, 102, 103):
        d = doc.load(V / f"AV2_AV3/cohort{s}/scores/scores.json")
        if d is None: continue
        e, c = d["end_to_end"], d["contrasts"]
        rows.append({"cohort": s, "triggers": d.get("triggers"), "bb": g(e, "BACKBONE/project", "macro_f1"), "ler": g(e, "LER/project", "macro_f1"),
                     "pool": g(e, "POOL/project", "macro_f1"), "d_bb": g(c, "LER_minus_BACKBONE/project/f1", "delta"),
                     "ci_bb": g(c, "LER_minus_BACKBONE/project/f1", "ci95"), "d_pool": g(c, "LER_minus_POOL/project/f1", "delta"),
                     "ci_pool": g(c, "LER_minus_POOL/project/f1", "ci95")})
    doc.table("Main", [("Cohort", "cohort", txt), ("Triggers", "triggers", n0), ("Backbone F1", "bb", f4), ("LER F1", "ler", f4),
                       ("Whole-pool F1", "pool", f4), ("LER − backbone", "d_bb", sg), ("95% CI", "ci_bb", ci),
                       ("LER − whole pool", "d_pool", sg), ("95% CI", "ci_pool", ci)], rows)

    # ---- open domain (AV4) -----------------------------------------------------------------------------------
    doc.section("open_domain", "Open-domain candidate pools (AV4, fixed tokenizer)", ["tab:opendomain", "tab:e3tax", "tab:e3ds"],
                "Same cohort-1 questions as the closed-pool row. Classes are passage-level. ψ = share of triggers whose pool contains "
                "every gold passage (A or B); ψ_k2 = share that k=2 can complete. Per-dataset abstentions are counted from the run "
                "files (answer is NOT_FOUND); corpus sizes are line counts of the run's union corpus files.")
    od, tax_rows, ds_rows, extra = [], [], [], []
    closed = doc.load(V / "AV2_AV3/cohort101/scores/scores.json")
    if closed:
        t = closed["taxonomy_passage_level"]; n = sum(t.values()); e, c = closed["end_to_end"], closed["contrasts"]
        od.append({"setting": "Closed pool, cohort 1 (AV2)", "base": g(e, "BACKBONE/project", "macro_f1"), "ler": g(e, "LER/project", "macro_f1"),
                   "d": g(c, "LER_minus_BACKBONE/project/f1", "delta"), "ci": g(c, "LER_minus_BACKBONE/project/f1", "ci95"),
                   "A": div(t.get("A", 0), n), "B": div(t.get("B", 0), n), "C": div(t.get("C", 0), n),
                   "psi": g(closed, "psi", "psi_full"), "psi_k2": g(closed, "psi", "psi_k2"),
                   "official_d": g(c, "LER_minus_BACKBONE/official/f1", "delta"), "official_ci": g(c, "LER_minus_BACKBONE/official/f1", "ci95")})
    for P in (20, 50):
        s = doc.load(V / f"AV4/P{P}/scores/scores.json")
        if s is None: continue
        t = s["taxonomy"]; n = s["triggers"]; e, c = s["end_to_end"], s["contrasts"]
        od.append({"setting": f"Open, P={P}", "base": g(e, "BACKBONE/project", "macro_f1"), "ler": g(e, "LER/project", "macro_f1"),
                   "d": g(c, "LER_minus_BACKBONE/project/f1", "delta"), "ci": g(c, "LER_minus_BACKBONE/project/f1", "ci95"),
                   "A": div(t.get("A", 0), n), "B": div(t.get("B", 0), n), "C": div(t.get("C", 0), n),
                   "psi": g(s, "psi", "psi_full"), "psi_k2": g(s, "psi", "psi_k2"), "official_d": g(c, "LER_minus_BACKBONE/official/f1", "delta"),
                   "official_ci": g(c, "LER_minus_BACKBONE/official/f1", "ci95")})
        run = V / f"AV4/P{P}"
        corpus = {ds: sum(1 for l in (run / f"corpus_{ds}.jsonl").open() if l.strip()) if (run / f"corpus_{ds}.jsonl").exists() else None for ds in DATASETS}
        tax_rows.append({"P": P, "triggers": n, "A": t.get("A", 0), "B": t.get("B", 0), "C": t.get("C", 0), "psi": g(s, "psi", "psi_full"),
                         "psi_k2": g(s, "psi", "psi_k2"), "corpus": " / ".join(n0(corpus[ds]) for ds in DATASETS)})
        B = doc.lines(run / "backbone.jsonl") or []; R = {(r["dataset"], r["example_id"]): r for r in (doc.lines(run / "repair.jsonl") or [])}
        final = {}                                     # the policy's answer: LER's where the backbone abstained, else the backbone's
        for b in B:
            k = (b["dataset"], b["example_id"]); final[k] = g(R[k], "arms", "LER_MATCHED", "answer") if k in R else b["answer"]
        for ds in DATASETS:
            bb_ab = sum(1 for b in B if b["dataset"] == ds and nf(b["answer"]))
            pol_ab = sum(1 for k, x in final.items() if k[0] == ds and nf(x))
            bf, lf = g(e, "BACKBONE/project", "per_dataset_f1", ds), g(e, "LER/project", "per_dataset_f1", ds)
            ds_rows.append({"P": P, "dataset": DS_NAME[ds], "bb": bf, "ler": lf, "d": sub(lf, bf), "abst": f"{bb_ab} → {pol_ab}",
                            "pool_all_gold": g(s, "retrieval", "pool_contains_all_gold", ds)})
        ds_rows.append({"P": P, "dataset": "Macro", "bb": g(e, "BACKBONE/project", "macro_f1"), "ler": g(e, "LER/project", "macro_f1"),
                        "d": g(c, "LER_minus_BACKBONE/project/f1", "delta"),
                        "abst": f"{g(e, 'BACKBONE/project', 'abstentions')} → {g(e, 'LER/project', 'abstentions')}"})
        tc = s.get("trigger_conditional", {})
        extra.append({"P": P, "admitted": tc.get("admitted"), "exact": tc.get("exact"), "partial": tc.get("partial"), "zero": tc.get("zero_f1"),
                      "err": tc.get("error_rate_of_admitted"), "trig_f1": tc.get("trigger_macro_f1"), "p2": tc.get("P2_retrospective_admitted"),
                      "requests": g(s, "request_health", "requests"), "errors": g(s, "request_health", "errors"),
                      "overflow": g(s, "request_health", "overflow_risk"), "max_prompt": g(s, "request_health", "max_prompt_tokens")})
    doc.table("Closed vs open pools", [("Setting", "setting", txt), ("Base F1", "base", f4), ("LER F1", "ler", f4), ("Δ", "d", sg), ("95% CI", "ci", ci),
                                       ("A", "A", pc), ("B", "B", pc), ("C", "C", pc), ("ψ", "psi", pc), ("ψ_k2", "psi_k2", pc),
                                       ("Δ official", "official_d", sg), ("official CI", "official_ci", ci)], od)
    doc.table("Open-domain classes", [("P", "P", txt), ("Triggers", "triggers", n0), ("A", "A", n0), ("B", "B", n0), ("C", "C", n0),
                                      ("ψ", "psi", pc), ("ψ_k2", "psi_k2", pc), ("Corpus passages (H / 2W / Mu)", "corpus", txt)], tax_rows)
    doc.table("Open-domain per dataset", [("P", "P", txt), ("Dataset", "dataset", txt), ("Backbone F1", "bb", f4), ("LER F1", "ler", f4),
                                          ("Δ", "d", sg), ("Abstentions", "abst", txt), ("Pool has all gold", "pool_all_gold", pc)], ds_rows)
    doc.table("Open-domain repair outcomes", [("P", "P", txt), ("Admitted", "admitted", n0), ("Exact", "exact", n0), ("Partial", "partial", n0),
                                              ("Zero", "zero", n0), ("Zero share", "err", pc), ("Trig. F1", "trig_f1", f4), ("P2 kept", "p2", n0),
                                              ("Requests", "requests", n0), ("Errors", "errors", n0), ("Overflow risk", "overflow", n0),
                                              ("Max prompt tok.", "max_prompt", n0)], extra)

    # ---- budget sweep ----------------------------------------------------------------------------------------
    doc.section("ksweep", "Budget sweep on cohort 2 (ksweep_c102)", ["tab:ksweep"],
                "k = 2, 3 and 4 interleaved in one execution on cohort 2's abstentions. Δ is arm minus k=2 on trigger F1.")
    s = doc.load(F / "ksweep_c102/scores_arms.json", "ksweep_c102"); rows = []
    for arm in ("LER_k2", "LER_k3", "LER_k4"):
        v = g(s, "arms", arm)
        if v is None: continue
        rows.append({"k": arm[-1], "triggers": v["triggers"], "answered": v["admitted"], "exact": v.get("exact", 0), "partial": v.get("partial", 0),
                     "zero": v.get("zero", 0), "tf1": v["trigger_macro_f1"], "zr": v["zero_f1_share_of_admitted"],
                     "tok": g(v, "cost_per_trigger", "total_tokens"), "d": g(v, "trigger_f1_vs_reference", "delta"),
                     "ci": g(v, "trigger_f1_vs_reference", "ci95"), "e2e": g(v, "end_to_end", "project", "macro_f1"),
                     "e2e_d": g(v, "e2e_f1_vs_backbone", "delta"), "e2e_ci": g(v, "e2e_f1_vs_backbone", "ci95"),
                     "e2e_r": g(v, "e2e_f1_vs_reference", "delta"), "e2e_rci": g(v, "e2e_f1_vs_reference", "ci95")})
    doc.table("Budget sweep", [("k", "k", txt), ("Triggers", "triggers", n0), ("Answ.", "answered", n0), ("Exact", "exact", n0),
                               ("Partial", "partial", n0), ("Zero", "zero", n0), ("Trig. F1", "tf1", f4), ("Zero rate", "zr", n3),
                               ("Tokens/trigger", "tok", n0), ("Trig. Δ vs k=2", "d", sg), ("95% CI", "ci", ci), ("E2E F1", "e2e", f4),
                               ("E2E Δ vs k=2", "e2e_r", sg), ("95% CI", "e2e_rci", ci), ("E2E − backbone", "e2e_d", sg), ("95% CI", "e2e_ci", ci)], rows)
    if s: doc.p(f"Backbone end-to-end macro F1 on cohort 2: {f4(g(s, 'backbone_end_to_end', 'project', 'macro_f1'))}.")

    # ---- matched comparison with published adaptive systems ----------------------------------------------------
    doc.section("e4", "Matched comparison with IRCoT and Adaptive-RAG (e4_*)", ["tab:baselines", "tab:e4ds", "tab:e4cost"],
                "300 questions, the same closed pools. The baselines retrieve with the same cross-encoder over the same pool, use their "
                "historical prompts, and use the same final reader. Ours = cross-encoder top-4 backbone + LER k=2 on its abstentions.")
    e4 = doc.load(F / "e4/ircot/scores_e4.json", "e4_arag"); bb = doc.load(F / "e4/ours_backbone/scores_uniform.json", "e4_ours_bb")
    rep = doc.load(F / "e4/ours_ler/scores_arms.json", "e4_ours_ler")
    named = {"ircot": "IRCoT (pool adaptation)", "adaptive_rag": "Adaptive-RAG-style (zero-shot)",
             "search_o1": "Search-o1 (EMNLP 2025; pool adaptation)", "thor": "THOR (ACL 2026; pool adaptation)"}
    extra = [m for m in (e4 or {}) if m not in ("kind", "runs", "ours", "ircot", "adaptive_rag")]   # later baselines
    systems = [(named["ircot"], g(e4, "ircot")), (named["adaptive_rag"], g(e4, "adaptive_rag"))] \
        + [(named.get(m, m), g(e4, m)) for m in extra] \
        + [("Backbone (ours)", {"end_to_end": bb["end_to_end"], "per_question": bb["cost_per_question"]} if bb else None),
           ("Backbone + LER", g(e4, "ours"))]
    rows, ds_rows, cost_rows = [], [], []
    for name, v in systems:
        if v is None: continue
        e, pq = v["end_to_end"], v["per_question"]
        rows.append({"sys": name, "f1": g(e, "project", "macro_f1"), "em": g(e, "project", "macro_em"), "ab": div(e.get("abstentions"), e.get("n")),
                     "tok": pq.get("total_tokens"), "gen": pq.get("generation_calls"), "ret": pq.get("retrieval_calls"), "ce": pq.get("ce_pairs"),
                     "lat": pq.get("summed_request_latency_s"), "off": g(e, "official", "macro_f1"),
                     "d": g(v, "ours_minus_this_f1", "delta"), "ci": g(v, "ours_minus_this_f1", "ci95")})
        ds_rows.append({"sys": name, **{ds: (g(e, "project", "per_dataset_f1", ds), div(g(e, "per_dataset_abstentions", ds), g(e, "per_dataset_n", ds)))
                                        for ds in DATASETS}})
        cost_rows.append({"sys": name, "pt": pq.get("prompt_tokens"), "ct": pq.get("completion_tokens"), "tok": pq.get("total_tokens"),
                          "gen": pq.get("generation_calls"), "ret": pq.get("retrieval_calls"), "ce": pq.get("ce_pairs"), "lat": pq.get("summed_request_latency_s")})
    r2 = g(rep, "arms", "LER_k2")
    if rep is not None and r2 is None: doc.p("**NOTICE:** `e4/ours_ler/scores_arms.json` has no LER_k2 rows; the repair-step-alone costs are unavailable.")
    if r2:
        cp = r2["cost_per_trigger"]
        cost_rows.append({"sys": f"repair step alone, per trigger ({r2['triggers']} triggers)", "pt": cp.get("prompt_tokens"), "ct": cp.get("completion_tokens"),
                          "tok": cp.get("total_tokens"), "gen": cp.get("generation_calls"), "ret": cp.get("retrieval_calls"), "ce": cp.get("ce_pairs"),
                          "lat": cp.get("summed_request_latency_s")})
    doc.table("Matched comparison", [("System", "sys", txt), ("F1", "f1", f4), ("EM", "em", f4), ("Abst. rate", "ab", n2), ("Tok./q", "tok", n0),
                                     ("Gen./q", "gen", n2), ("Retr./q", "ret", n2), ("CE/q", "ce", n1), ("Lat./q", "lat", sec_),
                                     ("F1 official", "off", f4), ("Ours − this", "d", sg), ("95% CI", "ci", ci)], rows)
    doc.table("Matched comparison per dataset: F1 (abstention rate)", [("System", "sys", txt)] + [(DS_NAME[ds], ds, f1rate) for ds in DATASETS], ds_rows)
    doc.table("Matched comparison costs per question", [("System", "sys", txt), ("Prompt tok.", "pt", n0), ("Compl. tok.", "ct", n0), ("Total tok.", "tok", n0),
                                                        ("Gen.", "gen", n2), ("Retr.", "ret", n2), ("CE pairs", "ce", n1), ("Latency", "lat", sec_)], cost_rows)
    if r2: doc.p(f"Ours minus backbone alone on these 300 questions: {sg(g(r2, 'e2e_f1_vs_backbone', 'delta'))} {ci(g(r2, 'e2e_f1_vs_backbone', 'ci95'))}.")
    if e4: doc.p(f"Adaptive-RAG routes: {json.dumps(g(e4, 'adaptive_rag', 'routes'))}. Request health: IRCoT {json.dumps(g(e4, 'ircot', 'request_health'))}; "
                 f"Adaptive-RAG {json.dumps(g(e4, 'adaptive_rag', 'request_health'))}.")

    # ---- judge ---------------------------------------------------------------------------------------------------
    doc.section("judge", "Independent-model audit of admitted LER answers, cohort 1 (judge_c101)", ["tab:judgematrix", "tab:judgefn"],
                "Qwen3-30B-A3B judge, shown the verbatim evidence block of the reader's own request, never gold.")
    j = doc.load(F / "judge/c101/scores_judge.json", "judge_c101")
    if j:
        m = j["matrix_benchmark_by_judge"]; verdicts = sorted({k.split("|", 1)[1] for k in m}, key=lambda x: (x != "yes", x != "no", x))
        rows = [{"bench": b, **{vd: m.get(f"{b}|{vd}", 0) for vd in verdicts}, "total": sum(m.get(f"{b}|{vd}", 0) for vd in verdicts)}
                for b in ("exact", "partial", "zero")]
        rows.append({"bench": "total", **{vd: sum(m.get(f"{b}|{vd}", 0) for b in ("exact", "partial", "zero")) for vd in verdicts}, "total": j["items"]})
        doc.table("Benchmark category × judge 'correct' verdict", [("Benchmark", "bench", txt)] + [(f"judge: {vd}", vd, n0) for vd in verdicts]
                  + [("Total", "total", n0)], rows)
        doc.p(f"Judge correct rate {pc(j['judge_correct_rate'])}; supported rate {pc(j['judge_supported_rate'])}; "
              f"supported verdicts {json.dumps(j['judge_supported'])}.")
        doc.table("Zero-overlap answers judged correct", [("Dataset", "dataset", txt), ("Question", "question", txt), ("Answer", "answer", txt),
                                                          ("Gold", "gold", txt), ("Judge rationale", "judge_why", txt)],
                  [{**x, "gold": " / ".join(x["gold_answers"])} for x in j.get("items_zero_overlap_judged_correct", [])])
        doc.table("Exact answers judged incorrect", [("Dataset", "dataset", txt), ("Question", "question", txt), ("Answer", "answer", txt),
                                                     ("Judge rationale", "judge_why", txt)], j.get("items_exact_judged_incorrect", []))

    # ---- ablations -----------------------------------------------------------------------------------------------
    doc.section("ablations", "Ablations on cohort 1 (ablations_c101)", ["tab:ablation", "tab:ablfull", "tab:abldeltas", "tab:historical-factorial"],
                "17 arms interleaved in one execution on cohort 1's abstentions; per-trigger costs. Rows sorted by trigger F1.")
    ab = doc.load(F / "ablations_c101/scores_arms.json", "ablations_c101"); rows, drows = [], []
    for arm, v in sorted((g(ab, "arms") or {}).items(), key=lambda kv: -kv[1]["trigger_macro_f1"]):
        cp = v["cost_per_trigger"]
        rows.append({"arm": f"{arm}: {ARMS.get(arm, '')}", "answered": v["admitted"], "exact": v.get("exact", 0), "partial": v.get("partial", 0),
                     "zero": v.get("zero", 0), "tf1": v["trigger_macro_f1"], "tem": v["trigger_macro_em"], "ce": cp.get("ce_pairs"),
                     "gen": cp.get("generation_calls"), "lat": cp.get("summed_request_latency_s"), "zr": v["zero_f1_share_of_admitted"],
                     "p2": v.get("P2_admitted"), "e2e": g(v, "end_to_end", "project", "macro_f1"), "triggers": v["triggers"]})
        if arm != "LER_k2" and "reference_minus_arm_trigger_f1" in v:
            c = v["reference_minus_arm_trigger_f1"]
            drows.append({"arm": f"{arm}: {ARMS.get(arm, '')}", "d": c["delta"], "ci": c["ci95"], "sig": sig(c["ci95"])})
    doc.table("All arms", [("Arm", "arm", txt), ("Triggers", "triggers", n0), ("Answ.", "answered", n0), ("Exact", "exact", n0), ("Partial", "partial", n0),
                           ("Zero", "zero", n0), ("Trig. F1", "tf1", f4), ("Trig. EM", "tem", f4), ("CE pairs", "ce", n1), ("Gen.", "gen", n2),
                           ("Lat.", "lat", sec_), ("Zero rate", "zr", n3), ("P2 kept", "p2", n0), ("E2E F1", "e2e", f4)], rows)
    doc.table("LER k=2 minus each arm (trigger F1)", [("Arm", "arm", txt), ("Δ", "d", sg), ("95% CI", "ci", ci), ("Interval", "sig", txt)],
              sorted(drows, key=lambda r: -r["d"]))
    fa = doc.load(V / "AV6/post_queue/four_arm_contrasts_v2.json", "ablations_c101")
    if fa:
        doc.table("Ranking-signal contrasts (trigger F1)", [("Contrast", "name", txt), ("Δ", "d", sg), ("95% CI", "ci", ci), ("Interval", "sig", txt)],
                  [{"name": k, "d": v["delta"], "ci": v["ci95"], "sig": sig(v["ci95"])} for k, v in fa.items() if isinstance(v, dict) and "delta" in v])

    # ---- context and cost study ------------------------------------------------------------------------------------
    doc.section("context", "Context-ceiling and cost study on the 300-question set (ctx_*, ler_on_*)",
                ["tab:e1", "tab:window", "tab:constraints", "tab:position", "tab:ksweepclean", "tab:aggregate"],
                "\"Shipped\" = the inherited reader as shipped (document cap 8, sentence filter, 45 candidate spans, span-list prompt). "
                "\"Unconstrained\" = cap 25, no sentence filter, 200 spans, simple prompt. `--select all` keeps the benchmark pool order "
                "with no reranker, so the position test's reference row is pool order.")
    U = {c: doc.load(F / f"context/{c}/scores_uniform.json", f"ctx_{c}") for c in CTX}
    CP = {(b, arm): doc.load(F / f"context/ler_on_{b}/scores_compose_{arm}.json", f"ler_on_{b}") for b in ("top4_shipped", "top4_unconstrained") for arm in ("LER_k2", "LER_k4")}

    def urow(c):
        u = U.get(c)
        if u is None: return None
        e, pq, h = u["end_to_end"], u["cost_per_question"], u["request_health"]
        return {"run": c, "desc": CTX[c], "f1": g(e, "project", "macro_f1"), "em": g(e, "project", "macro_em"), "ab": div(e["abstentions"], e["n"]),
                "pt": pq.get("prompt_tokens"), "tok": pq.get("total_tokens"), "gen": pq.get("generation_calls"), "ce": pq.get("ce_pairs"),
                "lat": pq.get("summed_request_latency_s"), "maxp": h.get("max_prompt_tokens"), "ovf": h.get("overflow_risk"),
                "nonstop": sum(v for k, v in h.get("done_reasons", {}).items() if k != "stop"), "err": h.get("errors"), "off": g(e, "official", "macro_f1"),
                "exact": e.get("exact_answers"), "T": u["costs"].get("total_tokens"), "G": u["costs"].get("generation_calls"),
                "CE": u["costs"].get("ce_pairs"), "L": u["costs"].get("summed_request_latency_s"), "n": e["n"]}

    def crow(b, arm):
        v = CP.get((b, arm))
        if v is None: return None
        e, pq = v["end_to_end"], v["cost_per_question"]
        return {"run": f"ler_on_{b} + {arm}", "desc": f"LER k={arm[-1]} on the CE top-4 backbone, reader {b.split('_', 1)[1]}",
                "f1": g(e, "project", "macro_f1"), "em": g(e, "project", "macro_em"), "ab": div(e["abstentions"], e["n"]), "pt": pq.get("prompt_tokens"),
                "tok": pq.get("total_tokens"), "gen": pq.get("generation_calls"), "ce": pq.get("ce_pairs"), "lat": pq.get("summed_request_latency_s"),
                "off": g(e, "official", "macro_f1"), "d": g(v, "e2e_f1_vs_backbone", "delta"), "ci": g(v, "e2e_f1_vs_backbone", "ci95"),
                "exact": e.get("exact_answers"), "T": v["costs"].get("total_tokens"), "G": v["costs"].get("generation_calls"),
                "CE": v["costs"].get("ce_pairs"), "L": v["costs"].get("summed_request_latency_s"), "n": e["n"],
                "marg": v.get("marginal_tokens_per_extra_exact"), "same": g(v, "reference", "same_question_keys")}

    def pick(names): return [r for r in (urow(c) for c in names) if r]
    full_cols = [("Run", "run", txt), ("Reader input", "desc", txt), ("F1", "f1", f4), ("EM", "em", f4), ("Abst.", "ab", n3), ("Prompt tok./q", "pt", n0),
                 ("Tok./q", "tok", n0), ("Gen./q", "gen", n2), ("CE/q", "ce", n1), ("Lat./q", "lat", sec_), ("Max prompt tok.", "maxp", n0),
                 ("Overflow risk", "ovf", n0), ("Non-stop finishes", "nonstop", n0), ("Errors", "err", n0), ("F1 official", "off", f4)]
    doc.table("All uniform runs", full_cols, pick(CTX))
    ler_rows = [r for r in (crow(b, arm) for b in ("top4_shipped", "top4_unconstrained") for arm in ("LER_k2", "LER_k4")) if r]
    doc.table("LER on the K=4 backbones", [("Policy", "run", txt), ("F1", "f1", f4), ("EM", "em", f4), ("Abst.", "ab", n3), ("Tok./q", "tok", n0),
                                           ("Gen./q", "gen", n2), ("CE/q", "ce", n1), ("Lat./q", "lat", sec_), ("Δ vs its backbone", "d", sg),
                                           ("95% CI", "ci", ci), ("F1 official", "off", f4)], ler_rows)
    short = [("Configuration", "desc", txt), ("F1", "f1", f4), ("EM", "em", f4), ("Abst.", "ab", n3), ("Prompt tok./q", "pt", n0)]
    doc.table("Uniform budget, reader as shipped (tab:e1 view)", [("Configuration", "desc", txt), ("F1", "f1", f4), ("EM", "em", f4), ("Abst.", "ab", n3),
              ("Tok./q", "tok", n0), ("Gen./q", "gen", n2), ("CE/q", "ce", n1), ("Lat./q", "lat", sec_)],
              pick(["all_shipped", "top2_shipped", "top4_shipped", "top6_shipped", "top8_shipped", "top10_shipped"])
              + [r for r in (crow("top4_shipped", arm) for arm in ("LER_k2", "LER_k4")) if r])
    doc.table("Served window at K=4, as shipped (tab:window view)", short + [("Overflow risk", "ovf", n0), ("Max prompt tok.", "maxp", n0)],
              pick(["top4_ctx4096", "top4_shipped", "top4_ctx131072"]))
    doc.table("Whole pool, constraints lifted one at a time (tab:constraints view)", short,
              pick(["all_shipped", "all_cap25", "all_cap25_nofilter", "all_cap25_spans200", "all_cap25_simpleprompt", "all_unconstrained"]))
    doc.table("Position test, whole pool, cap 25 (tab:position view)", short[:4],
              pick(["all_cap25", "all_cap25_gold_first", "all_cap25_gold_last", "all_cap25_random"]))
    doc.table("Reranked K with the reader unconstrained (tab:ksweepclean view)", short,
              pick(["top4_unconstrained", "top8_unconstrained", "top16_unconstrained", "all_unconstrained", "top4_shipped", "top8_shipped", "top10_cap25"]))
    ref = urow("top4_unconstrained"); keys = {}

    def qkeys(path):
        if path not in keys:
            rows_ = doc.lines(path / "backbone.jsonl"); keys[path] = {(b["dataset"], b["example_id"]) for b in rows_} if rows_ else None
        return keys[path]
    agg = []
    for r in pick([c for c in CTX if c not in DIAGNOSTIC]) + ler_rows:
        x = dict(r); x["tpe"] = div(r["T"], r["exact"])
        if "marg" in r: x["mtpe"] = r["marg"] if r.get("same") else None
        elif ref and r["exact"] is not None and ref["exact"] is not None and r["exact"] > ref["exact"] \
                and qkeys(F / f"context/{r['run']}") == qkeys(F / "context/top4_unconstrained"):
            x["mtpe"] = (r["T"] - ref["T"]) / (r["exact"] - ref["exact"])
        else: x["mtpe"] = None
        agg.append(x)
    doc.table("Policy totals on the same 300 questions (tab:aggregate view)",
              [("Policy", "desc", txt), ("F1", "f1", f4), ("EM", "em", f4), ("Exact", "exact", n0), ("Tokens", "T", n0), ("Gen.", "G", n0), ("CE", "CE", n0),
               ("Lat.", "L", sec_), ("Tok./exact", "tpe", n0), ("Tok./extra exact vs top4_unconstrained", "mtpe", n0)], sorted(agg, key=lambda r: -r["f1"]),
              "Tok./extra exact = (T − T_ref) / (X − X_ref) against CE top-4 unconstrained"
              + (f" ({n0(ref['exact'])} exact, {n0(ref['T'])} tokens)" if ref else "") + "; n/a when X ≤ X_ref or the question keys differ.")

    # ---- second reader family ------------------------------------------------------------------------------------
    doc.section("qwen", "Second reader family on cohort 3 (qwen_c103_*)", ["tab:qwends"],
                "Qwen3-30B-A3B as both readers, cohort 3 end to end (backbone K=4, then LER k=2 on its abstentions).")
    q = doc.load(F / "qwen_c103/ler/scores_compose_LER_k2.json", "qwen_c103_ler"); qa = doc.load(F / "qwen_c103/ler/scores_arms.json", "qwen_c103_ler")
    gem = doc.load(V / "AV2_AV3/cohort103/scores/scores.json")
    if q:
        be, pe = q["backbone_end_to_end"], q["end_to_end"]; rows = []
        for ds in DATASETS:
            b_, p_ = g(be, "project", "per_dataset_f1", ds), g(pe, "project", "per_dataset_f1", ds)
            rows.append({"ds": DS_NAME[ds], "bb": b_, "ler": p_, "d": sub(p_, b_),
                         "abst": f"{g(be, 'per_dataset_abstentions', ds)} → {g(pe, 'per_dataset_abstentions', ds)}",
                         "gem_bb": g(gem, "end_to_end", "BACKBONE/project", "per_dataset_f1", ds), "gem_ler": g(gem, "end_to_end", "LER/project", "per_dataset_f1", ds)})
        rows.append({"ds": "Macro", "bb": g(be, "project", "macro_f1"), "ler": g(pe, "project", "macro_f1"), "d": g(q, "e2e_f1_vs_backbone", "delta"),
                     "ci": g(q, "e2e_f1_vs_backbone", "ci95"), "abst": f"{be.get('abstentions')} → {pe.get('abstentions')}",
                     "gem_bb": g(gem, "end_to_end", "BACKBONE/project", "macro_f1"), "gem_ler": g(gem, "end_to_end", "LER/project", "macro_f1")})
        doc.table("Qwen3-30B-A3B, cohort 3", [("Dataset", "ds", txt), ("Backbone F1", "bb", f4), ("LER F1", "ler", f4), ("Δ", "d", sg), ("95% CI", "ci", ci),
                                             ("Abstentions", "abst", txt), ("Gemma backbone (AV2)", "gem_bb", f4), ("Gemma LER (AV2)", "gem_ler", f4)], rows)
        v = g(qa, "arms", "LER_k2")
        if v: doc.p(f"Qwen trigger level: {v['triggers']} triggers, {v['admitted']} admitted ({v.get('exact', 0)} exact, {v.get('partial', 0)} partial, "
                    f"{v.get('zero', 0)} zero; zero share {n3(v['zero_f1_share_of_admitted'])}); trigger F1 {f4(v['trigger_macro_f1'])}; "
                    f"{n0(g(v, 'cost_per_trigger', 'total_tokens'))} tokens per trigger. Official-scorer macro F1: backbone "
                    f"{f4(g(be, 'official', 'macro_f1'))}, policy {f4(g(pe, 'official', 'macro_f1'))}.")

    # ---- resource profile -----------------------------------------------------------------------------------------
    doc.section("resources", "Resource profile (prof_*)", ["tab:resources"],
                "profile_resources.py samples every 2 s; 20 questions per dataset per uniform policy, and the LER repair on the top-4 "
                "profiling run's abstentions. No dense model is loaded anywhere in the closed-pool pipeline.")
    rows = []
    for p, desc in PROF.items():
        r = doc.load(F / f"profiling/{p}/{p}_resources.json", f"prof_{p}")
        if r is None: continue
        rr = F / f"profiling/runs/{p}"; cnt = doc.lines(rr / ("repair.jsonl" if p == "ler_repair" else "backbone.jsonl"))
        rows.append({"p": p, "desc": desc, "units": len(cnt) if cnt is not None else None, "peak": g(r, "peak", "device_gpu_mb"),
                     "above": r.get("peak_gpu_above_baseline_mb"), "base": r.get("baseline_device_gpu_mb"),
                     "runner": div(g(r, "peak", "runner_rss_mb"), 1024), "ollama": div(g(r, "peak", "ollama_rss_mb"), 1024),
                     "el": r.get("elapsed_s"), "rc": r.get("returncode"), "samples": r.get("samples")})
    doc.table("Resources", [("Policy", "p", txt), ("Scorer components", "desc", txt), ("Questions / triggers", "units", n0), ("Peak device GPU MiB", "peak", n0),
                            ("Above baseline MiB", "above", n0), ("Baseline MiB", "base", n0), ("Runner RSS GB", "runner", n2), ("Ollama RSS GB", "ollama", n2),
                            ("Elapsed", "el", sec_), ("Exit code", "rc", txt), ("Samples", "samples", n0)], rows)

    # ---- micro-benchmark --------------------------------------------------------------------------------------------
    doc.section("microbench", "Prompt-length and context-window micro-benchmark (microbench)", ["tab:microlen", "tab:microctx"],
                "exp_e11_cost_profile.py on the idle GPU with only the pinned Gemma loaded; uniquely generated prompts.")
    mb = doc.load(F / "microbench/e11a_micro_benchmark.json", "microbench"); tags = doc.load(F / "microbench/ollama_tags.json", "microbench")
    if mb:
        doc.table("Prompt length", [("Prompt tok.", "prompt_tokens", n0), ("Prefill", "prefill_s", n3), ("Decode", "decode_s", n3), ("Wall", "wall_s", n3),
                                    ("Device MiB", "device_mb", n0), ("ms per 1k prompt tok.", "ms_per_1k_prompt_tokens", n1)], mb.get("length_sweep", []))
        doc.table("Configured context window", [("num_ctx", "num_ctx", n0), ("Prompt tok.", "prompt_tokens", n0), ("Prefill", "prefill_s", n3),
                                                ("Device MiB", "device_mb", n0), ("Δ MiB vs smallest", "delta_mb", n0)], mb.get("ctx_sweep", []))
        doc.p(f"Model {mb.get('model')}; baseline device memory {n0(mb.get('baseline_device_mb'))} MiB.")
    if tags: doc.p("Served models at benchmark time: " + "; ".join(f"{m.get('name')} digest {m.get('digest')}" for m in tags.get("models", [])) + ".")

    # ---- serving variation (exploratory) -----------------------------------------------------------------------------
    doc.section("rerun_variability", "Serving variation of one configuration (EXPLORATORY, no gold)", [],
                "The same LER k=2 configuration executed twice on the same cohort (the AV2 run and the FULL_V2 run's "
                "within-execution reference), and the AV2 duplicate-prompt probes re-sent within one execution. "
                "Counts only; the macro F1 values are copied from the two runs' score files.")
    rv = doc.load(V / "AV6/post_queue/rerun_variability.json")
    if rv:
        doc.table("Across executions", [("Cohort", "c", txt), ("Triggers", "triggers", n0), ("Identical added passages", "identical_added_passages", n0),
                                        ("Identical first prompt", "identical_first_prompt_sha256", n0),
                                        ("Identical raw output", "identical_first_raw_output_given_identical_prompt", n0),
                                        ("Final answer differs", "final_answer_differs", n0), ("Answered → abstained", "answered_then_abstained", n0),
                                        ("Abstained → answered", "abstained_then_answered", n0), ("Both answered, differently", "both_answered_differently", n0),
                                        ("E2E F1 first", "e2e_macro_f1_first", f4), ("E2E F1 second", "e2e_macro_f1_second", f4)],
                  [{"c": c, **v} for c, v in rv["across_executions"].items() if isinstance(v, dict)])
        doc.table("Within one execution (duplicate-prompt probes)", [("Cohort", "c", txt), ("Probe requests", "probe_requests", n0),
                                                                    ("Identical raw output", "identical_raw_output", n0),
                                                                    ("Probe questions", "pq", n0), ("Same final answer", "sa", n0)],
                  [{"c": c, **v, "pq": g(v, "probe_questions_same_final_answer", "n"), "sa": g(v, "probe_questions_same_final_answer", "same_answer")}
                   for c, v in rv["within_execution_probes"].items()])

    # ---- sources -------------------------------------------------------------------------------------------------------
    doc.md += ["", "## Sources (sha256)", ""]
    for key, s in doc.data.items():
        for path, h in s["sources"].items(): doc.md.append(f"- `{path}` {h}")
    gen = {"tkde_validation/full_v2_summary.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "tkde_validation/score_full_v2.py": hashlib.sha256((HERE / "score_full_v2.py").read_bytes()).hexdigest()}
    doc.md += [f"- generator `{k}` {v}" for k, v in gen.items()] + [""]
    (F / "RESULTS_SUMMARY.md").write_text("\n".join(doc.md), encoding="utf-8")
    (F / "results_summary.json").write_text(json.dumps({"generated": now, "complete": complete, "stages": st, "code": gen, "sections": doc.data},
                                                       indent=1, default=str), encoding="utf-8")
    missing = sorted({m for s in doc.data.values() for m in s["missing"]})
    print(f"written {F / 'RESULTS_SUMMARY.md'} ({len(doc.md)} lines); missing sources: {len(missing)}")
    for m in missing: print("  missing:", m)


if __name__ == "__main__":
    main()
