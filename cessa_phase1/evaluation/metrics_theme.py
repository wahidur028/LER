from __future__ import annotations

from ..schemas import EvidenceItem


def summarize_theme_scores(candidates: list[EvidenceItem]) -> dict[str, float]:
    if not candidates:
        return {
            'avg_theme_score': 0.0,
            'off_theme_rate': 0.0,
            'num_candidates': 0.0,
        }
    avg = sum(float(c.score_theme) for c in candidates) / len(candidates)
    off = sum(1 for c in candidates if float(c.score_theme) < 0.12) / len(candidates)
    return {
        'avg_theme_score': round(avg, 4),
        'off_theme_rate': round(off, 4),
        'num_candidates': float(len(candidates)),
    }
