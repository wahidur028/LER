from __future__ import annotations

import json
import re
from dataclasses import replace

from ..llm.ollama_client import OllamaClient
from ..schemas import QueryContext, SearchState, SupportUnit
from ..utils import print_block
from .learned_su_completion import complete_learned_support_units


class LLMRepairPlanner:
    """
    Selective LLM-assisted retrieval repair planner.

    The LLM does not answer. It only proposes missing-hop retrieval queries.
    """

    def __init__(
        self,
        model: str = "gemma4:latest",
        base_url: str = "http://localhost:11434",
        max_queries: int = 3,
        verbose: bool = True,
    ):
        self.model = model
        self.base_url = base_url
        self.max_queries = max_queries
        self.verbose = verbose

    def _title_text(self, ev) -> str:
        meta = getattr(ev, "metadata", None) or {}
        return str(
            meta.get("title_clean")
            or meta.get("title")
            or getattr(ev, "source_doc_id", "")
            or ""
        )

    def _norm(self, text: str) -> str:
        text = str(text or "").lower().strip()
        text = re.sub(r"[^a-z0-9À-ÖØ-öø-ÿ\s'.\-]", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _unit_role(self, unit) -> str:
        return getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "")

    def _unit_query(self, unit) -> str:
        return (
            getattr(unit, "query_text", None)
            or getattr(unit, "retrieval_text", None)
            or getattr(unit, "text", "")
        )

    def _selected_summary(
        self,
        state: SearchState,
        max_docs: int = 4,
        max_chars: int = 500,
    ) -> str:
        blocks = []

        for i, ev in enumerate(
            list(getattr(state, "selected", []) or [])[:max_docs],
            start=1,
        ):
            title = self._title_text(ev)
            text = re.sub(
                r"\s+",
                " ",
                str(getattr(ev, "text", "") or ""),
            ).strip()

            blocks.append(f"[{i}] {title}\n{text[:max_chars].rstrip()}")

        return "\n\n".join(blocks) if blocks else "No selected evidence."

    def _uncovered_units(
        self,
        ctx: QueryContext,
        state: SearchState,
        threshold: float = 0.55,
    ):
        out = []

        for u in ctx.support_units:
            if self._unit_role(u) == "answer_type":
                continue

            score = float((state.coverage_scores or {}).get(u.unit_id, 0.0))

            if score < threshold:
                out.append((u, score))

        return out

    def _uncovered_summary(self, ctx: QueryContext, state: SearchState) -> str:
        rows = []

        for u, score in self._uncovered_units(ctx, state):
            rows.append(
                f"- role={self._unit_role(u)}, "
                f"hop={getattr(u, 'hop_index', None)}, "
                f"score={score:.3f}, "
                f"query={self._unit_query(u)}"
            )

        return "\n".join(rows) if rows else "No clearly uncovered requirement."

    def _fallback_queries(self, ctx: QueryContext, state: SearchState) -> list[str]:
        titles = [
            self._title_text(ev)
            for ev in list(getattr(state, "selected", []) or [])
            if self._title_text(ev)
        ]

        uncovered = self._uncovered_units(ctx, state)

        high_hop = [
            u
            for u, _ in uncovered
            if self._unit_role(u)
            in {"relation_step", "bridge_requirement", "comparison_attribute"}
        ]

        queries = []

        for u in high_hop[:3]:
            uq = self._unit_query(u)

            for title in titles[:3]:
                q = re.sub(r"\s+", " ", f"{title} {uq}").strip()

                if q and q not in queries:
                    queries.append(q)

        if not queries:
            for u, _ in uncovered[:3]:
                q = self._unit_query(u)

                if q and q not in queries:
                    queries.append(q)

        return queries[: self.max_queries]

    def _extract_json(self, text: str) -> dict:
        text = str(text or "").strip()

        try:
            return json.loads(text)
        except Exception:
            pass

        m = re.search(r"\{.*\}", text, flags=re.S)

        if not m:
            return {}

        try:
            return json.loads(m.group(0))
        except Exception:
            return {}

    def _valid_query(
        self,
        query: str,
        ctx: QueryContext,
        state: SearchState,
    ) -> bool:
        q = re.sub(r"\s+", " ", str(query or "")).strip()

        if len(q.split()) < 2 or len(q.split()) > 14:
            return False

        grounding_text = ctx.question + " "

        for u in ctx.support_units:
            grounding_text += (
                " "
                + str(getattr(u, "text", ""))
                + " "
                + str(getattr(u, "query_text", ""))
            )

        for ev in list(getattr(state, "selected", []) or []):
            grounding_text += (
                " "
                + self._title_text(ev)
                + " "
                + str(getattr(ev, "text", "") or "")[:400]
            )

        q_tokens = {t for t in self._norm(q).split() if len(t) > 3}
        g_tokens = {t for t in self._norm(grounding_text).split() if len(t) > 3}

        return bool(q_tokens & g_tokens)

    def plan(self, ctx: QueryContext, state: SearchState) -> list[str]:
        client = OllamaClient(model=self.model, base_url=self.base_url)

        prompt = (
            "You are a retrieval repair planner for multi-hop QA.\n"
            "Do NOT answer the question.\n"
            "Only create missing-hop search queries.\n"
            "Use only entities/relations visible in the question, support requirements, or selected evidence.\n"
            "Return JSON only.\n\n"
            "Rules:\n"
            "- Generate at most 3 short retrieval queries.\n"
            "- Each query should target one missing hop.\n"
            "- Do not guess the final answer.\n"
            "- Do not introduce unrelated entities.\n"
            "- Prefer entity + relation keyword queries.\n\n"
            "JSON schema:\n"
            "{\n"
            '  "needs_repair": true,\n'
            '  "missing_role": "short phrase",\n'
            '  "repair_queries": ["query 1", "query 2", "query 3"]\n'
            "}\n\n"
            f"Question:\n{ctx.question}\n\n"
            f"Current selected evidence:\n{self._selected_summary(state)}\n\n"
            f"Uncovered / weak requirements:\n{self._uncovered_summary(ctx, state)}\n\n"
            "Return JSON:"
        )

        try:
            raw = client.generate(prompt).strip()
            data = self._extract_json(raw)

            queries = data.get("repair_queries", []) if isinstance(data, dict) else []

            if not isinstance(queries, list):
                queries = []

            queries = [
                str(q).strip()
                for q in queries
                if self._valid_query(str(q), ctx, state)
            ]

            queries = list(dict.fromkeys(queries))[: self.max_queries]

        except Exception:
            queries = []

        if not queries:
            queries = self._fallback_queries(ctx, state)

        if self.verbose:
            print_block("LLMRepairPlanner", [f"Repair queries: {queries}"])

        return queries[: self.max_queries]


