"""CR-v1: generate the nine actual schedules on CPU and report their balance (no model, no answers).

Uses the runner's own shuffled() and order_index() on the exact question lists (load_benchmark order, as the runner
builds them). Writes common_reader_v1/schedule_check.json and exits 1 if a claimed per-execution balance fails.

    python tkde_validation/common_reader_v1/schedule_check.py [--out PATH]
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent; ROOT = TV.parent.parent
for p in (str(HERE), str(TV), str(TV.parent), str(ROOT)):
    if p not in sys.path: sys.path.insert(0, p)
from cr_runner import DATASETS, ORDERS, UNITS, order_index, shuffled   # noqa: E402

V = ROOT / "reports/ler_tkde_validation_v1"


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--out", type=Path, default=V / "common_reader_v1/schedule_check.json"); a = ap.parse_args()
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    out, ok = {"orders": ORDERS, "formula": "order index = (position + 2*(execution-1)) mod 6; position from the execution's own shuffle"}, True
    for c in ("101", "102", "103"):
        keys = [(ds, str(e.example_id)) for ds in DATASETS for e in load_benchmark(
            ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl", limit=None, seed=42, shuffle=False)]
        assert len(keys) == 1500 == len(set(keys))
        per_q = {}
        res = {}
        for e in (1, 2, 3):
            sched = {k: order_index(pos, e) for pos, k in enumerate(shuffled(keys, c, e))}
            for k, oi in sched.items(): per_q.setdefault(k, []).append(oi)
            uses = Counter(sched.values())
            posn = Counter((ORDERS[oi].index(u), u) for oi in sched.values() for u in UNITS)
            pred = Counter((ORDERS[oi][i], ORDERS[oi][i + 1]) for oi in sched.values() for i in range(2))
            first_ds = Counter((k[0], ORDERS[oi][0]) for k, oi in sched.items())
            r = {"order_uses": dict(sorted(uses.items())), "each_order_250": set(uses.values()) == {250} and len(uses) == 6,
                 "unit_position_counts_equal": len(set(posn.values())) == 1 and len(posn) == 9,
                 "ordered_adjacent_pairs_equal": len(set(pred.values())) == 1 and len(pred) == 6,
                 "first_unit_by_dataset (descriptive)": {f"{d}|{u}": n for (d, u), n in sorted(first_ds.items())}}
            ok &= r["each_order_250"] and r["unit_position_counts_equal"] and r["ordered_adjacent_pairs_equal"]
            res[f"execution_{e}"] = r
        distinct = Counter(len(set(v)) for v in per_q.values())
        ler_pos = Counter(tuple(sorted(ORDERS[oi].index("LER_UNIT") + 1 for oi in v)) for v in per_q.values())
        res["per_question_across_executions"] = {
            "questions_by_number_of_distinct_orders": {str(k): distinct[k] for k in (1, 2, 3)},
            "questions_with_LER_UNIT_in_all_three_positions": sum(1 for v in per_q.values() if len({ORDERS[oi].index('LER_UNIT') for oi in v}) == 3),
            "note": "not guaranteed: positions come from independent shuffles; reported, not claimed"}
        out[f"cohort_{c}"] = res
    out["per_execution_balance_holds"] = ok
    a.out.write_text(json.dumps(out, indent=1))
    for c in ("101", "102", "103"):
        print(c, "per-question distinct orders:", out[f"cohort_{c}"]["per_question_across_executions"]["questions_by_number_of_distinct_orders"],
              "| LER in all three positions:", out[f"cohort_{c}"]["per_question_across_executions"]["questions_with_LER_UNIT_in_all_three_positions"])
    print("per-execution balance holds:", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
