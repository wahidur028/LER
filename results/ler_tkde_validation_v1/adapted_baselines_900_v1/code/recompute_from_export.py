#!/usr/bin/env python3
"""Independent recomputation of the 900-question table from the export alone (no server paths, no model, no raw logs).

Inputs, relative to the export root: study_900/outputs/per_question.csv (every method's canonical answer and resources
per question), the 900 question files (study_900/inputs/... for cohorts 101/103, references/e4_cohort/... for cohort 102),
references/alias_refs.json (variant-B 2Wiki aliases). The EM/F1 scorer and the bootstrap below are verbatim copies of
cessa_phase1/evaluation/metrics_answer.py (normalize_answer, exact_match, token_f1), score_v2.GoldV2.score (project
scorer) and addexp_v1_oct28/code/score_addexp.boot. Checks: every recomputed EM/F1 equals per_question.csv; every
aggregate, SD and contrast equals study_900/outputs/RESULTS_900.json.

    python3 recompute/recompute_from_export.py        # run from the export root; standard library only
"""
import csv
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import fmean, stdev

E = Path(__file__).resolve().parents[1]
DS, COH = ("hotpotqa", "2wiki", "musique"), ("101", "102", "103")
ORDER = ["IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "Iter-RetGen T=1", "Iter-RetGen T=2", "Iter-RetGen T=3", "ICR-Q", "LER"]


# ---- verbatim: cessa_phase1/evaluation/metrics_answer.py
def normalize_answer(text: str) -> str:
    text = str(text).lower().strip()
    text = re.sub(r'\b(a|an|the)\b', ' ', text)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def exact_match(prediction: str, gold: str) -> float:
    return 1.0 if normalize_answer(prediction) == normalize_answer(gold) else 0.0


def token_f1(prediction: str, gold: str) -> float:
    pred_tokens = normalize_answer(prediction).split()
    gold_tokens = normalize_answer(gold).split()
    if not pred_tokens and not gold_tokens:
        return 1.0
    if not pred_tokens or not gold_tokens:
        return 0.0
    common = Counter(pred_tokens) & Counter(gold_tokens)
    num_same = sum(common.values())
    if num_same == 0:
        return 0.0
    precision = num_same / len(pred_tokens)
    recall = num_same / len(gold_tokens)
    return 2 * precision * recall / (precision + recall)


# ---- verbatim logic: score_v2.nf and GoldV2.score(scorer="project")
def nf(v):
    return str(v or "").strip().upper() == "NOT_FOUND"


def score(refs, pred):
    if pred is None or nf(pred):
        return 0.0, 0.0
    return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)


# ---- verbatim: addexp_v1_oct28/code/score_addexp.boot
def boot(scores: dict, contrasts: dict, m: int, replicates: int = 20000, seed: int = 20261002) -> dict:
    pols = sorted({p for w in contrasts.values() for p in w})
    keys = sorted(set.intersection(*(set(scores[p]) for p in pols)))
    strata: dict = {}
    for k in keys: strata.setdefault(k[0], []).append(k)
    names = list(contrasts)
    val = {n: {k: sum(w * scores[p][k] for p, w in contrasts[n].items()) for k in keys} for n in names}
    obs = {n: fmean(fmean(val[n][k] for k in ks) for ks in strata.values()) for n in names}
    rng = random.Random(seed); samples = {n: [] for n in names}
    for _ in range(replicates):
        draws = [[ks[rng.randrange(len(ks))] for _ in ks] for ks in strata.values()]
        for n in names:
            samples[n].append(fmean(fmean(val[n][k] for k in d) for d in draws))
    out = {}
    for n in names:
        s = sorted(samples[n]); L = len(s) - 1
        q = lambda x: s[min(L, max(0, int(x * L)))]
        a = 0.05 / (2 * m)
        out[n] = {"delta": obs[n], "ci95": [q(0.025), q(0.975)], "ci_bonferroni": [q(a), q(1 - a)]}
    return out


def main():
    alias = {str(k): [str(x) for x in v] for k, v in json.load(open(E / "references/alias_refs.json", encoding="utf-8")).items()}
    refs = {}
    for c in COH:
        for ds in DS:
            p = E / (f"references/e4_cohort/{ds}_e4.jsonl" if c == "102" else f"study_900/inputs/cohort{c}/{ds}_c{c}_s100.jsonl")
            for line in open(p, encoding="utf-8"):
                if not line.strip():
                    continue
                r = json.loads(line); qid = str(r.get("_id") or r.get("id"))
                rr = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
                if ds == "2wiki":
                    rr += [a for a in alias.get(qid, []) if a not in rr]
                refs[(c, ds, qid)] = rr
    S, bad = {}, 0
    for r in csv.DictReader(open(E / "study_900/outputs/per_question.csv", encoding="utf-8")):
        k = (r["cohort"], r["dataset"], r["example_id"])
        em, f1 = score(refs[k], r["answer"])
        bad += (em != float(r["em"])) or (f1 != float(r["f1"]))
        S.setdefault(r["method"], {})[k] = {"em": em, "f1": f1}
    ref = json.loads((E / "study_900/outputs/RESULTS_900.json").read_text())
    checks = {"900 questions per method": all(len(S[m]) == 900 for m in ORDER), "recomputed EM/F1 equal per_question.csv": bad == 0}
    for m in ORDER:
        for f in ("f1", "em"):
            cm = [fmean(fmean(S[m][k][f] for k in S[m] if k[0] == c and k[1] == d) for d in DS) for c in COH]
            checks[f"{m} {f} mean"] = math.isclose(fmean(cm), ref["scores"][m][f]["mean"], abs_tol=1e-12)
            checks[f"{m} {f} SD (ddof=1)"] = math.isclose(stdev(cm), ref["scores"][m][f]["sd"], abs_tol=1e-12)
    for f in ("f1", "em"):
        sc = {m: {(f"{k[0]}/{k[1]}", k[2]): v[f] for k, v in S[m].items()} for m in ORDER}
        b = boot(sc, {f"LER - {m}": {"LER": 1.0, m: -1.0} for m in ORDER if m != "LER"}, 8, replicates=20000, seed=20261111)
        for n, v in b.items():
            r0 = ref["contrasts"][f][n]
            checks[f"{f} {n}"] = (math.isclose(v["delta"], r0["delta"], abs_tol=1e-12) and v["ci95"] == r0["ci95"]
                                  and v["ci_bonferroni"] == r0["ci_bonferroni"])
    fails = [k for k, ok in checks.items() if not ok]
    print(f"recompute checks {len(checks) - len(fails)}/{len(checks)} pass")
    for k in fails:
        print("FAIL", k)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
