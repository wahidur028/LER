"""Build a frozen, label-free trigger manifest from cached backbone runs.

Sources:
  live      : conditional_rows.jsonl of the conditional run (triggered rows only)
  historical: control_rows.jsonl of the five-control collection (302 frozen triggers)

Each manifest row carries the incumbent (backbone-selected) document ids and the cached
CURRENT_RECOVER answer as a comparator. No gold field is copied into the manifest.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path


def _ids(value):
    if isinstance(value, list):
        return [str(v) for v in value]
    try:
        return [str(v) for v in ast.literal_eval(value)]
    except Exception:
        return [str(v) for v in json.loads(value)]


def from_live(path: Path) -> list[dict]:
    rows = []
    for line in path.open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        if not r.get("triggered"):
            continue
        rows.append({
            "source": "live_run",
            "dataset": r["dataset"],
            "example_id": str(r["example_id"]),
            "question": r["question"],
            "incumbent_doc_ids": _ids(r["backbone_doc_ids"]),
            "backbone_answer": r["backbone_answer"],
            "comparator": {"current_recover": r.get("recovery_answer"),
                           "current_recover_retrieval_calls": r.get("recovery_retrieval_calls"),
                           "current_recover_generation_calls": r.get("recovery_generation_calls"),
                           "current_recover_latency_ms": r.get("recovery_latency_ms")},
        })
    return rows


def from_controls(path: Path) -> list[dict]:
    by = {}
    for line in path.open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        by.setdefault((r["dataset"], str(r["example_id"])), {})[r["control"]] = r
    rows = []
    for (ds, qid), arms in sorted(by.items()):
        base = arms.get("same_evidence_retry")
        rec = arms.get("current_recover")
        if base is None or rec is None:
            continue
        rows.append({
            "source": "historical_controls",
            "dataset": ds,
            "example_id": qid,
            "question": base["question"],
            "incumbent_doc_ids": _ids(base["selected_doc_ids"]),
            "backbone_answer": "NOT_FOUND",
            "comparator": {"current_recover": rec["answer"],
                           "current_recover_retrieval_calls": float(rec.get("retrieval_calls", 0) or 0),
                           "current_recover_generation_calls": float(rec.get("generation_calls", 0) or 0),
                           "current_recover_latency_ms": float(rec.get("latency_ms", 0) or 0),
                           "query_rewrite_bge": arms.get("query_rewrite_bge", {}).get("answer"),
                           "larger_bge_pool": arms.get("larger_bge_pool", {}).get("answer"),
                           "same_evidence_retry": base["answer"],
                           "bge_evidence_learned_context": arms.get("bge_evidence_learned_context", {}).get("answer")},
        })
    return rows


def from_baseline_dir(spec: str, method: str = "BGE_M3_Hybrid_Rerank") -> list[dict]:
    """LABEL=DIR where DIR holds {dataset}_{method}_rows.jsonl files of a cached backbone run (dev300 seed folders).
    Triggers are rows whose predicted_answer is exactly NOT_FOUND. The gold_answer field present in those files is
    deliberately NOT copied."""
    label, d = spec.split("=", 1)
    rows = []
    for ds in ("hotpotqa", "2wiki", "musique"):
        f = Path(d) / f"{ds}_{method}_rows.jsonl"
        if not f.exists():
            raise FileNotFoundError(f)
        for line in f.open(encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            if str(r.get("predicted_answer", "")).strip().upper() != "NOT_FOUND":
                continue
            rows.append({
                "source": label,
                "dataset": ds,
                "example_id": str(r["example_id"]),
                "question": r["question"],
                "incumbent_doc_ids": _ids(r["selected_doc_ids"]),
                "backbone_answer": "NOT_FOUND",
                "comparator": {},
            })
    return rows


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live-rows", type=Path, default=None)
    p.add_argument("--control-rows", type=Path, default=None)
    p.add_argument("--baseline-dir", action="append", default=[], help="LABEL=DIR of cached backbone rows (see from_baseline_dir)")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    rows = []
    if a.live_rows:
        rows += from_live(a.live_rows)
    if a.control_rows:
        rows += from_controls(a.control_rows)
    for spec in a.baseline_dir:
        rows += from_baseline_dir(spec)
    if not rows:
        raise SystemExit("ERROR=no trigger rows built")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("w", encoding="utf-8") as h:
        for r in rows:
            h.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    from collections import Counter
    print("MANIFEST_ROWS=%d" % len(rows))
    print("BY_SOURCE=%s" % dict(Counter(r["source"] for r in rows)))
    print("BY_DATASET=%s" % dict(Counter(r["dataset"] for r in rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
