"""Sample-size and resource planning for both studies, fixed before any new model outcome exists. CPU only.
Precision uses worst-case variances (p = 0.5) and stated discordance bounds; it reads no outcome of the planned samples.
Resource figures are measured MuSiQue means from saved runs (sources below). Writes plans/sample_size_plan.json."""
from __future__ import annotations
import json, math
from pathlib import Path
W = Path(__file__).resolve().parents[1]
Z95, ZB4 = 1.959964, 2.497705                     # two-sided 95 %; Bonferroni m = 4 (98.75 %)

# Measured MuSiQue costs (warm service, one request at a time); sources are saved runs, not the planned sample
BACKBONE_S = 7.2      # addexp Study 3 exec1 ler_backbone: 6.8 s summed reader latency + ~0.4 s cross-encoder per question
REPAIR_S = 11.5       # addexp Study 1/2 per-question CSV, MuSiQue: S_LER 11.47 s, S_APPEND2 11.45 s per abstention
A_TRIGGER_PLAN = 0.37 # addexp Study 3 MuSiQue-Ans trigger share; a planning value for answerable cases only
ARMS = 2              # LER and Append two


def hw_prop(n, z, p=0.5, fpc=1.0): return z * math.sqrt(p * (1 - p) / n) * fpc
def hw_paired(n, z, discord): return z * math.sqrt(discord / n)   # bound for a paired difference of proportions


def answerability(pairs: int) -> dict:
    inst = 2 * pairs
    lo = inst * BACKBONE_S + ARMS * REPAIR_S * (pairs * A_TRIGGER_PLAN + pairs * A_TRIGGER_PLAN)
    hi = inst * BACKBONE_S + ARMS * REPAIR_S * (pairs * A_TRIGGER_PLAN + pairs * 1.0)
    return {"pairs": pairs, "instances": inst,
            "single_rate_hw95_worst": round(hw_prop(pairs, Z95), 4), "single_rate_hw_bonf4_worst": round(hw_prop(pairs, ZB4), 4),
            **{f"paired_diff_hw95_discord_{d}": round(hw_paired(pairs, Z95, d), 4) for d in (0.2, 0.3, 0.4)},
            **{f"paired_diff_hw_bonf4_discord_{d}": round(hw_paired(pairs, ZB4, d), 4) for d in (0.2, 0.3, 0.4)},
            "conditional_rate_hw95_worst_if_half_abstain": round(hw_prop(pairs / 2, Z95), 4),
            "gpu_h_per_execution_low": round(lo / 3600, 1), "gpu_h_per_execution_high": round(hi / 3600, 1),
            "gpu_h_three_executions_low": round(3 * lo / 3600, 1), "gpu_h_three_executions_high": round(3 * hi / 3600, 1)}


def hv_design(n_exact: int, census_nonexact: bool, N=(501, 96, 61), n_prop: int | None = None) -> dict:
    Nt = sum(N)
    n = [round(n_prop * x / Nt) for x in N] if n_prop else [n_exact, N[1] if census_nonexact else 0, N[2] if census_nonexact else 0]
    var = sum((Nh / Nt) ** 2 * 0.25 / nh * (1 - nh / Nh) for Nh, nh in zip(N, n) if nh)
    strata = {name: round(Z95 * math.sqrt(0.25 / nh * (1 - nh / Nh)), 4) if nh else None for name, Nh, nh in zip(("exact", "partial", "zero"), N, n)}
    return {"n": dict(zip(("exact", "partial", "zero"), n)), "total": sum(n), "overall_hw95_worst": round(Z95 * math.sqrt(var), 4),
            "stratum_hw95_worst": strata, "annotator_hours_each_at_3min": round(sum(n) * 3 / 60, 1)}


def main() -> int:
    plan = {"assumptions": {"backbone_s_per_question": BACKBONE_S, "repair_s_per_abstention_per_arm": REPAIR_S,
                            "answerable_trigger_share_planning": A_TRIGGER_PLAN,
                            "unanswerable_trigger_share": "bounded: low = answerable share, high = 1.0 (no outcome of the planned sample is used)",
                            "annotation_minutes_per_item": "3 (assumption; to be replaced by calibration timing)"},
            "answerability": [answerability(n) for n in (200, 300, 400, 500, 600)],
            "human_validation": {"proportional_200": hv_design(0, False, n_prop=200), "proportional_300": hv_design(0, False, n_prop=300),
                                 "census_nonexact_plus_43_exact": hv_design(43, True), "census_nonexact_plus_93_exact": hv_design(93, True),
                                 "census_nonexact_plus_143_exact": hv_design(143, True)},
            "chosen": {"answerability_pairs": 400, "human_validation": "census_nonexact_plus_143_exact"}}
    (W / "plans").mkdir(exist_ok=True)
    (W / "plans/sample_size_plan.json").write_text(json.dumps(plan, indent=1))
    print(json.dumps(plan, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
