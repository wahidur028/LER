#!/usr/bin/env python3
"""Consolidated adapted-baseline comparison on the 300-question cohort (saved records only, CPU only).

Every method is scored on all 300 questions with the same references (variant B: 2WikiMultihopQA aliases added) and
the project EM/F1 scorer (score_v2.GoldV2.score). Per-question scores are averaged over a method's executions.
Contrasts are LER minus method, from the joint stratified paired bootstrap of addexp_v1_oct28/code/score_addexp.boot
(20,000 replicates, seed 20261002, strata = datasets; Bonferroni over the retrospective family).

Resources per question over all 300, including initial reading and repair:
  tokens = Ollama prompt_eval_count + eval_count over every LLM request (hidden reasoning output is counted where the
           server produced it); calls = LLM generation calls;
  time   = summed client request latency of every LLM call + ranking compute (cross-encoder scoring; for ICR-Q the
           attention forward passes inside selection_s). Model loading, process start-up and idle time are excluded.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/consolidate.py
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
R = ROOT / "reports/ler_tkde_validation_v1"
A = R / "addexp_v1_oct28"
E4 = ROOT / "reports/experiments/e4_cohort"
ALIAS = R / "alias_sensitivity_v1/mapping/alias_refs.json"
DS = ("hotpotqa", "2wiki", "musique")
EX = (1, 2, 3)
sys.path.insert(0, str(ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation")); sys.path.insert(0, str(ROOT))
from score_v2 import GoldV2, nf  # noqa: E402

_spec = importlib.util.spec_from_file_location("score_addexp", A / "code/score_addexp.py")
_sa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_sa)
boot = _sa.boot


def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


checks = []


def add(name, got, want, tol=None):
    ok = (abs(got - want) <= tol) if tol is not None else (got == want)
    if isinstance(got, set) or isinstance(want, set):
        got, want = f"set of {len(got)}", f"set of {len(want)}"
    checks.append({"check": name, "pass": bool(ok), "got": got, "want": want})


# ------------------------------------------------------------------ references (variant B)
gold = GoldV2([(ds, E4 / f"{ds}_e4.jsonl") for ds in DS])
extra = {str(k): [str(x) for x in v] for k, v in json.load(open(ALIAS, encoding="utf-8")).items()}
for (ds, qid), refs in gold.refs.items():
    if ds == "2wiki" and qid in extra:
        refs.extend(a for a in extra[qid] if a not in refs)


def score(k, ans):
    em, f1 = gold.score(k, ans)
    return float(em), float(f1)


# ------------------------------------------------------------------ per-method, per-execution records
# rec[method][exec] = {key: {"answer", "tokens", "prompt_tokens", "completion_tokens", "calls", "time", ...}}
rec: dict = {}
inputs: dict = {}


S3 = A / "runs/study3"
for e in EX:
    bb = {(b["dataset"], b["example_id"]): b for b in jl(S3 / f"exec{e}/ler_backbone/backbone.jsonl")}
    rp = {(r["dataset"], r["example_id"]): r for r in jl(S3 / f"exec{e}/ler_repair/repair.jsonl")}
    add(f"LER exec{e}: repair rows == backbone triggers", set(rp), {k for k, b in bb.items() if b["trigger"]})
    ids = set()
    ler, base = {}, {}
    for k, b in bb.items():
        c = b["cost"]
        ids |= set(c["request_ids"])
        base[k] = {"answer": b["answer"], "prompt_tokens": c["prompt_tokens"], "completion_tokens": c["completion_tokens"],
                   "calls": c["generation_calls"], "time": c["summed_request_latency_s"] + c["ce_s"], "trigger": b["trigger"]}
        d = dict(base[k])
        if b["trigger"]:
            arm = rp[k]["arms"]["LER_k2"]; ac = arm["cost"]
            ids |= set(ac["request_ids"])
            d.update(answer=arm["answer"], prompt_tokens=d["prompt_tokens"] + ac["prompt_tokens"],
                     completion_tokens=d["completion_tokens"] + ac["completion_tokens"], calls=d["calls"] + ac["generation_calls"],
                     time=d["time"] + ac["summed_request_latency_s"] + arm["selection_s"])
        ler[k] = d
    rec.setdefault("LER", {})[e] = ler
    rec.setdefault("_backbone", {})[e] = base
    for f in ("ler_backbone/backbone.jsonl", "ler_backbone/requests.jsonl", "ler_repair/repair.jsonl", "ler_repair/requests.jsonl", "iterretgen/iterretgen.jsonl", "iterretgen/requests.jsonl"):
        inputs[str((S3 / f"exec{e}/{f}").relative_to(ROOT))] = sha(S3 / f"exec{e}/{f}")
    # request ledger reconciliation (backbone + repair files together)
    led = {r["request_id"] for r in jl(S3 / f"exec{e}/ler_backbone/requests.jsonl")} | {r["request_id"] for r in jl(S3 / f"exec{e}/ler_repair/requests.jsonl")}
    add(f"LER exec{e}: row request_ids == request ledger", ids == led, True)
    # Iter-RetGen
    for t in (1, 2, 3):
        m = f"Iter-RetGen T={t}"
        d = {}
        for r in jl(S3 / f"exec{e}/iterretgen/iterretgen.jsonl"):
            cu = r["endpoints"][f"T{t}"]["cumulative"]
            d[(r["dataset"], r["example_id"])] = {"answer": r["endpoints"][f"T{t}"]["answer"], "prompt_tokens": cu["prompt_tokens"],
                                                  "completion_tokens": cu["output_tokens"], "calls": t, "time": cu["reader_s"] + cu["ce_s"]}
        rec.setdefault(m, {})[e] = d
    add(f"Iter-RetGen exec{e}: 900 requests (3 per question)", sum(1 for _ in open(S3 / f"exec{e}/iterretgen/requests.jsonl")), 900)

# ICR-Q (post-hoc run, PROTOCOL_ADDENDUM.md)
ICR_DIR = OUT / "runs/icr_q"
icr_ok = all((ICR_DIR / f"exec{e}/status.txt").exists() and "STATUS=COMPLETE" in (ICR_DIR / f"exec{e}/status.txt").read_text() for e in EX)
add("ICR-Q: all three executions COMPLETE", icr_ok, True)
icr_fwd_tokens = {}
if icr_ok:
    for e in EX:
        base = rec["_backbone"][e]
        rp = {(r["dataset"], r["example_id"]): r for r in jl(ICR_DIR / f"exec{e}/repair.jsonl")}
        add(f"ICR-Q exec{e}: rows == fresh LER triggers", set(rp), {k for k, b in base.items() if b["trigger"]})
        add(f"ICR-Q exec{e}: E0 preserved and 2 passages added",
            sum(1 for r in rp.values() if len(r["arms"]["S_ICR_Q"].get("added", [])) == min(2, r.get("n_candidates", 2))), len(rp))
        d = {}
        ids = set()
        for k, b in base.items():
            x = dict(b)
            if b["trigger"]:
                arm = rp[k]["arms"]["S_ICR_Q"]; ac = arm["cost"]; ids |= set(ac["request_ids"])
                x.update(answer=arm["answer"], prompt_tokens=x["prompt_tokens"] + ac["prompt_tokens"],
                         completion_tokens=x["completion_tokens"] + ac["completion_tokens"], calls=x["calls"] + ac["generation_calls"],
                         time=x["time"] + ac["summed_request_latency_s"] + arm["selection_s"])
                icr_fwd_tokens[(e, k)] = (arm.get("n_tokens") or 0) + (arm.get("n_tokens_calib") or 0)
            d[k] = x
        led = {r["request_id"] for r in jl(ICR_DIR / f"exec{e}/requests.jsonl")}
        add(f"ICR-Q exec{e}: row request_ids == request ledger", ids == led, True)
        add(f"ICR-Q exec{e}: no request error", sum(1 for r in jl(ICR_DIR / f"exec{e}/requests.jsonl") if r.get("error")), 0)
        rec.setdefault("ICR-Q", {})[e] = d
        for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json"):
            inputs[str((ICR_DIR / f"exec{e}/{f}").relative_to(ROOT))] = sha(ICR_DIR / f"exec{e}/{f}")

# archived baselines (one execution each)
BL = {"IRCoT": "ircot", "Adaptive-RAG-style": "adaptive_rag", "Search-o1": "search_o1", "THOR": "thor"}
for name, d_ in BL.items():
    p = R / f"FULL_V2/e4/{d_}"
    rows = jl(p / "baseline_rows.jsonl")
    rec[name] = {1: {(r["dataset"], r["example_id"]): {"answer": r["predicted_answer"], "prompt_tokens": r["cost"]["prompt_tokens"],
                                                         "completion_tokens": r["cost"]["completion_tokens"], "calls": r["cost"]["generation_calls"],
                                                         "time": r["cost"]["summed_request_latency_s"] + r["cost"]["ce_s"]} for r in rows}}
    ids = {i for r in rows for i in r["cost"]["request_ids"]}
    led = {r["request_id"] for r in jl(p / "requests.jsonl")}
    add(f"{name}: row request_ids == request ledger", ids == led, True)
    add(f"{name}: no request error", sum(1 for r in jl(p / "requests.jsonl") if r.get("error")), 0)
    for f in ("baseline_rows.jsonl", "requests.jsonl", "run_manifest.json"):
        inputs[str((p / f).relative_to(ROOT))] = sha(p / f)
for f in [E4 / f"{ds}_e4.jsonl" for ds in DS] + [ALIAS]:
    inputs[str(Path(f).relative_to(ROOT))] = sha(f)

# ------------------------------------------------------------------ keys, scores
KEYS = sorted(rec["LER"][1])
add("300 questions", len(KEYS), 300)
for m, ex in rec.items():
    if m.startswith("_"):
        continue
    for e, d in ex.items():
        add(f"{m} exec{e}: same 300 question keys as the fresh LER reference", sorted(d) == KEYS, True)
METHODS = ["LER", "IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3"] + (["ICR-Q"] if icr_ok else [])
per_q = {}       # method -> key -> dict of execution-mean values
for m in METHODS:
    per_q[m] = {}
    for k in KEYS:
        vals = [rec[m][e][k] for e in sorted(rec[m])]
        sc = [score(k, v["answer"]) for v in vals]
        per_q[m][k] = {"em": fmean(s[0] for s in sc), "f1": fmean(s[1] for s in sc),
                       "answered": fmean(0.0 if nf(v["answer"]) else 1.0 for v in vals),
                       "tokens": fmean(v["prompt_tokens"] + v["completion_tokens"] for v in vals),
                       "prompt_tokens": fmean(v["prompt_tokens"] for v in vals), "completion_tokens": fmean(v["completion_tokens"] for v in vals),
                       "calls": fmean(v["calls"] for v in vals), "time": fmean(v["time"] for v in vals),
                       "answers_identical_across_execs": len({v["answer"] for v in vals}) == 1}

# reproduction of previously recorded values (variant B)
EXPECT = {"LER": (0.6262, 0.5333), "Iter-RetGen T=1": (0.5822, 0.4767), "Iter-RetGen T=2": (0.6728, 0.5767), "Iter-RetGen T=3": (0.6426, 0.5433)}
recB = json.load(open(R / "alias_sensitivity_v1/outputs/aliases/E5/e4/ircot/scores_e4.json", encoding="utf-8"))
for name, d_ in BL.items():
    pr = recB[d_]["end_to_end"]["project"]; EXPECT[name] = (pr["macro_f1"], pr["macro_em"])
for m, (f1, em) in EXPECT.items():
    add(f"{m}: variant-B F1 reproduces the recorded value", round(fmean(per_q[m][k]["f1"] for k in KEYS), 4), round(f1, 4))
    add(f"{m}: variant-B EM reproduces the recorded value", round(fmean(per_q[m][k]["em"] for k in KEYS), 4), round(em, 4))
for m in ("LER",) + tuple(f"Iter-RetGen T={t}" for t in (1, 2, 3)):
    add(f"{m}: answers identical across the 3 executions", sum(per_q[m][k]["answers_identical_across_execs"] for k in KEYS), 300)

# archived LER (context only; not a table row)
arch_bb = {(b["dataset"], b["example_id"]): b for b in jl(R / "FULL_V2/e4/ours_backbone/backbone.jsonl")}
arch_rp = {(r["dataset"], r["example_id"]): r for r in jl(R / "FULL_V2/e4/ours_ler/repair.jsonl")}
arch = {k: (arch_rp[k]["arms"]["LER_k2"]["answer"] if b["trigger"] else b["answer"]) for k, b in arch_bb.items()}
arch_f1 = fmean(score(k, arch[k])[1] for k in KEYS)
add("archived LER (2026-10-04): variant-B F1 reproduces the recorded value", round(arch_f1, 4), round(recB["ours"]["end_to_end"]["project"]["macro_f1"], 4))

# ------------------------------------------------------------------ contrasts
COMP = [m for m in METHODS if m != "LER"]
mfam = len(COMP)
f1s = {m: {(k[0], k[1]): per_q[m][k]["f1"] for k in KEYS} for m in METHODS}
ems = {m: {(k[0], k[1]): per_q[m][k]["em"] for k in KEYS} for m in METHODS}
f1s["LER_archived"] = {k: score(k, arch[k])[1] for k in KEYS}
con = {f"LER - {m}": {"LER": 1.0, m: -1.0} for m in COMP}
bf1 = boot(f1s, con, mfam)
bem = boot(ems, con, mfam)
for d_ in (bf1, bem):
    for v in d_.values():
        v["weights"] = {kk: vv for kk, vv in v["weights"].items()}
drift = boot(f1s, {"LER fresh - LER archived": {"LER": 1.0, "LER_archived": -1.0}}, 1)

# ------------------------------------------------------------------ table
def mean(m, f):
    return fmean(per_q[m][k][f] for k in KEYS)


EXEC = {m: len(rec[m]) for m in METHODS}
rows = []
for m in METHODS:
    r = {"method": m, "executions": EXEC[m], "f1": mean(m, "f1"), "em": mean(m, "em"), "answered": mean(m, "answered"),
         "tokens_per_q": mean(m, "tokens"), "prompt_tokens_per_q": mean(m, "prompt_tokens"), "completion_tokens_per_q": mean(m, "completion_tokens"),
         "calls_per_q": mean(m, "calls"), "time_s_per_q": mean(m, "time")}
    if m != "LER":
        b, be = bf1[f"LER - {m}"], bem[f"LER - {m}"]
        r.update(ler_minus_f1=b["delta"], ci95=b["ci95"], ci_bonf=b["ci_bonferroni"], ler_minus_em=be["delta"], em_ci95=be["ci95"])
    rows.append(r)
if icr_ok:
    rows[-1]["icr_attention_tokens_per_q"] = sum(icr_fwd_tokens.values()) / (len(EX) * len(KEYS))
per_dataset = {m: {ds: fmean(per_q[m][k]["f1"] for k in KEYS if k[0] == ds) for ds in DS} for m in METHODS}

(OUT / "outputs").mkdir(parents=True, exist_ok=True)
with open(OUT / "outputs/per_question.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["dataset", "example_id", "method", "executions", "f1", "em", "answered", "tokens", "calls", "time_s", "answers_identical_across_execs"])
    for m in METHODS:
        for k in KEYS:
            v = per_q[m][k]
            w.writerow([k[0], k[1], m, EXEC[m], round(v["f1"], 6), round(v["em"], 6), round(v["answered"], 6), round(v["tokens"], 1), v["calls"], round(v["time"], 4), v["answers_identical_across_execs"]])
res = {"rows": rows, "per_dataset_f1": per_dataset, "contrasts_f1": bf1, "contrasts_em": bem, "family_size": mfam,
       "ler_session_drift_f1": drift, "archived_ler_f1": arch_f1, "archived_ler_answers_differ": sum(arch[k] != rec["LER"][1][k]["answer"] for k in KEYS),
       "icr_forward_tokens_note": "ICR attention forward tokens are Hugging Face tokenizer counts on the ICR model, not Ollama LLM tokens",
       "inputs": inputs, "script_sha256": sha(Path(__file__)), "score_addexp_sha256": sha(A / "code/score_addexp.py"), "checks": checks}
(OUT / "outputs/RESULTS.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))

md = ["| Method | Exec. | F1 | EM | Answered | LER − method, F1 [95% CI] | Bonferroni CI | Tokens/q | Calls/q | Time s/q |", "|---|---:|---:|---:|---:|---|---|---:|---:|---:|"]
for r in rows:
    d = "—" if r["method"] == "LER" else f"{r['ler_minus_f1']:+.4f} [{r['ci95'][0]:+.4f}, {r['ci95'][1]:+.4f}]"
    bc = "—" if r["method"] == "LER" else f"[{r['ci_bonf'][0]:+.4f}, {r['ci_bonf'][1]:+.4f}]"
    md.append(f"| {r['method']} | {r['executions']} | {r['f1']:.4f} | {r['em']:.4f} | {100 * r['answered']:.1f}% | {d} | {bc} | {r['tokens_per_q']:,.0f} | {r['calls_per_q']:.2f} | {r['time_s_per_q']:.2f} |")
(OUT / "outputs/TABLE.md").write_text("\n".join(md) + "\n")
fails = [c for c in checks if not c["pass"]]
print("\n".join(md))
print(f"\nchecks {len(checks) - len(fails)}/{len(checks)} pass")
for c in fails:
    print("FAIL", c)
sys.exit(1 if fails else 0)