class EvidenceSetRetriever:
    def __init__(
        self,
        support_extractor,
        beam_search,
        verbose: bool = True,
        use_llm_repair: bool = True,
        llm_model: str = "llama3.2",
        llm_base_url: str = "http://localhost:11434",
        repair_max_queries: int = 3,
        repair_max_additions: int = 2,
        repair_trigger_must_progress: float = 0.72,
        repair_trigger_soft_hit: float = 0.70,
        repair_trigger_hard_hit: float = 0.75,
        repair_trigger_avg_cov: float = 0.52,
    ):
        self.support_extractor = support_extractor
        self.beam_search = beam_search
        self.verbose = verbose
        self.use_llm_repair = use_llm_repair
        self.repair_max_additions = int(repair_max_additions)

        self.repair_trigger_must_progress = repair_trigger_must_progress
        self.repair_trigger_soft_hit = repair_trigger_soft_hit
        self.repair_trigger_hard_hit = repair_trigger_hard_hit
        self.repair_trigger_avg_cov = repair_trigger_avg_cov

        self.repair_planner = LLMRepairPlanner(
            model=llm_model,
            base_url=llm_base_url,
            max_queries=repair_max_queries,
            verbose=verbose,
        )

    def _avg_cov(self, state: SearchState) -> float:
        return (
            sum(state.coverage_scores.values()) / max(1, len(state.coverage_scores))
            if state.coverage_scores
            else 0.0
        )

    def _must_progress(self, state: SearchState) -> float:
        return float((state.notes or {}).get("must_progress", 0.0))

    def _soft_hit_rate(self, state: SearchState) -> float:
        return float((state.notes or {}).get("soft_hit_rate", 0.0))

    def _hard_hit_rate(self, state: SearchState) -> float:
        return float((state.notes or {}).get("hard_hit_rate", 0.0))

    def _unit_role(self, unit) -> str:
        return getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "")

    def _safe_hop_index(self, unit):
        h = getattr(unit, "hop_index", None)

        if h is None:
            return None

        try:
            return int(h)
        except Exception:
            return None

    def _is_complex_multihop(self, ctx: QueryContext) -> bool:
        roles = [self._unit_role(u) for u in ctx.support_units]

        hop_indices = [
            self._safe_hop_index(u)
            for u in ctx.support_units
            if self._safe_hop_index(u) is not None
        ]

        relation_like = sum(
            1
            for r in roles
            if r
            in {
                "relation_step",
                "bridge_requirement",
                "bridge_target",
                "comparison_attribute",
            }
        )

        has_late_hop = any(h >= 2 for h in hop_indices)

        return relation_like >= 2 or has_late_hop

    def _has_repair_evidence(self, state: SearchState) -> bool:
        for ev in list(getattr(state, "selected", []) or []):
            meta = getattr(ev, "metadata", None) or {}

            if meta.get("channel") == "bridge_expansion":
                return True

            if str(meta.get("target_hop", "")).lower() == "followup":
                return True

            if str(meta.get("target_unit", "")).startswith("llm_repair_u"):
                return True

            matched = meta.get("matched_units", []) or []

            if any(str(x).startswith("llm_repair_u") for x in matched):
                return True

        return False

    def _repair_reason(self, ctx: QueryContext, state: SearchState) -> str:
        if not self.use_llm_repair:
            return "disabled"

        feasible = bool(state.feasible)
        must_progress = self._must_progress(state)
        soft_hit = self._soft_hit_rate(state)
        hard_hit = self._hard_hit_rate(state)
        avg_cov = self._avg_cov(state)
        complex_multihop = self._is_complex_multihop(ctx)

        if not feasible:
            return "not_feasible"

        if must_progress < self.repair_trigger_must_progress:
            return "low_must_progress"

        if soft_hit < self.repair_trigger_soft_hit:
            return "low_soft_hit_rate"

        if hard_hit < self.repair_trigger_hard_hit:
            return "low_hard_hit_rate_partial_support_risk"

        if avg_cov < self.repair_trigger_avg_cov:
            return "low_avg_coverage"

        if complex_multihop and avg_cov < 0.72 and soft_hit < 0.85:
            return "complex_partial_support_suspected"

        if complex_multihop and not self._has_repair_evidence(state) and avg_cov < 0.78:
            return "missing_bridge_or_followup_evidence"

        return "not_triggered"

    def _needs_repair(self, ctx: QueryContext, state: SearchState) -> bool:
        return self._repair_reason(ctx, state) not in {"disabled", "not_triggered"}

    def _make_repair_units(
        self,
        ctx: QueryContext,
        queries: list[str],
    ) -> list[SupportUnit]:
        start_idx = len(ctx.support_units) + 1
        units = []

        for i, q in enumerate(queries, start=start_idx):
            units.append(
                SupportUnit(
                    unit_id=f"llm_repair_u{i}",
                    text=f"LLM repair retrieval query: {q}",
                    unit_type="bridge_requirement",
                    weight=0.85,
                    must_cover=False,
                    query_text=q,
                    unit_role="bridge_requirement",
                    hop_index=99,
                    metadata={
                        "source": "llm_repair",
                        "repair_query": q,
                    },
                )
            )

        return units

    def _run_search(self, ctx: QueryContext) -> SearchState:
        state = self.beam_search.search(ctx)
        state.feasible = self.beam_search.scorer.check_feasible(ctx, state, final=True)
        return state

    def _state_key(self, state: SearchState):
        return (
            bool(state.feasible),
            round(self._must_progress(state), 6),
            round(self._soft_hit_rate(state), 6),
            round(self._hard_hit_rate(state), 6),
            round(self._avg_cov(state), 6),
            round(state.state_value, 6),
        )

    def _evidence_key(self, ev) -> str:
        return str(
            getattr(ev, "source_doc_id", None)
            or getattr(ev, "evidence_id", None)
            or ""
        ).strip()

    def _append_only_repair_state(
        self,
        ctx: QueryContext,
        initial_state: SearchState,
        repaired_state: SearchState,
    ) -> tuple[SearchState, list[str]]:
        """
        Monotonic append-only LLM repair.

        The LLM repair branch may contribute additional evidence, but it is
        never allowed to delete, replace, reorder-by-replacement, or overwrite
        the initial evidence set selected by deterministic RECOVER.

        Final invariant:
            final.selected = initial.selected + accepted_new_repair_evidence

        A repair candidate is appended only if it helps an uncovered/weak
        original support unit. Repair-generated auxiliary units are not allowed
        to redefine the original evidence objective.
        """
        initial_selected = list(getattr(initial_state, "selected", []) or [])
        initial_keys = {self._evidence_key(ev) for ev in initial_selected}
        initial_keys.discard("")

        scorer = getattr(self.beam_search, "scorer", None)
        if scorer is None:
            return initial_state, []

        soft_threshold = float(getattr(scorer, "soft_cover_threshold", 0.38))

        # Only original support units are used to decide whether repair is useful.
        # This prevents LLM-generated repair units from pulling the search away
        # from the original question requirements.
        weak_units = [
            u
            for u in list(getattr(ctx, "support_units", []) or [])
            if bool(getattr(u, "must_cover", False))
            and float((initial_state.coverage_scores or {}).get(u.unit_id, 0.0)) < soft_threshold
        ]

        # If the original selected evidence already covers all must-cover units,
        # repair has no missing original requirement to complete. Return unchanged.
        if not weak_units:
            protected_ids = [
                getattr(ev, "source_doc_id", None) or getattr(ev, "evidence_id", "")
                for ev in initial_selected
            ]
            unchanged = initial_state
            unchanged.notes = dict(unchanged.notes or {})
            unchanged.notes["llm_repair_append_only"] = True
            unchanged.notes["llm_repair_added_doc_ids"] = []
            unchanged.notes["llm_repair_protected_doc_ids"] = protected_ids
            unchanged.notes["llm_repair_no_weak_original_units"] = True
            return unchanged, []

        additions = []
        added_keys = set(initial_keys)

        for ev in list(getattr(repaired_state, "selected", []) or []):
            k = self._evidence_key(ev)
            if not k or k in added_keys:
                continue

            # Candidate must improve at least one weak original support unit.
            best_weak_score = 0.0
            for u in weak_units:
                try:
                    best_weak_score = max(best_weak_score, float(scorer.aligner.score(u, ev, ctx)))
                except Exception:
                    pass

            if best_weak_score < soft_threshold:
                continue

            additions.append(ev)
            added_keys.add(k)

            if len(additions) >= max(0, int(self.repair_max_additions)):
                break

        if not additions:
            protected_ids = [
                getattr(ev, "source_doc_id", None) or getattr(ev, "evidence_id", "")
                for ev in initial_selected
            ]
            unchanged = initial_state
            unchanged.notes = dict(unchanged.notes or {})
            unchanged.notes["llm_repair_append_only"] = True
            unchanged.notes["llm_repair_added_doc_ids"] = []
            unchanged.notes["llm_repair_protected_doc_ids"] = protected_ids
            unchanged.notes["llm_repair_no_accepted_additions"] = True
            return unchanged, []

        combined = initial_selected + additions

        # Recompute state on the original context so coverage diagnostics remain
        # comparable with NoRepair. Temporarily allow the fixed repair budget.
        old_max_evidence = getattr(scorer, "max_evidence", None)
        try:
            if old_max_evidence is not None:
                scorer.max_evidence = max(int(old_max_evidence), len(combined))

            new_state = self.beam_search._empty_state(ctx)
            for ev in combined:
                new_state = scorer.expand_state(ev, ctx, new_state)

            new_state.feasible = scorer.check_feasible(ctx, new_state, final=True)
            new_state.state_value = scorer.state_value(ctx, new_state)

        finally:
            if old_max_evidence is not None:
                scorer.max_evidence = old_max_evidence

        added_doc_ids = [
            getattr(ev, "source_doc_id", None) or getattr(ev, "evidence_id", "")
            for ev in additions
        ]
        protected_doc_ids = [
            getattr(ev, "source_doc_id", None) or getattr(ev, "evidence_id", "")
            for ev in initial_selected
        ]

        new_state.notes = dict(new_state.notes or {})
        new_state.notes["llm_repair_append_only"] = True
        new_state.notes["llm_repair_added_doc_ids"] = added_doc_ids
        new_state.notes["llm_repair_protected_doc_ids"] = protected_doc_ids
        new_state.notes["llm_repair_weak_unit_ids"] = [u.unit_id for u in weak_units]

        # Hard invariant: no original evidence may be removed.
        final_keys = {self._evidence_key(ev) for ev in new_state.selected}
        missing_initial = sorted(k for k in initial_keys if k not in final_keys)
        if missing_initial:
            raise RuntimeError(
                "Append-only LLM repair invariant violated. "
                f"Missing initial evidence keys: {missing_initial}"
            )

        return new_state, added_doc_ids

    def _accept_repair(
        self,
        initial_state: SearchState,
        repaired_state: SearchState,
    ) -> bool:
        init_cov = self._avg_cov(initial_state)
        rep_cov = self._avg_cov(repaired_state)

        init_soft = self._soft_hit_rate(initial_state)
        rep_soft = self._soft_hit_rate(repaired_state)

        init_hard = self._hard_hit_rate(initial_state)
        rep_hard = self._hard_hit_rate(repaired_state)

        init_must = self._must_progress(initial_state)
        rep_must = self._must_progress(repaired_state)

        init_key = self._state_key(initial_state)
        rep_key = self._state_key(repaired_state)

        improves = (
            rep_cov >= init_cov + 0.03
            or rep_soft >= init_soft + 0.05
            or rep_hard >= init_hard + 0.05
            or rep_must >= init_must + 0.05
            or rep_key > init_key
        )

        damages = (
            rep_cov < init_cov - 0.02
            or rep_soft < init_soft - 0.05
            or rep_hard < init_hard - 0.05
        )

        return improves and not damages

    def _support_unit_lines(self, ctx: QueryContext) -> list[str]:
        lines = []

        for u in ctx.support_units:
            lines.append(
                f"id={u.unit_id}, "
                f"role={getattr(u, 'unit_role', None) or getattr(u, 'unit_type', '')}, "
                f"hop={getattr(u, 'hop_index', None)}, "
                f"must_cover={getattr(u, 'must_cover', None)}, "
                f"query={getattr(u, 'query_text', '')}"
            )

        return lines

    def _selected_hop_metadata(self, state: SearchState) -> list[str]:
        hops = []

        for ev in list(getattr(state, "selected", []) or []):
            meta = getattr(ev, "metadata", None) or {}

            hop = (
                meta.get("target_hop")
                or meta.get("hop_index")
                or meta.get("hop")
            )

            if hop is not None:
                hops.append(str(hop))

        return sorted(set(hops))

    def _print_final(
        self,
        final_state: SearchState,
        repair_used: bool,
        repair_queries: list[str],
        repair_reason: str,
    ):
        lines = [
            f"Final feasible evidence set size: {len(final_state.selected)}",
            f"Final state value: {final_state.state_value:.4f}",
            f"Final feasible: {final_state.feasible}",
            f"Final must_progress: {self._must_progress(final_state):.4f}",
            f"Final soft_hit_rate: {self._soft_hit_rate(final_state):.4f}",
            f"Final hard_hit_rate: {self._hard_hit_rate(final_state):.4f}",
            f"Final avg coverage: {self._avg_cov(final_state):.4f}",
            f"Final bridge score: {final_state.bridge_score:.4f}",
            f"Final theme score: {final_state.theme_score:.4f}",
            f"Final episodic score: {final_state.episodic_score:.4f}",
            f"Repair reason: {repair_reason}",
            f"Repair used: {repair_used}",
            f"Repair queries: {repair_queries}",
            f"Selected hop metadata: {self._selected_hop_metadata(final_state)}",
            f"Evidence ids: {final_state.selected_ids}",
        ]

        print_block("EvidenceSetRetriever", lines)

    # PAIRWISE_STATE_SELECTOR_RUNTIME_V1
    def _apply_pairwise_state_selector(self, ctx: QueryContext, current_state: SearchState) -> SearchState:
        """Apply the frozen neural selector only to the initial pre-repair state pool."""
        from .pairwise_state_selector_runtime_v1 import (
            get_pairwise_state_selector_runtime_v1,
            pairwise_state_selector_enabled,
        )

        if not pairwise_state_selector_enabled():
            return current_state

        import os

        pool = list(getattr(self.beam_search, "last_final_pool", []) or [])
        if not pool:
            # Explicitly audit the legitimate fallback case.  The neural
            # selector cannot rerank when beam search produced no acceptable
            # final-state pool, so preserve the current RECOVER state.
            audit = {
                "status": "no_reachable_final_pool",
                "pool_size": 0,
                "changed": False,
                "current_score": None,
                "selected_score": None,
                "score_margin_vs_current": None,
                "current_doc_ids": [],
                "selected_doc_ids": [],
            }

            audit_path = os.environ.get(
                "RECOVER_PAIRWISE_STATE_SELECTOR_AUDIT_PATH",
                "",
            ).strip()

            if audit_path:
                import json
                from pathlib import Path

                output = Path(audit_path)
                output.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                record = {
                    "question": ctx.question,
                    **audit,
                }

                with output.open(
                    "a",
                    encoding="utf-8",
                ) as f:
                    f.write(
                        json.dumps(
                            record,
                            ensure_ascii=False,
                            sort_keys=True,
                        )
                        + "\n"
                    )

            current_state.notes = dict(
                current_state.notes or {}
            )

            current_state.notes[
                "pairwise_state_selector_used"
            ] = False

            current_state.notes[
                "pairwise_state_selector_reason"
            ] = "no_reachable_final_pool"

            return current_state

        fail_closed = os.environ.get(
            "RECOVER_PAIRWISE_STATE_SELECTOR_FAIL_CLOSED",
            "1",
        ).lower() in {"1", "true", "yes", "on"}

        try:
            selector = get_pairwise_state_selector_runtime_v1()
            selected_state, audit = selector.select(ctx, pool, current_state)
            selector.append_audit(question=ctx.question, audit=audit)

            selected_state.notes = dict(selected_state.notes or {})
            selected_state.notes["pairwise_state_selector_used"] = True
            selected_state.notes["pairwise_state_selector_pool_size"] = int(
                audit.get("pool_size", 0)
            )
            selected_state.notes["pairwise_state_selector_changed"] = bool(
                audit.get("changed", False)
            )
            selected_state.notes["pairwise_state_selector_score"] = audit.get(
                "selected_score"
            )
            selected_state.notes["pairwise_state_selector_current_score"] = audit.get(
                "current_score"
            )
            return selected_state

        except Exception:
            if fail_closed:
                raise

            current_state.notes = dict(current_state.notes or {})
            current_state.notes["pairwise_state_selector_used"] = False
            current_state.notes["pairwise_state_selector_reason"] = "selector_error_fallback"
            return current_state

    def retrieve(self, question: str) -> tuple[QueryContext, SearchState]:
        units, gist, signature = self.support_extractor.extract(question)

        # Optional deterministic completion for LearnedSU outputs.
        # Off by default. Enable with RECOVER_LEARNED_SU_COMPLETION=1.
        units = complete_learned_support_units(question, units)

        ctx = QueryContext(
            query_id=f"q_{abs(hash(question)) % 10**8}",
            question=question,
            support_units=units,
            query_gist=gist,
            query_signature=signature,
        )

        if self.verbose:
            print_block("SupportUnits", self._support_unit_lines(ctx))

        initial_state = self._run_search(ctx)
        initial_state = self._apply_pairwise_state_selector(ctx, initial_state)

        final_state = initial_state
        repair_used = False
        repair_queries: list[str] = []
        repair_reason = self._repair_reason(ctx, initial_state)

        if self._needs_repair(ctx, initial_state):
            repair_queries = self.repair_planner.plan(ctx, initial_state)

            if repair_queries:
                repaired_ctx = replace(
                    ctx,
                    support_units=ctx.support_units
                    + self._make_repair_units(ctx, repair_queries),
                    metadata={
                        **(ctx.metadata or {}),
                        "llm_repair_used": True,
                        "llm_repair_queries": repair_queries,
                        "llm_repair_reason": repair_reason,
                    },
                )

                repaired_state = self._run_search(repaired_ctx)

                # Append-only repair: the LLM branch may add useful missing-hop
                # evidence, but it cannot replace/delete the initial RECOVER set.
                appended_state, added_doc_ids = self._append_only_repair_state(
                    ctx=ctx,
                    initial_state=initial_state,
                    repaired_state=repaired_state,
                )

                if added_doc_ids:
                    final_state = appended_state
                    repair_used = True
                else:
                    final_state = initial_state
                    final_state.notes = dict(final_state.notes or {})
                    final_state.notes["llm_repair_rejected"] = True
                    final_state.notes["llm_repair_queries"] = repair_queries
                    final_state.notes["llm_repair_reason"] = repair_reason
                    final_state.notes["llm_repair_append_only"] = True
                    final_state.notes["llm_repair_added_doc_ids"] = []

        final_state.notes = dict(final_state.notes or {})
        final_state.notes["llm_repair_used"] = repair_used
        final_state.notes["llm_repair_queries"] = repair_queries
        final_state.notes["llm_repair_reason"] = repair_reason
        final_state.notes["llm_repair_rejected"] = (
            bool(final_state.notes.get("llm_repair_rejected", False))
            if not repair_used
            else False
        )

        if self.verbose:
            self._print_final(
                final_state=final_state,
                repair_used=repair_used,
                repair_queries=repair_queries,
                repair_reason=repair_reason,
            )

        return ctx, final_state
