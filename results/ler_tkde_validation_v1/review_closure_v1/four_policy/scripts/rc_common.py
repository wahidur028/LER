"""Shared helpers for the review-closure analyses (CPU only, no model calls, no network).

All scoring goes through the frozen GoldV2 (score_v2.py) and the campaign bootstrap
(common.stratified_bootstrap_delta: right minus left, datasets weighted equally) with 20,000 replicates and seed
20261002, exactly as score_full_v2.py. Costs are summed exactly as score_full_v2.cost_sum (latency = summed request
time + cross-encoder time). Existing result directories are only read.
"""
from __future__ import annotations
import csv, hashlib, json, sys
from collections import Counter
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1" / "tkde_validation"
V = ROOT / "reports" / "ler_tkde_validation_v1"
OUT = V / "review_closure_v1"
for p in (str(ROOT), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
DATASETS = ("hotpotqa", "2wiki", "musique")
E1 = {ds: ROOT / f"reports/exp_e1_efficiency/cohort/{ds}_e1.jsonl" for ds in DATASETS}
C101 = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed101/{ds}_test500_seed101.jsonl" for ds in DATASETS}


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def jl(p: Path) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def gold(files: dict):
    from score_v2 import GoldV2
    return GoldV2([(ds, files[ds]) for ds in DATASETS])


def macro(d: dict):
    from score_v2 import macro as m
    return m(d)


def boot(left: dict, right: dict) -> dict:
    """right minus left, paired, stratified by dataset (campaign definition)."""
    from common import stratified_bootstrap_delta
    b = stratified_bootstrap_delta(left, right, replicates=20000, seed=20261002)
    return {"delta": b["delta_right_minus_left"], "ci95": b["ci95"], "n": b["n"]}


def nf(x) -> bool:
    return str(x or "").strip().upper() == "NOT_FOUND"


def score_all(g, answers: dict) -> dict:
    out = {}
    for scorer in ("project", "official"):
        em, f1 = {}, {}
        for k, x in answers.items(): em[k], f1[k] = g.score(k, x, scorer)
        pf, mf = macro(f1); pe, me = macro(em)
        out[scorer] = {"macro_f1": mf, "macro_em": me, "per_dataset_f1": pf, "per_dataset_em": pe, "_f1": f1, "_em": em}
    out["abstentions"] = sum(1 for x in answers.values() if nf(x))
    out["per_dataset_abstentions"] = {ds: sum(1 for k, x in answers.items() if k[0] == ds and nf(x)) for ds in DATASETS}
    out["exact_answers"] = sum(1 for v in out["project"]["_em"].values() if v == 1)
    return out


def cost_sum(costs) -> dict:
    c = Counter()
    for x in costs:
        for f in ("prompt_tokens", "completion_tokens", "generation_calls", "ce_pairs", "retrieval_calls"): c[f] += x.get(f, 0) or 0
        c["summed_request_latency_s"] += (x.get("summed_request_latency_s") or 0.0) + (x.get("ce_s") or 0.0)
    c["total_tokens"] = c["prompt_tokens"] + c["completion_tokens"]
    return dict(c)


def strip(d):
    return {k: (strip(v) if isinstance(v, dict) else v) for k, v in d.items() if not str(k).startswith("_")}


def write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(obj, indent=2, sort_keys=False, default=str))


def write_csv(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    if not rows: p.write_text(""); return
    with open(p, "w", newline="", encoding="utf-8") as f:
        fields = list(dict.fromkeys(k for r in rows for k in r.keys()))          # union of columns, first-seen order
        w = csv.DictWriter(f, fieldnames=fields, restval=""); w.writeheader(); w.writerows(rows)


def project_norm(s) -> str:
    from cessa_phase1.evaluation.metrics_answer import normalize_answer
    return normalize_answer(str(s or ""))
