from __future__ import annotations

from ..schemas import QueryContext, SearchState
from ..utils import print_block
from .search_trace import SearchTraceLogger


class ConstraintAwareBeamSearch:
    """
    Role-aware beam search for CARE-Core.

    Main changes:
    - understands new SupportUnit roles:
      anchor, relation_step, bridge_requirement,
      comparison_target, comparison_attribute
    - does not stop at the first barely feasible state
    - ranks final states by role completeness, coverage, bridge score,
      low redundancy, and state value
    - explores more than beam_size + 2 candidates when candidate_top_k is larger
    """

    def __init__(
        self,
        candidate_generator,
        scorer,
        beam_size: int = 4,
        max_steps: int = 4,
        candidate_top_k: int = 6,
        verbose: bool = True,
        trace_logger: SearchTraceLogger | None = None,
        min_stop_step: int = 2,
        early_stop_final: bool = False,
    ):
        self.generator = candidate_generator
        self.scorer = scorer
        self.beam_size = beam_size
        self.max_steps = max_steps
        self.candidate_top_k = candidate_top_k
        self.verbose = verbose
        self.trace_logger = trace_logger or SearchTraceLogger()
        self.min_stop_step = min_stop_step
        self.early_stop_final = early_stop_final

    # ------------------------------------------------------------------
    # state helpers
    # ------------------------------------------------------------------

    def _empty_state(self, ctx: QueryContext) -> SearchState:
        return SearchState(
            selected=[],
            coverage_scores={u.unit_id: 0.0 for u in ctx.support_units},
            support_graph_components=len(ctx.support_units),
            bridge_score=0.0,
            theme_score=0.0,
            episodic_score=0.0,
            redundancy_score=0.0,
            total_cost=0.0,
            feasible=True,
            state_value=0.0,
        )

    def _unit_role(self, unit) -> str:
        return getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "")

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

    def _note(self, state: SearchState, key: str, default: float = 0.0) -> float:
        return float((state.notes or {}).get(key, default))

    def _must_progress(self, state: SearchState) -> float:
        return self._note(state, "must_progress", 0.0)

    def _soft_hit_rate(self, state: SearchState) -> float:
        return self._note(state, "soft_hit_rate", 0.0)

    def _hard_hit_rate(self, state: SearchState) -> float:
        return self._note(state, "hard_hit_rate", 0.0)

    def _anchor_hit(self, state: SearchState) -> float:
        return self._note(state, "anchor_hit", 0.0)

    def _relation_hit(self, state: SearchState) -> float:
        return self._note(state, "relation_hit", 0.0)

    def _bridge_hit(self, state: SearchState) -> float:
        return self._note(state, "bridge_hit", 0.0)

    def _comparison_target_hit(self, state: SearchState) -> float:
        return self._note(state, "comparison_target_hit", 1.0)

    def _comparison_attribute_hit(self, state: SearchState) -> float:
        return self._note(state, "comparison_attribute_hit", 1.0)

    def _avg_coverage(self, state: SearchState) -> float:
        if not state.coverage_scores:
            return 0.0
        return sum(state.coverage_scores.values()) / max(1, len(state.coverage_scores))

    def _role_completeness(self, ctx: QueryContext, state: SearchState) -> float:
        """
        Average only roles that actually exist in the question.
        This avoids meaningless comparison_hit=1.0 for non-comparison questions.
        """
        vals = []

        if self._role_units(ctx, {"anchor"}, must_only=True):
            vals.append(self._anchor_hit(state))

        if self._role_units(ctx, {"relation_step", "relation"}, must_only=True):
            vals.append(self._relation_hit(state))

        if self._role_units(ctx, {"bridge_requirement", "bridge_target"}, must_only=True):
            vals.append(self._bridge_hit(state))

        if self._role_units(ctx, {"comparison_target"}, must_only=True):
            vals.append(self._comparison_target_hit(state))

        if self._role_units(ctx, {"comparison_attribute"}, must_only=True):
            vals.append(self._comparison_attribute_hit(state))

        if not vals:
            return self._soft_hit_rate(state)

        return sum(vals) / len(vals)

    def _min_unique_docs_enabled(self) -> bool:
        """Enable minimum unique-document evidence constraint by environment variable."""
        import os
        return os.environ.get("RECOVER_MIN_UNIQUE_DOCS", "0").lower() in {"1", "true", "yes", "on"}


    def _doc_key(self, ev) -> str:
        """Document-level key used to count unique selected evidence documents."""
        meta = getattr(ev, "metadata", None) or {}
        key = (
            meta.get("title_clean")
            or meta.get("title")
            or getattr(ev, "source_doc_id", "")
            or getattr(ev, "evidence_id", "")
        )
        return " ".join(str(key or "").lower().strip().split())


    def _selected_doc_keys(self, state: SearchState) -> set[str]:
        keys = set()
        for ev in list(getattr(state, "selected", []) or []):
            k = self._doc_key(ev)
            if k:
                keys.add(k)
        return keys


    def _candidate_doc_key(self, ev) -> str:
        return self._doc_key(ev)


    def _unique_selected_doc_count(self, state: SearchState) -> int:
        keys = []
        for ev in list(getattr(state, "selected", []) or []):
            k = self._doc_key(ev)
            if k:
                keys.append(k)
        return len(set(keys))


    def _uncovered_completion_enabled(self) -> bool:
        """Enable selective completion only when uncovered support units remain."""
        import os
        return os.environ.get("RECOVER_UNCOVERED_COMPLETION", "0").lower() in {"1", "true", "yes", "on"}


    def _title_aware_completion_enabled(self) -> bool:
        """Enable title-aware selective evidence completion."""
        import os
        return os.environ.get("RECOVER_TITLE_AWARE_COMPLETION", "0").lower() in {"1", "true", "yes", "on"}


    def _obj_get(self, obj, key: str, default=None):
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)


    def _completion_norm(self, x) -> str:
        return " ".join(str(x or "").lower().strip().split())


    def _completion_tokens(self, x):
        stop = {
            "the", "a", "an", "of", "in", "on", "for", "to", "by", "with",
            "and", "or", "is", "are", "was", "were", "who", "what", "which",
            "where", "when", "did", "does", "do", "from", "same", "both",
            "film", "movie", "album", "series", "book"
        }
        text = self._completion_norm(x)
        toks = []
        cur = []
        for ch in text:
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


    def _ctx_support_units_for_completion(self, ctx):
        """Best-effort access to support units from QueryContext without assuming one schema."""
        for attr in ("support_units", "requirements", "units", "support_requirements"):
            val = getattr(ctx, attr, None)
            if val:
                return list(val)
        return []


    def _hard_units_for_completion(self, ctx):
        units = self._ctx_support_units_for_completion(ctx)
        hard_roles = {
            "anchor",
            "relation_step",
            "bridge_requirement",
            "comparison_target",
            "comparison_attribute",
            "constraint",
        }

        hard = []
        for u in units:
            role = self._obj_get(u, "role", self._obj_get(u, "unit_role", ""))
            role = str(role or "").lower()
            must_cover = bool(self._obj_get(u, "must_cover", False))

            # Exclude generic answer type unless explicitly must-cover.
            if role == "answer_type" and not must_cover:
                continue

            if must_cover or role in hard_roles:
                hard.append(u)

        return hard


    def _evidence_title_for_completion(self, ev) -> str:
        """Best-effort evidence document title only."""
        parts = []

        meta = getattr(ev, "metadata", None) or {}
        if isinstance(meta, dict):
            for k in (
                "title_clean",
                "title",
                "doc_title",
                "document_title",
                "source_title",
            ):
                v = meta.get(k)
                if v:
                    parts.append(str(v))

        for attr in ("title", "source_doc_id", "doc_id", "evidence_id"):
            v = getattr(ev, attr, None)
            if v:
                parts.append(str(v))

        return " ".join(parts)


    def _evidence_text_for_completion(self, ev) -> str:
        parts = []

        for attr in ("text", "content", "passage", "body", "title", "source_doc_id", "evidence_id"):
            v = getattr(ev, attr, None)
            if v:
                parts.append(str(v))

        meta = getattr(ev, "metadata", None) or {}
        if isinstance(meta, dict):
            for k in (
                "title",
                "title_clean",
                "doc_title",
                "document_title",
                "source_title",
                "passage_text",
                "text",
                "content",
            ):
                v = meta.get(k)
                if v:
                    parts.append(str(v))

        return " ".join(parts)


    def _unit_text_for_completion(self, unit) -> str:
        vals = []
        for k in ("query_text", "query", "text", "description"):
            v = self._obj_get(unit, k, None)
            if v:
                vals.append(str(v))
        return " ".join(vals)


    def _evidence_covers_unit_for_completion(self, ev, unit) -> bool:
        """
        Title-aware coverage used only for selective completion.

        For entity-like units, use document title matching, not full passage text.
        This prevents one passage from being treated as covering both hops simply
        because it mentions many words in the question.
        """
        role = str(self._obj_get(unit, "role", self._obj_get(unit, "unit_role", "")) or "").lower()

        unit_text = self._completion_norm(self._unit_text_for_completion(unit))
        unit_query = self._completion_norm(
            self._obj_get(unit, "query_text", self._obj_get(unit, "query", ""))
        )

        if not unit_text and not unit_query:
            return False

        title_text = self._completion_norm(self._evidence_title_for_completion(ev))
        full_text = self._completion_norm(self._evidence_text_for_completion(ev))

        entity_roles = {"anchor", "comparison_target"}

        # Entity-like units should be covered by the document title.
        if role in entity_roles:
            target_texts = [x for x in [unit_query, unit_text] if x]
            for t in target_texts:
                if t and title_text and (t in title_text or title_text in t):
                    return True

            unit_toks = self._completion_tokens(unit_query or unit_text)
            title_toks = self._completion_tokens(title_text)

            if not unit_toks or not title_toks:
                return False

            overlap = len(unit_toks & title_toks)
            ratio = overlap / max(1, len(unit_toks))

            return overlap >= 1 and ratio >= 0.50

        # For bridge/relation units, full text can be used, but keep it conservative.
        target_text = unit_query or unit_text
        if target_text and full_text and target_text in full_text:
            return True

        unit_toks = self._completion_tokens(target_text)
        ev_toks = self._completion_tokens(full_text)

        if not unit_toks or not ev_toks:
            return False

        overlap = len(unit_toks & ev_toks)
        ratio = overlap / max(1, len(unit_toks))

        if role in {"bridge_requirement", "relation_step", "comparison_attribute", "constraint"}:
            return overlap >= 2 and ratio >= 0.50

        return overlap >= 1 and ratio >= 0.50


    def _uncovered_units_for_completion(self, ctx, state):
        selected = list(getattr(state, "selected", []) or [])
        hard_units = self._hard_units_for_completion(ctx)

        uncovered = []
        for u in hard_units:
            covered = any(self._evidence_covers_unit_for_completion(ev, u) for ev in selected)
            if not covered:
                uncovered.append(u)

        return uncovered


    def _needs_uncovered_completion(self, ctx, state) -> bool:
        """
        Require another unique document only when the current one-document final
        leaves title-like evidence requirements uncovered.
        """
        if not (self._uncovered_completion_enabled() or self._title_aware_completion_enabled()):
            return False

        selected = list(getattr(state, "selected", []) or [])
        if not selected:
            return False

        unique_docs = self._unique_selected_doc_count(state) if hasattr(self, "_unique_selected_doc_count") else len(selected)

        # Only intervene for one-document finals.
        if unique_docs >= 2:
            return False

        hard_units = self._hard_units_for_completion(ctx)
        if len(hard_units) < 2:
            return False

        def role_of(u):
            return str(self._obj_get(u, "role", self._obj_get(u, "unit_role", "")) or "").lower()

        entity_units = [u for u in hard_units if role_of(u) in {"anchor", "comparison_target"}]
        comparison_targets = [u for u in hard_units if role_of(u) == "comparison_target"]
        bridge_units = [u for u in hard_units if role_of(u) == "bridge_requirement"]

        uncovered_entity_units = []
        for u in entity_units:
            if not any(self._evidence_covers_unit_for_completion(ev, u) for ev in selected):
                uncovered_entity_units.append(u)

        # Comparison questions usually require evidence for two compared targets.
        if len(comparison_targets) >= 2 and uncovered_entity_units:
            return True

        # Multi-hop bridge questions should not stop at one document when the
        # bridge requirement remains unsupported by a distinct document.
        if bridge_units and unique_docs < 2:
            # To avoid behaving exactly like global MinUniqueDocs, require either
            # an uncovered entity unit or a bridge unit that is not covered by the
            # selected passage under the stricter bridge coverage rule.
            uncovered_bridge_units = []
            for u in bridge_units:
                if not any(self._evidence_covers_unit_for_completion(ev, u) for ev in selected):
                    uncovered_bridge_units.append(u)

            if uncovered_entity_units or uncovered_bridge_units:
                return True

        # For non-comparison cases with multiple anchors, require coverage of all anchors.
        if len(entity_units) >= 2 and uncovered_entity_units:
            return True

        return False


    def _min_required_docs(self, ctx: QueryContext) -> int:
        """
        New role-aware minimum evidence size.

        Chain/comparison questions should not stop with one document unless the
        question is truly simple. This prevents premature one-document finals.
        """
        hard_units = [u for u in ctx.support_units if u.must_cover]

        has_bridge = bool(
            self._role_units(ctx, {"bridge_requirement", "bridge_target"}, must_only=True)
        )

        relation_units = self._role_units(ctx, {"relation_step", "relation"}, must_only=True)
        comparison_targets = self._role_units(ctx, {"comparison_target"}, must_only=True)
        comparison_attrs = self._role_units(ctx, {"comparison_attribute"}, must_only=True)

        has_comparison = bool(comparison_targets or comparison_attrs)

        if has_comparison:
            return 2

        if has_bridge:
            return 2

        if len(relation_units) >= 2:
            return 2

        if self._min_unique_docs_enabled() and len(hard_units) >= 2:
            return 2

        if len(hard_units) >= 3:
            return 2

        return 1


    def _coverage_first_enabled(self) -> bool:
        """Enable coverage-first final-state ranking for complex multi-hop questions."""
        import os
        return os.environ.get("RECOVER_BEAM_COVERAGE_FIRST", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _must_units_for_rank(self, ctx: QueryContext):
        return [u for u in list(getattr(ctx, "support_units", []) or []) if getattr(u, "must_cover", False)]

    def _coverage_holes(self, ctx: QueryContext, state: SearchState, threshold: float) -> int:
        """
        Count must-cover support units below a threshold.
        This is the key internal signal for avoiding compact but incomplete final states.
        """
        cov = getattr(state, "coverage_scores", None) or {}
        holes = 0
        for u in self._must_units_for_rank(ctx):
            if float(cov.get(u.unit_id, 0.0) or 0.0) < float(threshold):
                holes += 1
        return holes

    def _target_doc_count(self, ctx: QueryContext) -> int:
        """
        Soft target evidence size for final ranking.

        This is not a BM25-style fallback and not a hard rerank.
        It only tells the beam that complex questions should not prefer a tiny
        evidence set while important support units remain uncovered.
        """
        max_ev = int(getattr(self.scorer, "max_evidence", None) or self.max_steps or 4)
        max_ev = max(1, max_ev)

        hard_units = self._must_units_for_rank(ctx)

        comparison_targets = self._role_units(ctx, {"comparison_target"}, must_only=True)
        comparison_attrs = self._role_units(ctx, {"comparison_attribute"}, must_only=True)
        relation_units = self._role_units(ctx, {"relation_step", "relation"}, must_only=True)
        bridge_units = self._role_units(ctx, {"bridge_requirement", "bridge_target"}, must_only=True)
        anchors = self._role_units(ctx, {"anchor"}, must_only=True)

        # MuSiQue-style 3/4-hop questions usually expose several must-cover
        # requirements. The old beam often accepted a compact two-doc state.
        if len(hard_units) >= 4:
            return min(max_ev, 4)

        if len(hard_units) >= 3:
            return min(max_ev, 3)

        # Comparison and bridge questions normally need at least two distinct
        # documents unless one passage truly covers everything.
        if comparison_targets or comparison_attrs:
            return min(max_ev, 2)

        if bridge_units:
            return min(max_ev, 2)

        if len(relation_units) >= 2:
            return min(max_ev, 2)

        if len(anchors) >= 2:
            return min(max_ev, 2)

        return 1

    def _doc_count_for_rank(self, state: SearchState) -> int:
        if self._min_unique_docs_enabled():
            return self._unique_selected_doc_count(state)
        return len(list(getattr(state, "selected", []) or []))

    def _coverage_first_should_reject_tiny_final(self, ctx: QueryContext, state: SearchState) -> bool:
        """
        Reject a too-small final state only when coverage is still incomplete.
        This preserves compactness when a small set really covers the question.
        """
        if not self._coverage_first_enabled():
            return False

        target_docs = self._target_doc_count(ctx)
        doc_count = self._doc_count_for_rank(state)

        if doc_count >= target_docs:
            return False

        cover_thr = float(getattr(self.scorer, "cover_threshold", 0.8))
        soft_thr = float(getattr(self.scorer, "soft_cover_threshold", 0.5))

        hard_holes = self._coverage_holes(ctx, state, cover_thr)
        soft_holes = self._coverage_holes(ctx, state, soft_thr)

        role_complete = self._role_completeness(ctx, state)
        must_prog = self._must_progress(state)
        soft_hit = self._soft_hit_rate(state)

        return (
            hard_holes > 0
            or soft_holes > 0
            or role_complete < 0.95
            or must_prog < 0.95
            or soft_hit < 0.95
        )


    def _balanced_coverage_enabled(self) -> bool:
        """
        Soft beam optimization.
        Unlike the previous coverage-first experiment, this does not reject
        compact states. It only changes ranking so coverage-complete states
        survive beam expansion and final selection.
        """
        import os
        return os.environ.get("RECOVER_BEAM_BALANCED_COVERAGE", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _must_units_for_balanced_rank(self, ctx: QueryContext):
        return [
            u for u in list(getattr(ctx, "support_units", []) or [])
            if getattr(u, "must_cover", False)
        ]

    def _coverage_holes_balanced(self, ctx: QueryContext, state: SearchState, threshold: float) -> int:
        cov = getattr(state, "coverage_scores", None) or {}
        holes = 0
        for u in self._must_units_for_balanced_rank(ctx):
            if float(cov.get(u.unit_id, 0.0) or 0.0) < float(threshold):
                holes += 1
        return holes

    def _balanced_coverage_key(self, ctx: QueryContext, state: SearchState):
        """
        Key for keeping promising partial hypotheses.

        It prefers:
        1. fewer hard coverage holes
        2. fewer soft coverage holes
        3. higher hard/soft hit rates
        4. higher must-progress and role completeness
        5. useful bridge/connectivity score
        6. lower redundancy
        7. state value only after coverage signals
        """
        cover_thr = float(getattr(self.scorer, "cover_threshold", 0.8))
        soft_thr = float(getattr(self.scorer, "soft_cover_threshold", 0.5))

        hard_holes = self._coverage_holes_balanced(ctx, state, cover_thr)
        soft_holes = self._coverage_holes_balanced(ctx, state, soft_thr)

        connectivity_bonus = float((state.notes or {}).get("connectivity_bonus", 0.0))

        return (
            -hard_holes,
            -soft_holes,
            round(self._hard_hit_rate(state), 6),
            round(self._soft_hit_rate(state), 6),
            round(self._must_progress(state), 6),
            round(self._role_completeness(ctx, state), 6),
            round(state.bridge_score, 6),
            round(connectivity_bonus, 6),
            round(self._avg_coverage(state), 6),
            round(-state.redundancy_score, 6),
            round(state.state_value, 6),
        )

    def _is_strong_final(self, ctx: QueryContext, state: SearchState) -> bool:
        """
        A genuinely strong final state. Used only if early stopping is enabled.
        """
        if not self._is_acceptable_final(ctx, state):
            return False

        role_complete = self._role_completeness(ctx, state)

        return (
            self._must_progress(state) >= 0.95
            and self._soft_hit_rate(state) >= 0.95
            and role_complete >= 0.95
            and state.redundancy_score <= 0.45
        )

    def _is_acceptable_final(self, ctx: QueryContext, state: SearchState) -> bool:
        if not self.scorer.check_feasible(ctx, state, final=True):
            return False

        min_docs = self._min_required_docs(ctx)

        # Smart uncovered-unit completion:
        # only reject a too-small final set when some hard support unit remains uncovered.
        if (
            self._uncovered_completion_enabled()
            or self._title_aware_completion_enabled()
        ) and self._needs_uncovered_completion(ctx, state):
            return False

        if self._min_unique_docs_enabled():
            if self._unique_selected_doc_count(state) < min_docs:
                return False
        else:
            if len(state.selected) < min_docs:
                return False

        return True

    def _connectivity_rank_enabled(self) -> bool:
        import os
        return os.environ.get("RECOVER_CONNECTIVITY_BONUS", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _conditional_linked_enabled(self) -> bool:
        """
        Off by default.

        Enable with:
            RECOVER_CONDITIONAL_LINKED=1

        Purpose:
        Linked-entity candidates are useful when a partial evidence set still
        misses bridge/relation/comparison coverage. But preserving every linked
        page can add noise. This gate only allows linked candidates when the
        current state still has weak structural coverage.
        """
        import os
        return os.environ.get("RECOVER_CONDITIONAL_LINKED", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _linked_state_needs_more_structure(self, ctx: QueryContext, state: SearchState) -> bool:
        if not self._conditional_linked_enabled():
            return True

        if state is None or not state.selected:
            return False

        has_relation = bool(self._role_units(ctx, {"relation_step"}, must_only=False))
        has_bridge = bool(self._role_units(ctx, {"bridge_requirement"}, must_only=False))
        has_comp_attr = bool(self._role_units(ctx, {"comparison_attribute"}, must_only=False))

        relation_hit = self._relation_hit(state)
        bridge_hit = self._bridge_hit(state)
        comp_attr_hit = self._comparison_attribute_hit(state)
        must_prog = self._must_progress(state)
        soft_hit = self._soft_hit_rate(state)
        avg_cov = self._avg_coverage(state)

        # Chain-style questions: allow linked pages while relation/bridge
        # requirements are still weak.
        if has_bridge and bridge_hit < 0.67:
            return True

        if has_relation and relation_hit < 0.67:
            return True

        # Comparison questions often need linked second-hop pages, but only
        # while the comparison attribute is not yet fully supported.
        if has_comp_attr and comp_attr_hit < 1.0:
            return True

        # General fallback: allow linked pages only if the state is still
        # incomplete by coverage diagnostics.
        if must_prog < 0.75 or soft_hit < 0.75 or avg_cov < 0.72:
            return True

        return False

    def _linked_candidate_structural_score(
        self,
        ctx: QueryContext,
        cand,
    ) -> float:
        """
        Score whether a linked candidate actually supports an uncovered
        relation/bridge/comparison requirement.

        This prevents exact-title linked pages from being preserved only because
        they are mentioned, when they do not help complete the reasoning chain.
        """
        aligner = getattr(self.scorer, "aligner", None)
        if aligner is None:
            return 0.0

        vals = []

        for unit in getattr(ctx, "support_units", []) or []:
            role = self._unit_role(unit)

            if role == "relation":
                role = "relation_step"
            elif role == "bridge_target":
                role = "bridge_requirement"

            if role not in {
                "relation_step",
                "bridge_requirement",
                "comparison_attribute",
            }:
                continue

            try:
                vals.append(float(aligner.score(unit, cand, ctx)))
            except Exception:
                continue

        return max(vals) if vals else 0.0

    def _linked_candidate_allowed(
        self,
        ctx: QueryContext,
        state: SearchState,
        cand,
    ) -> bool:
        meta = getattr(cand, "metadata", None) or {}

        # Non-linked candidates are never affected by this gate.
        if meta.get("channel") != "linked_entity":
            return True

        # Old LinkedConn behavior remains unchanged unless the new flag is set.
        if not self._conditional_linked_enabled():
            return True

        # First, the current partial state must actually need more structure.
        state_needs_link = self._linked_state_needs_more_structure(ctx, state)

        structural_score = self._linked_candidate_structural_score(ctx, cand)

        meta["conditional_linked_state_needs_link"] = bool(state_needs_link)
        meta["conditional_linked_structural_score"] = round(float(structural_score), 4)

        if not state_needs_link:
            meta["conditional_linked_allowed"] = False
            meta["conditional_linked_reason"] = "state_already_structurally_sufficient"
            return False

        import os

        hard_thr = float(os.environ.get("RECOVER_CONDITIONAL_LINKED_STRUCT_THR", "0.58"))
        weak_thr = float(os.environ.get("RECOVER_CONDITIONAL_LINKED_WEAK_THR", "0.46"))

        must_prog = self._must_progress(state)
        soft_hit = self._soft_hit_rate(state)

        # Main rule: linked candidate must itself support a structural unit.
        if structural_score >= hard_thr:
            meta["conditional_linked_allowed"] = True
            meta["conditional_linked_reason"] = "candidate_has_strong_structural_support"
            return True

        # Emergency fallback: if the state is very incomplete, allow a weaker
        # linked candidate, but still require some structural support.
        if (must_prog < 0.62 or soft_hit < 0.62) and structural_score >= weak_thr:
            meta["conditional_linked_allowed"] = True
            meta["conditional_linked_reason"] = "weak_structural_support_but_state_is_incomplete"
            return True

        meta["conditional_linked_allowed"] = False
        meta["conditional_linked_reason"] = "linked_candidate_lacks_structural_support"
        return False

    def _final_rank_key(self, ctx: QueryContext, state: SearchState):
        final_ok = self._is_acceptable_final(ctx, state)
        role_complete = self._role_completeness(ctx, state)
        must_prog = self._must_progress(state)
        soft_hit = self._soft_hit_rate(state)
        hard_hit = self._hard_hit_rate(state)
        avg_cov = self._avg_coverage(state)

        connectivity_bonus = float((state.notes or {}).get("connectivity_bonus", 0.0))
        connectivity_rank = connectivity_bonus if self._connectivity_rank_enabled() else 0.0

        min_docs = self._min_required_docs(ctx)
        unique_docs = self._unique_selected_doc_count(state)
        doc_count_for_rank = unique_docs if self._min_unique_docs_enabled() else len(state.selected)
        duplicate_doc_penalty = max(0, len(state.selected) - unique_docs) if self._min_unique_docs_enabled() else 0

        if self._balanced_coverage_enabled():
            cover_thr = float(getattr(self.scorer, "cover_threshold", 0.8))
            soft_thr = float(getattr(self.scorer, "soft_cover_threshold", 0.5))
            hard_holes = self._coverage_holes_balanced(ctx, state, cover_thr)
            soft_holes = self._coverage_holes_balanced(ctx, state, soft_thr)

            # Soft final ranking: coverage holes dominate redundancy/compactness,
            # but compact states are not rejected.
            return (
                1 if final_ok else 0,
                -hard_holes,
                -soft_holes,
                round(hard_hit, 6),
                round(soft_hit, 6),
                round(must_prog, 6),
                round(role_complete, 6),
                round(connectivity_rank, 6),
                round(state.bridge_score, 6),
                round(avg_cov, 6),
                round(-state.redundancy_score, 6),
                round(state.state_value, 6),
                1 if doc_count_for_rank >= min_docs else 0,
                -abs(doc_count_for_rank - min_docs),
                -duplicate_doc_penalty,
            )

        # Original final ranking.
        return (
            1 if final_ok else 0,
            round(connectivity_rank, 6),
            round(role_complete, 6),
            round(must_prog, 6),
            round(soft_hit, 6),
            round(hard_hit, 6),
            round(state.bridge_score, 6),
            round(avg_cov, 6),
            round(-state.redundancy_score, 6),
            round(state.state_value, 6),
            1 if doc_count_for_rank >= min_docs else 0,
            -abs(doc_count_for_rank - min_docs),
            -duplicate_doc_penalty,
        )


    # ------------------------------------------------------------------
    # Adaptive final selection
    # ------------------------------------------------------------------
    def _adaptive_final_selection_enabled(self) -> bool:
        """
        State-based final rescue.

        Important:
        - This does not globally enable RecallGuard.
        - This does not globally enable balanced coverage beam survival.
        - This only changes final evidence-set selection.
        """
        import os
        return os.environ.get("RECOVER_ADAPTIVE_FINAL_SELECTION", "0").lower() in {"1", "true", "yes", "on"}

    def _adaptive_final_threshold(self, name: str, default: float) -> float:
        import os
        raw = os.environ.get(name)
        if raw is None or raw == "":
            return default
        try:
            return float(raw)
        except Exception:
            return default

    def _adaptive_final_unit_id(self, unit, index: int):
        for attr in ("unit_id", "id", "uid", "key"):
            if hasattr(unit, attr):
                val = getattr(unit, attr)
                if val is not None:
                    return val
        return index

    def _adaptive_final_unit_score(self, state: SearchState, unit, index: int) -> float:
        scores = getattr(state, "coverage_scores", {}) or {}
        uid = self._adaptive_final_unit_id(unit, index)

        candidates = [uid, str(uid), index, str(index)]
        for k in candidates:
            try:
                if k in scores:
                    return float(scores.get(k, 0.0) or 0.0)
            except Exception:
                pass

        try:
            return float(scores.get(uid, 0.0) or 0.0)
        except Exception:
            return 0.0

    def _adaptive_final_must_units(self, ctx: QueryContext):
        units = list(getattr(ctx, "support_units", []) or [])
        must = [u for u in units if bool(getattr(u, "must_cover", False))]

        # If must_cover metadata is missing, fall back to all support units.
        # This avoids a silent zero-hole result when the extractor did not
        # preserve the must_cover flag.
        return must if must else units

    def _adaptive_final_hard_holes(self, ctx: QueryContext, state: SearchState) -> int:
        threshold = self._adaptive_final_threshold("RECOVER_ADAPTIVE_HARD_THR", 0.70)

        units = self._adaptive_final_must_units(ctx)
        holes = 0
        for i, u in enumerate(units):
            if self._adaptive_final_unit_score(state, u, i) < threshold:
                holes += 1
        return holes

    def _adaptive_final_soft_holes(self, ctx: QueryContext, state: SearchState) -> int:
        threshold = self._adaptive_final_threshold("RECOVER_ADAPTIVE_SOFT_THR", 0.50)

        units = self._adaptive_final_must_units(ctx)
        holes = 0
        for i, u in enumerate(units):
            if self._adaptive_final_unit_score(state, u, i) < threshold:
                holes += 1
        return holes

    def _adaptive_final_doc_count(self, state: SearchState) -> int:
        if hasattr(self, "_doc_count_for_rank"):
            try:
                return int(self._doc_count_for_rank(state))
            except Exception:
                pass

        try:
            selected = getattr(state, "selected", []) or []
            doc_ids = []
            for ev in selected:
                did = getattr(ev, "doc_id", None) or getattr(ev, "source_doc_id", None) or getattr(ev, "title", None)
                doc_ids.append(str(did) if did is not None else str(id(ev)))
            return len(set(doc_ids))
        except Exception:
            return int(len(getattr(state, "selected", []) or []))

    def _adaptive_final_safe_float(self, value, default: float = 0.0) -> float:
        try:
            return float(value)
        except Exception:
            return default

    def _adaptive_final_role_complete(self, ctx: QueryContext, state: SearchState) -> float:
        if hasattr(self, "_role_completeness"):
            try:
                return self._adaptive_final_safe_float(self._role_completeness(ctx, state))
            except Exception:
                pass
        if hasattr(self, "_soft_hit_rate"):
            try:
                return self._adaptive_final_safe_float(self._soft_hit_rate(state))
            except Exception:
                pass
        return 0.0

    def _adaptive_final_hard_hit(self, state: SearchState) -> float:
        if hasattr(self, "_hard_hit_rate"):
            try:
                return self._adaptive_final_safe_float(self._hard_hit_rate(state))
            except Exception:
                pass
        return 0.0

    def _adaptive_final_soft_hit(self, state: SearchState) -> float:
        if hasattr(self, "_soft_hit_rate"):
            try:
                return self._adaptive_final_safe_float(self._soft_hit_rate(state))
            except Exception:
                pass
        return 0.0

    def _adaptive_final_must_progress(self, state: SearchState) -> float:
        if hasattr(self, "_must_progress"):
            try:
                return self._adaptive_final_safe_float(self._must_progress(state))
            except Exception:
                pass
        return 0.0

    def _adaptive_final_avg_coverage(self, state: SearchState) -> float:
        if hasattr(self, "_avg_coverage"):
            try:
                return self._adaptive_final_safe_float(self._avg_coverage(state))
            except Exception:
                pass

        scores = list((getattr(state, "coverage_scores", {}) or {}).values())
        vals = []
        for v in scores:
            try:
                vals.append(float(v))
            except Exception:
                pass
        return sum(vals) / len(vals) if vals else 0.0

    def _adaptive_final_incomplete(self, ctx: QueryContext, state: SearchState) -> bool:
        """
        Decide whether the normal best final state needs rescue.

        This is the key generalized gate:
        if the current final state is already good, do not disturb it.
        """
        hard_holes = self._adaptive_final_hard_holes(ctx, state)
        soft_holes = self._adaptive_final_soft_holes(ctx, state)

        role_complete = self._adaptive_final_role_complete(ctx, state)
        hard_hit = self._adaptive_final_hard_hit(state)
        must_prog = self._adaptive_final_must_progress(state)

        min_role = self._adaptive_final_threshold("RECOVER_ADAPTIVE_MIN_ROLE", 0.72)
        min_hard_hit = self._adaptive_final_threshold("RECOVER_ADAPTIVE_MIN_HARD_HIT", 0.50)
        min_must = self._adaptive_final_threshold("RECOVER_ADAPTIVE_MIN_MUST", 0.55)

        if hard_holes > 0:
            return True

        if soft_holes > 0 and role_complete < min_role:
            return True

        if hard_hit < min_hard_hit and must_prog < min_must:
            return True

        return False

    def _adaptive_final_rescue_key(self, ctx: QueryContext, state: SearchState):
        """
        Ranking used only after normal final state is judged incomplete.
        Coverage holes are important here, but redundancy and evidence size
        still protect precision.
        """
        hard_holes = self._adaptive_final_hard_holes(ctx, state)
        soft_holes = self._adaptive_final_soft_holes(ctx, state)

        role_complete = self._adaptive_final_role_complete(ctx, state)
        hard_hit = self._adaptive_final_hard_hit(state)
        soft_hit = self._adaptive_final_soft_hit(state)
        must_prog = self._adaptive_final_must_progress(state)
        avg_cov = self._adaptive_final_avg_coverage(state)

        doc_count = self._adaptive_final_doc_count(state)
        try:
            min_docs = int(self._min_required_docs(ctx))
        except Exception:
            min_docs = 1

        redundancy = self._adaptive_final_safe_float(getattr(state, "redundancy_score", 0.0))
        bridge = self._adaptive_final_safe_float(getattr(state, "bridge_score", 0.0))
        value = self._adaptive_final_safe_float(getattr(state, "state_value", 0.0))

        return (
            -int(hard_holes),
            -int(soft_holes),
            round(hard_hit, 6),
            round(role_complete, 6),
            round(must_prog, 6),
            round(soft_hit, 6),
            round(bridge, 6),
            round(avg_cov, 6),
            1 if doc_count >= min_docs else 0,
            round(-redundancy, 6),
            round(value, 6),
            -abs(doc_count - min_docs),
        )

    def _adaptive_final_accept_rescue(self, ctx: QueryContext, normal_state: SearchState, rescue_state: SearchState) -> bool:
        """
        Accept rescue only if it clearly improves completeness and does not
        introduce too much noise.
        """
        if rescue_state is normal_state:
            return False

        normal_hard = self._adaptive_final_hard_holes(ctx, normal_state)
        rescue_hard = self._adaptive_final_hard_holes(ctx, rescue_state)

        normal_soft = self._adaptive_final_soft_holes(ctx, normal_state)
        rescue_soft = self._adaptive_final_soft_holes(ctx, rescue_state)

        normal_role = self._adaptive_final_role_complete(ctx, normal_state)
        rescue_role = self._adaptive_final_role_complete(ctx, rescue_state)

        normal_hard_hit = self._adaptive_final_hard_hit(normal_state)
        rescue_hard_hit = self._adaptive_final_hard_hit(rescue_state)

        normal_docs = self._adaptive_final_doc_count(normal_state)
        rescue_docs = self._adaptive_final_doc_count(rescue_state)

        normal_redundancy = self._adaptive_final_safe_float(getattr(normal_state, "redundancy_score", 0.0))
        rescue_redundancy = self._adaptive_final_safe_float(getattr(rescue_state, "redundancy_score", 0.0))

        max_extra_docs = int(self._adaptive_final_threshold("RECOVER_ADAPTIVE_MAX_EXTRA_DOCS", 1.0))
        max_red_delta = self._adaptive_final_threshold("RECOVER_ADAPTIVE_MAX_REDUNDANCY_DELTA", 0.35)
        min_role_gain = self._adaptive_final_threshold("RECOVER_ADAPTIVE_MIN_ROLE_GAIN", 0.08)
        min_hard_hit_gain = self._adaptive_final_threshold("RECOVER_ADAPTIVE_MIN_HARD_HIT_GAIN", 0.08)

        if rescue_docs - normal_docs > max_extra_docs:
            return False

        if rescue_redundancy - normal_redundancy > max_red_delta:
            return False

        # Strong rescue: fewer hard holes.
        if rescue_hard < normal_hard:
            return True

        # Medium rescue: same hard holes but fewer soft holes, without role damage.
        if rescue_hard == normal_hard and rescue_soft < normal_soft and rescue_role >= normal_role - 1e-9:
            return True

        # Soft rescue: meaningful role/hard-hit improvement with no coverage loss.
        if rescue_hard <= normal_hard and rescue_soft <= normal_soft:
            if rescue_role >= normal_role + min_role_gain:
                return True
            if rescue_hard_hit >= normal_hard_hit + min_hard_hit_gain:
                return True

        return False

    def _select_final_state_adaptive(self, ctx: QueryContext, finals: list[SearchState]) -> SearchState:
        """
        Two-pass final selector.

        Pass 1:
            current/default final ranking.

        Pass 2:
            only if pass-1 state is incomplete, allow rescue.
        """
        if not finals:
            raise ValueError("_select_final_state_adaptive called with empty finals")

        normal_sorted = sorted(finals, key=lambda s: self._final_rank_key(ctx, s), reverse=True)
        normal_best = normal_sorted[0]

        if not self._adaptive_final_incomplete(ctx, normal_best):
            return normal_best

        rescue_sorted = sorted(finals, key=lambda s: self._adaptive_final_rescue_key(ctx, s), reverse=True)
        rescue_best = rescue_sorted[0]

        if self._adaptive_final_accept_rescue(ctx, normal_best, rescue_best):
            return rescue_best

        return normal_best



    # ------------------------------------------------------------------
    # Chain-conditioned evidence-state scorer v1
    # ------------------------------------------------------------------
    def _chain_scorer_env_on(self, name: str) -> bool:
        import os
        return os.environ.get(name, "0").lower() in {"1", "true", "yes", "on"}

    def _chain_scorer_selection_enabled(self) -> bool:
        return self._chain_scorer_env_on("RECOVER_CHAIN_SCORER_SELECTION")

    def _chain_scorer_trace_enabled(self) -> bool:
        import os
        return bool(os.environ.get("RECOVER_CHAIN_TRACE_PATH"))

    def _chain_scorer_safe_float(self, x, default: float = 0.0) -> float:
        try:
            return float(x)
        except Exception:
            return default

    def _chain_scorer_question(self, ctx: QueryContext) -> str:
        for attr in ("question", "query", "input_question"):
            if hasattr(ctx, attr):
                v = getattr(ctx, attr)
                if v:
                    return str(v)
        return ""

    def _chain_scorer_selected_items(self, state: SearchState):
        return list(getattr(state, "selected", []) or [])

    def _chain_scorer_item_title(self, ev) -> str:
        for attr in ("title", "doc_title", "source_title", "page_title"):
            if hasattr(ev, attr):
                v = getattr(ev, attr)
                if v:
                    return str(v)
        return ""

    def _chain_scorer_item_doc_id(self, ev) -> str:
        for attr in ("doc_id", "source_doc_id", "id", "pid", "paragraph_id"):
            if hasattr(ev, attr):
                v = getattr(ev, attr)
                if v is not None:
                    return str(v)
        title = self._chain_scorer_item_title(ev)
        return title if title else str(id(ev))

    def _chain_scorer_item_text(self, ev) -> str:
        for attr in ("text", "contents", "content", "paragraph", "sentences"):
            if hasattr(ev, attr):
                v = getattr(ev, attr)
                if v:
                    if isinstance(v, list):
                        return " ".join(str(x) for x in v)
                    return str(v)
        return ""

    def _chain_scorer_doc_count(self, state: SearchState) -> int:
        items = self._chain_scorer_selected_items(state)
        ids = [self._chain_scorer_item_doc_id(x) for x in items]
        return len(set(ids))

    def _chain_scorer_role_complete(self, ctx: QueryContext, state: SearchState) -> float:
        if hasattr(self, "_role_completeness"):
            try:
                return self._chain_scorer_safe_float(self._role_completeness(ctx, state))
            except Exception:
                pass
        if hasattr(self, "_soft_hit_rate"):
            try:
                return self._chain_scorer_safe_float(self._soft_hit_rate(state))
            except Exception:
                pass
        return 0.0

    def _chain_scorer_hard_hit(self, state: SearchState) -> float:
        if hasattr(self, "_hard_hit_rate"):
            try:
                return self._chain_scorer_safe_float(self._hard_hit_rate(state))
            except Exception:
                pass
        return 0.0

    def _chain_scorer_soft_hit(self, state: SearchState) -> float:
        if hasattr(self, "_soft_hit_rate"):
            try:
                return self._chain_scorer_safe_float(self._soft_hit_rate(state))
            except Exception:
                pass
        return 0.0

    def _chain_scorer_must_progress(self, state: SearchState) -> float:
        if hasattr(self, "_must_progress"):
            try:
                return self._chain_scorer_safe_float(self._must_progress(state))
            except Exception:
                pass
        return 0.0

    def _chain_scorer_avg_coverage(self, state: SearchState) -> float:
        if hasattr(self, "_avg_coverage"):
            try:
                return self._chain_scorer_safe_float(self._avg_coverage(state))
            except Exception:
                pass
        scores = list((getattr(state, "coverage_scores", {}) or {}).values())
        vals = []
        for v in scores:
            try:
                vals.append(float(v))
            except Exception:
                pass
        return sum(vals) / len(vals) if vals else 0.0

    def _chain_scorer_min_docs(self, ctx: QueryContext) -> int:
        if hasattr(self, "_min_required_docs"):
            try:
                return int(self._min_required_docs(ctx))
            except Exception:
                pass
        return 1

    def _chain_scorer_norm_tokens(self, text: str, max_tokens: int = 80):
        import re
        toks = re.findall(r"[a-z0-9]+", (text or "").lower())
        return toks[:max_tokens]

    def _chain_scorer_feature_dict(self, ctx: QueryContext, state: SearchState) -> dict:
        q = self._chain_scorer_question(ctx)
        items = self._chain_scorer_selected_items(state)
        titles = [self._chain_scorer_item_title(x) for x in items]
        texts = [self._chain_scorer_item_text(x) for x in items]

        doc_count = self._chain_scorer_doc_count(state)
        min_docs = self._chain_scorer_min_docs(ctx)

        feats = {
            "bias": 1.0,
            "doc_count": float(doc_count),
            "min_docs": float(min_docs),
            "doc_minus_min": float(doc_count - min_docs),
            "abs_doc_minus_min": float(abs(doc_count - min_docs)),
            "state_value": self._chain_scorer_safe_float(getattr(state, "state_value", 0.0)),
            "bridge_score": self._chain_scorer_safe_float(getattr(state, "bridge_score", 0.0)),
            "redundancy_score": self._chain_scorer_safe_float(getattr(state, "redundancy_score", 0.0)),
            "avg_coverage": self._chain_scorer_avg_coverage(state),
            "must_progress": self._chain_scorer_must_progress(state),
            "hard_hit": self._chain_scorer_hard_hit(state),
            "soft_hit": self._chain_scorer_soft_hit(state),
            "role_complete": self._chain_scorer_role_complete(ctx, state),
        }

        # Chain-conditioned lexical features:
        # question tokens + selected evidence title/text tokens.
        for tok in self._chain_scorer_norm_tokens(q, 80):
            feats[f"q_tok={tok}"] = 1.0

        title_text = " ".join(titles)
        for tok in self._chain_scorer_norm_tokens(title_text, 120):
            feats[f"title_tok={tok}"] = 1.0

        evidence_text = " ".join(texts)
        for tok in self._chain_scorer_norm_tokens(evidence_text, 160):
            feats[f"ev_tok={tok}"] = 1.0

        # Question-title overlap proxy.
        q_toks = set(self._chain_scorer_norm_tokens(q, 120))
        t_toks = set(self._chain_scorer_norm_tokens(title_text, 120))
        if q_toks:
            feats["q_title_overlap"] = float(len(q_toks & t_toks) / max(1, len(q_toks)))
        else:
            feats["q_title_overlap"] = 0.0

        return feats

    def _chain_scorer_state_payload(self, ctx: QueryContext, state: SearchState, rank: int = 0) -> dict:
        items = self._chain_scorer_selected_items(state)
        titles = [self._chain_scorer_item_title(x) for x in items]
        doc_ids = [self._chain_scorer_item_doc_id(x) for x in items]
        texts = [self._chain_scorer_item_text(x)[:500] for x in items]

        return {
            "rank": int(rank),
            "question": self._chain_scorer_question(ctx),
            "selected_titles": titles,
            "selected_doc_ids": doc_ids,
            "selected_texts": texts,
            "doc_count": self._chain_scorer_doc_count(state),
            "state_value": self._chain_scorer_safe_float(getattr(state, "state_value", 0.0)),
            "bridge_score": self._chain_scorer_safe_float(getattr(state, "bridge_score", 0.0)),
            "redundancy_score": self._chain_scorer_safe_float(getattr(state, "redundancy_score", 0.0)),
            "avg_coverage": self._chain_scorer_avg_coverage(state),
            "must_progress": self._chain_scorer_must_progress(state),
            "hard_hit": self._chain_scorer_hard_hit(state),
            "soft_hit": self._chain_scorer_soft_hit(state),
            "role_complete": self._chain_scorer_role_complete(ctx, state),
            "features": self._chain_scorer_feature_dict(ctx, state),
        }

    def _chain_scorer_trace_finals(self, ctx: QueryContext, finals: list[SearchState]) -> None:
        if not self._chain_scorer_trace_enabled():
            return

        import json
        import os

        path = os.environ.get("RECOVER_CHAIN_TRACE_PATH")
        if not path:
            return

        try:
            max_states = int(os.environ.get("RECOVER_CHAIN_TRACE_MAX_STATES", "25"))
        except Exception:
            max_states = 25

        try:
            ranked = sorted(finals, key=lambda s: self._final_rank_key(ctx, s), reverse=True)
            states = [
                self._chain_scorer_state_payload(ctx, s, rank=i)
                for i, s in enumerate(ranked[:max_states])
            ]
            rec = {
                "question": self._chain_scorer_question(ctx),
                "num_finals": len(finals),
                "states": states,
            }
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception as e:
            # Never crash retrieval because tracing failed.
            try:
                err_path = path + ".errors"
                with open(err_path, "a", encoding="utf-8") as f:
                    f.write(str(e) + "\n")
            except Exception:
                pass

    def _chain_scorer_load_model(self):
        import os
        path = os.environ.get("RECOVER_CHAIN_SCORER_MODEL_PATH")
        if not path:
            return None

        cache_key = "_recover_chain_scorer_model_cache"
        cache_path_key = "_recover_chain_scorer_model_cache_path"

        if getattr(self, cache_path_key, None) == path and hasattr(self, cache_key):
            return getattr(self, cache_key)

        try:
            import joblib
            obj = joblib.load(path)
            setattr(self, cache_key, obj)
            setattr(self, cache_path_key, path)
            return obj
        except Exception:
            return None

    def _chain_scorer_predict(self, ctx: QueryContext, state: SearchState) -> float:
        obj = self._chain_scorer_load_model()
        if obj is None:
            return 0.0

        feats = self._chain_scorer_feature_dict(ctx, state)

        try:
            model = obj.get("model", obj) if isinstance(obj, dict) else obj
            pred = model.predict([feats])[0]
            return float(pred)
        except Exception:
            return 0.0

    def _select_final_state_chain_scorer(self, ctx: QueryContext, finals: list[SearchState]) -> SearchState:
        """
        Learned final-state selection.

        Conservative rule:
        - compute original best using the existing RECOVER rank key
        - compute learned best using chain-conditioned scorer
        - replace only if learned score beats original by a margin
        """
        import os

        if not finals:
            raise ValueError("_select_final_state_chain_scorer called with empty finals")

        original_sorted = sorted(finals, key=lambda s: self._final_rank_key(ctx, s), reverse=True)
        original_best = original_sorted[0]

        scored = [(self._chain_scorer_predict(ctx, s), s) for s in finals]
        scored.sort(key=lambda x: x[0], reverse=True)
        learned_score, learned_best = scored[0]
        original_score = self._chain_scorer_predict(ctx, original_best)

        try:
            margin = float(os.environ.get("RECOVER_CHAIN_SCORER_MARGIN", "0.03"))
        except Exception:
            margin = 0.03

        try:
            max_extra_docs = int(os.environ.get("RECOVER_CHAIN_SCORER_MAX_EXTRA_DOCS", "1"))
        except Exception:
            max_extra_docs = 1

        orig_docs = self._chain_scorer_doc_count(original_best)
        learn_docs = self._chain_scorer_doc_count(learned_best)

        if learn_docs - orig_docs > max_extra_docs:
            return original_best

        if learned_score >= original_score + margin:
            return learned_best

        return original_best


    def _dedup_states(self, states: list[SearchState]) -> list[SearchState]:
        uniq = {}

        for st in states:
            key = tuple(sorted(st.selected_ids))
            if key not in uniq or self._final_rank_key_dummy(st) > self._final_rank_key_dummy(uniq[key]):
                uniq[key] = st

        return list(uniq.values())

    def _final_rank_key_dummy(self, state: SearchState):
        """
        Used only for deduping states with the same selected ids.
        No ctx available here, so use state value and notes.
        """
        return (
            round(self._must_progress(state), 6),
            round(self._soft_hit_rate(state), 6),
            round(state.bridge_score, 6),
            round(-state.redundancy_score, 6),
            round(state.state_value, 6),
        )


    def _top2_branching_enabled(self) -> bool:
        """
        Enable V4 top-k branching beam.

        This keeps multiple candidate expansions per parent path, similar in
        spirit to end-to-end beam retrieval for multi-hop QA. It prevents one
        early high-scoring path from monopolizing the next beam.
        """
        import os
        return os.environ.get("RECOVER_BEAM_TOP2_BRANCHING", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _branch_child_top_k(self) -> int:
        """Number of child expansions kept per parent path."""
        import os
        try:
            return max(1, int(os.environ.get("RECOVER_BEAM_CHILD_TOP_K", "2")))
        except Exception:
            return 2

    def _state_ids_for_branch(self, state: SearchState) -> list[str]:
        ids = list(getattr(state, "selected_ids", []) or [])
        if ids:
            return [str(x) for x in ids]

        out = []
        for ev in list(getattr(state, "selected", []) or []):
            ev_id = (
                getattr(ev, "evidence_id", None)
                or getattr(ev, "source_doc_id", None)
                or getattr(ev, "doc_id", None)
                or ""
            )
            out.append(str(ev_id))
        return out

    def _parent_key_for_branch(self, state: SearchState):
        """
        Parent key for a child state.

        If a state is [A, B, C], its parent is [A, B].
        At the first hop, all single-candidate states share ROOT, so only
        top-2 first-hop branches survive when RECOVER_BEAM_CHILD_TOP_K=2.
        """
        ids = self._state_ids_for_branch(state)
        if len(ids) <= 1:
            return ("<ROOT>",)
        return tuple(ids[:-1])

    def _dedup_key_for_branch(self, state: SearchState):
        ids = self._state_ids_for_branch(state)
        return tuple(sorted(ids))

    def _branch_rank_key(self, ctx: QueryContext, state: SearchState):
        """
        Expansion-time ranking key.

        This is different from final ranking. During expansion, the goal is
        survival of promising partial hypotheses, not final compactness.
        """
        if (
            hasattr(self, "_balanced_coverage_enabled")
            and self._balanced_coverage_enabled()
            and hasattr(self, "_balanced_coverage_key")
        ):
            coverage_key = self._balanced_coverage_key(ctx, state)
        else:
            coverage_key = (
                round(self._must_progress(state), 6),
                round(self._soft_hit_rate(state), 6),
                round(self._hard_hit_rate(state), 6),
                round(self._role_completeness(ctx, state), 6),
                round(self._avg_coverage(state), 6),
            )

        return (
            coverage_key,
            round(self._role_completeness(ctx, state), 6),
            round(self._must_progress(state), 6),
            round(self._soft_hit_rate(state), 6),
            round(self._hard_hit_rate(state), 6),
            round(state.bridge_score, 6),
            round(-state.redundancy_score, 6),
            round(state.state_value, 6),
        )


    def _marginal_branching_enabled(self) -> bool:
        """
        V5 beam-only marginal coverage branching.

        This does not use a reranker. It keeps child branches that newly cover
        previously uncovered support units.
        """
        import os
        return os.environ.get("RECOVER_BEAM_MARGINAL_COVERAGE", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _role_of_unit_for_marginal(self, unit) -> str:
        return str(
            self._obj_get(unit, "role", self._obj_get(unit, "unit_role", ""))
            or ""
        ).lower()

    def _covered_unit_ids_by_evidence_list(self, ctx: QueryContext, evs) -> set[str]:
        """
        Best-effort coverage check using existing title-aware completion logic.
        This is used only for beam child ranking, not for final metric computation.
        """
        covered = set()
        hard_units = self._hard_units_for_completion(ctx)

        for u in hard_units:
            try:
                if any(self._evidence_covers_unit_for_completion(ev, u) for ev in evs):
                    covered.add(str(self._obj_get(u, "unit_id", "")))
            except Exception:
                continue

        return {x for x in covered if x}

    def _marginal_coverage_key(self, ctx: QueryContext, state: SearchState):
        """
        Rank a child state by what the last added evidence contributes.

        This is the core V5 idea:
        beam expansion should preserve children that cover missing requirements,
        not only children with high total state score.
        """
        selected = list(getattr(state, "selected", []) or [])
        if not selected:
            return (
                0, 0, 0, 0,
                round(self._must_progress(state), 6),
                round(self._soft_hit_rate(state), 6),
                round(self._role_completeness(ctx, state), 6),
                round(state.state_value, 6),
            )

        parent_evs = selected[:-1]
        last_ev = selected[-1:]

        hard_units = self._hard_units_for_completion(ctx)
        total_hard = max(1, len(hard_units))

        parent_covered = self._covered_unit_ids_by_evidence_list(ctx, parent_evs)
        last_covered = self._covered_unit_ids_by_evidence_list(ctx, last_ev)
        child_covered = self._covered_unit_ids_by_evidence_list(ctx, selected)

        newly_covered = child_covered - parent_covered

        parent_holes = total_hard - len(parent_covered)
        child_holes = total_hard - len(child_covered)
        holes_reduced = parent_holes - child_holes

        # Role-specific marginal gains.
        role_gain = {
            "anchor": 0,
            "relation": 0,
            "bridge": 0,
            "comparison": 0,
        }

        for u in hard_units:
            uid = str(self._obj_get(u, "unit_id", ""))
            if not uid or uid not in newly_covered:
                continue

            role = self._role_of_unit_for_marginal(u)

            if role == "anchor":
                role_gain["anchor"] += 1
            elif role in {"relation_step", "relation"}:
                role_gain["relation"] += 1
            elif role in {"bridge_requirement", "bridge_target"}:
                role_gain["bridge"] += 1
            elif role in {"comparison_target", "comparison_attribute"}:
                role_gain["comparison"] += 1

        # Redundancy should matter, but only after marginal coverage.
        return (
            len(newly_covered),
            holes_reduced,
            role_gain["bridge"],
            role_gain["relation"],
            role_gain["anchor"],
            role_gain["comparison"],
            round(self._must_progress(state), 6),
            round(self._soft_hit_rate(state), 6),
            round(self._hard_hit_rate(state), 6),
            round(self._role_completeness(ctx, state), 6),
            round(state.bridge_score, 6),
            round(-state.redundancy_score, 6),
            round(state.state_value, 6),
        )

    def _build_next_beam(self, ctx: QueryContext, expanded: list[SearchState]) -> list[SearchState]:
        by_value = sorted(expanded, key=lambda s: s.state_value, reverse=True)
        by_final = sorted(expanded, key=lambda s: self._final_rank_key(ctx, s), reverse=True)
        by_role = sorted(expanded, key=lambda s: self._role_completeness(ctx, s), reverse=True)

        # ------------------------------------------------------------------
        # V5: Marginal-coverage top-k branching beam.
        # ------------------------------------------------------------------
        if self._top2_branching_enabled() and self._marginal_branching_enabled():
            child_k = self._branch_child_top_k()

            grouped = {}
            for st in expanded:
                parent_key = self._parent_key_for_branch(st)
                grouped.setdefault(parent_key, []).append(st)

            branch_pool = []
            seen = set()

            for parent_key, children in grouped.items():
                # Main change:
                # choose top-k children by marginal coverage contribution,
                # not by global final score and not by reranker.
                children_sorted = sorted(
                    children,
                    key=lambda s: self._marginal_coverage_key(ctx, s),
                    reverse=True,
                )

                for st in children_sorted[:child_k]:
                    key = self._dedup_key_for_branch(st)
                    if key not in seen:
                        seen.add(key)
                        branch_pool.append(st)

            # Safety net: preserve a few globally strong states as well.
            if len(branch_pool) < self.beam_size:
                global_candidates = sorted(
                    expanded,
                    key=lambda s: (
                        self._marginal_coverage_key(ctx, s),
                        self._branch_rank_key(ctx, s),
                    ),
                    reverse=True,
                )
                for st in global_candidates:
                    key = self._dedup_key_for_branch(st)
                    if key not in seen:
                        seen.add(key)
                        branch_pool.append(st)
                    if len(branch_pool) >= self.beam_size:
                        break

            # Expansion ranking remains marginal-coverage-first.
            branch_pool.sort(
                key=lambda s: (
                    self._marginal_coverage_key(ctx, s),
                    self._branch_rank_key(ctx, s),
                ),
                reverse=True,
            )
            return branch_pool[: self.beam_size]

        # ------------------------------------------------------------------
        # V4: Top-2 branching beam without marginal coverage.
        # ------------------------------------------------------------------
        if self._top2_branching_enabled():
            child_k = self._branch_child_top_k()

            grouped = {}
            for st in expanded:
                parent_key = self._parent_key_for_branch(st)
                grouped.setdefault(parent_key, []).append(st)

            branch_pool = []
            seen = set()

            for parent_key, children in grouped.items():
                children_sorted = sorted(
                    children,
                    key=lambda s: self._branch_rank_key(ctx, s),
                    reverse=True,
                )

                for st in children_sorted[:child_k]:
                    key = self._dedup_key_for_branch(st)
                    if key not in seen:
                        seen.add(key)
                        branch_pool.append(st)

            if len(branch_pool) < self.beam_size:
                global_candidates = sorted(
                    expanded,
                    key=lambda s: self._branch_rank_key(ctx, s),
                    reverse=True,
                )
                for st in global_candidates:
                    key = self._dedup_key_for_branch(st)
                    if key not in seen:
                        seen.add(key)
                        branch_pool.append(st)
                    if len(branch_pool) >= self.beam_size:
                        break

            branch_pool.sort(
                key=lambda s: self._branch_rank_key(ctx, s),
                reverse=True,
            )
            return branch_pool[: self.beam_size]

        # ------------------------------------------------------------------
        # Existing balanced-coverage mode, if enabled.
        # ------------------------------------------------------------------
        if (
            hasattr(self, "_balanced_coverage_enabled")
            and self._balanced_coverage_enabled()
            and hasattr(self, "_balanced_coverage_key")
        ):
            by_coverage = sorted(expanded, key=lambda s: self._balanced_coverage_key(ctx, s), reverse=True)

            mixed = []
            seen = set()

            def add_states(states, limit):
                for st in states[:limit]:
                    key = self._dedup_key_for_branch(st)
                    if key not in seen:
                        seen.add(key)
                        mixed.append(st)

            add_states(by_coverage, self.beam_size)
            add_states(by_final, self.beam_size)
            add_states(by_role, max(1, self.beam_size // 2))
            add_states(by_value, max(1, self.beam_size // 2))

            mixed.sort(key=lambda s: self._final_rank_key(ctx, s), reverse=True)
            return mixed[: self.beam_size]

        # ------------------------------------------------------------------
        # Original beam construction.
        # ------------------------------------------------------------------
        mixed = []
        seen = set()

        for st in by_value[: self.beam_size]:
            key = self._dedup_key_for_branch(st)
            if key not in seen:
                seen.add(key)
                mixed.append(st)

        for st in by_role[: self.beam_size]:
            key = self._dedup_key_for_branch(st)
            if key not in seen:
                seen.add(key)
                mixed.append(st)

        for st in by_final[: self.beam_size]:
            key = self._dedup_key_for_branch(st)
            if key not in seen:
                seen.add(key)
                mixed.append(st)

        mixed.sort(key=lambda s: self._final_rank_key(ctx, s), reverse=True)
        return mixed[: self.beam_size]

    def _req_adaptive_pool_enabled(self) -> bool:
        """
        Requirement-adaptive candidate-pool widening.

        This does NOT change answer generation.
        This does NOT use dataset names.
        This does NOT change final-state ranking.

        It only lets complex questions expose more candidates to the existing
        beam/scorer. The learned trajectory next-score still decides selection.
        """
        import os
        return os.environ.get("RECOVER_REQ_ADAPTIVE_POOL", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _req_adaptive_int(self, name: str, default: int) -> int:
        import os
        try:
            return int(os.environ.get(name, str(default)))
        except Exception:
            return int(default)

    def _req_adaptive_candidate_top_k(
        self,
        ctx: QueryContext,
        state: SearchState,
        step: int,
    ) -> int:
        """
        Choose candidate-pool width from support-unit complexity and current
        coverage state.

        Simple states keep the original candidate_top_k.
        Complex/incomplete states get a wider candidate pool.
        """
        base_k = int(self.candidate_top_k)

        if not self._req_adaptive_pool_enabled():
            return base_k

        relation_k = max(base_k, self._req_adaptive_int("RECOVER_REQ_POOL_RELATION_K", 10))
        complex_k = max(base_k, self._req_adaptive_int("RECOVER_REQ_POOL_COMPLEX_K", 12))
        max_k = max(base_k, self._req_adaptive_int("RECOVER_REQ_POOL_MAX_K", 12))

        units = list(getattr(ctx, "support_units", []) or [])
        must_units = [u for u in units if getattr(u, "must_cover", False)]

        roles = set()
        max_hop = 0

        for u in units:
            role = self._unit_role(u)
            if role:
                roles.add(str(role))

            try:
                hop = getattr(u, "hop_index", 0)
                if hop is not None:
                    max_hop = max(max_hop, int(hop))
            except Exception:
                pass

        has_bridge = bool(roles & {"bridge_requirement", "bridge_target"})
        has_relation = bool(roles & {"relation_step", "relation"})
        has_comparison = bool(roles & {"comparison_target", "comparison_attribute"})

        cover_thr = float(getattr(self.scorer, "cover_threshold", 0.8))
        soft_thr = float(getattr(self.scorer, "soft_cover_threshold", 0.5))

        hard_holes = self._coverage_holes(ctx, state, cover_thr)
        soft_holes = self._coverage_holes(ctx, state, soft_thr)

        must_prog = self._must_progress(state)
        soft_hit = self._soft_hit_rate(state)
        role_complete = self._role_completeness(ctx, state)

        # If the current state is already structurally strong, avoid widening.
        if (
            step > 1
            and must_prog >= 0.95
            and soft_hit >= 0.95
            and role_complete >= 0.95
            and hard_holes == 0
            and soft_holes == 0
        ):
            return base_k

        k = base_k

        # Relation/bridge/comparison questions need more candidate visibility.
        if has_bridge or has_relation or has_comparison:
            k = max(k, relation_k)

        # Long/many-requirement questions need more visibility, especially MuSiQue-like chains.
        if len(must_units) >= 3 or max_hop >= 2 or hard_holes >= 2 or soft_holes >= 2:
            k = max(k, complex_k)

        # If early state is empty/root and question is complex, widen immediately.
        if step == 1 and (len(must_units) >= 3 or has_bridge or has_comparison):
            k = max(k, complex_k)

        return int(max(base_k, min(max_k, k)))



    # ------------------------------------------------------------------
    # main search
    # ------------------------------------------------------------------

    def search(self, ctx: QueryContext) -> SearchState:
        beam = [self._empty_state(ctx)]
        best_any = beam[0]
        best_final = None

        # PAIRWISE_STATE_SELECTOR_RUNTIME_V1
        # Export every acceptable final state seen across all beam steps.
        # Current selection behavior is unchanged; the retriever may optionally
        # apply the frozen pairwise neural selector to this pool before repair.
        all_acceptable_finals = []
        self.last_final_pool = []

        for step in range(1, self.max_steps + 1):
            expanded = []
            trace_candidates = []
            parent_ids = []

            for state in beam:
                parent_id = "|".join(state.selected_ids) if state.selected_ids else "root"
                parent_ids.append(parent_id)

                local_top_k = self._req_adaptive_candidate_top_k(ctx, state, step)

                candidates = self.generator.generate(
                    ctx,
                    state=state,
                    top_k=local_top_k,
                )

                candidate_budget = max(local_top_k, self.beam_size + 2)

                # Keep the normal top-budget candidates. Under the optional
                # conditional-linked gate, linked_entity candidates are used only
                # while the current state still has weak structural coverage.
                budgeted_candidates = [
                    cand for cand in candidates[:candidate_budget]
                    if self._linked_candidate_allowed(ctx, state, cand)
                ]

                # Preserve out-of-budget linked candidates only when the
                # conditional gate allows them. This keeps the useful recall
                # behavior of LinkedConn without always flooding the beam.
                for cand in candidates[candidate_budget:]:
                    meta = getattr(cand, "metadata", None) or {}
                    if (
                        meta.get("channel") == "linked_entity"
                        and self._linked_candidate_allowed(ctx, state, cand)
                    ):
                        budgeted_candidates.append(cand)

                selected_doc_keys = self._selected_doc_keys(state)
                seen_candidate_doc_keys = set()

                for cand_rank, cand in enumerate(budgeted_candidates):
                    try:
                        meta = getattr(cand, "metadata", None) or {}
                        if isinstance(meta, dict):
                            meta = dict(meta)
                            meta.setdefault("candidate_source_index", cand_rank)
                            meta.setdefault("candidate_pool_size", len(budgeted_candidates))
                            setattr(cand, "metadata", meta)
                    except Exception:
                        pass

                    cand_doc_key = self._candidate_doc_key(cand)

                    # Do not add another evidence item from a document that is
                    # already selected in this state. This prevents wasting the
                    # evidence budget on duplicate document titles.
                    if cand_doc_key and cand_doc_key in selected_doc_keys:
                        continue

                    # Also avoid expanding multiple candidates from the same
                    # document title for the same parent state.
                    if cand_doc_key and cand_doc_key in seen_candidate_doc_keys:
                        continue

                    if cand_doc_key:
                        seen_candidate_doc_keys.add(cand_doc_key)

                    new_state = self.scorer.expand_state(cand, ctx, state)
                    expanded.append(new_state)

                    trace_candidates.append({
                        "parent": parent_id,
                        "evidence_id": cand.evidence_id,
                        "theme": cand.score_theme,
                        "episode": cand.score_episode,
                        "value": new_state.state_value,
                        "feasible_now": new_state.feasible,
                        "final_feasible": self.scorer.check_feasible(ctx, new_state, final=True),
                        "acceptable_final": self._is_acceptable_final(ctx, new_state),
                        "strong_final": self._is_strong_final(ctx, new_state),
                        "must_progress": self._must_progress(new_state),
                        "soft_hit_rate": self._soft_hit_rate(new_state),
                        "hard_hit_rate": self._hard_hit_rate(new_state),
                        "role_completeness": self._role_completeness(ctx, new_state),
                        "anchor_hit": self._anchor_hit(new_state),
                        "relation_hit": self._relation_hit(new_state),
                        "bridge_hit": self._bridge_hit(new_state),
                        "comparison_target_hit": self._comparison_target_hit(new_state),
                        "comparison_attribute_hit": self._comparison_attribute_hit(new_state),
                        "redundancy": new_state.redundancy_score,
                        "num_selected": len(new_state.selected),
                        "local_top_k": local_top_k,
                    })

            expanded = self._dedup_states(expanded)

            if expanded:
                expanded_by_value = sorted(expanded, key=lambda s: s.state_value, reverse=True)
                if expanded_by_value[0].state_value > best_any.state_value:
                    best_any = expanded_by_value[0]

            finals = [s for s in expanded if self._is_acceptable_final(ctx, s)]
            if finals:
                all_acceptable_finals.extend(finals)
                self._chain_scorer_trace_finals(ctx, finals)
                if self._chain_scorer_selection_enabled():
                    candidate_final = self._select_final_state_chain_scorer(ctx, finals)
                    if best_final is None:
                        best_final = candidate_final
                    else:
                        best_final = self._select_final_state_chain_scorer(ctx, [best_final, candidate_final])
                elif self._adaptive_final_selection_enabled():
                    candidate_final = self._select_final_state_adaptive(ctx, finals)
                    if best_final is None:
                        best_final = candidate_final
                    else:
                        best_final = self._select_final_state_adaptive(ctx, [best_final, candidate_final])
                else:
                    finals.sort(key=lambda s: self._final_rank_key(ctx, s), reverse=True)
                    if best_final is None or self._final_rank_key(ctx, finals[0]) > self._final_rank_key(ctx, best_final):
                        best_final = finals[0]

            beam = self._build_next_beam(ctx, expanded) if expanded else beam
            kept_ids = ["|".join(s.selected_ids) if s.selected_ids else "root" for s in beam]
            self.trace_logger.record_step(step, parent_ids, trace_candidates, kept_ids)

            if self.verbose:
                feasible_now = [s for s in expanded if s.feasible]
                acceptable_finals = [s for s in expanded if self._is_acceptable_final(ctx, s)]
                strong_finals = [s for s in expanded if self._is_strong_final(ctx, s)]

                lines = [
                    f"Beam size before expansion: {len(parent_ids)}",
                    f"Expanded states: {len(expanded)}",
                    f"Step-feasible states: {len(feasible_now)}",
                    f"Acceptable final states this step: {len(acceptable_finals)}",
                    f"Strong final states this step: {len(strong_finals)}",
                    f"Minimum required docs: {self._min_required_docs(ctx)}",
                ]

                if beam:
                    top = beam[0]
                    lines.extend([
                        f"Top beam state score: {top.state_value:.4f}",
                        f"Top beam role completeness: {self._role_completeness(ctx, top):.4f}",
                        f"Top beam must_progress: {self._must_progress(top):.4f}",
                        f"Top beam soft_hit_rate: {self._soft_hit_rate(top):.4f}",
                        f"Top beam hard_hit_rate: {self._hard_hit_rate(top):.4f}",
                        f"Top beam anchor_hit: {self._anchor_hit(top):.4f}",
                        f"Top beam relation_hit: {self._relation_hit(top):.4f}",
                        f"Top beam bridge_hit: {self._bridge_hit(top):.4f}",
                        f"Top beam comparison_target_hit: {self._comparison_target_hit(top):.4f}",
                        f"Top beam comparison_attribute_hit: {self._comparison_attribute_hit(top):.4f}",
                        f"Top beam avg coverage: {self._avg_coverage(top):.4f}",
                        f"Top beam bridge score: {top.bridge_score:.4f}",
                        f"Top beam redundancy: {top.redundancy_score:.4f}",
                        f"Top beam theme score: {top.theme_score:.4f}",
                        f"Top beam episodic score: {top.episodic_score:.4f}",
                        f"Top beam num docs: {len(top.selected)}",
                        f"Selected evidence ids: {top.selected_ids}",
                    ])

                if best_final is not None:
                    lines.extend([
                        f"Best final state score: {best_final.state_value:.4f}",
                        f"Best final role completeness: {self._role_completeness(ctx, best_final):.4f}",
                        f"Best final docs: {best_final.selected_ids}",
                    ])

                print_block(f"BeamSearch Step {step}", lines)

            # Default: do not stop early. Explore all steps.
            # This is intentional because CARE-Core needs role-complete evidence sets,
            # not the first barely feasible set.
            if (
                self.early_stop_final
                and best_final is not None
                and step >= self.min_stop_step
                and self._is_strong_final(ctx, best_final)
            ):
                self.last_final_pool = self._dedup_states(all_acceptable_finals)
                self.trace_logger.save()
                return best_final

        self.last_final_pool = self._dedup_states(all_acceptable_finals)
        self.trace_logger.save()

        # Trace fallback states too.
        #
        # The original chain-state trace only emitted records when acceptable
        # final states existed during expansion. Hard 2Wiki/MuSiQue examples
        # can finish with no acceptable final, then return the best beam/best_any
        # fallback below. For state-bank construction, those fallback states are
        # exactly the cases we need to supervise. This does not change retrieval
        # behavior; it only writes trace records when tracing is enabled.
        if self._chain_scorer_trace_enabled() and best_final is None:
            try:
                if beam:
                    fallback_states = sorted(
                        beam,
                        key=lambda s: self._final_rank_key(ctx, s),
                        reverse=True,
                    )
                    self._chain_scorer_trace_finals(ctx, fallback_states)
                elif best_any is not None:
                    self._chain_scorer_trace_finals(ctx, [best_any])
            except Exception:
                # Tracing must never affect retrieval.
                pass

        if best_final is not None:
            return best_final

        if beam:
            beam.sort(key=lambda s: self._final_rank_key(ctx, s), reverse=True)
            return beam[0]

        return best_any
