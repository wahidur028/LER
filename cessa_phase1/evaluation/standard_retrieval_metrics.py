from __future__ import annotations

"""
Standard retrieval metrics for CESSA-Core.

Design goals
------------
1. Use established evaluation frameworks instead of re-implementing ranking metrics.
2. Keep all metric logic in one place so future changes only touch this file.
3. Support both:
   - deterministic IR metrics via pytrec_eval
   - optional RAG-style metrics via ragas (ID-based context precision/recall)

Recommended installation
------------------------
pip install pytrec_eval
pip install ragas rapidfuzz   # optional, only for ragas ID-based metrics
"""

from dataclasses import dataclass
from typing import Sequence, Any


@dataclass
class RetrievalMetricInput:
    query_id: str
    gold_doc_ids: list[str]
    ranked_doc_ids: list[str]
    ranked_scores: list[float] | None = None
    question: str | None = None
    answer: str | None = None
    retrieved_texts: list[str] | None = None


def _normalize_doc_id(x: Any) -> str:
    return str(x).strip()


def _dedupe_keep_order(xs: Sequence[str]) -> list[str]:
    out: list[str] = []
    seen = set()
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _safe_rank_scores(n: int, provided_scores: list[float] | None) -> list[float]:
    if provided_scores is not None and len(provided_scores) == n:
        return [float(v) for v in provided_scores]
    return [1.0 / (idx + 1) for idx in range(n)]


def build_pytrec_qrels_run(
    rows: Sequence[RetrievalMetricInput],
) -> tuple[dict[str, dict[str, int]], dict[str, dict[str, float]]]:
    qrels: dict[str, dict[str, int]] = {}
    run: dict[str, dict[str, float]] = {}

    for row in rows:
        qid = str(row.query_id)
        gold = _dedupe_keep_order([_normalize_doc_id(x) for x in row.gold_doc_ids])
        ranked = _dedupe_keep_order([_normalize_doc_id(x) for x in row.ranked_doc_ids])
        scores = _safe_rank_scores(len(ranked), row.ranked_scores)

        qrels[qid] = {doc_id: 1 for doc_id in gold}
        run[qid] = {doc_id: float(score) for doc_id, score in zip(ranked, scores)}

    return qrels, run


def compute_pytrec_metrics(
    rows: Sequence[RetrievalMetricInput],
    k_values: Sequence[int] = (1, 3, 5, 10),
    include_map: bool = True,
) -> dict[str, float]:
    try:
        import pytrec_eval
    except Exception as e:
        raise ImportError(
            "pytrec_eval is required for compute_pytrec_metrics(). "
            "Install it with: pip install pytrec_eval"
        ) from e

    qrels, run = build_pytrec_qrels_run(rows)

    metric_names = {"recip_rank"}
    for k in k_values:
        metric_names.add(f"ndcg_cut_{k}")
        metric_names.add(f"recall_{k}")
        metric_names.add(f"P_{k}")
        if include_map:
            metric_names.add(f"map_cut_{k}")

    evaluator = pytrec_eval.RelevanceEvaluator(qrels, metric_names)
    per_query = evaluator.evaluate(run)

    if not per_query:
        return {m: 0.0 for m in sorted(metric_names)}

    out: dict[str, float] = {}
    for metric in metric_names:
        vals = [float(per_query[qid].get(metric, 0.0)) for qid in per_query]
        out[metric] = round(sum(vals) / len(vals), 6)

    for k in k_values:
        key = f"hit_rate_{k}"
        hits = []
        for qid in per_query:
            rec = float(per_query[qid].get(f"recall_{k}", 0.0))
            hits.append(1.0 if rec > 0.0 else 0.0)
        out[key] = round(sum(hits) / len(hits), 6)

    return dict(sorted(out.items()))


