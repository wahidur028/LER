from __future__ import annotations

import re
from collections import Counter

from ..schemas import BenchmarkExample, QueryContext, SearchState
from .metrics_constraints import constraint_metrics


ABSTENTION_PATTERNS = (
    "not_found",
    "the evidence does not",
    "no information",
    "insufficient evidence",
    "not enough information",
    "cannot be determined",
    "does not mention",
    "not provided",
    "unknown",
)


def is_abstention(answer: str) -> bool:
    if answer is None:
        return True

    text = str(answer).lower().strip()
    if text == "":
        return True

    return text.startswith(ABSTENTION_PATTERNS)


def normalize_answer(text: str) -> str:
    text = str(text).lower().strip()
    text = re.sub(r'\b(a|an|the)\b', ' ', text)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def exact_match(prediction: str, gold: str) -> float:
    return 1.0 if normalize_answer(prediction) == normalize_answer(gold) else 0.0


def token_f1(prediction: str, gold: str) -> float:
    pred_tokens = normalize_answer(prediction).split()
    gold_tokens = normalize_answer(gold).split()

    if not pred_tokens and not gold_tokens:
        return 1.0

    if not pred_tokens or not gold_tokens:
        return 0.0

    common = Counter(pred_tokens) & Counter(gold_tokens)
    num_same = sum(common.values())

    if num_same == 0:
        return 0.0

    precision = num_same / len(pred_tokens)
    recall = num_same / len(gold_tokens)

    return 2 * precision * recall / (precision + recall)


def support_consistency(prediction: str, state: SearchState) -> float:
    if is_abstention(prediction):
        return 0.0

    pred = normalize_answer(prediction)

    if not pred:
        return 0.0

    evidence_text = ' '.join([ev.source_doc_id + ' ' + ev.text for ev in state.selected])
    evidence_norm = normalize_answer(evidence_text)

    pred_tokens = set(pred.split())

    if not pred_tokens:
        return 0.0

    evidence_tokens = set(evidence_norm.split())

    return len(pred_tokens & evidence_tokens) / max(1, len(pred_tokens))


def answer_metrics(
    example: BenchmarkExample,
    prediction: str,
    ctx: QueryContext,
    state: SearchState,
) -> dict[str, float]:
    con = constraint_metrics(ctx, state)

    if is_abstention(prediction):
        return {
            'em': 0.0,
            'f1': 0.0,
            'support_consistency': 0.0,
            'coverage': con['coverage'],
            'abstention_rate': 1.0,
        }

    em = exact_match(prediction, example.answer)
    f1 = token_f1(prediction, example.answer)
    sc = support_consistency(prediction, state)

    return {
        'em': round(em, 4),
        'f1': round(f1, 4),
        'support_consistency': round(sc, 4),
        'coverage': con['coverage'],
        'abstention_rate': 0.0,
    }


def aggregate_answer_metrics(rows: list[dict[str, float]]) -> dict[str, float]:
    if not rows:
        return {
            'em': 0.0,
            'f1': 0.0,
            'support_consistency': 0.0,
            'coverage': 0.0,
            'abstention_rate': 0.0,
        }

    return {
        k: round(sum(r[k] for r in rows) / len(rows), 4)
        for k in rows[0].keys()
    }