"""Development-only smoke set and label-free input-length checks.

* Smoke set: from the registered development cohort dev300_seed42 (0 overlap with the 4,500 evaluation questions and
  the S5 300), the questions the recorded seed-42 reference backbone abstained on; 10 per dataset by ascending
  sha256("addexp_smoke_20261028:<dataset>:<id>"), plus the 2 dev abstentions per dataset with the longest candidate
  text (ICR length stress). Only the system's abstention flag is used; no answer, alias or support label is read.
* Length check: ICR prompt token counts (tokenizer only, no model) over the 1,462 evaluation abstentions' candidate
  sets, to confirm the context limit and memory plan without looking at any output or label.
Writes work/smoke/{dataset}_smoke.jsonl (raw source rows), work/smoke/SMOKE_SET.json, work/icr_tests/eval_lengths.json.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CAMPAIGN = HERE.parent
for p in (str(HERE), str(ROOT / "RECOVER_ANCHORED_CASCADE_V1" / "tkde_validation"), str(ROOT)):
    sys.path.insert(0, p)
from v2_common import closed_pool_passages  # noqa: E402
import icr_adapter as A  # noqa: E402
from cessa_phase1.evaluation.benchmark_loader import load_benchmark  # noqa: E402

DS = ("hotpotqa", "2wiki", "musique")
LER = ROOT.parent / "LER"
DEV_IDS = LER / "data/cohort_ids/dev300_seed42_cohort.txt"
DEV_ROWS = ROOT / "reports/recover_anchored_cascade_v1/dev300_seed42_conditional_rows_from_reference.jsonl"
SRC = {ds: ROOT / f"data/benchmarks/full_validation/{ds}_validation.jsonl" for ds in DS}
EVAL = {"files": lambda c: {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DS},
        "backbone": lambda c: ROOT / f"reports/ler_tkde_validation_v1/AV2_AV3/cohort{c}/backbone.jsonl"}
MODEL = ROOT / "models/hf/gemma-4-E4B-it@ee0ef602"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rid(row: dict) -> str:
    return str(row.get("_id") or row.get("id"))


def icr_tokens(tok, q: str, cand) -> int:
    text, spans, q0 = A.build(q, [A.display(p.title, p.text) for p in cand], A.GEMMA4)
    return len(A.token_spans(tok, text, spans, q0, A.GEMMA4)[0])


def main() -> None:
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(MODEL))
    cohort = {tuple(l.split("\t")) for l in DEV_IDS.read_text().split("\n") if l.strip()}
    trig = {(r["dataset"], str(r["example_id"])) for r in map(json.loads, DEV_ROWS.open())
            if r.get("triggered") in (True, "True", "true", 1)}
    assert trig <= cohort, "abstention rows outside the registered cohort"
    out_dir = CAMPAIGN / "work" / "smoke"; out_dir.mkdir(parents=True, exist_ok=True)
    chosen, info = {}, {}
    for ds in DS:
        rows = {rid(r): r for r in map(json.loads, SRC[ds].open()) if (ds, rid(r)) in trig}
        ex = {str(e.example_id): e for e in load_benchmark(ds, SRC[ds], limit=None, seed=42, shuffle=False) if str(e.example_id) in rows}
        by_hash = sorted(rows, key=lambda i: hashlib.sha256(f"addexp_smoke_20261028:{ds}:{i}".encode()).hexdigest())[:10]
        pools = {i: closed_pool_passages(ds, ex[i]) for i in ex}
        # candidate text of an abstention is unknown before a fresh backbone; use the whole pool as the upper bound
        longest = sorted((i for i in rows if i not in by_hash), key=lambda i: -sum(len(p.text) for p in pools[i]))[:2]
        chosen[ds] = by_hash + longest
        with (out_dir / f"{ds}_smoke.jsonl").open("w") as f:
            for i in chosen[ds]:
                f.write(json.dumps(rows[i], ensure_ascii=False) + "\n")
        info[ds] = {"hash_ordered": by_hash, "length_stress": longest, "n_dev_abstentions": len(rows),
                    "stress_pool_tokens_upper_bound": [icr_tokens(tok, ex[i].question, pools[i]) for i in longest]}
    # label-free length check on the evaluation abstentions
    lens = {ds: [] for ds in DS}; ncand = {ds: [] for ds in DS}
    for c in (101, 102, 103):
        bb = [json.loads(l) for l in EVAL["backbone"](c).open() if l.strip()]
        need = {(b["dataset"], b["example_id"]): b for b in bb if b["trigger"]}
        for ds, f in EVAL["files"](c).items():
            for e in load_benchmark(ds, f, limit=None, seed=42, shuffle=False):
                b = need.get((ds, str(e.example_id)))
                if not b: continue
                cand = [p for p in closed_pool_passages(ds, e) if p.pid not in set(b["e0"])]
                ncand[ds].append(len(cand))
                if cand: lens[ds].append(icr_tokens(tok, str(e.question), cand))
    ev = {ds: {"n": len(ncand[ds]), "candidates_min_max": [min(ncand[ds]), max(ncand[ds])],
               "zero_candidate_triggers": ncand[ds].count(0),
               "icr_tokens_max": max(lens[ds]), "icr_tokens_mean": sum(lens[ds]) / len(lens[ds])} for ds in DS}
    (CAMPAIGN / "work" / "icr_tests" / "eval_lengths.json").write_text(json.dumps(ev, indent=1))
    (out_dir / "SMOKE_SET.json").write_text(json.dumps({
        "population": "dev300_seed42 (registered development cohort)", "rule": __doc__, "datasets": info,
        "inputs_sha256": {"cohort_ids": sha(DEV_IDS), "abstention_rows": sha(DEV_ROWS), **{ds: sha(SRC[ds]) for ds in DS}},
        "files_sha256": {ds: sha(out_dir / f"{ds}_smoke.jsonl") for ds in DS}}, indent=1))
    print({ds: (len(chosen[ds]), info[ds]["stress_pool_tokens_upper_bound"]) for ds in DS})
    print(json.dumps(ev))


if __name__ == "__main__":
    main()
