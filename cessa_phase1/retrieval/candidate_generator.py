from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import replace

from ..schemas import EvidenceItem, QueryContext, SearchState
from ..utils import print_block, content_tokens


class CandidateGenerator:
    def __init__(
        self,
        sparse_retriever,
        semantic_retriever,
        theme_calibrator=None,
        verbose: bool = True,
        uncovered_threshold: float = 0.55,
        sparse_top_k: int = 6,
        semantic_top_k: int = 6,
        theme_top_k: int = 3,
        support_unit_top_k: int = 3,
        bridge_top_k: int = 3,
        retrieval_mode: str = "cessa",
    ):
        self.sparse = sparse_retriever
        self.semantic = semantic_retriever
        self.theme_calibrator = theme_calibrator
        self.verbose = verbose
        self.uncovered_threshold = uncovered_threshold
        self.sparse_top_k = sparse_top_k
        self.semantic_top_k = semantic_top_k
        self.theme_top_k = theme_top_k
        self.support_unit_top_k = support_unit_top_k
        self.bridge_top_k = bridge_top_k
        self.retrieval_mode = retrieval_mode

    # ------------------------------------------------------------------
    # copy / metadata helpers
    # ------------------------------------------------------------------

    def _clone_item(self, item: EvidenceItem) -> EvidenceItem:
        return replace(item, metadata=deepcopy(item.metadata or {}))

    def _clear_query_metadata(self, item: EvidenceItem) -> None:
        stale_keys = [
            "matched_units",
            "channel",
            "target_unit",
            "target_role",
            "target_query",
            "target_hop",
            "bridge_query",
            "bridge_entity",
            "bridge_validation_score",
            "bridge_validation_tier",
            "bridge_validation_reason",
            "bridge_answer_terms",
            "novelty_bonus",
            "base_score",
        ]

        for key in stale_keys:
            item.metadata.pop(key, None)

    def _merge(self, groups: list[list[EvidenceItem]]) -> list[EvidenceItem]:
        merged: dict[str, EvidenceItem] = {}

        for group in groups:
            for item in group:
                if item.evidence_id not in merged:
                    merged[item.evidence_id] = self._clone_item(item)
                    continue

                cur = merged[item.evidence_id]

                cur.score_sparse = max(cur.score_sparse, item.score_sparse)
                cur.score_semantic = max(cur.score_semantic, item.score_semantic)
                cur.score_theme = max(cur.score_theme, item.score_theme)
                cur.score_episode = max(cur.score_episode, item.score_episode)

                old_units = list(cur.metadata.get("matched_units", []))
                new_units = list(item.metadata.get("matched_units", []))

                merged_units = []
                for u in old_units + new_units:
                    if u not in merged_units:
                        merged_units.append(u)

                cur.metadata.update(deepcopy(item.metadata or {}))

                if merged_units:
                    cur.metadata["matched_units"] = merged_units

        return list(merged.values())

    # ------------------------------------------------------------------
    # support-unit helpers
    # ------------------------------------------------------------------

    def _unit_role(self, unit) -> str:
        return getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "")

    def _unit_query(self, unit) -> str:
        return (
            getattr(unit, "query_text", None)
            or getattr(unit, "retrieval_text", None)
            or unit.text
        )

    def _ordered_uncovered_units(self, units):
        role_priority = {
            "anchor": 0,
            "comparison_target": 0,
            "relation_step": 1,
            "bridge_requirement": 2,
            "comparison_attribute": 2,
            "constraint": 3,
            "answer_type": 9,
        }

        return sorted(
            units,
            key=lambda u: (
                role_priority.get(self._unit_role(u), 8),
                getattr(u, "hop_index", 99)
                if getattr(u, "hop_index", None) is not None
                else 99,
                u.unit_id,
            ),
        )

    def _top_k_for_role(self, role: str, top_k: int) -> int:
        if role in {"anchor", "comparison_target"}:
            return min(4, self.support_unit_top_k)

        if role in {"relation_step", "comparison_attribute"}:
            return min(max(3, top_k // 2), self.support_unit_top_k)

        if role == "bridge_requirement":
            return min(max(3, top_k // 2), self.bridge_top_k)

        if role == "constraint":
            return min(2, self.support_unit_top_k)

        return min(2, self.support_unit_top_k)

    def _search_for_unit(self, unit, top_k: int) -> list[EvidenceItem]:
        role = self._unit_role(unit)
        query = self._unit_query(unit)
        k = self._top_k_for_role(role, top_k)

        if not query:
            return []

        if role in {"anchor", "comparison_target"}:
            group = self.sparse.search(query, top_k=k)

        elif role in {"relation_step", "comparison_attribute", "bridge_requirement"}:
            sparse_group = self.sparse.search(query, top_k=k)
            semantic_group = self.semantic.search(query, top_k=k)
            group = self._merge([sparse_group, semantic_group])

        else:
            group = self.semantic.search(query, top_k=k)

        clean_group: list[EvidenceItem] = []

        for raw_item in group:
            it = self._clone_item(raw_item)
            self._clear_query_metadata(it)

            it.metadata["matched_units"] = [unit.unit_id]
            it.metadata["channel"] = "support_unit"
            it.metadata["target_unit"] = unit.unit_id
            it.metadata["target_role"] = role
            it.metadata["target_query"] = query
            it.metadata["target_hop"] = getattr(unit, "hop_index", None)

            clean_group.append(it)

        return clean_group

    def _bridge_queries_from_units(self, ordered_units) -> list[str]:
        queries: list[str] = []

        relation_units = [
            u for u in ordered_units
            if self._unit_role(u) == "relation_step"
        ]

        bridge_units = [
            u for u in ordered_units
            if self._unit_role(u) == "bridge_requirement"
        ]

        comparison_attr_units = [
            u for u in ordered_units
            if self._unit_role(u) == "comparison_attribute"
        ]

        for u in bridge_units:
            q = self._unit_query(u)
            if q and q not in queries:
                queries.append(q)

        if len(relation_units) >= 2:
            relation_units = sorted(
                relation_units,
                key=lambda u: (
                    getattr(u, "hop_index", 99)
                    if getattr(u, "hop_index", None) is not None
                    else 99
                ),
            )
            q = f"{self._unit_query(relation_units[0])} {self._unit_query(relation_units[1])}"
            if q and q not in queries:
                queries.append(q)

        for u in comparison_attr_units:
            q = self._unit_query(u)
            if q and q not in queries:
                queries.append(q)

        return queries[:3]

    # ------------------------------------------------------------------
    # bridge-entity expansion helpers
    # ------------------------------------------------------------------

    def _norm(self, text: str) -> str:
        text = str(text).lower().strip()
        text = re.sub(r"[^a-z0-9À-ÖØ-öø-ÿ\s'.\-]", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _title_text(self, ev: EvidenceItem) -> str:
        meta = ev.metadata or {}
        return str(
            meta.get("title_clean")
            or meta.get("title")
            or ev.source_doc_id
            or ""
        )

    def _selected_text(self, state: SearchState | None) -> str:
        if state is None:
            return ""

        parts = []
        for ev in state.selected:
            title = self._title_text(ev)
            if title:
                parts.append(title)
            parts.append(ev.text)

        return "\n".join(parts)

    def _linked_entity_candidates_enabled(self) -> bool:
        """
        Off by default.

        Enable with:
            RECOVER_LINKED_ENTITY_CANDIDATES=1

        Purpose:
        If a selected evidence page mentions another context-document title,
        add that linked/mentioned document as a candidate. This directly helps
        multi-hop cases such as:
            film page -> director page
            person page -> parent page
        """
        import os
        return os.environ.get("RECOVER_LINKED_ENTITY_CANDIDATES", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _title_tokens_for_linking(self, title: str) -> set[str]:
        stop = {
            "the", "a", "an", "of", "in", "on", "for", "to", "by", "with",
            "and", "or", "is", "are", "was", "were",
            "film", "movie", "prince", "director", "person"
        }

        toks = []
        cur = []

        for ch in self._norm(title):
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

    def _title_is_mentioned(self, title: str, selected_text: str) -> bool:
        title_n = self._norm(title)
        selected_n = self._norm(selected_text)

        if not title_n or not selected_n:
            return False

        # Strict exact-title linking only.
        # This avoids false links such as:
        #   John V, Prince of Anhalt-Zerbst -> John VI, Prince of Anhalt-Zerbst
        # while preserving true links such as:
        #   Ronnie Rocket -> David Lynch
        #   John V -> Ernest I, Prince of Anhalt-Dessau
        if len(title_n) >= 4 and title_n in selected_n:
            return True

        return False


    def _linked_entity_candidates(
        self,
        ctx: QueryContext,
        state: SearchState | None,
        top_k: int,
    ) -> list[EvidenceItem]:
        if not self._linked_entity_candidates_enabled():
            return []

        if state is None or not state.selected:
            return []

        selected_text = self._selected_text(state)
        selected_titles = {
            self._norm(self._title_text(ev))
            for ev in state.selected
            if self._title_text(ev)
        }

        group: list[EvidenceItem] = []
        seen = set()

        # ctx.raw_candidates is the benchmark/context corpus.
        for raw_item in list(ctx.raw_candidates or []):
            title = self._title_text(raw_item)
            title_n = self._norm(title)

            if not title_n:
                continue

            if title_n in selected_titles:
                continue

            if title_n in seen:
                continue

            if not self._title_is_mentioned(title, selected_text):
                continue

            it = self._clone_item(raw_item)
            self._clear_query_metadata(it)

            # Give this candidate enough retrieval prior to survive candidate
            # merging/ranking, while still leaving final choice to coverage/scoring.
            it.score_semantic = max(float(it.score_semantic), 0.75)
            it.score_theme = max(float(it.score_theme), 0.50)

            it.metadata["channel"] = "linked_entity"
            it.metadata["linked_entity_title"] = title
            it.metadata["linked_entity_reason"] = "context_title_mentioned_in_selected_evidence"
            it.metadata["linked_from_selected"] = True
            it.metadata["base_score"] = max(
                float(it.metadata.get("base_score", 0.0) or 0.0),
                1.25,
            )

            group.append(it)
            seen.add(title_n)

            if len(group) >= max(top_k, self.bridge_top_k, 6):
                break

        return group


    def _is_bad_bridge_entity(self, entity: str, ctx: QueryContext) -> bool:
        e = entity.strip(" ,.;:\"'()[]{}")
        low = e.lower()

        if len(e) < 3:
            return True

        bad_exact = {
            "he",
            "she",
            "it",
            "they",
            "his",
            "her",
            "him",
            "its",
            "their",
            "the",
            "this",
            "that",
            "these",
            "those",
            "film",
            "song",
            "award",
            "director",
            "performer",
            "writer",
            "author",
            "mother",
            "father",
            "parents",
            "spouse",
            "wife",
            "husband",
            "british",
            "american",
            "french",
            "italian",
            "russian",
            "greek",
            "egyptian",
            "nice",
            "new york",
            "united states",
            "united kingdom",
        }

        if low in bad_exact:
            return True

        if low.startswith(("the ", "a ", "an ")):
            return True

        q_low = ctx.question.lower()
        if low == q_low:
            return True

        if len(e.split()) > 6:
            return True

        if re.fullmatch(r"\d{3,4}", low):
            return True

        return False

    def _extract_capitalized_entities(self, text: str, ctx: QueryContext) -> list[str]:
        if not text:
            return []

        pattern = (
            r"\b(?:[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’.\-]*|[A-Z]\.)"
            r"(?:\s+(?:of|de|del|da|du|di|la|le|van|von|the|and|"
            r"[A-Z][A-Za-zÀ-ÖØ-öø-ÿ'’.\-]*|[A-Z]\.))*"
        )

        raw = re.findall(pattern, text)
        cleaned = []

        for ent in raw:
            ent = ent.strip(" ,.;:\"'()[]{}")
            ent = re.sub(r"\s+", " ", ent).strip()

            if not ent:
                continue

            if self._is_bad_bridge_entity(ent, ctx):
                continue

            cleaned.append(ent)

        deduped = []
        seen = set()

        for ent in cleaned:
            key = ent.lower()
            if key not in seen:
                seen.add(key)
                deduped.append(ent)

        return deduped

    def _entities_after_marker(
        self,
        text: str,
        marker_pattern: str,
        ctx: QueryContext,
        pick: str = "first",
        window: int = 140,
    ) -> list[str]:
        entities = []

        for m in re.finditer(marker_pattern, text, flags=re.I):
            span = text[m.end(): m.end() + window]

            # Avoid drifting too far into the next sentence, but do not split on initials like "T."
            hard_cut = re.search(r"\.\s+[A-Z][a-z]", span)
            if hard_cut:
                span = span[: hard_cut.start() + 1]

            ents = self._extract_capitalized_entities(span, ctx)

            if not ents:
                continue

            if pick == "last":
                entities.append(ents[-1])
            else:
                entities.append(ents[0])

        deduped = []
        seen = set()

        for ent in entities:
            key = ent.lower()
            if key not in seen:
                seen.add(key)
                deduped.append(ent)

        return deduped

    def _bridge_entities_from_selected(
        self,
        ctx: QueryContext,
        state: SearchState | None,
        ordered_uncovered,
    ) -> list[str]:
        if state is None or not state.selected:
            return []

        text = self._selected_text(state)
        question_n = self._norm(ctx.question)

        unit_text = " ".join(
            [
                str(getattr(u, "text", ""))
                + " "
                + str(getattr(u, "query_text", ""))
                + " "
                + str((getattr(u, "metadata", None) or {}).get("relation", ""))
                for u in ctx.support_units
            ]
        )
        unit_n = self._norm(unit_text)

        entities: list[str] = []

        def add_many(values: list[str]) -> None:
            for v in values:
                if v and not self._is_bad_bridge_entity(v, ctx):
                    entities.append(v)

        if "director" in question_n or "director" in unit_n:
            add_many(self._entities_after_marker(text, r"\bwritten and directed by\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bdirected by\b", ctx, pick="first"))

        if "performer" in question_n or "performed" in question_n or "song" in question_n or "performer" in unit_n:
            add_many(self._entities_after_marker(text, r"\bwritten and performed by\b", ctx, pick="last"))
            add_many(self._entities_after_marker(text, r"\bperformed by\b", ctx, pick="last"))
            add_many(self._entities_after_marker(text, r"\bsung by\b", ctx, pick="last"))
            add_many(self._entities_after_marker(text, r"\brecorded by\b", ctx, pick="last"))

        if any(x in question_n or x in unit_n for x in ["mother", "father", "spouse", "wife", "husband", "maternal"]):
            add_many(self._entities_after_marker(text, r"\bby his wife\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bby her husband\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bhis wife\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bher husband\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bwife\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bhusband\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bmother\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bfather\b", ctx, pick="first"))

        if "writer" in question_n or "author" in question_n or "wrote" in question_n or "writer" in unit_n:
            add_many(self._entities_after_marker(text, r"\bwritten by\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bwrote\b", ctx, pick="first"))
            add_many(self._entities_after_marker(text, r"\bauthor\b", ctx, pick="first"))

        # Add selected titles as weak bridge candidates. They will be filtered later.
        for ev in state.selected:
            title = self._title_text(ev)
            if title and not self._is_bad_bridge_entity(title, ctx):
                entities.append(title)

        deduped = []
        seen = set()

        for ent in entities:
            ent = ent.strip(" ,.;:\"'()[]{}")
            ent = re.sub(r"\s+", " ", ent).strip()
            key = ent.lower()

            if not ent or key in seen:
                continue

            if self._is_bad_bridge_entity(ent, ctx):
                continue

            seen.add(key)
            deduped.append(ent)

        return deduped[:8]

    def _answer_terms_from_units(self, ctx: QueryContext, ordered_uncovered) -> list[str]:
        text = " ".join(
            [
                str(getattr(u, "text", ""))
                + " "
                + str(getattr(u, "query_text", ""))
                + " "
                + str((getattr(u, "metadata", None) or {}).get("relation", ""))
                + " "
                + str((getattr(u, "metadata", None) or {}).get("attribute", ""))
                for u in ctx.support_units
            ]
        )
        q = f"{ctx.question} {text}".lower()

        terms = []

        if "place of death" in q or "died in" in q:
            terms.append("place of death died death")

        if "death date" in q or " when did " in f" {q} " or " die" in q:
            terms.append("death date died death")

        if "birthplace" in q or "born" in q or "place of birth" in q:
            terms.append("born birthplace place of birth")

        if "birth date" in q:
            terms.append("born date of birth")

        if "award" in q or "grammy" in q:
            terms.append("award Grammy prize")

        if "workplace" in q or "work organization" in q or "work at" in q:
            terms.append("workplace worked organization job")

        if "league" in q:
            terms.append("league plays for football club")

        if "country" in q or "nationality" in q:
            terms.append("country nationality from")

        if "father of mother" in q or "maternal grandfather" in q:
            terms.append("father parents family")
            terms.append("father of mother")

        if "mother" in q and "death" not in q:
            terms.append("mother parents family")

        if "father" in q and "death" not in q:
            terms.append("father parents family")

        if "release date" in q or "came out first" in q:
            terms.append("released release date premiered")

        if "lifespan" in q or "lived longer" in q:
            terms.append("born died lifespan age")

        if not terms:
            high_hop_units = sorted(
                [
                    u for u in ordered_uncovered
                    if self._unit_role(u) in {"relation_step", "comparison_attribute", "bridge_requirement"}
                ],
                key=lambda u: getattr(u, "hop_index", 0) or 0,
                reverse=True,
            )

            for u in high_hop_units[:2]:
                query = self._unit_query(u)
                toks = content_tokens(query)[:6]
                if toks:
                    terms.append(" ".join(toks))

        deduped = []
        seen = set()

        for t in terms:
            t = re.sub(r"\s+", " ", t).strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                deduped.append(t)

        return deduped[:4]

    def _target_units_for_bridge_expansion(self, ordered_uncovered) -> list:
        target_units = [
            u for u in ordered_uncovered
            if self._unit_role(u) in {"relation_step", "comparison_attribute"}
            and ((getattr(u, "hop_index", None) or 0) >= 2)
        ]

        if target_units:
            return target_units[:3]

        target_units = [
            u for u in ordered_uncovered
            if self._unit_role(u) in {"relation_step", "comparison_attribute", "bridge_requirement"}
        ]

        return target_units[:3]

    def _followup_bridge_expansion_queries(
        self,
        ctx: QueryContext,
        state: SearchState | None,
        ordered_uncovered,
    ) -> list[tuple[str, str, str, list]]:
        if state is None or not state.selected:
            return []

        entities = self._bridge_entities_from_selected(ctx, state, ordered_uncovered)
        answer_terms = self._answer_terms_from_units(ctx, ordered_uncovered)
        target_units = self._target_units_for_bridge_expansion(ordered_uncovered)

        if not entities or not answer_terms:
            return []

        selected_titles = {self._norm(self._title_text(ev)) for ev in state.selected}
        question_n = self._norm(ctx.question)

        queries: list[tuple[str, str, str, list]] = []
        seen = set()

        for ent in entities:
            ent_n = self._norm(ent)

            # Avoid querying the original anchor title itself if we found other bridge entities.
            if ent_n in question_n and ent_n in selected_titles and len(entities) > 1:
                continue

            for terms in answer_terms:
                query = f"{ent} {terms}"
                query = re.sub(r"\s+", " ", query).strip()
                key = query.lower()

                if key in seen:
                    continue

                seen.add(key)
                queries.append((query, ent, terms, target_units))

        return queries[:8]

    def _answer_term_hit_count(self, answer_terms: str, text: str) -> int:
        terms = set(content_tokens(answer_terms))
        text_tokens = set(content_tokens(text))

        weak_terms = {
            "place",
            "date",
            "family",
            "person",
            "entity",
            "organization",
        }

        terms = {t for t in terms if t not in weak_terms}

        if not terms:
            return 0

        return len(terms & text_tokens)

    def _validate_bridge_candidate(
        self,
        item: EvidenceItem,
        bridge_entity: str,
        answer_terms: str,
    ) -> tuple[str, float, str]:
        """
        Validate bridge-expanded evidence with a graded decision.

        Return:
            tier:
                "strong" = safe to claim target missing units
                "weak"   = plausible bridge evidence, keep it, but do NOT claim units
                "reject" = discard
            score:
                cheap lexical validation score
            reason:
                comma-separated explanation for debugging

        General principle:
        - Full validation requires entity evidence + answer-type evidence.
        - Weak validation allows entity-title bridge pages even when the answer
          phrase is not visible in the short snippet. This recovers recall for
          large/full datasets without polluting coverage with fake matched units.
        """
        title = self._title_text(item)
        combined = f"{title}\n{item.text}"

        title_n = self._norm(title)
        text_n = self._norm(item.text)
        combined_n = self._norm(combined)
        entity_n = self._norm(bridge_entity)

        score = 0.0
        reasons: list[str] = []

        # -------------------------
        # Entity signal
        # -------------------------
        if entity_n and entity_n == title_n:
            score += 0.55
            reasons.append("entity_exact_title")
        elif entity_n and (entity_n in title_n or title_n in entity_n):
            score += 0.40
            reasons.append("entity_partial_title")
        elif entity_n and entity_n in text_n:
            score += 0.25
            reasons.append("entity_in_text")

        # -------------------------
        # Answer-type signal
        # -------------------------
        answer_hits = self._answer_term_hit_count(answer_terms, combined)

        if answer_hits >= 2:
            score += 0.35
            reasons.append("answer_terms_2plus")
        elif answer_hits == 1:
            score += 0.18
            reasons.append("answer_terms_1")

        answer_low = answer_terms.lower()

        if "place of death" in answer_low:
            if any(p in combined_n for p in ["died in", "place of death", "death place"]):
                score += 0.25
                reasons.append("death_place_phrase")

        if "death date" in answer_low:
            if any(p in combined_n for p in ["died", "death", "date of death"]):
                score += 0.20
                reasons.append("death_phrase")

        if "birthplace" in answer_low or "place of birth" in answer_low:
            if any(p in combined_n for p in ["born in", "birthplace", "place of birth"]):
                score += 0.25
                reasons.append("birthplace_phrase")

        if "award" in answer_low or "grammy" in answer_low:
            if any(p in combined_n for p in ["grammy", "award", "prize"]):
                score += 0.25
                reasons.append("award_phrase")

        if "workplace" in answer_low:
            if any(
                p in combined_n
                for p in ["worked", "work", "employed", "minister", "united nations", "organization"]
            ):
                score += 0.20
                reasons.append("work_phrase")

        if "league" in answer_low:
            if any(p in combined_n for p in ["league", "division", "plays for", "club"]):
                score += 0.20
                reasons.append("league_phrase")

        if "father" in answer_low or "mother" in answer_low:
            if any(p in combined_n for p in ["father", "mother", "parents", "daughter of", "son of"]):
                score += 0.20
                reasons.append("family_phrase")

        has_exact_title = "entity_exact_title" in reasons
        has_partial_title = "entity_partial_title" in reasons
        has_entity_signal = any(
            r in reasons
            for r in ["entity_exact_title", "entity_partial_title", "entity_in_text"]
        )
        has_answer_signal = any(
            (r.startswith("answer_terms") or r.endswith("_phrase"))
            for r in reasons
            if not r.startswith("entity_")
        )

        # -------------------------
        # Graded decision
        # -------------------------
        # Strong: safe to mark target units. This is the old "valid" case.
        if score >= 0.55 and has_entity_signal and has_answer_signal:
            tier = "strong"

        # Weak: likely bridge page, but answer support is not proven in snippet.
        # Keep it as a candidate, but DO NOT give matched_units.
        elif has_exact_title and score >= 0.50:
            tier = "weak"

        elif has_partial_title and score >= 0.42:
            tier = "weak"

        elif has_entity_signal and has_answer_signal and score >= 0.45:
            tier = "weak"

        # Weak entity-in-text cases are allowed only if there is some answer signal.
        elif "entity_in_text" in reasons and has_answer_signal and score >= 0.43:
            tier = "weak"

        else:
            tier = "reject"

        return tier, round(score, 4), ",".join(reasons)

    def _search_bridge_expansion(
        self,
        query: str,
        bridge_entity: str,
        answer_terms: str,
        target_units: list,
        top_k: int,
    ) -> list[EvidenceItem]:
        k = max(4, min(max(top_k, self.bridge_top_k), top_k + self.bridge_top_k))

        sparse_group = self.sparse.search(query, top_k=k)
        semantic_group = self.semantic.search(query, top_k=k)
        group = self._merge([sparse_group, semantic_group])

        target_unit_ids = [u.unit_id for u in target_units]
        clean_group: list[EvidenceItem] = []

        for raw_item in group:
            it = self._clone_item(raw_item)
            self._clear_query_metadata(it)

            tier, validation_score, reason = self._validate_bridge_candidate(
                it,
                bridge_entity=bridge_entity,
                answer_terms=answer_terms,
            )

            if tier == "reject":
                continue

            # Strong candidates are allowed to claim missing target units.
            # Weak candidates are kept as plausible second-hop evidence, but they
            # do not get fake coverage credit. The aligner/scorer must earn it.
            if tier == "strong" and target_unit_ids:
                it.metadata["matched_units"] = target_unit_ids

            it.metadata["channel"] = "bridge_expansion"
            it.metadata["bridge_query"] = query
            it.metadata["bridge_entity"] = bridge_entity
            it.metadata["bridge_answer_terms"] = answer_terms
            it.metadata["bridge_validation_score"] = validation_score
            it.metadata["bridge_validation_tier"] = tier
            it.metadata["bridge_validation_reason"] = reason
            it.metadata["target_role"] = "bridge_expansion"
            it.metadata["target_query"] = query
            it.metadata["target_hop"] = "followup"

            # Ranking bump:
            # - strong: enough to compete with normal candidates
            # - weak: visible, but cannot dominate
            if tier == "strong":
                it.score_semantic = max(it.score_semantic, validation_score * 0.35)
            elif tier == "weak":
                it.score_semantic = max(it.score_semantic, validation_score * 0.18)

            clean_group.append(it)

        return clean_group

    # ------------------------------------------------------------------
    # scoring helpers
    # ------------------------------------------------------------------

    def _novelty_bonus(
        self,
        item: EvidenceItem,
        ctx: QueryContext,
        state: SearchState | None,
    ) -> float:
        if state is None:
            return 0.0

        bonus = 0.0
        channel = item.metadata.get("channel", "")

        uncovered_units = [
            u.unit_id
            for u in ctx.support_units
            if state.coverage_scores.get(u.unit_id, 0.0) < self.uncovered_threshold
        ]
        uncovered_set = set(uncovered_units)

        matched_units = set(item.metadata.get("matched_units", []))
        newly_targeted = len(uncovered_set & matched_units)

        target_role = item.metadata.get("target_role", "")

        if channel == "support_unit":
            bonus += 0.12 * newly_targeted

            if target_role in {"relation_step", "comparison_attribute"}:
                bonus += 0.06

            if target_role in {"anchor", "comparison_target"}:
                bonus += 0.04

            if target_role == "bridge_requirement":
                bonus += 0.08

        elif channel == "bridge":
            if len(uncovered_units) >= 2:
                bonus += 0.16
            elif len(uncovered_units) == 1:
                bonus += 0.08

        elif channel == "bridge_expansion":
            validation_score = float(item.metadata.get("bridge_validation_score", 0.0))
            tier = item.metadata.get("bridge_validation_tier", "")

            if tier == "strong":
                bonus += 0.08 + 0.10 * validation_score
                if newly_targeted > 0:
                    bonus += 0.08 * newly_targeted

            elif tier == "weak":
                # Weak candidates are plausible bridge pages. Keep them visible,
                # but do not let them overpower real support-unit evidence.
                bonus += 0.03 + 0.04 * validation_score

            else:
                bonus += 0.0

        elif channel == "theme":
            bonus += 0.03

        elif channel in {"sparse", "semantic"}:
            bonus -= 0.03

        return bonus

    def _apply_scores(
        self,
        merged: list[EvidenceItem],
        ctx: QueryContext,
        state: SearchState | None,
    ) -> list[EvidenceItem]:
        for item in merged:
            if self.theme_calibrator is not None and self.retrieval_mode == "cessa":
                tscore = self.theme_calibrator.score(item, ctx, state)
                item.score_theme = tscore.final_theme_score
                item.metadata["theme_reason"] = tscore.reason
                item.metadata["gist_similarity"] = tscore.gist_similarity
                item.metadata["support_compatibility"] = tscore.support_compatibility
                item.metadata["off_theme_penalty"] = tscore.off_theme_penalty
            else:
                item.score_theme = 0.0

            novelty_bonus = self._novelty_bonus(item, ctx, state)
            item.metadata["novelty_bonus"] = round(novelty_bonus, 4)

            item.metadata["base_score"] = (
                item.score_sparse
                + item.score_semantic
                + item.score_theme
                + novelty_bonus
            )

        merged.sort(key=lambda x: x.metadata.get("base_score", 0.0), reverse=True)
        return merged

    # ------------------------------------------------------------------
    # main generation
    # ------------------------------------------------------------------

    def generate(
        self,
        ctx: QueryContext,
        state: SearchState | None = None,
        top_k: int = 6,
    ) -> list[EvidenceItem]:
        uncovered = []

        if state is None:
            uncovered = ctx.support_units
        else:
            for u in ctx.support_units:
                if state.coverage_scores.get(u.unit_id, 0.0) < self.uncovered_threshold:
                    uncovered.append(u)

        ordered_uncovered = self._ordered_uncovered_units(uncovered)

        groups: list[list[EvidenceItem]] = []
        sparse_q: list[EvidenceItem] = []
        semantic_q: list[EvidenceItem] = []
        theme_q: list[EvidenceItem] = []
        unit_groups: list[list[EvidenceItem]] = []
        bridge_group: list[EvidenceItem] = []
        bridge_expansion_group: list[EvidenceItem] = []
        issued_queries: list[str] = []

        followup_mode = state is not None and len(state.selected) > 0

        question_sparse_k = (
            min(top_k, self.sparse_top_k)
            if not followup_mode
            else min(max(2, top_k // 2), self.sparse_top_k)
        )

        question_sem_k = (
            min(top_k, self.semantic_top_k)
            if not followup_mode
            else min(max(2, top_k // 2), self.semantic_top_k)
        )

        # 1. Original question retrieval
        if self.retrieval_mode in {"bm25", "hybrid", "cessa"}:
            raw_sparse_q = self.sparse.search(ctx.question, top_k=question_sparse_k)
            issued_queries.append(f"sparse::question::{ctx.question}")

            sparse_q = []
            for raw_item in raw_sparse_q:
                it = self._clone_item(raw_item)
                self._clear_query_metadata(it)
                it.metadata["channel"] = "sparse"
                sparse_q.append(it)

            groups.append(sparse_q)

        if self.retrieval_mode in {"dense", "hybrid", "cessa"}:
            raw_semantic_q = self.semantic.search(ctx.question, top_k=question_sem_k)
            issued_queries.append(f"semantic::question::{ctx.question}")

            semantic_q = []
            for raw_item in raw_semantic_q:
                it = self._clone_item(raw_item)
                self._clear_query_metadata(it)
                it.metadata["channel"] = "semantic"
                semantic_q.append(it)

            groups.append(semantic_q)

        if self.retrieval_mode == "cessa":
            # 2. Optional theme retrieval
            if self.theme_calibrator is not None:
                theme_query = ctx.query_gist or ctx.question
                raw_theme_q = self.semantic.search(
                    theme_query,
                    top_k=min(max(2, top_k // 2), self.theme_top_k),
                )
                issued_queries.append(f"semantic::theme::{theme_query}")

                theme_q = []
                for raw_item in raw_theme_q:
                    it = self._clone_item(raw_item)
                    self._clear_query_metadata(it)
                    it.score_theme = it.score_semantic
                    it.metadata["channel"] = "theme"
                    theme_q.append(it)

                groups.append(theme_q)

            # 3. Structured support-unit retrieval
            max_unit_queries = 8 if not followup_mode else 5

            useful_units = [
                u for u in ordered_uncovered
                if self._unit_role(u) != "answer_type"
            ][:max_unit_queries]

            for unit in useful_units:
                q = self._unit_query(unit)
                role = self._unit_role(unit)

                if not q:
                    continue

                group = self._search_for_unit(unit, top_k=top_k)
                issued_queries.append(f"unit::{role}::{q}")

                unit_groups.append(group)
                groups.append(group)

            # 4. Static bridge queries from decomposition
            bridge_queries = self._bridge_queries_from_units(ordered_uncovered)

            for bridge_query in bridge_queries:
                if not bridge_query:
                    continue

                raw_bg = self.semantic.search(
                    bridge_query,
                    top_k=min(max(3, top_k // 2), self.bridge_top_k),
                )
                issued_queries.append(f"semantic::bridge::{bridge_query}")

                bg = []
                for raw_item in raw_bg:
                    it = self._clone_item(raw_item)
                    self._clear_query_metadata(it)
                    it.metadata["channel"] = "bridge"
                    it.metadata["bridge_query"] = bridge_query
                    bg.append(it)

                bridge_group.extend(bg)
                groups.append(bg)

            # 5. Filtered follow-up bridge expansion
            # selected evidence -> bridge entity -> answer-bearing second-hop query
            if followup_mode:
                expansion_queries = self._followup_bridge_expansion_queries(
                    ctx,
                    state,
                    ordered_uncovered,
                )

                for query, bridge_entity, answer_terms, target_units in expansion_queries:
                    group = self._search_bridge_expansion(
                        query=query,
                        bridge_entity=bridge_entity,
                        answer_terms=answer_terms,
                        target_units=target_units,
                        top_k=top_k,
                    )

                    issued_queries.append(
                        f"followup_bridge::{bridge_entity}::{query}"
                    )

                    bridge_expansion_group.extend(group)
                    groups.append(group)

        # 6. Linked-entity expansion from selected evidence text.
        # If a selected page mentions another context-document title, add that
        # document as a candidate for the next hop.
        if followup_mode:
            linked_group = self._linked_entity_candidates(
                ctx,
                state,
                top_k=top_k,
            )

            if linked_group:
                issued_queries.append(f"linked_entity::selected_text::{len(linked_group)}")
                groups.append(linked_group)

        merged = self._merge(groups)

        if state is not None:
            already = set(state.selected_ids)
            merged = [m for m in merged if m.evidence_id not in already]

        merged = self._apply_scores(merged, ctx, state)

        # --------------------------------------------------------------
        # Optional linked-entity survival for beam search.
        #
        # Motivation:
        #   RECOVER_LINKED_ENTITY_CANDIDATES=1 can generate useful second-hop
        #   candidates from selected evidence, but those linked candidates may
        #   be ranked below the local top-k and never reach beam expansion.
        #
        # This block keeps the normal candidate list but appends a small number
        # of linked_entity candidates so the beam/scorer can evaluate them.
        # It does not change the answer agent and does not use rerank fallback.
        #
        # Enable:
        #   RECOVER_LINKED_ENTITY_SURVIVAL=1
        # Optional:
        #   RECOVER_LINKED_ENTITY_SURVIVAL_K=4
        # --------------------------------------------------------------
        try:
            import os as _os

            linked_survival = _os.environ.get(
                "RECOVER_LINKED_ENTITY_SURVIVAL", "0"
            ).lower() in {"1", "true", "yes", "on"}

            if linked_survival and followup_mode:
                survival_k = int(_os.environ.get("RECOVER_LINKED_ENTITY_SURVIVAL_K", "4"))
                normal_keep = int(_os.environ.get("RECOVER_LINKED_ENTITY_SURVIVAL_NORMAL_KEEP", str(top_k)))

                top_normal = list(merged[: max(0, normal_keep)])

                linked = []
                for ev in merged:
                    meta = getattr(ev, "metadata", None) or {}
                    if (
                        meta.get("channel") == "linked_entity"
                        or meta.get("linked_from_selected") is True
                    ):
                        linked.append(ev)

                new_merged = []
                seen = set()

                def _ev_key(x):
                    return (
                        getattr(x, "evidence_id", None)
                        or getattr(x, "source_doc_id", None)
                        or id(x)
                    )

                for ev in top_normal:
                    k = _ev_key(ev)
                    if k not in seen:
                        seen.add(k)
                        new_merged.append(ev)

                added = 0
                for ev in linked:
                    k = _ev_key(ev)
                    if k in seen:
                        continue
                    seen.add(k)
                    new_merged.append(ev)
                    added += 1
                    if added >= survival_k:
                        break

                # Keep remaining original candidates after the survival block,
                # preserving their original scored order.
                for ev in merged:
                    k = _ev_key(ev)
                    if k not in seen:
                        seen.add(k)
                        new_merged.append(ev)

                merged = new_merged
        except Exception:
            # Candidate survival is an ablation feature; never break retrieval.
            pass

        ctx.raw_candidates = merged

        # Optional diagnostic tracing.
        # This is disabled unless RECOVER_CANDIDATE_TRACE_PATH is set.
        # It records the candidate pool available to beam search at each expansion step.
        try:
            import os
            import json
            from pathlib import Path as _Path

            trace_path = os.environ.get("RECOVER_CANDIDATE_TRACE_PATH", "").strip()
            if trace_path:
                max_trace = int(os.environ.get("RECOVER_CANDIDATE_TRACE_MAX", "200"))
                parent_selected = list(getattr(state, "selected", []) or []) if state is not None else []

                rec = {
                    "query_id": getattr(ctx, "query_id", None),
                    "question": getattr(ctx, "question", None),
                    "num_support_units": len(getattr(ctx, "support_units", []) or []),
                    "support_units": [
                        {
                            "unit_id": getattr(u, "unit_id", None),
                            "role": getattr(u, "unit_role", None) or getattr(u, "unit_type", None),
                            "hop_index": getattr(u, "hop_index", None),
                            "must_cover": getattr(u, "must_cover", None),
                            "text": getattr(u, "text", None),
                            "query_text": getattr(u, "query_text", None),
                        }
                        for u in list(getattr(ctx, "support_units", []) or [])
                    ],
                    "parent_selected_doc_ids": [
                        getattr(ev, "source_doc_id", None) for ev in parent_selected
                    ],
                    "parent_selected_evidence_ids": [
                        getattr(ev, "evidence_id", None) for ev in parent_selected
                    ],
                    "followup_mode": state is not None,
                    "top_k": top_k,
                    "num_candidates": len(merged),
                    "candidate_doc_ids": [
                        getattr(ev, "source_doc_id", None) for ev in merged[:max_trace]
                    ],
                    "candidates": [
                        {
                            "rank": i + 1,
                            "evidence_id": getattr(ev, "evidence_id", None),
                            "source_doc_id": getattr(ev, "source_doc_id", None),
                            "retriever_source": getattr(ev, "retriever_source", None),
                            "score_sparse": float(getattr(ev, "score_sparse", 0.0) or 0.0),
                            "score_semantic": float(getattr(ev, "score_semantic", 0.0) or 0.0),
                            "score_theme": float(getattr(ev, "score_theme", 0.0) or 0.0),
                            "score_episode": float(getattr(ev, "score_episode", 0.0) or 0.0),
                            "metadata": dict(getattr(ev, "metadata", None) or {}),
                            "text_preview": str(getattr(ev, "text", ""))[:300],
                        }
                        for i, ev in enumerate(merged[:max_trace])
                    ],
                }

                _Path(trace_path).parent.mkdir(parents=True, exist_ok=True)
                with open(trace_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            # Candidate tracing must never affect retrieval.
            pass

        if self.verbose:
            lines = [
                f"Retrieval mode: {self.retrieval_mode}",
                f"Follow-up mode: {followup_mode}",
                f"Sparse candidates: {len(sparse_q)}",
                f"Semantic candidates: {len(semantic_q)}",
                f"Theme-guided candidates: {len(theme_q)}",
                f"Support-unit groups: {len(unit_groups)}",
                f"Bridge candidates: {len(bridge_group)}",
                f"Validated bridge-expansion candidates: {len(bridge_expansion_group)}",
                f"Merged unique candidates: {len(merged)}",
                "",
                "Issued queries:",
            ]

            for q in issued_queries:
                lines.append(f"- {q}")

            lines.append("")
            lines.append("Top 5 candidates after scoring:")

            for it in merged[:5]:
                lines.append(
                    f"- {it.evidence_id}: "
                    f"base={it.metadata.get('base_score', 0.0):.3f} "
                    f"sparse={it.score_sparse:.3f} "
                    f"semantic={it.score_semantic:.3f} "
                    f"theme={it.score_theme:.3f} "
                    f"novelty={it.metadata.get('novelty_bonus', 0.0):.3f} "
                    f"channel={it.metadata.get('channel', '')} "
                    f"target_role={it.metadata.get('target_role', '')} "
                    f"target_query={it.metadata.get('target_query', '')} "
                    f"bridge_entity={it.metadata.get('bridge_entity', '')} "
                    f"bridge_validation={it.metadata.get('bridge_validation_score', '')} "
                    f"bridge_tier={it.metadata.get('bridge_validation_tier', '')} "
                    f"bridge_reason={it.metadata.get('bridge_validation_reason', '')}"
                )

            print_block("CandidateGenerator", lines)

        return merged