"""Rebuild the E5 human-annotation items WITH full passage texts.

The original sheets listed only evidence document ids; a human cannot judge the `supported` label
from titles alone. This emits items_with_text.json — the exact content shown to the annotators —
still blinded: no gold answer, no system name, no benchmark or judge fields.

    python exp_e5_items_with_text.py --root . \
        --judgements reports/experiments/e5_judge/judgements.jsonl \
        --key reports/experiments/e5_judge/human_annotation/key.csv \
        --dataset-file hotpotqa=... 2wiki=... musique=... \
        --out reports/experiments/e5_judge/human_annotation/items_with_text.json
"""
from __future__ import annotations
import argparse, csv, json, re, sys
from pathlib import Path

def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--judgements", required=True, type=Path)
    ap.add_argument("--key", required=True, type=Path)
    ap.add_argument("--dataset-file", action="append", default=[])
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark

    doctext = {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1)
        for e in load_benchmark(ds, Path(path)):
            for d in e.context_docs:
                doctext[(ds, tnorm(d.source_doc_id))] = str(d.text)

    jrows = {}
    for line in a.judgements.open(encoding="utf-8"):
        r = json.loads(line)
        jrows[(r["dataset"], str(r["example_id"]))] = r

    items, missing = [], 0
    with a.key.open(encoding="utf-8") as h:
        for k in csv.DictReader(h):
            r = jrows[(k["dataset"], k["example_id"])]
            evid = []
            for did in r["evidence_doc_ids"]:
                txt = doctext.get((k["dataset"], tnorm(did)))
                if txt is None:
                    missing += 1
                evid.append({"title": did, "text": txt or "(passage text unavailable)"})
            items.append({"item_id": k["item_id"], "question": r["question"],
                          "proposed_answer": r["answer"], "evidence": evid})
    assert len(items) == sum(1 for _ in open(a.key)) - 1
    a.out.write_text(json.dumps({"n": len(items), "missing_texts": missing, "items": items},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} items -> {a.out} (missing texts: {missing})")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
