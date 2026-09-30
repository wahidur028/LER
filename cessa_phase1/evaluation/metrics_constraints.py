from __future__ import annotations

from ..schemas import QueryContext, SearchState


def constraint_metrics(ctx: QueryContext, state: SearchState) -> dict[str, float]:
    coverage = 0.0
    must_total = 0
    must_ok = 0
    total_weight = sum(u.weight for u in ctx.support_units) or 1.0

    # softer diagnostic threshold so the report reflects partial success better
    must_threshold = 0.45

    for u in ctx.support_units:
        score = state.coverage_scores.get(u.unit_id, 0.0)
        coverage += u.weight * score
        if u.must_cover:
            must_total += 1
            if score >= must_threshold:
                must_ok += 1

    must_cover_rate = must_ok / max(1, must_total)
    feasible = 1.0 if state.feasible else 0.0

    return {
        "coverage": round(coverage / total_weight, 4),
        "must_cover_rate": round(must_cover_rate, 4),
        "feasible_rate": round(feasible, 4),
        "bridge_score": round(state.bridge_score, 4),
        "theme_score": round(state.theme_score, 4),
        "episodic_score": round(state.episodic_score, 4),
        "redundancy_score": round(state.redundancy_score, 4),
    }


def aggregate_constraint_metrics(rows: list[dict[str, float]]) -> dict[str, float]:
    if not rows:
        return {
            k: 0.0
            for k in [
                "coverage",
                "must_cover_rate",
                "feasible_rate",
                "bridge_score",
                "theme_score",
                "episodic_score",
                "redundancy_score",
            ]
        }

    out = {}
    for key in rows[0].keys():
        out[key] = round(sum(r.get(key, 0.0) for r in rows) / len(rows), 4)
    return out