from __future__ import annotations

import heapq
import itertools
import os
from typing import Any


def _as_float(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except Exception:
        return float(default)


def _state_doc_key(searcher: Any, state: Any) -> tuple[str, ...]:
    ids = list(getattr(state, "selected_ids", []) or [])
    if ids:
        return tuple(sorted(str(x) for x in ids))

    selected = list(getattr(state, "selected", []) or [])
    out = []
    for ev in selected:
        out.append(
            str(
                getattr(ev, "source_doc_id", None)
                or getattr(ev, "evidence_id", None)
                or getattr(ev, "title", None)
                or id(ev)
            )
        )
    return tuple(sorted(out))


def _avg_coverage(state: Any) -> float:
    cov = getattr(state, "coverage_scores", None) or {}
    if not cov:
        return 0.0
    return sum(_as_float(v) for v in cov.values()) / max(1, len(cov))


def _note_float(state: Any, key: str, default: float = 0.0) -> float:
    notes = getattr(state, "notes", None) or {}
    if not isinstance(notes, dict):
        return float(default)
    return _as_float(notes.get(key, default), default)


def _priority(searcher: Any, ctx: Any, state: Any) -> float:
    """
    Best-first priority.

    This is A*-inspired, but we do not claim strict admissible A* optimality.
    It uses the existing RECOVER state_value plus a bounded remaining-coverage
    potential.
    """
    base = _as_float(getattr(state, "state_value", 0.0), 0.0)

    selected = list(getattr(state, "selected", []) or [])
    depth = len(selected)
    max_steps = max(1, int(getattr(searcher, "max_steps", 4) or 4))
    remaining_steps = max(0, max_steps - depth)
    remaining_ratio = remaining_steps / max(1.0, float(max_steps))

    avg_cov = _avg_coverage(state)
    must_progress = _note_float(state, "must_progress", 0.0)
    soft_hit = _note_float(state, "soft_hit_rate", 0.0)

    coverage_gap = max(0.0, 1.0 - avg_cov)
    must_gap = max(0.0, 1.0 - must_progress)
    soft_gap = max(0.0, 1.0 - soft_hit)

    h_weight = _as_float(os.getenv("RECOVER_BESTFS_HEURISTIC_WEIGHT", "0.20"), 0.20)
    length_penalty = _as_float(os.getenv("RECOVER_BESTFS_LENGTH_PENALTY", "0.005"), 0.005)

    heuristic = h_weight * remaining_ratio * (
        0.50 * coverage_gap
        + 0.35 * must_gap
        + 0.15 * soft_gap
    )

    return base + heuristic - length_penalty * depth


def _better_final(searcher: Any, ctx: Any, a: Any, b: Any) -> bool:
    if b is None:
        return True
    try:
        return searcher._final_rank_key(ctx, a) > searcher._final_rank_key(ctx, b)
    except Exception:
        return _as_float(getattr(a, "state_value", 0.0)) > _as_float(getattr(b, "state_value", 0.0))


def best_first_search(searcher: Any, ctx: Any) -> Any:
    """
    Budgeted anytime best-first evidence-set search.

    Difference from beam search:
      - Beam keeps top B states at each depth.
      - BestFS keeps a global priority queue of partial evidence sets.
      - Final output is still selected by RECOVER's final-state objective.
    """
    max_expansions = int(os.getenv("RECOVER_BESTFS_MAX_EXPANSIONS", "80"))
    max_open = int(os.getenv("RECOVER_BESTFS_MAX_OPEN", "128"))
    candidate_budget_env = int(os.getenv("RECOVER_BESTFS_CANDIDATE_BUDGET", "0"))

    root = searcher._empty_state(ctx)

    heap = []
    counter = itertools.count()

    root_priority = _priority(searcher, ctx, root)
    heapq.heappush(heap, (-root_priority, next(counter), root))

    best_any = root
    best_final = None

    expanded_count = 0
    pushed_count = 1
    seen_best_priority = {}

    while heap and expanded_count < max_expansions:
        neg_pri, _, state = heapq.heappop(heap)
        pri = -neg_pri

        key = _state_doc_key(searcher, state)
        old_pri = seen_best_priority.get(key)
        if old_pri is not None and pri + 1e-9 < old_pri:
            continue
        seen_best_priority[key] = pri

        if _as_float(getattr(state, "state_value", 0.0)) > _as_float(getattr(best_any, "state_value", 0.0)):
            best_any = state

        if searcher._is_acceptable_final(ctx, state):
            if _better_final(searcher, ctx, state, best_final):
                best_final = state

            # Do not expand already-complete states unless explicitly requested.
            expand_finals = str(os.getenv("RECOVER_BESTFS_EXPAND_FINALS", "0")).lower() in {
                "1", "true", "yes", "on"
            }
            if not expand_finals:
                continue

        selected = list(getattr(state, "selected", []) or [])
        if len(selected) >= int(getattr(searcher, "max_steps", 4) or 4):
            continue

        candidates = searcher.generator.generate(
            ctx,
            state=state,
            top_k=searcher.candidate_top_k,
        )

        default_budget = max(searcher.candidate_top_k, searcher.beam_size + 2)
        candidate_budget = candidate_budget_env if candidate_budget_env > 0 else default_budget

        budgeted_candidates = [
            cand
            for cand in candidates[:candidate_budget]
            if searcher._linked_candidate_allowed(ctx, state, cand)
        ]

        # Keep existing linked-entity append behavior.
        for cand in candidates[candidate_budget:]:
            meta = getattr(cand, "metadata", None) or {}
            if (
                isinstance(meta, dict)
                and meta.get("channel") == "linked_entity"
                and searcher._linked_candidate_allowed(ctx, state, cand)
            ):
                budgeted_candidates.append(cand)

        selected_doc_keys = searcher._selected_doc_keys(state)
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

            cand_doc_key = searcher._candidate_doc_key(cand)

            if cand_doc_key and cand_doc_key in selected_doc_keys:
                continue
            if cand_doc_key and cand_doc_key in seen_candidate_doc_keys:
                continue
            if cand_doc_key:
                seen_candidate_doc_keys.add(cand_doc_key)

            child = searcher.scorer.expand_state(cand, ctx, state)
            child_priority = _priority(searcher, ctx, child)
            child_key = _state_doc_key(searcher, child)

            old_child_priority = seen_best_priority.get(child_key)
            if old_child_priority is not None and child_priority <= old_child_priority + 1e-9:
                continue

            seen_best_priority[child_key] = child_priority
            heapq.heappush(heap, (-child_priority, next(counter), child))
            pushed_count += 1

            if _as_float(getattr(child, "state_value", 0.0)) > _as_float(getattr(best_any, "state_value", 0.0)):
                best_any = child

            if searcher._is_acceptable_final(ctx, child):
                if _better_final(searcher, ctx, child, best_final):
                    best_final = child

        expanded_count += 1

        if len(heap) > max_open:
            heap = heapq.nsmallest(max_open, heap)
            heapq.heapify(heap)

    final_state = best_final if best_final is not None else best_any

    try:
        final_state.notes = dict(final_state.notes or {})
        final_state.notes["best_first_search"] = True
        final_state.notes["best_first_expanded_count"] = expanded_count
        final_state.notes["best_first_pushed_count"] = pushed_count
        final_state.notes["best_first_open_remaining"] = len(heap)
        final_state.notes["best_first_max_expansions"] = max_expansions
        final_state.notes["best_first_max_open"] = max_open
        final_state.notes["best_first_candidate_budget"] = candidate_budget_env
        final_state.notes["best_first_heuristic_weight"] = _as_float(
            os.getenv("RECOVER_BESTFS_HEURISTIC_WEIGHT", "0.20"), 0.20
        )
    except Exception:
        pass

    return final_state
