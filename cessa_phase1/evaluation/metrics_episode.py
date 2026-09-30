from __future__ import annotations

from ..schemas import EvidenceItem


def summarize_episode_priors(candidates: list[EvidenceItem]) -> dict[str, float]:
    if not candidates:
        return {
            'avg_episode_prior': 0.0,
            'positive_prior_rate': 0.0,
            'negative_prior_rate': 0.0,
            'max_episode_prior': 0.0,
        }
    priors = [float(c.score_episode) for c in candidates]
    pos = sum(1 for p in priors if p > 0)
    neg = sum(1 for p in priors if p < 0)
    return {
        'avg_episode_prior': round(sum(priors) / len(priors), 4),
        'positive_prior_rate': round(pos / len(priors), 4),
        'negative_prior_rate': round(neg / len(priors), 4),
        'max_episode_prior': round(max(priors), 4),
    }
