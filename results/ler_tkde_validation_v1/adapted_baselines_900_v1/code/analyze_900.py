#!/usr/bin/env python3
"""900-question adapted-baseline comparison (PROTOCOL.md). Saved records only, CPU only.

One canonical scored execution per method and question (earliest complete compatible execution). Scores: project
EM/F1 with variant-B references. Per method: dataset means per cohort -> cohort macro -> mean and sample SD (ddof=1)
across the three cohort macros. Contrasts: LER minus each of 8 rows, joint paired bootstrap of question IDs within the
9 cohort x dataset strata, 20,000 replicates, seed 20261111, Bonferroni 99.375% + unadjusted 95% (F1); EM 95% only.
Resources per question over all 900: LLM tokens (prompt+output, Ollama counters), LLM calls, policy time (summed LLM
request latency + method-dependent ranking/selection compute; excludes model loading and common pool preparation).

    /home/jovyan/anaconda3/envs/care/bin/python -I code/analyze_900.py [--partial]
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, stdev

HERE = Path(__file__).resolve().parent
X = HERE.parent
ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
R = ROOT / "reports/ler_tkde_validation_v1"
A = R / "addexp_v1_oct28"
E4 = ROOT / "reports/experiments/e4_cohort"
ALIAS = R / "alias_sensitivity_v1/mapping/alias_refs.json"
DS = ("hotpotqa", "2wiki", "musique")
COH = (101, 102, 103)
SEED = 20261111
PARTIAL = "--partial" in sys.argv
sys.path.insert(0, str(ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation")); sys.path.insert(0, str(ROOT))
from score_v2 import GoldV2, nf  # noqa: E402

_spec = importlib.util.spec_from_file_location("score_addexp", A / "code/score_addexp.py")
_sa = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_sa)
boot = _sa.boot

ROWS_ORDER = ["IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3", "ICR-Q", "LER"]
BASE_DIR = {"IRCoT": "ircot", "Adaptive-RAG-style": "adaptive_rag", "Search-o1": "search_o1", "THOR": "thor"}
NEW_DIR = {"IRCoT": "ircot", "Adaptive-RAG-style": "arag", "Search-o1": "search_o1", "THOR": "thor"}


def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


checks = []


def add(group, name, got, want):
    if isinstance(got, set) or isinstance(want, set):
        ok = got == want; got, want = f"set of {len(got)}", f"set of {len(want)}"
    else:
        ok = got == want
    checks.append({"group": group, "check": name, "pass": bool(ok), "got": got, "want": want})


# ------------------------------------------------------------------ manifest and references
MAN = list(csv.DictReader(open(X / "manifest/manifest_900.csv", encoding="utf-8")))
add("manifest", "manifest hash equals frozen hash", sha(X / "manifest/manifest_900.csv"),
    (X / "manifest/MANIFEST_900.sha256").read_text().split()[0])
KEYS = {(int(r["cohort"]), r["dataset"], r["example_id"]) for r in MAN}
add("manifest", "900 unique questions", len(KEYS), 900)
qfile = {c: {ds: (E4 / f"{ds}_e4.jsonl" if c == 102 else X / f"inputs/cohort{c}/{ds}_c{c}_s100.jsonl") for ds in DS} for c in COH}
extra = {str(k): [str(x) for x in v] for k, v in json.load(open(ALIAS, encoding="utf-8")).items()}
gold = {}
for c in COH:
    g = GoldV2([(ds, qfile[c][ds]) for ds in DS])
    for (ds, qid), refs in g.refs.items():
        if ds == "2wiki" and qid in extra:
            refs.extend(a for a in extra[qid] if a not in refs)
    gold[c] = g
    add("manifest", f"cohort {c}: question files cover exactly its 300 manifest questions",
        {(ds, q) for ds, q in g.refs}, {(d, q) for cc, d, q in KEYS if cc == c})


def score(c, ds, qid, ans):
    em, f1 = gold[c].score((ds, qid), ans)
    return float(em), float(f1)


# ------------------------------------------------------------------ canonical records
rec = defaultdict(dict)       # method -> key -> record
ledger = []
missing = []


def put(method, key, d, src, block):
    rec[method][key] = d
    ledger.append({"method": method, "cohort": key[0], "dataset": key[1], "example_id": key[2], "block": block,
                   "execution": d.get("execution", 1), "source": src})


for c in COH:
    sub = {(d, q) for cc, d, q in KEYS if cc == c}
    block = "inherited_cohort2" if c == 102 else "new_sampled"
    # LER (AV2_AV3, 2026-10-02)
    run = R / f"AV2_AV3/cohort{c}"
    bb = {(b["dataset"], b["example_id"]): b for b in jl(run / "backbone.jsonl")}
    rp = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")}
    icr = {(r["dataset"], r["example_id"]): r for r in jl(A / f"runs/study12/exec1/cohort{c}/repair.jsonl")}
    trig = {k for k in sub if bb[k]["trigger"]}
    add("canonical", f"cohort {c}: LER repair rows exist for every subset trigger", trig <= set(rp), True)
    add("canonical", f"cohort {c}: ICR exec1 rows exist exactly for the subset triggers", {k for k in sub if k in icr}, trig)
    for k in sorted(sub):
        b = bb[k]; cb = b["cost"]
        base = {"answer": b["answer"], "prompt_tokens": cb["prompt_tokens"], "completion_tokens": cb["completion_tokens"],
                "calls": cb["generation_calls"], "time": cb["summed_request_latency_s"] + cb["ce_s"], "trigger": b["trigger"]}
        ler, ic = dict(base), dict(base)
        if b["trigger"]:
            a = rp[k]["arms"]["LER_MATCHED"]; ca = a["cost"]
            ler.update(answer=a["answer"], prompt_tokens=ler["prompt_tokens"] + ca["prompt_tokens"], completion_tokens=ler["completion_tokens"] + ca["completion_tokens"],
                       calls=ler["calls"] + ca["generation_calls"], time=ler["time"] + ca["summed_request_latency_s"] + a["ce_s"])
            s = icr[k]["arms"]["S_ICR_Q"]; cs = s["cost"]
            add_ok = list(icr[k]["e0"]) == list(b["e0"])
            ic.update(answer=s["answer"], prompt_tokens=ic["prompt_tokens"] + cs["prompt_tokens"], completion_tokens=ic["completion_tokens"] + cs["completion_tokens"],
                      calls=ic["calls"] + cs["generation_calls"], time=ic["time"] + cs["summed_request_latency_s"] + s["selection_s"],
                      icr_attention_tokens=(s.get("n_tokens") or 0) + (s.get("n_tokens_calib") or 0), e0_match=add_ok)
        put("LER", (c,) + k, ler, f"AV2_AV3/cohort{c}/backbone.jsonl" + ("+repair.jsonl[LER_MATCHED]" if b["trigger"] else ""), block)
        put("ICR-Q", (c,) + k, ic, f"AV2_AV3/cohort{c}/backbone.jsonl" + (f"+addexp_v1_oct28/runs/study12/exec1/cohort{c}/repair.jsonl[S_ICR_Q]" if b["trigger"] else ""), block)
    add("canonical", f"cohort {c}: ICR rows carry the canonical LER E0 for every trigger",
        sum(1 for k in trig if rec["ICR-Q"][(c,) + k].get("e0_match")), len(trig))
    # baselines
    for m in BASE_DIR:
        d = (R / f"FULL_V2/e4/{BASE_DIR[m]}") if c == 102 else (X / f"runs/c{c}/{NEW_DIR[m]}")
        if not (d / "status.txt").exists() or "STATUS=COMPLETE" not in (d / "status.txt").read_text():
            missing.append(f"{m} cohort {c}: run not complete ({d})"); continue
        rows = {(r["dataset"], r["example_id"]): r for r in jl(d / "baseline_rows.jsonl")}
        for k in sorted(sub):
            if k not in rows:
                missing.append(f"{m} {c} {k}"); continue
            r = rows[k]; cr = r["cost"]
            put(m, (c,) + k, {"answer": r["predicted_answer"], "prompt_tokens": cr["prompt_tokens"], "completion_tokens": cr["completion_tokens"],
                              "calls": cr["generation_calls"], "time": cr["summed_request_latency_s"] + cr["ce_s"]},
                str((d / "baseline_rows.jsonl").relative_to(R)), block)
    # Iter-RetGen
    d = (A / "runs/study3/exec1/iterretgen") if c == 102 else (X / f"runs/c{c}/iterretgen")
    if not (d / "status.txt").exists() or "STATUS=COMPLETE" not in (d / "status.txt").read_text():
        missing.append(f"Iter-RetGen cohort {c}: run not complete ({d})")
    else:
        rows = {(r["dataset"], r["example_id"]): r for r in jl(d / "iterretgen.jsonl")}
        for t in (1, 2, 3):
            for k in sorted(sub):
                cu = rows[k]["endpoints"][f"T{t}"]["cumulative"]
                put(f"Iter-RetGen T={t}", (c,) + k, {"answer": rows[k]["endpoints"][f"T{t}"]["answer"], "prompt_tokens": cu["prompt_tokens"],
                                                     "completion_tokens": cu["output_tokens"], "calls": t, "time": cu["reader_s"] + cu["ce_s"]},
                    str((d / "iterretgen.jsonl").relative_to(R)), block)

add("completeness", "no missing record", missing, [])
METHODS = [m for m in ROWS_ORDER if len(rec[m]) == 900]
if not PARTIAL:
    add("completeness", "every method has all 900 questions", METHODS, ROWS_ORDER)
for m in METHODS:
    add("completeness", f"{m}: ID set equals the manifest", set(rec[m]), KEYS)
add("ledger", "no smoke or failed-attempt record in the ledger", sum(1 for l in ledger if "_smoke" in l["source"] or "failed" in l["source"]), 0)

# ------------------------------------------------------------------ scores and aggregates
S = {m: {k: dict(zip(("em", "f1"), score(k[0], k[1], k[2], v["answer"]))) | {"answered": 0.0 if nf(v["answer"]) else 1.0} for k, v in rec[m].items()} for m in METHODS}
agg, res_agg = {}, {}
for m in METHODS:
    cm = {}
    for c in COH:
        cell = {ds: {f: fmean(S[m][k][f] for k in S[m] if k[0] == c and k[1] == ds) for f in ("f1", "em", "answered")} for ds in DS}
        cm[c] = {"cells": cell, **{f: fmean(cell[ds][f] for ds in DS) for f in ("f1", "em", "answered")}}
    out = {"per_cohort": cm}
    for f in ("f1", "em", "answered"):
        vals = [cm[c][f] for c in COH]
        out[f] = {"mean": fmean(vals), "sd": stdev(vals), "cohort_values": vals,
                  "sd_manual": math.sqrt(sum((v - fmean(vals)) ** 2 for v in vals) / 2)}
        add("aggregate", f"{m} {f}: ddof=1 SD equals the manual formula", round(out[f]["sd"], 12), round(out[f]["sd_manual"], 12))
        full = fmean(fmean(S[m][k][f] for k in S[m] if k[1] == ds) for ds in DS)
        add("aggregate", f"{m} {f}: mean of cohort macros equals the 900-question dataset macro", round(out[f]["mean"], 12), round(full, 12))
    agg[m] = out
    rr = {}
    for f in ("tokens", "prompt_tokens", "completion_tokens", "calls", "time"):
        get = (lambda v: v["prompt_tokens"] + v["completion_tokens"]) if f == "tokens" else (lambda v, f=f: v[f])
        vals = [fmean(get(v) for k, v in rec[m].items() if k[0] == c) for c in COH]
        rr[f] = {"mean": fmean(vals), "sd": stdev(vals), "cohort_values": vals}
    if m == "ICR-Q":
        vals = [fmean(v.get("icr_attention_tokens", 0) for k, v in rec[m].items() if k[0] == c) for c in COH]
        rr["icr_attention_tokens"] = {"mean": fmean(vals), "sd": stdev(vals), "cohort_values": vals}
    res_agg[m] = rr
trig_counts = {c: {ds: sum(1 for k, v in rec["LER"].items() if k[0] == c and k[1] == ds and v["trigger"]) for ds in DS} for c in COH}

# ------------------------------------------------------------------ paired bootstrap (9 strata)
contr = {}
if "LER" in METHODS:
    comp = [m for m in ROWS_ORDER if m != "LER" and m in METHODS]
    f1s = {m: {(f"{k[0]}/{k[1]}", k[2]): S[m][k]["f1"] for k in S[m]} for m in METHODS}
    ems = {m: {(f"{k[0]}/{k[1]}", k[2]): S[m][k]["em"] for k in S[m]} for m in METHODS}
    con = {f"LER - {m}": {"LER": 1.0, m: -1.0} for m in comp}
    if con:
        m_fam = 8
        contr = {"f1": boot(f1s, con, m_fam, replicates=20000, seed=SEED), "em": boot(ems, con, m_fam, replicates=20000, seed=SEED), "family_size": m_fam}
        for n, v in contr["f1"].items():
            add("bootstrap", f"{n}: 9 strata of 100", sorted(v["strata"].values()), [100] * 9)
            add("bootstrap", f"{n}: Bonferroni level 99.375%", round(v["bonferroni_level"], 5), 0.99375)

# ------------------------------------------------------------------ outputs
(X / "outputs").mkdir(parents=True, exist_ok=True)
with open(X / "outputs/per_question.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["method", "cohort", "dataset", "example_id", "answer", "em", "f1", "answered", "prompt_tokens", "completion_tokens", "calls", "policy_time_s", "trigger"])
    for m in METHODS:
        for k in sorted(rec[m]):
            v = rec[m][k]
            w.writerow([m, k[0], k[1], k[2], v["answer"], S[m][k]["em"], repr(S[m][k]["f1"]), S[m][k]["answered"], v["prompt_tokens"], v["completion_tokens"], v["calls"], repr(v["time"]), v.get("trigger", "")])
with open(X / "outputs/reuse_ledger.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(ledger[0])); w.writeheader(); w.writerows(ledger)
with open(X / "outputs/cells.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["method", "cohort", "dataset", "f1", "em", "answered"])
    for m in METHODS:
        for c in COH:
            for ds in DS:
                cl = agg[m]["per_cohort"][c]["cells"][ds]; w.writerow([m, c, ds, cl["f1"], cl["em"], cl["answered"]])
res = {"methods": METHODS, "scores": agg, "resources": res_agg, "contrasts": contr, "ler_triggers": trig_counts,
       "missing": missing, "checks": checks, "manifest_sha256": sha(X / "manifest/manifest_900.csv"), "script_sha256": sha(Path(__file__)),
       "partial": PARTIAL}
(X / "outputs/RESULTS_900.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
md = ["| Method | F1 | EM | LER − method, F1 [99.375% CI] | 95% CI | LLM tokens | LLM calls | Policy time (s) |", "|---|---|---|---|---|---|---|---|"]
for m in ROWS_ORDER:
    if m not in METHODS:
        md.append(f"| {m} | (missing) | | | | | | |"); continue
    a, r = agg[m], res_agg[m]
    if m == "LER" or not contr:
        d1 = d2 = "—"
    else:
        v = contr["f1"][f"LER - {m}"]; d1 = f"{v['delta']:+.4f} [{v['ci_bonferroni'][0]:+.4f}, {v['ci_bonferroni'][1]:+.4f}]"; d2 = f"[{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}]"
    md.append(f"| {m} | {a['f1']['mean']:.4f} ± {a['f1']['sd']:.4f} | {a['em']['mean']:.4f} ± {a['em']['sd']:.4f} | {d1} | {d2} | "
              f"{r['tokens']['mean']:,.0f} ± {r['tokens']['sd']:,.0f} | {r['calls']['mean']:.2f} ± {r['calls']['sd']:.2f} | {r['time']['mean']:.2f} ± {r['time']['sd']:.2f} |")
(X / "outputs/TABLE_900.md").write_text("\n".join(md) + "\n")
fails = [c for c in checks if not c["pass"]]
print("\n".join(md))
print(f"\nchecks {len(checks) - len(fails)}/{len(checks)} pass; missing records: {len(missing)}")
for c in fails[:20]:
    print("FAIL", json.dumps(c)[:300])
sys.exit(0 if (PARTIAL or not fails) else 1)
