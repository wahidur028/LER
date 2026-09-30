from .benchmark_loader import load_benchmark
from .metrics_retrieval import retrieval_metrics, aggregate_retrieval_metrics
from .metrics_constraints import constraint_metrics, aggregate_constraint_metrics
from .metrics_theme import summarize_theme_scores
from .metrics_episode import summarize_episode_priors
from .metrics_answer import answer_metrics, aggregate_answer_metrics

__all__ = [
    'load_benchmark',
    'retrieval_metrics', 'aggregate_retrieval_metrics',
    'constraint_metrics', 'aggregate_constraint_metrics',
    'summarize_theme_scores', 'summarize_episode_priors',
    'answer_metrics', 'aggregate_answer_metrics',
    'RetrievalEvaluator', 'EndToEndEvaluator', 'WarmStartEvaluator',
]


def __getattr__(name):
    if name in {'RetrievalEvaluator', 'EndToEndEvaluator', 'WarmStartEvaluator'}:
        from .evaluator import RetrievalEvaluator, EndToEndEvaluator, WarmStartEvaluator
        return {'RetrievalEvaluator': RetrievalEvaluator, 'EndToEndEvaluator': EndToEndEvaluator, 'WarmStartEvaluator': WarmStartEvaluator}[name]
    raise AttributeError(name)
