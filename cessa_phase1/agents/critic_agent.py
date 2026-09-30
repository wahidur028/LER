from __future__ import annotations

from dataclasses import dataclass

from ..evaluation.metrics_answer import answer_metrics
from ..schemas import BenchmarkExample, QueryContext, SearchState
from ..utils import print_block


@dataclass
class CriticResult:
    em: float
    f1: float
    support_consistency: float
    overall_score: float


class CriticAgent:
    def __init__(self, verbose: bool = True):
        self.verbose = verbose

    def critique(self, example: BenchmarkExample, answer: str, ctx: QueryContext, state: SearchState) -> CriticResult:
        metrics = answer_metrics(example, answer, ctx, state)
        overall = round(0.5 * metrics['f1'] + 0.25 * metrics['support_consistency'] + 0.25 * metrics['coverage'], 4)
        result = CriticResult(metrics['em'], metrics['f1'], metrics['support_consistency'], overall)
        if self.verbose:
            print_block('CriticAgent', [
                f"EM={result.em:.4f}",
                f"F1={result.f1:.4f}",
                f"Support consistency={result.support_consistency:.4f}",
                f"Overall score={result.overall_score:.4f}",
            ])
        return result
