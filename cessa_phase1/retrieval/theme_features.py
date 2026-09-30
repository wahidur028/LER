from __future__ import annotations

from dataclasses import dataclass
from collections import Counter
import math

from ..schemas import EvidenceItem, QueryContext
from ..utils import content_tokens, gist_from_question


@dataclass
class ThemeProfile:
    gist_text: str
    token_weights: dict[str, float]


def _normalize(counter: Counter) -> dict[str, float]:
    norm = math.sqrt(sum(v * v for v in counter.values()))
    if norm == 0:
        return {}
    return {k: float(v / norm) for k, v in counter.items()}


def _token_profile(text: str) -> dict[str, float]:
    return _normalize(Counter(content_tokens(text)))


def build_query_theme_profile(ctx: QueryContext) -> ThemeProfile:
    gist = ctx.query_gist or gist_from_question(ctx.question)
    return ThemeProfile(gist_text=gist, token_weights=_token_profile(gist))


def build_evidence_theme_profile(evidence: EvidenceItem, gist_chars: int = 120) -> ThemeProfile:
    gist = evidence.text[:gist_chars].strip()
    if not gist:
        gist = evidence.text
    return ThemeProfile(gist_text=gist, token_weights=_token_profile(gist))


def theme_similarity(query_profile: ThemeProfile, evidence_profile: ThemeProfile) -> float:
    if not query_profile.token_weights or not evidence_profile.token_weights:
        return 0.0
    common = set(query_profile.token_weights) & set(evidence_profile.token_weights)
    return round(sum(query_profile.token_weights[t] * evidence_profile.token_weights[t] for t in common), 4)