def compute_simple_support_metrics(
    rows: Sequence[RetrievalMetricInput],
) -> dict[str, float]:
    if not rows:
        return {
            "support_recall": 0.0,
            "support_precision": 0.0,
            "support_hit": 0.0,
            "exact_support_set": 0.0,
            "avg_evidence_set_size": 0.0,
        }

    recalls = []
    precisions = []
    hits = []
    exacts = []
    sizes = []

    for row in rows:
        gold = set(_dedupe_keep_order([_normalize_doc_id(x) for x in row.gold_doc_ids]))
        pred = _dedupe_keep_order([_normalize_doc_id(x) for x in row.ranked_doc_ids])

        pred_set = set(pred)
        inter = gold & pred_set

        recall = len(inter) / max(1, len(gold))
        precision = len(inter) / max(1, len(pred_set))
        hit = 1.0 if len(inter) > 0 else 0.0
        exact = 1.0 if pred_set == gold else 0.0

        recalls.append(recall)
        precisions.append(precision)
        hits.append(hit)
        exacts.append(exact)
        sizes.append(len(pred))

    return {
        "support_recall": round(sum(recalls) / len(recalls), 6),
        "support_precision": round(sum(precisions) / len(precisions), 6),
        "support_hit": round(sum(hits) / len(hits), 6),
        "exact_support_set": round(sum(exacts) / len(exacts), 6),
        "avg_evidence_set_size": round(sum(sizes) / len(sizes), 6),
    }


def compute_ragas_id_metrics(
    rows: Sequence[RetrievalMetricInput],
) -> dict[str, float]:
    try:
        from ragas import SingleTurnSample
        from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall
    except Exception as e:
        raise ImportError(
            "ragas is required for compute_ragas_id_metrics(). "
            "Install it with: pip install ragas"
        ) from e

    import asyncio

    async def _run():
        prec_metric = IDBasedContextPrecision()
        rec_metric = IDBasedContextRecall()

        prec_vals = []
        rec_vals = []

        for row in rows:
            sample = SingleTurnSample(
                retrieved_context_ids=_dedupe_keep_order([_normalize_doc_id(x) for x in row.ranked_doc_ids]),
                reference_context_ids=_dedupe_keep_order([_normalize_doc_id(x) for x in row.gold_doc_ids]),
            )
            prec_vals.append(float(await prec_metric.single_turn_ascore(sample)))
            rec_vals.append(float(await rec_metric.single_turn_ascore(sample)))

        return {
            "ragas_id_context_precision": round(sum(prec_vals) / max(1, len(prec_vals)), 6),
            "ragas_id_context_recall": round(sum(rec_vals) / max(1, len(rec_vals)), 6),
        }

    return asyncio.run(_run())


def compute_ragas_entity_recall(
    rows: Sequence[RetrievalMetricInput],
) -> dict[str, float]:
    try:
        from ragas import SingleTurnSample
        from ragas.metrics import ContextEntityRecall
    except Exception as e:
        raise ImportError(
            "ragas is required for compute_ragas_entity_recall(). "
            "Install it with: pip install ragas"
        ) from e

    import asyncio

    async def _run():
        metric = ContextEntityRecall()
        vals = []

        for row in rows:
            if not row.answer or not row.retrieved_texts:
                continue

            sample = SingleTurnSample(
                reference=str(row.answer),
                retrieved_contexts=[str(x) for x in row.retrieved_texts],
            )
            vals.append(float(await metric.single_turn_ascore(sample)))

        if not vals:
            return {"ragas_context_entity_recall": 0.0}

        return {
            "ragas_context_entity_recall": round(sum(vals) / len(vals), 6),
        }

    return asyncio.run(_run())


def compute_all_retrieval_metrics(
    rows: Sequence[RetrievalMetricInput],
    *,
    k_values: Sequence[int] = (1, 3, 5, 10),
    use_ragas_id_metrics: bool = False,
    use_ragas_entity_recall: bool = False,
) -> dict[str, float]:
    out: dict[str, float] = {}
    out.update(compute_simple_support_metrics(rows))
    out.update(compute_pytrec_metrics(rows, k_values=k_values, include_map=True))

    if use_ragas_id_metrics:
        out.update(compute_ragas_id_metrics(rows))

    if use_ragas_entity_recall:
        out.update(compute_ragas_entity_recall(rows))

    return out
