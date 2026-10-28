"""Checks that a clean checkout of the LER repository can run from tracked files alone (no private archive, no model,
no network). Python 3 standard library plus numpy (numpy only for the Class-A/B bootstrap).

    python results/ler_tkde_validation_v1/integration_oct28/verify_from_tracked.py [--repo REPO] [--skip-bootstrap]

A. Hash inventories: SHA256SUMS.txt (repository), dev_evidence_oct27/HASHES.sha256, classAB_v2_oct26/PACKAGE_FILES.sha256,
   closure_oct27/CLOSURE_FILES.sha256 (three manuscript copies are intentionally not committed; see the integration report).
B. Development evidence: counts, class totals, the 896 / 900 abstention counts and identifier overlaps, recomputed from
   dev_evidence_oct27/outputs/per_question_rows.csv and the tracked id lists.
C. Class-A/B: class outcome tables T1/T2 and the within-class contrasts T3 (paired bootstrap, 20,000 replicates,
   random.Random(20261002), strata cohort x dataset, sorted keys) recomputed from tables/rows_*.csv.
D. Alias-inclusive four-policy export: row count, schema and recorded sha256 of closure_oct27/outputs/fourpolicy_policy_scores_B.csv.
   Its contrasts are reproduced by closure_oct27/work/verify_two_stage_tracked.py --repo REPO (run separately).
Exit status 0 when every check passes.
"""
from __future__ import annotations
import argparse, csv, hashlib, itertools, json, random, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
ap.add_argument("--skip-bootstrap", action="store_true")
a = ap.parse_args(); REPO = Path(a.repo).resolve(); V = REPO / "results/ler_tkde_validation_v1"
DS = ("hotpotqa", "2wiki", "musique"); COH = ("101", "102", "103")
results = []
def check(group, name, ok, detail=""):
    results.append({"group": group, "check": name, "pass": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + f"[{group}] {name}" + (f"  ({detail})" if detail != "" else ""))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify_inventory(base, manifest, allowed_missing=()):
    bad, missing = [], []
    for line in open(base / manifest, encoding="utf-8"):
        h, p = line.rstrip("\n").split(None, 1); p = p[2:] if p.startswith("./") else p; f = base / p
        if not f.exists(): missing.append(p)
        elif sha(f) != h: bad.append(p)
    unexpected = [m for m in missing if m not in allowed_missing]
    return bad, missing, unexpected

# ---------------- A. hash inventories
bad, miss, unexp = verify_inventory(REPO, "SHA256SUMS.txt")
check("A", "SHA256SUMS.txt matches every listed file", not bad and not miss, f"{sum(1 for _ in open(REPO / 'SHA256SUMS.txt'))} entries; bad {len(bad)}; missing {len(miss)}")
for pkg, man, allow in (("dev_evidence_oct27", "HASHES.sha256", ()), ("classAB_v2_oct26", "PACKAGE_FILES.sha256", ()),
                        ("closure_oct27", "CLOSURE_FILES.sha256", ("inputs/LER_manuscript_oct-27.tex", "inputs/LER_supplementary_oct-27_updated.tex", "inputs/references.bib"))):
    bad, miss, unexp = verify_inventory(V / pkg, man, allow)
    check("A", f"{pkg}/{man}", not bad and not unexp, f"bad {len(bad)}; missing {len(miss)} (intentionally not committed: {len(miss) - len(unexp)})")

# ---------------- B. development evidence
P = V / "dev_evidence_oct27"
rows = list(csv.DictReader(open(P / "outputs/per_question_rows.csv", encoding="utf-8")))
by = defaultdict(list)
for r in rows: by[(r["dataset"], r["example_id"])].append(r)
check("B", "3,000 question-executions; 2,775 distinct questions", len(rows) == 3000 and len(by) == 2775, (len(rows), len(by)))
ab = Counter(r["cohort"] for r in rows if r["initial_abstention"] == "1")
check("B", "initial abstentions 302 / 94 / 280 / 306", ab == Counter({"dev300_seed42": 302, "live300": 94, "dev300_seed43": 280, "dev300_seed44": 306}), dict(ab))
lv = Counter(r["class"] for r in rows if r["cohort"] == "live300" and r["initial_abstention"] == "1")
lt = Counter(r["title_level_bucket_2026_09_22_rule"] for r in rows if r["cohort"] == "live300" and r["initial_abstention"] == "1")
check("B", "live300: title level 30 / 64; passage level 29 A / 64 B / 1 undetermined", lt == Counter({"full": 30, "partial": 64}) and lv == Counter({"A": 29, "B": 64, "unclassified": 1}), (dict(lt), dict(lv)))
PRIORITY = ["dev300_seed42", "live300", "dev300_seed43", "dev300_seed44"]   # fixed record-selection priority, not chronology
chosen = {k: min(v, key=lambda r: PRIORITY.index(r["cohort"])) for k, v in by.items()}
sel = {k for k, r in chosen.items() if r["initial_abstention"] == "1"}; ever = {k for k, v in by.items() if any(r["initial_abstention"] == "1" for r in v)}
cls = Counter(chosen[k]["class"] for k in sel)
check("B", "896 abstentions under the fixed priority (252 A / 585 B / 59 undetermined)", len(sel) == 896 and cls == Counter({"A": 252, "B": 585, "unclassified": 59}), (len(sel), dict(cls)))
check("B", "900 distinct questions abstain in at least one execution", len(ever) == 900 and len(ever - sel) == 4, (len(ever), len(ever - sel)))
pop = defaultdict(set)
for sd in (42, 43, 44):
    for l in open(REPO / f"data/cohort_ids/dev300_seed{sd}_cohort.txt"):
        if l.strip(): ds, q = l.rstrip("\n").split("\t"); pop[f"dev300_seed{sd}"].add((ds, q))
for ds in DS:
    for l in open(REPO / f"data/benchmarks/official/{ds}_dev.jsonl", encoding="utf-8"):
        x = json.loads(l); pop["live300"].add((ds, str(x.get("id") or x.get("_id"))))
held = set()
for c in COH:
    for ds in DS: held |= {(ds, l.strip()) for l in open(REPO / f"data/heldout_cohorts/seed{c}/{ds}_ids_seed{c}.txt") if l.strip()}
dev = set().union(*pop.values()); reg = set()
for ds in DS: reg |= {(ds, l.strip()) for l in open(REPO / f"results/heldout/exposure_cascade/exposure_{ds}.txt") if l.strip()}
check("B", "development ids (2,775) equal the exposure registry; overlap with the 4,500 evaluation ids = 0", len(dev) == 2775 and dev == reg and len(held) == 4500 and not (dev & held), (len(dev), len(reg), len(held), len(dev & held)))

# ---------------- C. Class-A/B from tracked rows
C = V / "classAB_v2_oct26"
R = {}
for study, f in (("recovery", "rows_recovery.csv"), ("fourpolicy", "rows_fourpolicy.csv")):
    for r in csv.DictReader(open(C / "tables" / f, encoding="utf-8")):
        R[(study, r["cohort"], r["dataset"], r["example_id"], r["policy"])] = r
CLS = {(k[1], k[2], k[3]): r["initial_class"] for k, r in R.items()}
check("C", "rows: 1,462 triggers (406 A / 1,056 B); 2,924 recovery and 5,848 four-policy rows",
      Counter(CLS.values()) == Counter({"A": 406, "B": 1056}) and sum(1 for k in R if k[0] == "recovery") == 2924 and sum(1 for k in R if k[0] == "fourpolicy") == 5848, dict(Counter(CLS.values())))
def mean(x): return statistics.fmean(x)
mism = 0; n_cells = 0
for study, tab in (("recovery", "T1_class_outcomes_recovery.csv"), ("fourpolicy", "T2_class_outcomes_fourpolicy.csv")):
    for t in csv.DictReader(open(C / "tables" / tab, encoding="utf-8")):
        ks = sorted(k for k, c in CLS.items() if c == t["class"])
        rr = [R[(study, *k, t["policy"])] for k in ks]; oc = Counter(r["outcome"] for r in rr)
        macro = {m: mean(mean(float(R[(study, *k, t["policy"])][m]) for k in ks if k[0] == c and k[1] == ds) for c in COH for ds in DS) for m in ("F1", "EM")}
        got = (str(len(ks)), str(len(ks) - oc["abstain"]), str(oc["abstain"]), str(oc["exact"]), f"{macro['F1']:.4f}", f"{macro['EM']:.4f}")
        want = (t["initial_abstentions"], t["new_answers"], t["remaining_abstentions"], t["exact"], f"{float(t['F1_macro9']):.4f}", f"{float(t['EM_macro9']):.4f}")
        n_cells += 1; mism += got != want
check("C", "class outcome tables T1/T2 recomputed from rows (size, new answers, remaining, exact, macro F1/EM)", mism == 0, f"{n_cells} rows, {mism} mismatches")
if not a.skip_bootstrap:
    import numpy as np
    STRATA = [(c, ds) for c in COH for ds in DS]; CTL = ("Append two", "Append four", "Title only"); cols = [(ctl, m) for ctl in CTL for m in ("F1", "EM")]
    def q(s, alpha): n = len(s); return [float(s[max(0, int(alpha / 2 * (n - 1)))]), float(s[min(n - 1, int((1 - alpha / 2) * (n - 1)))])]
    T3 = {(t["class"], t["contrast"], t["metric"]): t for t in csv.DictReader(open(C / "tables/T3_within_class_contrasts_fourpolicy.csv", encoding="utf-8"))}
    bad3 = []
    for X in ("A", "B"):
        groups = []
        for c, ds in STRATA:
            ks = sorted(k for k, v in CLS.items() if v == X and k[0] == c and k[1] == ds)
            groups.append(np.asarray([[float(R[("fourpolicy", *k, "LER")][m]) - float(R[("fourpolicy", *k, ctl)][m]) for ctl, m in cols] for k in ks]))
        rng = random.Random(20261002); draws = np.empty((20000, len(groups), len(cols)))
        for b in range(20000):
            for i, g in enumerate(groups):
                n = len(g); draws[b, i] = g[[rng.randrange(n) for _ in range(n)]].mean(axis=0)
        agg = draws.mean(axis=1)
        for j, (ctl, m) in enumerate(cols):
            s = np.sort(agg[:, j]); t = T3[(X, f"LER - {ctl}", m)]
            got = [round(float(np.mean([g[:, j].mean() for g in groups])), 4)] + [round(x, 4) for x in q(s, 0.05)] + [round(x, 4) for x in q(s, 0.05 / 6)]
            want = [float(t["delta_macro9"])] + json.loads(t["ci95"]) + json.loads(t["ci99.1667_bonferroni6"])
            if any(abs(x - y) > 1e-4 for x, y in zip(got, want)): bad3.append((X, ctl, m, got, want))
    check("C", "within-class contrasts T3 (12 rows: delta, 95% and 99.1667% intervals) reproduced from rows", not bad3, bad3[:2] if bad3 else "12 rows")

# ---------------- D. alias-inclusive four-policy export
Bf = V / "closure_oct27/outputs/fourpolicy_policy_scores_B.csv"
rec = open(str(Bf) + ".sha256").readline().split()[0]
rowsB = list(csv.DictReader(open(Bf, encoding="utf-8")))
check("D", "fourpolicy_policy_scores_B.csv: 18,000 rows, ids and scores only, sha256 as recorded",
      len(rowsB) == 18000 and list(rowsB[0]) == ["cohort", "dataset", "example_id", "policy", "source", "f1", "em", "f1_official", "em_official"] and sha(Bf) == rec, (len(rowsB), sha(Bf)[:16]))

print(f"\n{sum(r['pass'] for r in results)}/{len(results)} checks pass")
sys.exit(0 if all(r["pass"] for r in results) else 1)
