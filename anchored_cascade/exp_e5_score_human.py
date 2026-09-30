"""Score the returned human annotation sheets from E5: agreement, adjudication, and comparison.

    python exp_e5_score_human.py --sheet-a sheet_annotator_A.csv --sheet-b sheet_annotator_B.csv \
        --key key.csv [--out human_summary.json]

Reports Cohen's kappa per label, the adjudicated correctness and grounding rates, and how those
compare with the benchmark exact-match rate and the automatic judge. Items where the annotators
disagree are listed so they can be adjudicated and the sheets re-scored.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

CORRECT_COL = "correct (correct/partial/incorrect)"
SUPPORT_COL = "supported (full/partial/none)"


def cohens_kappa(a: list[str], b: list[str]) -> float:
    labels = sorted(set(a) | set(b))
    n = len(a)
    if n == 0 or len(labels) < 2:
        return float("nan")
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[l] / n) * (cb[l] / n) for l in labels)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def read_sheet(path: Path) -> dict:
    out = {}
    with path.open(encoding="utf-8") as h:
        for row in csv.DictReader(h):
            iid = (row.get("item_id") or "").strip()
            if iid:
                out[iid] = {"correct": (row.get(CORRECT_COL) or "").strip().lower(),
                            "supported": (row.get(SUPPORT_COL) or "").strip().lower()}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sheet-a", required=True, type=Path)
    ap.add_argument("--sheet-b", required=True, type=Path)
    ap.add_argument("--key", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    A, B = read_sheet(args.sheet_a), read_sheet(args.sheet_b)
    key = {}
    with args.key.open(encoding="utf-8") as h:
        for row in csv.DictReader(h):
            key[row["item_id"]] = row

    items = [i for i in key if i in A and i in B and A[i]["correct"] and B[i]["correct"]]
    if not items:
        raise SystemExit("ERROR: no items are filled in on both sheets")
    print(f"{len(items)} items annotated on both sheets (of {len(key)} issued)")

    ka = cohens_kappa([A[i]["correct"] for i in items], [B[i]["correct"] for i in items])
    ks = cohens_kappa([A[i]["supported"] for i in items], [B[i]["supported"] for i in items])
    print(f"Cohen's kappa — correctness {ka:.3f}, grounding {ks:.3f}")

    disagree = [i for i in items if A[i]["correct"] != B[i]["correct"]]
    # conservative adjudication: agreement only; disagreements are reported, not guessed
    agreed = [i for i in items if A[i]["correct"] == B[i]["correct"]]
    corr = Counter(A[i]["correct"] for i in agreed)
    supp = Counter(A[i]["supported"] for i in items if A[i]["supported"] == B[i]["supported"])
    n_ag = max(1, len(agreed))

    bench_exact = sum(1 for i in items if float(key[i].get("benchmark_em") or 0) == 1) / len(items)
    judge_yes = sum(1 for i in items if (key[i].get("judge_correct") or "") == "yes") / len(items)
    human_correct = corr["correct"] / n_ag

    # where the benchmark and the humans disagree — the number the paper wants
    bench_zero_human_correct = [i for i in agreed
                                if float(key[i].get("benchmark_f1") or 0) == 0
                                and A[i]["correct"] == "correct"]

    summary = {
        "n_issued": len(key), "n_annotated_both": len(items), "n_agreed": len(agreed),
        "kappa_correctness": ka, "kappa_grounding": ks,
        "human_correct_rate_on_agreed": human_correct,
        "human_correctness_counts": dict(corr), "human_grounding_counts": dict(supp),
        "benchmark_exact_rate": bench_exact, "judge_correct_rate": judge_yes,
        "benchmark_zero_but_human_correct": len(bench_zero_human_correct),
        "disagreed_items": disagree,
    }
    print(json.dumps(summary, indent=2))
    if disagree:
        print(f"\n{len(disagree)} items need adjudication: {', '.join(disagree[:20])}"
              + (" ..." if len(disagree) > 20 else ""))
    if args.out:
        args.out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
