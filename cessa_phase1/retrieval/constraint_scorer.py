from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import combinations

from ..schemas import EvidenceItem, QueryContext, SearchState
from ..utils import print_block


class ConstraintScorer:
    def __init__(
        self,
        support_aligner,
        episode_adapter=None,
        max_evidence: int = 4,
        cover_threshold: float = 0.52,
        support_edge_threshold: float = 0.40,
        theme_floor: float = 0.05,
        score_weights: dict[str, float] | None = None,
        verbose: bool = True,
        soft_cover_threshold: float = 0.38,
        anchor_hit_threshold: float = 0.50,
        relation_hit_threshold: float = 0.67,
        bridge_hit_threshold: float = 0.50,
        chain_must_progress_threshold: float = 0.70,
        chain_soft_hit_threshold: float = 0.67,
        chain_hard_hit_threshold: float = 0.00,
        comparison_target_hit_threshold: float = 1.00,
        comparison_attribute_hit_threshold: float = 1.00,
        comparison_must_progress_threshold: float = 0.70,
        comparison_soft_hit_threshold: float = 0.75,
        simple_hard_hit_threshold: float = 0.60,
        simple_must_progress_threshold: float = 0.75,
    ):
        self.aligner = support_aligner
        self.episode_adapter = episode_adapter
        self.max_evidence = max_evidence
        self.cover_threshold = cover_threshold
        self.soft_cover_threshold = soft_cover_threshold
        self.support_edge_threshold = support_edge_threshold
        self.theme_floor = theme_floor
        self.verbose = verbose

        self.anchor_hit_threshold = anchor_hit_threshold
        self.relation_hit_threshold = relation_hit_threshold
        self.bridge_hit_threshold = bridge_hit_threshold

        self.chain_must_progress_threshold = chain_must_progress_threshold
        self.chain_soft_hit_threshold = chain_soft_hit_threshold
        self.chain_hard_hit_threshold = chain_hard_hit_threshold

        self.comparison_target_hit_threshold = comparison_target_hit_threshold
        self.comparison_attribute_hit_threshold = comparison_attribute_hit_threshold
        self.comparison_must_progress_threshold = comparison_must_progress_threshold
        self.comparison_soft_hit_threshold = comparison_soft_hit_threshold

        self.simple_hard_hit_threshold = simple_hard_hit_threshold
        self.simple_must_progress_threshold = simple_must_progress_threshold

        self.score_weights = score_weights or {
            "coverage": 1.0,
            "bridge": 0.8,
            "theme": 0.25,
            "episode": 0.20,
            "redundancy": 0.90,
            "cost": 0.12,
            "must_progress": 0.45,
            "marginal_gain": 0.70,
            "novelty": 0.35,
            "connectivity": 0.65,
        }

    def _unit_role(self, unit) -> str:
        return getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "")

    def _coverage_scores(
        self,
        selected: list[EvidenceItem],
        ctx: QueryContext,
    ) -> dict[str, float]:
        scores = {u.unit_id: 0.0 for u in ctx.support_units}

        for ev in selected:
            for u in ctx.support_units:
                scores[u.unit_id] = max(
                    scores[u.unit_id],
                    self.aligner.score(u, ev, ctx),
                )

        return scores

    def _weighted_coverage(
        self,
        coverage_scores: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        total_weight = sum(u.weight for u in ctx.support_units) or 1.0
        cov = sum(
            u.weight * coverage_scores.get(u.unit_id, 0.0)
            for u in ctx.support_units
        )
        return round(cov / total_weight, 4)

    def _must_units(self, ctx: QueryContext):
        return [u for u in ctx.support_units if u.must_cover]

    def _role_units(
        self,
        ctx: QueryContext,
        roles: set[str],
        must_only: bool = True,
    ):
        units = ctx.support_units

        if must_only:
            units = [u for u in units if u.must_cover]

        return [u for u in units if self._unit_role(u) in roles]

    def _must_cover_progress(
        self,
        coverage_scores: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        must_units = self._must_units(ctx)

        if not must_units:
            return 1.0

        total_weight = sum(u.weight for u in must_units) or 1.0
        prog = 0.0

        for u in must_units:
            score = coverage_scores.get(u.unit_id, 0.0)
            prog += u.weight * min(score / max(self.cover_threshold, 1e-8), 1.0)

        return round(prog / total_weight, 4)

    def _soft_hit_rate(
        self,
        coverage_scores: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        must_units = self._must_units(ctx)

        if not must_units:
            return 1.0

        soft_hits = sum(
            1
            for u in must_units
            if coverage_scores.get(u.unit_id, 0.0) >= self.soft_cover_threshold
        )

        return round(soft_hits / len(must_units), 4)

    def _hard_hit_rate(
        self,
        coverage_scores: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        must_units = self._must_units(ctx)

        if not must_units:
            return 1.0

        hard_hits = sum(
            1
            for u in must_units
            if coverage_scores.get(u.unit_id, 0.0) >= self.cover_threshold
        )

        return round(hard_hits / len(must_units), 4)

    def _role_hit_rate(
        self,
        coverage_scores: dict[str, float],
        ctx: QueryContext,
        roles: set[str],
        threshold: float | None = None,
        must_only: bool = True,
    ) -> float:
        threshold = self.soft_cover_threshold if threshold is None else threshold
        units = self._role_units(ctx, roles, must_only=must_only)

        if not units:
            return 1.0

        hits = sum(
            1
            for u in units
            if coverage_scores.get(u.unit_id, 0.0) >= threshold
        )

        return round(hits / len(units), 4)

    def _components(self, selected: list[EvidenceItem], ctx: QueryContext) -> int:
        unit_ids = [u.unit_id for u in ctx.support_units]

        if not unit_ids:
            return 0

        adj = {u: set() for u in unit_ids}

        for ev in selected:
            supported = [
                u.unit_id
                for u in ctx.support_units
                if self.aligner.score(u, ev, ctx) >= self.support_edge_threshold
            ]

            for a, b in combinations(supported, 2):
                adj[a].add(b)
                adj[b].add(a)

        seen = set()
        comps = 0

        for u in unit_ids:
            if u in seen:
                continue

            comps += 1
            stack = [u]

            while stack:
                cur = stack.pop()

                if cur in seen:
                    continue

                seen.add(cur)
                stack.extend(adj[cur] - seen)

        return comps

    def _theme_score(self, selected: list[EvidenceItem]) -> float:
        if not selected:
            return 0.0

        vals = [float(ev.score_theme) for ev in selected]
        return round(sum(vals) / len(vals), 4)

    def _episode_score(self, selected: list[EvidenceItem]) -> float:
        if not selected:
            return 0.0

        vals = [float(ev.score_episode) for ev in selected]
        return round(sum(vals) / len(vals), 4)

    def _theme_active(self, selected: list[EvidenceItem]) -> bool:
        return any(float(ev.score_theme) > 1e-8 for ev in selected)

    def _supported_unit_set(self, ev: EvidenceItem, ctx: QueryContext) -> set[str]:
        return {
            u.unit_id
            for u in ctx.support_units
            if self.aligner.score(u, ev, ctx) >= self.support_edge_threshold
        }

    def _redundancy(
        self,
        selected: list[EvidenceItem],
        coverage_scores: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        if len(selected) <= 1:
            return 0.0

        support_sets = [self._supported_unit_set(ev, ctx) for ev in selected]

        pair_scores = []

        for i in range(len(support_sets)):
            for j in range(i + 1, len(support_sets)):
                a = support_sets[i]
                b = support_sets[j]

                if not a and not b:
                    pair_scores.append(0.0)
                    continue

                inter = len(a & b)
                union = len(a | b) or 1
                pair_scores.append(inter / union)

        pair_overlap = sum(pair_scores) / max(1, len(pair_scores))

        support_counts = {u.unit_id: 0 for u in ctx.support_units}

        for sset in support_sets:
            for uid in sset:
                support_counts[uid] += 1

        oversat = 0.0

        for _, c in support_counts.items():
            if c > 1:
                oversat += min(1.0, (c - 1) / 2.0)

        oversat /= max(1, len(support_counts))

        return round(min(1.0, 0.6 * pair_overlap + 0.4 * oversat), 4)

    def _marginal_weighted_gain(
        self,
        cov_old: dict[str, float],
        cov_new: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        total_weight = sum(u.weight for u in ctx.support_units) or 1.0
        gain = 0.0

        for u in ctx.support_units:
            delta = max(
                0.0,
                cov_new.get(u.unit_id, 0.0) - cov_old.get(u.unit_id, 0.0),
            )
            gain += u.weight * delta

        return round(gain / total_weight, 4)

    def _novelty_score(
        self,
        new_selected: list[EvidenceItem],
        cov_old: dict[str, float],
        cov_new: dict[str, float],
        ctx: QueryContext,
    ) -> float:
        marginal = self._marginal_weighted_gain(cov_old, cov_new, ctx)
        redundancy = self._redundancy(new_selected, cov_new, ctx)

        return round(max(0.0, marginal - 0.5 * redundancy), 4)

    def _connectivity_bonus_enabled(self) -> bool:
        """
        Off by default.

        Enable with:
            RECOVER_CONNECTIVITY_BONUS=1

        Purpose:
        Reward candidate evidence whose document title is mentioned by already
        selected evidence. This helps multi-hop chains select linked second-hop
        pages instead of generic lexical near-miss pages.
        """
        import os
        return os.environ.get("RECOVER_CONNECTIVITY_BONUS", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _norm_text_for_connectivity(self, text: str) -> str:
        return " ".join(str(text or "").lower().strip().split())

    def _ev_title_for_connectivity(self, ev: EvidenceItem) -> str:
        meta = getattr(ev, "metadata", None) or {}
        return str(
            meta.get("title_clean")
            or meta.get("title")
            or getattr(ev, "source_doc_id", "")
            or getattr(ev, "evidence_id", "")
            or ""
        )

    def _ev_text_for_connectivity(self, ev: EvidenceItem) -> str:
        meta = getattr(ev, "metadata", None) or {}

        parts = [
            self._ev_title_for_connectivity(ev),
            str(getattr(ev, "text", "") or ""),
            str(getattr(ev, "content", "") or ""),
        ]

        for k in ("title", "title_clean", "doc_title", "source_title", "text", "content"):
            v = meta.get(k)
            if v:
                parts.append(str(v))

        return " ".join(parts)

    def _tokens_for_connectivity(self, text: str) -> set[str]:
        stop = {
            "the", "a", "an", "of", "in", "on", "for", "to", "by", "with",
            "and", "or", "is", "are", "was", "were", "film", "movie",
            "prince", "director", "person"
        }

        toks = []
        cur = []

        for ch in self._norm_text_for_connectivity(text):
            if ch.isalnum():
                cur.append(ch)
            else:
                if cur:
                    t = "".join(cur)
                    if len(t) > 2 and t not in stop:
                        toks.append(t)
                    cur = []

        if cur:
            t = "".join(cur)
            if len(t) > 2 and t not in stop:
                toks.append(t)

        return set(toks)

    def _title_is_mentioned(
        self,
        candidate_title: str,
        selected_text: str,
    ) -> bool:
        cand_n = self._norm_text_for_connectivity(candidate_title)
        text_n = self._norm_text_for_connectivity(selected_text)

        if not cand_n or not text_n:
            return False

        # Strict exact-title linking only.
        # The earlier token-overlap fallback produced false positives among
        # near-identical family/title pages, e.g., John V vs John VI.
        if len(cand_n) >= 4 and cand_n in text_n:
            return True

        return False


    def _candidate_bridge_support(
        self,
        cand: EvidenceItem,
        ctx: QueryContext,
    ) -> float:
        vals = []

        for u in ctx.support_units:
            role = self._unit_role(u)
            if role in {
                "bridge_requirement",
                "bridge_target",
                "comparison_attribute",
                "relation_step",
                "relation",
            }:
                vals.append(self.aligner.score(u, cand, ctx))

        return max(vals) if vals else 0.0

    def _connectivity_bonus(
        self,
        cand: EvidenceItem,
        ctx: QueryContext,
        prev_selected: list[EvidenceItem],
    ) -> float:
        if not self._connectivity_bonus_enabled():
            return 0.0

        if not prev_selected:
            return 0.0

        cand_title = self._ev_title_for_connectivity(cand)
        if not cand_title:
            return 0.0

        selected_text = " ".join(
            self._ev_text_for_connectivity(ev)
            for ev in prev_selected
        )

        if not self._title_is_mentioned(cand_title, selected_text):
            return 0.0

        bridge_support = self._candidate_bridge_support(cand, ctx)

        # Full bonus if it both connects to selected evidence and supports a
        # relation/bridge/comparison unit. Smaller bonus for pure title linkage.
        if bridge_support >= self.soft_cover_threshold:
            return 1.0

        # With conditional linked activation, pure title linkage should not
        # dominate final-state ranking. It is still a weak connectivity signal,
        # but not strong enough to displace structurally useful evidence.
        import os
        if os.environ.get("RECOVER_CONDITIONAL_LINKED", "0").lower() in {
            "1", "true", "yes", "on"
        }:
            return 0.20

        return 0.55



    def _dynamic_redundancy_enabled(self) -> bool:
        import os
        return os.environ.get("RECOVER_DYNAMIC_REDUNDANCY", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _gate_connectivity_by_coverage_enabled(self) -> bool:
        import os
        return os.environ.get("RECOVER_GATE_CONNECTIVITY_BY_COVERAGE", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _dynamic_redundancy_scale(self, must_progress: float) -> float:
        """
        Early in search, redundancy should not suppress potentially useful chain evidence.
        Once coverage is mostly satisfied, restore the normal redundancy penalty.
        """
        mp = float(must_progress or 0.0)
        if mp < 0.35:
            return 0.25
        if mp < 0.55:
            return 0.45
        if mp < 0.75:
            return 0.70
        return 1.00

    def _coverage_gated_connectivity(self, connectivity_bonus: float, must_progress: float) -> float:
        """
        Connectivity can be misleading when coverage is weak.
        Gate it until the candidate/state has meaningful support-unit coverage.
        """
        cb = float(connectivity_bonus or 0.0)
        mp = float(must_progress or 0.0)

        if mp < 0.35:
            return 0.0
        if mp < 0.55:
            return 0.35 * cb
        if mp < 0.70:
            return 0.65 * cb
        return cb


    def _answerability_state_bonus_enabled(self) -> bool:
        import os
        return os.environ.get("RECOVER_ANSWERABILITY_STATE_BONUS", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _answerability_state_weight(self) -> float:
        import os
        try:
            return float(os.environ.get("RECOVER_ANSWERABILITY_WEIGHT", "0.35"))
        except Exception:
            return 0.35

    def _ctx_question_for_answerability(self, ctx: QueryContext) -> str:
        for attr in ["question", "query", "original_question"]:
            v = str(getattr(ctx, attr, "") or "")
            if v:
                return v
        return ""

    def _selected_text_for_answerability(self, selected: list[EvidenceItem]) -> str:
        parts = []
        for ev in selected:
            title = ""
            body = ""

            try:
                title = self._ev_title_for_connectivity(ev)
            except Exception:
                title = str(getattr(ev, "title", "") or getattr(ev, "source_doc_id", "") or "")

            try:
                body = self._ev_text_for_connectivity(ev)
            except Exception:
                body = str(getattr(ev, "text", "") or "")

            parts.append(str(title))
            parts.append(str(body))

        return "\n".join(parts)

    def _answerability_state_bonus(self, ctx: QueryContext, selected: list[EvidenceItem]) -> float:
        """
        Lightweight state-level answerability bonus.

        This is not a reranker. It does not score relevance directly.
        It only checks whether the current evidence set contains answer-type
        signals compatible with the question.
        """
        import re

        if not selected:
            return 0.0

        q_raw = self._ctx_question_for_answerability(ctx)
        q = q_raw.lower()
        text = self._selected_text_for_answerability(selected)
        text_l = text.lower()

        score = 0.0

        # Give a tiny prior to reasonably sized evidence sets.
        # This helps avoid over-compact states that cause NOT_FOUND.
        if len(selected) >= 3:
            score += 0.05
        if len(selected) >= 4:
            score += 0.04

        # WHEN / date / year questions.
        if (
            re.search(r"\bwhen\b", q)
            or "what year" in q
            or "which year" in q
            or "date" in q
            or "born" in q
            or "founded" in q
            or "released" in q
            or "established" in q
            or "died" in q
        ):
            if re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", text):
                score += 0.28
            if re.search(
                r"\b(january|february|march|april|may|june|july|august|"
                r"september|october|november|december)\b",
                text_l,
            ):
                score += 0.16

        # HOW MANY / numeric questions.
        if (
            "how many" in q
            or "how much" in q
            or "number of" in q
            or "population" in q
            or "age" in q
            or "height" in q
            or "length" in q
            or "distance" in q
        ):
            if re.search(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", text):
                score += 0.30

        # WHERE / location questions.
        if (
            re.search(r"\bwhere\b", q)
            or "which country" in q
            or "what country" in q
            or "which city" in q
            or "what city" in q
            or "birthplace" in q
            or "located" in q
            or "headquartered" in q
        ):
            # Location proxy: "in Paris", "from France", comma-separated places,
            # or common geopolitical words.
            if re.search(r"\b(in|at|near|from|located in|based in)\s+[A-Z][A-Za-z]+", text):
                score += 0.20
            if "," in text:
                score += 0.08
            if any(w in text_l for w in [
                "city", "country", "province", "state", "county", "region",
                "capital", "municipality", "village", "town", "district",
            ]):
                score += 0.10

        # WHO / person questions.
        if (
            re.search(r"\bwho\b", q)
            or "author" in q
            or "director" in q
            or "actor" in q
            or "actress" in q
            or "founder" in q
            or "president" in q
            or "composer" in q
            or "producer" in q
            or "writer" in q
        ):
            if re.search(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b", text):
                score += 0.22

        # Which/what entity-title questions.
        if (
            re.search(r"\bwhich\b", q)
            or re.search(r"\bwhat\b", q)
        ):
            # Named title/entity clue.
            if re.search(r"\b[A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){1,5}\b", text):
                score += 0.10

        # Category questions.
        if (
            "language" in q
            or "nationality" in q
            or "genre" in q
            or "type of" in q
            or "kind of" in q
            or "category" in q
        ):
            if any(w in text_l for w in [
                "language", "english", "french", "german", "spanish", "italian",
                "american", "british", "canadian", "nationality", "genre",
                "type", "category", "style", "class", "family",
            ]):
                score += 0.20

        return round(max(0.0, min(1.0, score)), 4)


    def _learned_traj_scorer_enabled(self) -> bool:
        import os
        return os.environ.get("RECOVER_LEARNED_TRAJ_SCORER", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _learned_traj_weight(self) -> float:
        import os
        try:
            return float(os.environ.get("RECOVER_LEARNED_TRAJ_WEIGHT", "0.65"))
        except Exception:
            return 0.65

    def _learned_traj_ctx_question(self, ctx: QueryContext) -> str:
        for attr in ["question", "query", "original_question"]:
            v = str(getattr(ctx, attr, "") or "")
            if v:
                return v
        return ""

    def _learned_traj_ev_title(self, ev: EvidenceItem) -> str:
        for attr in ["title", "source_title", "doc_title", "document_title"]:
            v = getattr(ev, attr, None)
            if v:
                return str(v)

        meta = getattr(ev, "metadata", None) or {}
        if isinstance(meta, dict):
            for k in ["title", "source_title", "doc_title", "document_title"]:
                if meta.get(k):
                    return str(meta[k])

        return str(
            getattr(ev, "source_doc_id", None)
            or getattr(ev, "doc_id", None)
            or getattr(ev, "evidence_id", None)
            or ""
        )

    def _learned_traj_ev_id(self, ev: EvidenceItem) -> str:
        for attr in ["source_doc_id", "doc_id", "evidence_id", "id"]:
            v = getattr(ev, attr, None)
            if v:
                return str(v)
        return self._learned_traj_ev_title(ev)

    def _learned_traj_ev_text(self, ev: EvidenceItem) -> str:
        return str(getattr(ev, "text", "") or "")

    def _learned_traj_selected_text(self, selected: list[EvidenceItem] | None) -> str:
        """Concatenate selected evidence text for v2 trajectory scoring."""
        selected = list(selected or [])
        parts = []

        for ev in selected:
            title = self._learned_traj_ev_title(ev)
            text = self._learned_traj_ev_text(ev)
            item = (str(title or "") + ". " + str(text or "")).strip()
            if item:
                parts.append(item)

        joined = "\n".join(parts)
        # Match the training-time current evidence truncation scale.
        return joined[:2600]

    def _learned_traj_support_units_text(self, ctx: QueryContext) -> str:
        parts = []
        for u in list(getattr(ctx, "support_units", []) or []):
            role = str(getattr(u, "unit_role", None) or getattr(u, "unit_type", None) or "")
            text = str(
                getattr(u, "text", None)
                or getattr(u, "requirement", None)
                or getattr(u, "normalized_requirement", None)
                or getattr(u, "query", None)
                or ""
            )
            query = str(getattr(u, "query", "") or "")
            final_text = text or query
            if final_text:
                parts.append(f"role={role}: {final_text}")
        return "\n".join(parts)

    def _learned_traj_candidate_pool_size(self, ctx: QueryContext) -> int:
        for attr in ["raw_candidates", "candidates", "candidate_pool"]:
            v = getattr(ctx, attr, None)
            if isinstance(v, (list, tuple)):
                return len(v)
        return 0

    def _learned_traj_numeric_features(self, ev: EvidenceItem) -> dict[str, float]:
        out: dict[str, float] = {}

        for attr in [
            "score", "score_sparse", "score_semantic", "score_dense", "score_hybrid",
            "score_theme", "score_episode", "rank", "retrieval_rank",
        ]:
            try:
                out[attr] = float(getattr(ev, attr, 0.0) or 0.0)
            except Exception:
                out[attr] = 0.0

        meta = getattr(ev, "metadata", None) or {}
        if isinstance(meta, dict):
            import re
            for k, v in meta.items():
                if any(x in str(k).lower() for x in ["score", "rank"]):
                    try:
                        kk = "meta_" + re.sub(r"[^a-zA-Z0-9_]+", "_", str(k).lower())
                        out[kk] = float(v)
                    except Exception:
                        pass

        return out

    def _learned_traj_aligner_features(self, ctx: QueryContext, ev: EvidenceItem) -> dict[str, float]:
        from cessa_phase1.retrieval.learned_trajectory_scorer import sanitize_role

        vals = []
        role_max = {}

        for u in list(getattr(ctx, "support_units", []) or []):
            role = str(getattr(u, "unit_role", None) or getattr(u, "unit_type", None) or "unknown")
            try:
                sc = float(self.aligner.score(u, ev, ctx))
            except Exception:
                sc = 0.0

            vals.append(sc)
            key = sanitize_role(role)
            role_max[key] = max(role_max.get(key, 0.0), sc)

        out = {
            "aligner_max": max(vals) if vals else 0.0,
            "aligner_mean": sum(vals) / len(vals) if vals else 0.0,
        }
        out.update(role_max)
        return out

    def _learned_traj_candidate_score(
        self,
        ctx: QueryContext,
        ev: EvidenceItem,
        selected: list[EvidenceItem] | None = None,
    ) -> float:
        """
        Score a candidate as the next evidence item conditioned on the current
        selected evidence set. This is the v2 trajectory-use path.
        """
        try:
            from cessa_phase1.retrieval.learned_trajectory_scorer import get_global_trajectory_scorer

            selected = list(selected or [])
            scorer = get_global_trajectory_scorer()

            features = {}
            features.update(self._learned_traj_aligner_features(ctx, ev))
            features.update(self._learned_traj_numeric_features(ev))

            current_size = len(selected)
            num_support_units = len(list(getattr(ctx, "support_units", []) or []))

            # Training-time v2 features used these names.
            features["step_idx"] = float(current_size)
            features["n_selected"] = float(current_size)
            features["n_gold_total"] = float(num_support_units)
            features["n_missing"] = float(max(num_support_units - current_size, 0))
            features["candidate_pool_size"] = float(self._learned_traj_candidate_pool_size(ctx))

            current_doc_ids = [self._learned_traj_ev_id(x) for x in selected]
            current_evidence_text = self._learned_traj_selected_text(selected)

            return scorer.score(
                question=self._learned_traj_ctx_question(ctx),
                support_units_text=self._learned_traj_support_units_text(ctx),
                candidate_title=self._learned_traj_ev_title(ev),
                candidate_text=self._learned_traj_ev_text(ev),
                features=features,
                current_doc_ids=current_doc_ids,
                current_evidence_text=current_evidence_text,
                current_size=current_size,
                candidate_pool_size=self._learned_traj_candidate_pool_size(ctx),
                num_support_units=num_support_units,
            )
        except Exception:
            return 0.0

    def _learned_traj_state_bonus(self, ctx: QueryContext, selected: list[EvidenceItem]) -> float:
        if not selected:
            return 0.0

        scores = []
        prefix = []

        # Score each selected item as if it were selected next from its prefix.
        for ev in selected:
            sc = self._learned_traj_candidate_score(ctx, ev, selected=prefix)
            scores.append(float(sc))
            prefix.append(ev)

        scores = [float(s) for s in scores if s is not None]

        if not scores:
            return 0.0

        mean_score = sum(scores) / len(scores)
        max_score = max(scores)

        return round(0.70 * mean_score + 0.30 * max_score, 4)

    def state_value(self, ctx: QueryContext, state: SearchState) -> float:
        cov = self._weighted_coverage(state.coverage_scores, ctx)
        must_prog = self._must_cover_progress(state.coverage_scores, ctx)
        red_penalty = state.redundancy_score
        marginal_gain = float((state.notes or {}).get("marginal_weighted_gain", 0.0))
        novelty_score = float((state.notes or {}).get("novelty_score", 0.0))
        connectivity_bonus = float((state.notes or {}).get("connectivity_bonus", 0.0))

        if self._dynamic_redundancy_enabled():
            red_penalty = red_penalty * self._dynamic_redundancy_scale(must_prog)

        if self._gate_connectivity_by_coverage_enabled():
            connectivity_bonus = self._coverage_gated_connectivity(connectivity_bonus, must_prog)


        answerability_bonus = 0.0
        if self._answerability_state_bonus_enabled():
            answerability_bonus = self._answerability_state_bonus(ctx, state.selected)


        learned_traj_bonus = 0.0
        if self._learned_traj_scorer_enabled():
            import os
            use_next = os.environ.get("RECOVER_LEARNED_TRAJ_USE_NEXT", "0").lower() in {
                "1", "true", "yes", "on"
            }
            if use_next:
                learned_traj_bonus = float((state.notes or {}).get("learned_traj_next_score", 0.0) or 0.0)
            else:
                learned_traj_bonus = self._learned_traj_state_bonus(ctx, state.selected)

        sw = self.score_weights

        value = (
            sw.get("coverage", 1.0) * cov
            + sw.get("must_progress", 0.45) * must_prog
            + sw.get("bridge", 0.8) * state.bridge_score
            + sw.get("theme", 0.25) * state.theme_score
            + sw.get("episode", 0.20) * state.episodic_score
            + sw.get("marginal_gain", 0.70) * marginal_gain
            + sw.get("novelty", 0.35) * novelty_score
            + sw.get("connectivity", 0.0) * connectivity_bonus
            + sw.get("learned_traj", self._learned_traj_weight()) * learned_traj_bonus
            + sw.get("answerability", self._answerability_state_weight()) * answerability_bonus
            - sw.get("redundancy", 0.90) * red_penalty
            - sw.get("cost", 0.12) * state.total_cost
        )

        return round(value, 4)

    def check_feasible(
        self,
        ctx: QueryContext,
        state: SearchState,
        final: bool = False,
    ) -> bool:
        if state.total_cost > self.max_evidence:
            return False

        if final and self._theme_active(state.selected) and state.theme_score < self.theme_floor:
            return False

        if not final:
            return True

        cov = state.coverage_scores

        must_progress = self._must_cover_progress(cov, ctx)
        soft_hit_rate = self._soft_hit_rate(cov, ctx)
        hard_hit_rate = self._hard_hit_rate(cov, ctx)

        anchor_hit = self._role_hit_rate(
            cov,
            ctx,
            {"anchor"},
            threshold=self.soft_cover_threshold,
        )

        relation_hit = self._role_hit_rate(
            cov,
            ctx,
            {"relation_step", "relation"},
            threshold=self.soft_cover_threshold,
        )

        bridge_hit = self._role_hit_rate(
            cov,
            ctx,
            {"bridge_requirement", "bridge_target"},
            threshold=self.soft_cover_threshold,
        )

        comparison_target_hit = self._role_hit_rate(
            cov,
            ctx,
            {"comparison_target"},
            threshold=self.soft_cover_threshold,
        )

        comparison_attribute_hit = self._role_hit_rate(
            cov,
            ctx,
            {"comparison_attribute"},
            threshold=self.soft_cover_threshold,
        )

        has_comparison = bool(
            self._role_units(ctx, {"comparison_target"}, must_only=True)
            or self._role_units(ctx, {"comparison_attribute"}, must_only=True)
        )

        has_chain = bool(
            self._role_units(ctx, {"relation_step", "relation"}, must_only=True)
        )

        has_bridge = bool(
            self._role_units(ctx, {"bridge_requirement", "bridge_target"}, must_only=True)
        )

        if has_comparison:
            return (
                comparison_target_hit >= self.comparison_target_hit_threshold
                and comparison_attribute_hit >= self.comparison_attribute_hit_threshold
                and must_progress >= self.comparison_must_progress_threshold
                and soft_hit_rate >= self.comparison_soft_hit_threshold
            )

        if has_chain:
            if anchor_hit < self.anchor_hit_threshold:
                return False

            if relation_hit < self.relation_hit_threshold:
                return False

            if has_bridge and bridge_hit < self.bridge_hit_threshold:
                return False

            return (
                must_progress >= self.chain_must_progress_threshold
                and soft_hit_rate >= self.chain_soft_hit_threshold
                and hard_hit_rate >= self.chain_hard_hit_threshold
            )

        return (
            hard_hit_rate >= self.simple_hard_hit_threshold
            and must_progress >= self.simple_must_progress_threshold
        )

    def expand_state(
        self,
        evidence: EvidenceItem,
        ctx: QueryContext,
        state: SearchState,
    ) -> SearchState:
        cand = replace(evidence, metadata=deepcopy(evidence.metadata or {}))

        if self.episode_adapter is not None:
            prior = self.episode_adapter.prior(cand, ctx, state)
            cand.score_episode = prior.final_prior
            cand.metadata["episode_reason"] = prior.reason
            cand.metadata["matched_episode_count"] = prior.matched_episode_count

        new_selected = state.selected + [cand]

        cov_old = state.coverage_scores or {
            u.unit_id: 0.0 for u in ctx.support_units
        }

        cov_new = self._coverage_scores(new_selected, ctx)

        comps_old = state.support_graph_components if state.selected else len(ctx.support_units)
        comps_new = self._components(new_selected, ctx)
        bridge_delta = max(0, comps_old - comps_new)

        supported = [
            u.unit_id
            for u in ctx.support_units
            if self.aligner.score(u, cand, ctx) >= self.support_edge_threshold
        ]

        bridge_multi = (
            min(1.0, len(set(supported)) / max(2, len(ctx.support_units)))
            if supported
            else 0.0
        )

        bridge_score = min(
            1.0,
            round(state.bridge_score + 0.6 * bridge_delta + 0.4 * bridge_multi, 4),
        )

        theme_score = self._theme_score(new_selected)
        episodic_score = self._episode_score(new_selected)
        redundancy = self._redundancy(new_selected, cov_new, ctx)
        marginal_gain = self._marginal_weighted_gain(cov_old, cov_new, ctx)
        novelty_score = self._novelty_score(new_selected, cov_old, cov_new, ctx)
        connectivity_bonus = self._connectivity_bonus(cand, ctx, state.selected)

        notes = {
            "coverage_gain": round(sum(cov_new.values()) - sum(cov_old.values()), 4),
            "marginal_weighted_gain": marginal_gain,
            "novelty_score": novelty_score,
            "connectivity_bonus": connectivity_bonus,
            "learned_traj_next_score": (
                self._learned_traj_candidate_score(ctx, cand, selected=state.selected)
                if self._learned_traj_scorer_enabled()
                else 0.0
            ),
            "bridge_delta": bridge_delta,
            "added_evidence": cand.evidence_id,
            "evidence_theme": float(cand.score_theme),
            "evidence_episode": float(cand.score_episode),
            "must_progress": self._must_cover_progress(cov_new, ctx),
            "soft_hit_rate": self._soft_hit_rate(cov_new, ctx),
            "hard_hit_rate": self._hard_hit_rate(cov_new, ctx),
            "anchor_hit": self._role_hit_rate(cov_new, ctx, {"anchor"}),
            "relation_hit": self._role_hit_rate(cov_new, ctx, {"relation_step", "relation"}),
            "bridge_hit": self._role_hit_rate(cov_new, ctx, {"bridge_requirement", "bridge_target"}),
            "comparison_target_hit": self._role_hit_rate(cov_new, ctx, {"comparison_target"}),
            "comparison_attribute_hit": self._role_hit_rate(cov_new, ctx, {"comparison_attribute"}),
            "supported_units": supported,
        }

        new_state = SearchState(
            selected=new_selected,
            coverage_scores=cov_new,
            support_graph_components=comps_new,
            bridge_score=bridge_score,
            theme_score=theme_score,
            episodic_score=episodic_score,
            redundancy_score=redundancy,
            total_cost=float(len(new_selected)),
            feasible=True,
            notes=notes,
        )

        new_state.feasible = self.check_feasible(ctx, new_state, final=False)
        new_state.state_value = self.state_value(ctx, new_state)

        if self.verbose:
            lines = [
                f"Added evidence: {cand.evidence_id}",
                f"Coverage gain: {new_state.notes['coverage_gain']:.4f}",
                f"Marginal weighted gain: {marginal_gain:.4f}",
                f"Novelty score: {novelty_score:.4f}",
                f"Connectivity bonus: {connectivity_bonus:.4f}",
                f"Components: {comps_old} -> {comps_new}",
                f"Bridge score: {bridge_score:.4f}",
                f"Theme score: {theme_score:.4f}",
                f"Episodic score: {episodic_score:.4f}",
                f"Redundancy: {redundancy:.4f}",
                f"Must progress: {new_state.notes['must_progress']:.4f}",
                f"Soft hit rate: {new_state.notes['soft_hit_rate']:.4f}",
                f"Hard hit rate: {new_state.notes['hard_hit_rate']:.4f}",
                f"Anchor hit: {new_state.notes['anchor_hit']:.4f}",
                f"Relation hit: {new_state.notes['relation_hit']:.4f}",
                f"Bridge hit: {new_state.notes['bridge_hit']:.4f}",
                f"Comparison target hit: {new_state.notes['comparison_target_hit']:.4f}",
                f"Comparison attribute hit: {new_state.notes['comparison_attribute_hit']:.4f}",
                f"Supported units: {supported}",
                f"State value: {new_state.state_value:.4f}",
                f"Feasible: {new_state.feasible}",
            ]

            print_block("ConstraintScorer", lines)

        return new_state


# --- RECOVER candidate survival gate integration v1 ---
try:
    _RECOVER_ORIG_EXPAND_STATE_FOR_SURVIVAL
except NameError:
    _RECOVER_ORIG_EXPAND_STATE_FOR_SURVIVAL = ConstraintScorer.expand_state

    def _recover_expand_state_with_candidate_survival(self, ev, ctx, state):
        import os as _recover_os

        new_state = _RECOVER_ORIG_EXPAND_STATE_FOR_SURVIVAL(self, ev, ctx, state)

        enabled = str(_recover_os.getenv("RECOVER_CANDIDATE_SURVIVAL_GATE", "0")).lower()
        if enabled not in {"1", "true", "yes", "on"}:
            return new_state

        try:
            if not hasattr(self, "_recover_candidate_survival_gate"):
                from .candidate_survival_gate import CandidateSurvivalGate

                gate_path = _recover_os.getenv("RECOVER_CANDIDATE_SURVIVAL_GATE_PATH", "").strip()
                if not gate_path:
                    raise RuntimeError("RECOVER_CANDIDATE_SURVIVAL_GATE_PATH is not set")

                self._recover_candidate_survival_gate = CandidateSurvivalGate.load(gate_path)

            surv_score = float(self._recover_candidate_survival_gate.score(ctx, state, ev))
            surv_weight = float(_recover_os.getenv("RECOVER_CANDIDATE_SURVIVAL_WEIGHT", "0.10"))
            bonus = surv_weight * surv_score

            notes = getattr(new_state, "notes", None)
            if isinstance(notes, dict):
                notes = dict(notes)
            else:
                notes = {}

            notes["candidate_survival_score"] = surv_score
            notes["candidate_survival_weight"] = surv_weight
            notes["candidate_survival_bonus"] = bonus

            old_value = float(getattr(new_state, "state_value", 0.0) or 0.0)
            new_value = old_value + bonus

            # Mutable state case.
            try:
                setattr(new_state, "notes", notes)
                setattr(new_state, "state_value", new_value)
                return new_state
            except Exception:
                pass

            # Dataclass frozen/immutable state case.
            try:
                from dataclasses import replace
                return replace(new_state, notes=notes, state_value=new_value)
            except Exception:
                pass

            # Namedtuple-style fallback.
            try:
                return new_state._replace(notes=notes, state_value=new_value)
            except Exception:
                pass

            return new_state

        except Exception as exc:
            if str(_recover_os.getenv("RECOVER_CANDIDATE_SURVIVAL_FAIL_HARD", "0")).lower() in {"1", "true", "yes", "on"}:
                raise
            try:
                notes = getattr(new_state, "notes", None)
                if isinstance(notes, dict):
                    notes["candidate_survival_error"] = str(exc)[:300]
            except Exception:
                pass
            return new_state

    ConstraintScorer.expand_state = _recover_expand_state_with_candidate_survival
# --- end RECOVER candidate survival gate integration v1 ---


# -------------------------------------------------------------------------
# RECOVER active question-style state scoring experiment v2
# -------------------------------------------------------------------------
# Default behavior is unchanged unless:
#
#   RECOVER_ACTIVE_QSTYLE_SCORE=1
#
# Motivation:
# Current experiments disable theme and episode, so this score uses only
# active evidence-selection signals:
#   coverage, must-progress, bridge/relation progress,
#   learned trajectory score, redundancy penalty, cost penalty.
#
# It also adapts the state score to question style:
#   who/where/when/which, what/how, yes-no/comparison, bridge-description.
# -------------------------------------------------------------------------

try:
    _RECOVER_ORIG_STATE_VALUE_ACTIVE_QSTYLE_V2
except NameError:
    import os as _recover_qstyle_os
    import re as _recover_qstyle_re

    _RECOVER_ORIG_STATE_VALUE_ACTIVE_QSTYLE_V2 = ConstraintScorer.state_value

    def _recover_qstyle_v2(question: str) -> str:
        q = str(question or "").lower().strip()

        if q.startswith(("are ", "is ", "was ", "were ", "do ", "does ", "did ")):
            return "yes_no_or_comparison"

        if q.startswith("who "):
            return "who"
        if q.startswith("where "):
            return "where"
        if q.startswith("when "):
            return "when"
        if q.startswith("which "):
            return "which"
        if q.startswith("how "):
            return "how"
        if q.startswith("what "):
            return "what"

        # Common Hotpot/MuSiQue bridge phrasing:
        # "The director of X ...", "The author of Y ...", etc.
        if _recover_qstyle_re.search(r"\b(the|a|an)\s+.+\s+of\s+.+", q):
            return "bridge_description"

        return "other"

    def _recover_env_float_v2(name: str, default: float) -> float:
        val = _recover_qstyle_os.environ.get(name, "").strip()
        if not val:
            return float(default)
        try:
            return float(val)
        except Exception:
            return float(default)

    def _recover_learned_score_v2(self, ctx, state) -> float:
        try:
            if not self._learned_traj_scorer_enabled():
                return 0.0

            use_next = _recover_qstyle_os.environ.get(
                "RECOVER_LEARNED_TRAJ_USE_NEXT", "0"
            ).lower() in {"1", "true", "yes", "on"}

            if use_next:
                return float((state.notes or {}).get("learned_traj_next_score", 0.0) or 0.0)

            return float(self._learned_traj_state_bonus(ctx, state.selected))
        except Exception:
            return 0.0

    def _recover_active_qstyle_state_value_v2(self, ctx, state) -> float:
        enabled = _recover_qstyle_os.environ.get(
            "RECOVER_ACTIVE_QSTYLE_SCORE", "0"
        ).lower() in {"1", "true", "yes", "on"}

        if not enabled:
            return _RECOVER_ORIG_STATE_VALUE_ACTIVE_QSTYLE_V2(self, ctx, state)

        style = _recover_qstyle_v2(getattr(ctx, "question", ""))

        cov = float(self._weighted_coverage(state.coverage_scores, ctx))
        must = float(self._must_cover_progress(state.coverage_scores, ctx))
        bridge = float(getattr(state, "bridge_score", 0.0) or 0.0)
        red = float(getattr(state, "redundancy_score", 0.0) or 0.0)
        cost = float(getattr(state, "total_cost", 0.0) or 0.0)
        learned = _recover_learned_score_v2(self, ctx, state)

        # Base active score.
        # No theme. No episode. No answer-stage signal.
        w_cov = _recover_env_float_v2("RECOVER_QSTYLE_W_COV", 1.00)
        w_must = _recover_env_float_v2("RECOVER_QSTYLE_W_MUST", 0.60)
        w_bridge = _recover_env_float_v2("RECOVER_QSTYLE_W_BRIDGE", 0.25)
        w_learned = _recover_env_float_v2("RECOVER_QSTYLE_W_LEARNED", 0.35)
        w_red = _recover_env_float_v2("RECOVER_QSTYLE_W_RED", 0.22)
        w_cost = _recover_env_float_v2("RECOVER_QSTYLE_W_COST", 0.04)

        value = (
            w_cov * cov
            + w_must * must
            + w_bridge * bridge
            + w_learned * learned
            - w_red * red
            - w_cost * cost
        )

        # Question-style guidance.
        # These are deliberately small adjustments.
        # We do not want style to dominate the learned/evidence score.
        if style == "yes_no_or_comparison":
            # Need enough evidence to verify both sides.
            value += 0.25 * must
            value += 0.10 * bridge
            value -= 0.06 * red

        elif style == "bridge_description":
            # Need chain progress and learned trajectory confidence.
            value += 0.18 * bridge
            value += 0.10 * learned

        elif style in {"who", "where", "when", "which"}:
            # Entity/date/location answers benefit from answer-bearing evidence.
            value += 0.12 * learned
            value += 0.06 * cov

        elif style in {"what", "how"}:
            # Broader descriptive questions should avoid noisy expansion.
            value += 0.08 * cov
            value -= 0.04 * cost

        # Store style for debugging, if possible.
        try:
            if getattr(state, "notes", None) is not None:
                state.notes["qstyle_v2"] = style
                state.notes["active_qstyle_score_v2"] = round(float(value), 4)
        except Exception:
            pass

        return round(float(value), 4)

    ConstraintScorer.state_value = _recover_active_qstyle_state_value_v2
