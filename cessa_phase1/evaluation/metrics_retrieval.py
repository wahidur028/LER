from __future__ import annotations

import re

from ..schemas import BenchmarkExample, SearchState


def _normalize_title(x: str) -> str:
    s = str(x).strip().lower()
    s = s.replace("_", " ")
    s = re.sub(r"\s+", " ", s)
    return s


def selected_doc_ids(state: SearchState) -> list[str]:
    ids = []
    seen = set()
    for ev in state.selected:
        raw = str(ev.source_doc_id)
        norm = _normalize_title(raw)
        if norm not in seen:
            seen.add(norm)
            ids.append(raw)
    return ids


def retrieval_metrics(example: BenchmarkExample, state: SearchState) -> dict[str, float]:
    selected_raw = selected_doc_ids(state)
    gold_raw = example.supporting_facts or []

    selected_norm = {_normalize_title(x) for x in selected_raw}
    gold_norm = {_normalize_title(x) for x in gold_raw}

    overlap = gold_norm & selected_norm

    hit = 1.0 if overlap else 0.0
    recall = len(overlap) / max(1, len(gold_norm)) if gold_norm else 0.0
    precision = len(overlap) / max(1, len(selected_norm)) if selected_norm else 0.0

    # True exact set match: selected titles must equal gold titles
    exact_support = 1.0 if gold_norm and gold_norm == selected_norm else 0.0

    return {
        "support_hit": round(hit, 4),
        "support_recall": round(recall, 4),
        "support_precision": round(precision, 4),
        "exact_support_set": round(exact_support, 4),
        "evidence_set_size": float(len(state.selected)),
    }


def aggregate_retrieval_metrics(rows: list[dict[str, float]]) -> dict[str, float]:
    if not rows:
        return {
            k: 0.0
            for k in [
                "support_hit",
                "support_recall",
                "support_precision",
                "exact_support_set",
                "evidence_set_size",
            ]
        }

    out = {}
    for key in rows[0].keys():
        out[key] = round(sum(r.get(key, 0.0) for r in rows) / len(rows), 4)
    return out