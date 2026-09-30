from __future__ import annotations

from ..schemas import EvidenceItem, QueryContext, SearchState, ThemeScore
from ..utils import print_block
from .theme_features import build_query_theme_profile, build_evidence_theme_profile, theme_similarity


class ThemeCalibrator:
    """
    Coverage-aware theme calibrator.

    Main changes:
    - theme is computed against still-uncovered units, not all units equally
    - support compatibility is based on top uncovered alignments, not a single max only
    - theme reward is reduced when evidence adds little marginal uncovered support
    - off-theme penalty can trigger even when gist similarity is decent but marginal support is weak
    """

    def __init__(
        self,
        support_aligner,
        alpha_t: float = 0.45,
        lambda_t: float = 0.85,
        gist_threshold: float = 0.12,
        verbose: bool = True,
        uncovered_threshold: float = 0.55,
        support_match_threshold: float = 0.45,
    ):
        self.support_aligner = support_aligner
        self.alpha_t = alpha_t
        self.lambda_t = lambda_t
        self.gist_threshold = gist_threshold
        self.verbose = verbose
        self.uncovered_threshold = uncovered_threshold
        self.support_match_threshold = support_match_threshold

    def _target_units(self, ctx: QueryContext, state: SearchState | None):
        if state is None:
            return ctx.support_units

        uncovered = [
            u for u in ctx.support_units
            if state.coverage_scores.get(u.unit_id, 0.0) < self.uncovered_threshold
        ]
        if not uncovered:
            return ctx.support_units

        hard_uncovered = [u for u in uncovered if u.must_cover]
        return hard_uncovered or uncovered

    def _support_scores(self, evidence: EvidenceItem, ctx: QueryContext, state: SearchState | None) -> list[tuple[object, float]]:
        units = self._target_units(ctx, state)
        pairs = []
        for u in units:
            sc = self.support_aligner.score(u, evidence, ctx)
            pairs.append((u, sc))
        pairs.sort(key=lambda x: x[1], reverse=True)
        return pairs

    def _support_compatibility(self, evidence: EvidenceItem, ctx: QueryContext, state: SearchState | None) -> float:
        pairs = self._support_scores(evidence, ctx, state)
        if not pairs:
            return 0.0

        # Use average of top-2 target unit matches instead of pure max
        top_scores = [sc for _, sc in pairs[:2]]
        return round(sum(top_scores) / len(top_scores), 4)

    def _marginal_support_gain(self, evidence: EvidenceItem, ctx: QueryContext, state: SearchState | None) -> float:
        pairs = self._support_scores(evidence, ctx, state)
        if not pairs:
            return 0.0

        units = [u for u, _ in pairs]
        total_weight = sum(u.weight for u in units) or 1.0

        gain = 0.0
        matched_count = 0
        for u, sc in pairs:
            if sc >= self.support_match_threshold:
                gain += u.weight * sc
                matched_count += 1

        weighted_gain = gain / total_weight
        count_bonus = min(1.0, matched_count / max(2, len(units)))
        return round(0.75 * weighted_gain + 0.25 * count_bonus, 4)

    def score(self, evidence: EvidenceItem, ctx: QueryContext, state: SearchState | None = None) -> ThemeScore:
        q_profile = build_query_theme_profile(ctx)
        e_profile = build_evidence_theme_profile(evidence)

        gist_sim = theme_similarity(q_profile, e_profile)
        support_compat = self._support_compatibility(evidence, ctx, state)
        marginal_gain = self._marginal_support_gain(evidence, ctx, state)

        # Penalize documents that look globally related but add weak uncovered support
        if gist_sim < self.gist_threshold:
            off_theme = (1.0 - gist_sim) * (1.0 - support_compat)
        else:
            weak_local = max(0.0, 0.35 - marginal_gain)
            off_theme = weak_local * (1.0 - support_compat)

        structural_score = max(support_compat, marginal_gain)

        final_score = round(
            max(
                0.0,
                self.alpha_t * gist_sim
                + (1.0 - self.alpha_t) * structural_score
                - self.lambda_t * off_theme,
            ),
            4,
        )

        if marginal_gain >= 0.45 and support_compat >= 0.5:
            reason = "theme-aligned and adds useful uncovered support"
        elif gist_sim >= self.gist_threshold and marginal_gain >= 0.25:
            reason = "globally aligned with moderate uncovered support gain"
        elif gist_sim >= self.gist_threshold:
            reason = "globally aligned but weak on uncovered support"
        else:
            reason = "weak global alignment; retained only for possible bridge value"

        result = ThemeScore(
            gist_similarity=round(gist_sim, 4),
            support_compatibility=round(support_compat, 4),
            off_theme_penalty=round(off_theme, 4),
            final_theme_score=final_score,
            reason=reason,
        )

        if self.verbose:
            lines = [
                f"Evidence: {evidence.evidence_id}",
                f"Gist similarity: {result.gist_similarity:.4f}",
                f"Support compatibility: {result.support_compatibility:.4f}",
                f"Marginal uncovered gain: {marginal_gain:.4f}",
                f"Off-theme penalty: {result.off_theme_penalty:.4f}",
                f"Final theme score: {result.final_theme_score:.4f}",
                f"Reason: {result.reason}",
            ]
            print_block("ThemeCalibrator", lines)

        return result