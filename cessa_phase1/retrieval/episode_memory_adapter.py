from __future__ import annotations

from pathlib import Path
from typing import Any

from ..memory.episodic_store import EpisodicStore
from ..memory.feature_store import FeatureStore
from ..schemas import EpisodePrior, EpisodeRecord, EvidenceItem, QueryContext, SearchState
from ..utils import content_tokens, print_block


class EpisodeMemoryAdapter:
    def __init__(self, store_dir: str | Path, support_aligner, verbose: bool = True):
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.episodes = EpisodicStore(self.store_dir / 'episodes.jsonl')
        self.features = FeatureStore(self.store_dir / 'feature_stats.json')
        self.support_aligner = support_aligner
        self.verbose = verbose

    def _question_similarity(self, ctx: QueryContext, query_signature: dict[str, Any]) -> float:
        score = 0.0
        total = 0.0
        if ctx.query_signature.get('answer_type') == query_signature.get('answer_type'):
            score += 0.30
        total += 0.30
        if ctx.query_signature.get('question_family') == query_signature.get('question_family'):
            score += 0.20
        total += 0.20
        na = ctx.query_signature.get('num_units', 0)
        nb = query_signature.get('num_units', 0)
        score += 0.20 * max(0.0, 1.0 - min(abs(na - nb), 5) / 5)
        total += 0.20
        wa = set(ctx.query_signature.get('content_words', []))
        wb = set(query_signature.get('content_words', []))
        if wa or wb:
            score += 0.30 * (len(wa & wb) / max(1, len(wa | wb)))
        total += 0.30
        return score / max(total, 1e-9)

    def build_feature_keys(self, evidence: EvidenceItem, ctx: QueryContext, state: SearchState | None = None) -> list[str]:
        support_types = []
        multi_unit = 0
        for u in ctx.support_units:
            if self.support_aligner.score(u, evidence, ctx) >= 0.45:
                support_types.append(u.unit_type)
                multi_unit += 1
        support_types = sorted(set(support_types)) or ['none']
        tok_len = len(content_tokens(evidence.text))
        length_bucket = 'short' if tok_len < 8 else 'medium' if tok_len < 16 else 'long'
        theme_bucket = 'theme_high' if evidence.score_theme >= 0.65 else 'theme_mid' if evidence.score_theme >= 0.35 else 'theme_low'
        multi_bucket = 'multiunit_high' if multi_unit >= 2 else 'multiunit_low'
        bridge_like = 'bridge_like' if multi_unit >= 2 or evidence.metadata.get('channel') == 'bridge' else 'not_bridge'
        source = evidence.retriever_source or evidence.metadata.get('channel', 'unknown')
        keys = [
            f'source::{source}',
            f'length::{length_bucket}',
            f'theme::{theme_bucket}',
            f'multi::{multi_bucket}',
            f'bridge::{bridge_like}',
        ]
        for st in support_types:
            keys.append(f'support_type::{st}')
        if state is not None and state.coverage_scores:
            uncovered = sum(1 for val in state.coverage_scores.values() if val < 0.55)
            keys.append(f'uncovered::{min(uncovered, 5)}')
        return keys

    def prior(self, evidence: EvidenceItem, ctx: QueryContext, state: SearchState) -> EpisodePrior:
        similar = self.episodes.find_similar(ctx.query_signature, top_k=8)
        if not similar:
            result = EpisodePrior(0.0, 0.0, 0.0, 0.0, 0, 'no similar episodes yet')
            if self.verbose:
                print_block('EpisodeMemoryAdapter', [
                    'Matched prior episodes: 0',
                    'Positive pattern score: 0.0000',
                    'Negative pattern score: 0.0000',
                    'Final episodic prior: 0.0000',
                    f'Reason: {result.reason}',
                ])
            return result
        weights = [self._question_similarity(ctx, ep.query_signature) for ep in similar]
        similarity_to_past = round(sum(weights) / max(1, len(weights)), 4)
        feature_keys = self.build_feature_keys(evidence, ctx, state)
        feature_scores = [self.features.score(k) for k in feature_keys]
        positive = [s for s in feature_scores if s > 0]
        negative = [-s for s in feature_scores if s < 0]
        pos_score = sum(positive) / max(1, len(positive)) if positive else 0.0
        neg_score = sum(negative) / max(1, len(negative)) if negative else 0.0
        final = max(-1.0, min(1.0, 0.6 * similarity_to_past + 0.4 * (pos_score - neg_score)))
        reason = 'feature-level retrieval priors derived from similar question signatures'
        result = EpisodePrior(round(similarity_to_past, 4), round(pos_score, 4), round(neg_score, 4), round(final, 4), len(similar), reason)
        if self.verbose:
            print_block('EpisodeMemoryAdapter', [
                f'Matched prior episodes: {result.matched_episode_count}',
                f'Positive pattern score: {result.positive_pattern_score:.4f}',
                f'Negative pattern score: {result.negative_pattern_score:.4f}',
                f'Final episodic prior: {result.final_prior:.4f}',
                f'Reason: {result.reason}',
            ])
        return result

    def _compute_outcome(self, final_state: SearchState) -> float:
        coverage_avg = sum(final_state.coverage_scores.values()) / max(1, len(final_state.coverage_scores))
        outcome = 0.45 * coverage_avg + 0.20 * final_state.bridge_score + 0.20 * final_state.theme_score - 0.15 * final_state.redundancy_score
        if not final_state.feasible:
            outcome -= 0.25
        return round(max(-1.0, min(1.0, outcome)), 4)

    def update(self, ctx: QueryContext, final_state: SearchState, outcome: dict[str, Any] | None = None) -> None:
        retrieval_outcome = self._compute_outcome(final_state) if outcome is None else float(outcome.get('retrieval_outcome', self._compute_outcome(final_state)))
        selected_feature_payload = []
        for ev in final_state.selected:
            keys = self.build_feature_keys(ev, ctx, final_state)
            for key in keys:
                self.features.update(key, retrieval_outcome)
            selected_feature_payload.append({
                'evidence_features': keys,
                'retriever_source': ev.retriever_source,
                'theme_score': ev.score_theme,
            })
        record = EpisodeRecord(
            query_id=ctx.query_id,
            question=ctx.question,
            query_signature=ctx.query_signature,
            selected_evidence_features=selected_feature_payload,
            final_answer_score=float(outcome.get('final_answer_score', 0.0)) if outcome else 0.0,
            coverage_final=round(sum(final_state.coverage_scores.values()) / max(1, len(final_state.coverage_scores)), 4),
            bridge_final=round(final_state.bridge_score, 4),
            theme_final=round(final_state.theme_score, 4),
            notes={
                'retrieval_outcome': retrieval_outcome,
                'selected_count': len(final_state.selected),
                'feasible': final_state.feasible,
            },
        )
        self.episodes.save(record)
        if self.verbose:
            print_block('EpisodeMemoryAdapter Update', [
                f'Selected evidence items stored: {len(final_state.selected)}',
                f'Retrieval outcome written: {retrieval_outcome:.4f}',
                'Feature priors stored successfully',
            ])
