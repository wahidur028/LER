from __future__ import annotations

import re

from ..schemas import EvidenceItem, QueryContext, SupportUnit
from ..utils import overlap_ratio, jaccard, print_block, content_tokens


class SupportAligner:
    """
    Role-aware support aligner for CARE-Core.

    It scores how well one evidence item supports one structured requirement unit.

    Supported roles:
    - answer_type
    - anchor
    - relation_step
    - bridge_requirement
    - comparison_target
    - comparison_attribute
    - constraint

    Backward-compatible with old unit_type values:
    - relation
    - bridge_target
    """

    def __init__(self, verbose: bool = True):
        self.verbose = verbose

    # ------------------------------------------------------------------
    # basic helpers
    # ------------------------------------------------------------------

    def _title_text(self, evidence: EvidenceItem) -> str:
        meta = evidence.metadata or {}
        return str(
            meta.get("title_clean")
            or meta.get("title")
            or evidence.source_doc_id
            or ""
        )

    def _norm(self, text: str) -> str:
        text = str(text).lower().strip()
        text = re.sub(r"[^a-z0-9\s\-']", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _unit_role(self, unit: SupportUnit) -> str:
        return getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "")

    def _unit_query(self, unit: SupportUnit) -> str:
        return (
            getattr(unit, "query_text", None)
            or getattr(unit, "retrieval_text", None)
            or unit.text
        )

    def _token_sets(self, unit_text: str, evidence: EvidenceItem):
        ev_text = evidence.text
        ev_title = self._title_text(evidence)

        unit_tokens = set(content_tokens(unit_text))
        text_tokens = set(content_tokens(ev_text))
        title_tokens = set(content_tokens(ev_title))

        return unit_tokens, text_tokens, title_tokens

    def _base_overlap_score(self, unit_text: str, evidence: EvidenceItem) -> float:
        ev_text = evidence.text
        ev_title = self._title_text(evidence)

        text_overlap = overlap_ratio(unit_text, ev_text)
        text_jac = jaccard(unit_text, ev_text)

        title_overlap = overlap_ratio(unit_text, ev_title)
        title_jac = jaccard(unit_text, ev_title)

        base_text = 0.55 * text_overlap + 0.20 * text_jac
        base_title = 0.65 * title_overlap + 0.25 * title_jac

        return max(base_text, base_title)

    def _phrase_bonus(self, phrase: str, evidence: EvidenceItem) -> float:
        phrase_n = self._norm(phrase)
        text_n = self._norm(evidence.text)
        title_n = self._norm(self._title_text(evidence))

        bonus = 0.0

        if phrase_n and phrase_n == title_n:
            bonus += 0.35
        elif phrase_n and phrase_n in title_n:
            bonus += 0.25

        if phrase_n and phrase_n in text_n:
            bonus += 0.18

        return bonus

    def _metadata_value(self, unit: SupportUnit, key: str) -> str:
        meta = getattr(unit, "metadata", None) or {}
        value = meta.get(key, "")
        return self._norm(str(value))

    def _has_any(self, words: list[str], text: str) -> bool:
        text_n = self._norm(text)
        return any(self._norm(w) in text_n for w in words)

    # ------------------------------------------------------------------
    # optional calibration helpers
    # ------------------------------------------------------------------

    def _calibrated_alignment_enabled(self) -> bool:
        """
        Off by default.

        Enable with:
            RECOVER_CALIBRATED_ALIGNMENT=1

        Purpose:
        Prevent anchor/title overlap from fully satisfying relation, bridge,
        or comparison units when the actual relational signal is missing.
        """
        import os
        return os.environ.get("RECOVER_CALIBRATED_ALIGNMENT", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _relation_synonyms(self, relation: str) -> list[str]:
        relation = self._norm(relation)
        table = {
            "spouse": ["spouse", "wife", "husband", "married"],
            "husband": ["husband", "spouse", "married"],
            "wife": ["wife", "spouse", "married"],
            "mother": ["mother", "daughter of", "son of", "parents"],
            "father": ["father", "parents"],
            "director": ["director", "directed by", "film director"],
            "birthplace": ["born in", "birthplace", "place of birth"],
            "birth date": ["born", "date of birth"],
            "death date": ["died", "death", "date of death"],
            "place of death": ["died in", "place of death"],
            "workplace": ["worked", "work", "employed", "organization"],
            "host": ["host", "hosted"],
            "league": ["league", "division"],
            "home_team": ["home stadium", "home ground", "plays", "team"],
            "education": ["educated", "studied", "university", "college", "school"],
            "writer": ["wrote", "writer", "author"],
            "award": ["award", "grammy", "prize"],
            "performer": ["performer", "artist", "singer", "song"],
            "country": ["country", "nationality", "from"],
        }
        return table.get(relation, [relation] if relation else [])

    def _meta_norm_any(self, unit: SupportUnit, keys: list[str]) -> str:
        meta = getattr(unit, "metadata", None) or {}
        for k in keys:
            v = meta.get(k, "")
            if v:
                return self._norm(str(v))
        return ""

    def _calibrate_relation_like_score(
        self,
        unit: SupportUnit,
        evidence: EvidenceItem,
        raw_score: float,
        kind: str,
    ) -> float:
        """
        Conservative cap for relation-like units.

        The current aligner can assign very high scores to relation/bridge units
        from lexical overlap alone. This cap keeps high scores only when the
        evidence contains a role-compatible relational signal.
        """
        query = self._unit_query(unit)
        evidence_title = self._norm(self._title_text(evidence))
        evidence_text = self._norm(evidence.text)
        evidence_combined = f"{evidence_title} {evidence_text}"

        unit_tokens, text_tokens, title_tokens = self._token_sets(query, evidence)
        title_hits = len(unit_tokens & title_tokens)
        text_hits = len(unit_tokens & text_tokens)

        score = float(raw_score)

        if kind == "relation":
            relation = self._meta_norm_any(unit, ["relation", "bridge_relation"])
            anchor = self._meta_norm_any(unit, ["anchor", "bridge_from", "depends_on"])
            target = self._meta_norm_any(unit, ["target"])

            relation_terms = self._relation_synonyms(relation)
            has_relation_signal = bool(relation_terms) and self._has_any(
                relation_terms,
                evidence_combined,
            )

            has_anchor_signal = bool(anchor) and anchor in evidence_combined
            has_target_signal = bool(target) and target in evidence_combined

            # Title/anchor match alone should not complete a relation step.
            if title_hits >= 1 and text_hits <= 1 and not has_relation_signal:
                score = min(score, 0.46)

            # A relation unit without relation predicate evidence should stay soft.
            if relation and not has_relation_signal:
                score = min(score, 0.52)

            # If a target is specified, missing target should prevent near-perfect coverage.
            if target and not has_target_signal:
                score = min(score, 0.68)

            # Anchor-only pages can support the start of the chain but not fully close it.
            if has_anchor_signal and not has_relation_signal and not has_target_signal:
                score = min(score, 0.55)

        elif kind == "bridge":
            bridge_from = self._meta_norm_any(unit, ["bridge_from", "anchor", "depends_on"])
            bridge_relation = self._meta_norm_any(unit, ["bridge_relation", "relation"])
            anchor = self._meta_norm_any(unit, ["anchor"])

            relation_terms = self._relation_synonyms(bridge_relation)
            has_bridge_relation = bool(relation_terms) and self._has_any(
                relation_terms,
                evidence_combined,
            )
            has_bridge_from = bool(bridge_from) and bridge_from in evidence_combined

            meta = getattr(unit, "metadata", None) or {}
            source = str(meta.get("source", "")).lower()

            # LearnedSU completion units represent the answer-bearing final hop.
            # The original anchor page may mention the first-hop relation, but it
            # should not hard-cover the completed bridge unless it has strong
            # final-hop evidence.
            is_learned_completion = source == "learned_su_completion"
            is_anchor_page = False
            if anchor:
                is_anchor_page = (
                    anchor in evidence_title
                    or evidence_title in anchor
                    or anchor in evidence_combined[: max(len(evidence_title) + 80, 120)]
                )

            if is_learned_completion and is_anchor_page:
                strong_final_signal = False

                if bridge_relation in {"mother", "father"}:
                    strong_final_signal = self._has_any(
                        [bridge_relation, "parents", "daughter of", "son of"],
                        evidence_combined,
                    )
                elif bridge_relation in {"birthplace", "birth place"}:
                    strong_final_signal = self._has_any(
                        ["born in", "birthplace", "place of birth"],
                        evidence_combined,
                    )
                elif bridge_relation in {"award"}:
                    strong_final_signal = self._has_any(
                        ["award", "won", "recipient", "academy awards"],
                        evidence_combined,
                    )
                elif bridge_relation in {"death date"}:
                    strong_final_signal = self._has_any(
                        ["died", "death", "date of death"],
                        evidence_combined,
                    )
                elif bridge_relation in {"grandfather"}:
                    strong_final_signal = self._has_any(
                        ["grandfather", "father of", "parents"],
                        evidence_combined,
                    )

                if not strong_final_signal:
                    score = min(score, 0.34)
                else:
                    # Even with a surface cue, keep anchor-page final-hop credit soft.
                    score = min(score, 0.46)

            if title_hits >= 1 and text_hits <= 1 and not has_bridge_relation:
                score = min(score, 0.46)

            if bridge_relation and not has_bridge_relation:
                score = min(score, 0.55)

            if bridge_from and not has_bridge_from:
                score = min(score, 0.62)

        elif kind == "comparison":
            target = self._meta_norm_any(unit, ["target"])
            attribute = self._meta_norm_any(unit, ["attribute"])

            has_target = bool(target) and target in evidence_combined

            attribute_terms = {
                "release_date": ["released", "release date", "came out", "premiered"],
                "lifespan": ["born", "died", "death", "age"],
                "director_death_date": ["director", "died", "death"],
            }

            has_attribute = True
            if attribute:
                terms = attribute_terms.get(attribute, [attribute])
                has_attribute = self._has_any(terms, evidence_combined)

            if target and not has_target:
                score = min(score, 0.58)

            if attribute and not has_attribute:
                score = min(score, 0.60)

            if title_hits >= 1 and text_hits <= 1 and not has_attribute:
                score = min(score, 0.50)

        return max(0.0, min(1.0, score))


    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # V6-lite: soft lexical + entity anchor + answer-usefulness calibration
    # ------------------------------------------------------------------

    def _v6_lite_enabled(self) -> bool:
        import os
        return os.environ.get("RECOVER_ALIGNMENT_V6_LITE", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _v6_stopwords(self) -> set[str]:
        return {
            "the", "a", "an", "and", "or", "of", "in", "on", "to", "for", "by",
            "with", "from", "as", "at", "is", "are", "was", "were", "be", "been",
            "being", "this", "that", "these", "those", "which", "what", "who",
            "whom", "whose", "when", "where", "why", "how", "did", "does", "do",
            "find", "identify", "determine", "given", "question", "answer",
            "entity", "title", "person", "place", "thing", "name",
        }

    def _v6_tokens(self, text: str) -> list[str]:
        import re
        toks = re.findall(r"[a-z0-9]+", self._norm(str(text or "")))
        sw = self._v6_stopwords()
        return [t for t in toks if len(t) >= 3 and t not in sw]

    def _v6_token_f1(self, a: str, b: str) -> float:
        from collections import Counter

        ta = self._v6_tokens(a)
        tb = self._v6_tokens(b)
        if not ta or not tb:
            return 0.0

        ca = Counter(ta)
        cb = Counter(tb)
        overlap = sum((ca & cb).values())
        if overlap <= 0:
            return 0.0

        precision = overlap / max(1, len(tb))
        recall = overlap / max(1, len(ta))
        return 2.0 * precision * recall / max(1e-8, precision + recall)

    def _v6_evidence_text(self, evidence: EvidenceItem) -> str:
        title = self._title_text(evidence)
        body = str(getattr(evidence, "text", "") or "")
        return f"{title}\n{body}"

    def _v6_candidate_entities_from_unit(self, unit: SupportUnit) -> list[str]:
        """
        Lightweight entity/title extraction.

        Uses unit metadata first, then capitalized spans from the raw unit text.
        This is intentionally simple and offline-safe.
        """
        import re

        vals = []

        # Common metadata keys used across support-unit extractors.
        for key in [
            "entity", "entities", "anchor", "anchor_entity", "target", "target_entity",
            "target_title", "source_title", "bridge_entity", "bridge_target",
            "comparison_target", "answer_entity", "title",
        ]:
            try:
                v = self._metadata_value(unit, key)
            except Exception:
                v = ""
            if v:
                if isinstance(v, str):
                    vals.append(v)
                elif isinstance(v, (list, tuple, set)):
                    vals.extend([str(x) for x in v if x])

        # Raw unit text/query.
        raw = " ".join([
            str(getattr(unit, "text", "") or ""),
            str(getattr(unit, "query", "") or ""),
            str(getattr(unit, "requirement", "") or ""),
            str(getattr(unit, "normalized_requirement", "") or ""),
            str(self._unit_query(unit) or ""),
        ])

        # Capitalized multi-token spans, e.g. "Barack Obama", "New York City".
        for m in re.finditer(r"\b[A-Z][A-Za-z0-9_\-]+(?:\s+[A-Z][A-Za-z0-9_\-]+){0,5}", raw):
            vals.append(m.group(0))

        # Quoted spans.
        for m in re.finditer(r"['\"]([^'\"]{3,80})['\"]", raw):
            vals.append(m.group(1))

        out = []
        seen = set()
        sw = self._v6_stopwords()

        for v in vals:
            v = str(v or "").strip()
            if not v:
                continue
            vn = self._norm(v)
            toks = [t for t in self._v6_tokens(vn) if t not in sw]
            if not toks:
                continue
            # Avoid single generic words.
            if len(toks) == 1 and len(toks[0]) < 5:
                continue
            key = " ".join(toks)
            if key and key not in seen:
                seen.add(key)
                out.append(key)

        return out[:8]

    def _v6_entity_anchor_bonus(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        role = self._unit_role(unit)
        if role == "relation":
            role = "relation_step"
        if role == "bridge_target":
            role = "bridge_requirement"

        entities = self._v6_candidate_entities_from_unit(unit)
        if not entities:
            return 0.0

        title_n = self._norm(self._title_text(evidence))
        text_n = self._norm(self._v6_evidence_text(evidence))

        title_hit = False
        text_hit = False

        for ent in entities:
            if ent and ent in title_n:
                title_hit = True
                break

        for ent in entities:
            if ent and ent in text_n:
                text_hit = True
                break

        if not title_hit and not text_hit:
            return 0.0

        if role in {"anchor", "comparison_target"}:
            return 0.18 if title_hit else 0.12

        if role in {"bridge_requirement", "bridge_target"}:
            return 0.16 if title_hit else 0.11

        if role in {"relation_step", "relation"}:
            return 0.10 if title_hit else 0.07

        if role in {"comparison_attribute"}:
            return 0.10 if title_hit else 0.07

        return 0.08 if title_hit else 0.05

    def _v6_question_text(self, ctx: QueryContext, unit: SupportUnit) -> str:
        q = ""
        for attr in ["question", "query", "original_question"]:
            q = str(getattr(ctx, attr, "") or "")
            if q:
                break
        if not q:
            q = self._unit_query(unit)
        return q

    def _v6_answer_type_bonus(
        self,
        unit: SupportUnit,
        evidence: EvidenceItem,
        ctx: QueryContext,
        gate_score: float,
    ) -> float:
        """
        Small gated answer-usefulness signal.

        It should never dominate alignment. It only fires when the candidate
        already has lexical/entity/role evidence.
        """
        if gate_score < 0.28:
            return 0.0

        import re

        q = self._norm(self._v6_question_text(ctx, unit))
        text = self._v6_evidence_text(evidence)
        text_n = self._norm(text)

        bonus = 0.0

        # when / date / year
        if any(w in q for w in [" when ", " year ", " date ", " born ", " founded ", " released ", " established "]):
            if re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", text):
                bonus = max(bonus, 0.07)
            if re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\b", text_n):
                bonus = max(bonus, 0.06)

        # how many / numeric
        if any(w in q for w in [" how many ", " how much ", " number ", " population ", " age ", " length ", " height "]):
            if re.search(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", text):
                bonus = max(bonus, 0.07)

        # where / location-ish
        if any(w in q for w in [" where ", " country ", " city ", " place ", " located ", " birthplace ", " born "]):
            # Lightweight location proxy: comma-separated place phrase or common location prepositions.
            if re.search(r"\b(in|at|near|from)\s+[A-Z][A-Za-z]+", text):
                bonus = max(bonus, 0.06)
            if "," in text:
                bonus = max(bonus, 0.04)

        # who / person-ish
        if any(w in q for w in [" who ", " person ", " author ", " director ", " actor ", " actress ", " founder ", " president "]):
            if re.search(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b", text):
                bonus = max(bonus, 0.06)

        # language / nationality / genre/category
        if any(w in q for w in [" language ", " nationality ", " genre ", " type ", " category "]):
            if any(w in text_n for w in [
                "language", "english", "french", "german", "spanish", "italian",
                "american", "british", "canadian", "nationality", "genre",
                "type", "category", "style",
            ]):
                bonus = max(bonus, 0.05)

        return min(0.08, bonus)


    def _v7_threshold_lift_enabled(self) -> bool:
        """
        V7 beam-only alignment improvement.

        This is not reranking. It only calibrates support-unit/evidence alignment
        so near-miss answer-useful candidates can cross soft/hard coverage thresholds.
        """
        import os
        return os.environ.get("RECOVER_ALIGNMENT_V7_THRESHOLD_LIFT", "0").lower() in {
            "1", "true", "yes", "on"
        }

    def _v7_role_norm(self, unit: SupportUnit) -> str:
        role = self._unit_role(unit)
        if role == "relation":
            role = "relation_step"
        if role == "bridge_target":
            role = "bridge_requirement"
        return role

    def _v7_chain_context(self, ctx: QueryContext) -> bool:
        try:
            units = list(getattr(ctx, "support_units", []) or [])
        except Exception:
            return False

        must_units = [u for u in units if bool(getattr(u, "must_cover", False))]
        if not must_units:
            must_units = units

        roles = [self._v7_role_norm(u) for u in must_units]
        chain_roles = {
            "relation_step",
            "bridge_requirement",
            "bridge_target",
            "comparison_attribute",
        }

        chain_count = sum(1 for r in roles if r in chain_roles)

        # MuSiQue-like / harder chain proxy.
        return len(must_units) >= 3 or chain_count >= 2

    def _v7_threshold_lift_score(
        self,
        unit: SupportUnit,
        evidence: EvidenceItem,
        ctx: QueryContext,
        raw_score: float,
    ) -> float:
        """
        Aggressive but bounded alignment calibration.

        Goal:
        - raise answer-useful near-miss evidence above soft/hard coverage threshold
        - avoid global noisy boosts
        - preserve strong existing matches
        """
        score = float(raw_score)
        role = self._v7_role_norm(unit)

        # Already strong enough; do not disturb.
        if score >= 0.68:
            return score

        query = self._unit_query(unit)
        ev_text = self._v6_evidence_text(evidence) if hasattr(self, "_v6_evidence_text") else (
            str(self._title_text(evidence)) + "\n" + str(getattr(evidence, "text", "") or "")
        )

        soft_f1 = self._v6_token_f1(query, ev_text) if hasattr(self, "_v6_token_f1") else 0.0
        entity_raw = self._v6_entity_anchor_bonus(unit, evidence) if hasattr(self, "_v6_entity_anchor_bonus") else 0.0

        chain_ctx = self._v7_chain_context(ctx)

        # Role groups.
        anchor_roles = {"anchor", "comparison_target"}
        chain_roles = {"relation_step", "bridge_requirement", "bridge_target", "comparison_attribute", "constraint"}

        # Basic evidence that the candidate is related to the unit.
        has_lexical_signal = soft_f1 >= 0.10
        has_entity_signal = entity_raw > 0.0
        near_threshold = 0.24 <= score < 0.62

        if not (near_threshold or has_lexical_signal or has_entity_signal):
            return score

        # Very weak candidates need both lexical and entity signal.
        if score < 0.22 and not (has_lexical_signal and has_entity_signal):
            return score

        # Compute small components.
        lexical_boost = 0.0
        if soft_f1 >= 0.10:
            lexical_boost = min(0.075, 0.16 * soft_f1)

        entity_boost = 0.0
        if entity_raw > 0.0:
            # Shrink the original entity bonus. It should help, not dominate.
            entity_boost = min(0.075, 0.40 * entity_raw)

        # Answer-type compatibility only after unit/evidence relation exists.
        gate = max(score, score + lexical_boost + entity_boost)
        answer_boost = 0.0
        if gate >= 0.32 and hasattr(self, "_v6_answer_type_bonus"):
            answer_boost = min(
                0.035,
                0.50 * self._v6_answer_type_bonus(unit, evidence, ctx, gate),
            )

        # Role-specific cap.
        if role in anchor_roles:
            # Anchor boosts hurt V6-lite, so keep them very small and title/entity-driven.
            if not has_entity_signal or score < 0.32:
                return score
            max_boost = 0.055
        elif role in chain_roles:
            # Main target: relation/bridge chain evidence.
            max_boost = 0.14 if chain_ctx else 0.09
        else:
            max_boost = 0.06

        boost = min(max_boost, lexical_boost + entity_boost + answer_boost)

        # Threshold-lift behavior:
        # If the candidate is just below useful thresholds, help it cross them.
        proposed = score + boost

        # Soft threshold around 0.38.
        if chain_ctx and role in chain_roles and score >= 0.28 and proposed < 0.40:
            proposed = min(score + max_boost, 0.40)

        # Hard coverage threshold around 0.52.
        if chain_ctx and role in chain_roles and score >= 0.40 and proposed < 0.54:
            proposed = min(score + max_boost, 0.54)

        # Anchors should not be aggressively lifted.
        if role in anchor_roles:
            proposed = min(proposed, score + 0.055)

        return max(0.0, min(1.0, proposed))

    def _v6_lite_calibrate_score(
        self,
        unit: SupportUnit,
        evidence: EvidenceItem,
        ctx: QueryContext,
        raw_score: float,
    ) -> float:
        """
        Final optional V6-lite calibration layer.

        Adds a bounded score boost for:
        - soft token-level support-unit overlap
        - entity/title anchoring
        - gated answer-type usefulness

        This is not a reranker. It only improves support-unit coverage scoring.
        """
        score = float(raw_score)

        query = self._unit_query(unit)
        ev_text = self._v6_evidence_text(evidence)

        soft_f1 = self._v6_token_f1(query, ev_text)
        entity_bonus = self._v6_entity_anchor_bonus(unit, evidence)

        # Soft lexical boost: bounded and strongest when current score is low/mid.
        lexical_bonus = min(0.12, 0.22 * soft_f1)

        gate_score = max(score, lexical_bonus + entity_bonus)
        answer_bonus = self._v6_answer_type_bonus(unit, evidence, ctx, gate_score)

        # Conservative total boost to avoid pure-rerank-like noise.
        total_boost = min(0.24, lexical_bonus + entity_bonus + answer_bonus)

        # Avoid making completely unrelated evidence relevant from answer type alone.
        if soft_f1 < 0.08 and entity_bonus <= 0.0 and score < 0.25:
            total_boost = 0.0

        return max(0.0, min(1.0, score + total_boost))

    # role-specific scoring
    # ------------------------------------------------------------------

    def _score_answer_type(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        q = self._norm(unit.text)
        text = self._norm(evidence.text)
        title = self._norm(self._title_text(evidence))
        combined = f"{title} {text}"

        score = 0.05

        if "person" in q and self._has_any(
            ["director", "actor", "singer", "writer", "professor", "researcher", "scientist", "minister", "politician"],
            combined,
        ):
            score += 0.12

        elif "time" in q and re.search(r"\b\d{4}\b|\b\d{1,2}\s+[a-z]+\s+\d{4}\b", combined):
            score += 0.12

        elif "location" in q and self._has_any(
            ["city", "country", "state", "county", "province", "born in", "located in", "died in"],
            combined,
        ):
            score += 0.12

        elif "organization" in q and self._has_any(
            ["company", "organization", "university", "league", "club", "team", "agency"],
            combined,
        ):
            score += 0.12

        elif "title" in q or "entity" in q:
            score += 0.06

        return min(0.35, score)

    def _score_anchor(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        query = self._unit_query(unit)
        title = self._title_text(evidence)

        score = self._base_overlap_score(query, evidence)
        score += self._phrase_bonus(query, evidence)

        unit_tokens, text_tokens, title_tokens = self._token_sets(query, evidence)

        title_hits = len(unit_tokens & title_tokens)
        text_hits = len(unit_tokens & text_tokens)

        if title_hits >= max(1, min(2, len(unit_tokens))):
            score += 0.20

        if text_hits >= max(1, min(2, len(unit_tokens))):
            score += 0.10

        if self._norm(query) == self._norm(title):
            score += 0.25

        return min(1.0, score)

    def _score_relation_step(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        query = self._unit_query(unit)
        unit_text = unit.text
        meta = getattr(unit, "metadata", None) or {}

        score = self._base_overlap_score(query, evidence)
        score += 0.5 * self._phrase_bonus(query, evidence)

        unit_tokens, text_tokens, title_tokens = self._token_sets(query, evidence)

        text_hits = len(unit_tokens & text_tokens)
        title_hits = len(unit_tokens & title_tokens)

        if text_hits >= 3:
            score += 0.18
        elif text_hits >= 2:
            score += 0.12
        elif text_hits >= 1:
            score += 0.05

        if title_hits >= 1:
            score += 0.08

        relation = self._norm(str(meta.get("relation", "")))
        anchor = self._norm(str(meta.get("anchor", "")))
        target = self._norm(str(meta.get("target", "")))
        depends_on = self._norm(str(meta.get("depends_on", "")))

        evidence_combined = self._norm(self._title_text(evidence) + " " + evidence.text)

        # Relation keyword must matter.
        if relation and relation in evidence_combined:
            score += 0.15

        # Anchor/target presence matters.
        if anchor and anchor in evidence_combined:
            score += 0.18

        if target and target in evidence_combined:
            score += 0.18

        # For second-hop units, partial support of previous hop is useful but not enough.
        if depends_on:
            depends_tokens = set(content_tokens(depends_on))
            evidence_tokens = set(content_tokens(evidence_combined))
            dep_hits = len(depends_tokens & evidence_tokens)

            if dep_hits >= 2:
                score += 0.10

        # Common relation synonym support
        relation_synonyms = {
            "spouse": ["spouse", "wife", "husband", "married"],
            "husband": ["husband", "spouse", "married"],
            "wife": ["wife", "spouse", "married"],
            "mother": ["mother", "daughter of", "son of", "parents"],
            "father": ["father", "parents"],
            "director": ["director", "directed by", "film director"],
            "birthplace": ["born in", "birthplace", "place of birth"],
            "birth date": ["born", "date of birth"],
            "death date": ["died", "death", "date of death"],
            "place of death": ["died in", "place of death"],
            "workplace": ["worked", "work", "employed", "organization"],
            "host": ["host", "hosted"],
            "league": ["league", "division"],
            "home_team": ["home stadium", "home ground", "plays", "team"],
            "education": ["educated", "studied", "university", "college", "school"],
            "writer": ["wrote", "writer", "author"],
            "award": ["award", "grammy", "prize"],
            "performer": ["performer", "artist", "singer", "song"],
            "country": ["country", "nationality", "from"],
        }

        if relation in relation_synonyms:
            if self._has_any(relation_synonyms[relation], evidence_combined):
                score += 0.16

        if self._calibrated_alignment_enabled():
            score = self._calibrate_relation_like_score(unit, evidence, score, kind="relation")

        return min(1.0, score)

    def _score_bridge_requirement(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        query = self._unit_query(unit)
        meta = getattr(unit, "metadata", None) or {}

        score = self._base_overlap_score(query, evidence)
        score += 0.5 * self._phrase_bonus(query, evidence)

        bridge_from = self._norm(str(meta.get("bridge_from", "")))
        bridge_relation = self._norm(str(meta.get("bridge_relation", "")))

        evidence_combined = self._norm(self._title_text(evidence) + " " + evidence.text)

        if bridge_from and bridge_from in evidence_combined:
            score += 0.20

        if bridge_relation and bridge_relation in evidence_combined:
            score += 0.16

        unit_tokens, text_tokens, title_tokens = self._token_sets(query, evidence)
        text_hits = len(unit_tokens & text_tokens)
        title_hits = len(unit_tokens & title_tokens)

        if text_hits >= 2:
            score += 0.12

        if title_hits >= 1:
            score += 0.10

        if self._calibrated_alignment_enabled():
            score = self._calibrate_relation_like_score(unit, evidence, score, kind="bridge")

        return min(1.0, score)

    def _score_comparison_attribute(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        query = self._unit_query(unit)
        meta = getattr(unit, "metadata", None) or {}

        score = self._base_overlap_score(query, evidence)
        score += 0.4 * self._phrase_bonus(query, evidence)

        target = self._norm(str(meta.get("target", "")))
        attribute = self._norm(str(meta.get("attribute", "")))

        evidence_combined = self._norm(self._title_text(evidence) + " " + evidence.text)

        if target and target in evidence_combined:
            score += 0.22

        attribute_terms = {
            "release_date": ["released", "release date", "came out", "premiered"],
            "lifespan": ["born", "died", "death", "age"],
            "director_death_date": ["director", "died", "death"],
        }

        if attribute in attribute_terms and self._has_any(attribute_terms[attribute], evidence_combined):
            score += 0.22

        unit_tokens, text_tokens, title_tokens = self._token_sets(query, evidence)
        text_hits = len(unit_tokens & text_tokens)
        title_hits = len(unit_tokens & title_tokens)

        if text_hits >= 3:
            score += 0.14
        elif text_hits >= 2:
            score += 0.08

        if title_hits >= 1:
            score += 0.08

        if self._calibrated_alignment_enabled():
            score = self._calibrate_relation_like_score(unit, evidence, score, kind="comparison")

        return min(1.0, score)

    def _score_constraint(self, unit: SupportUnit, evidence: EvidenceItem) -> float:
        query = self._unit_query(unit)

        score = 0.5 * self._base_overlap_score(query, evidence)

        unit_tokens, text_tokens, title_tokens = self._token_sets(query, evidence)

        text_hits = len(unit_tokens & text_tokens)
        title_hits = len(unit_tokens & title_tokens)

        if text_hits >= 1:
            score += 0.05

        if title_hits >= 1:
            score += 0.04

        return min(0.45, score)

    # ------------------------------------------------------------------
    # main scoring
    # ------------------------------------------------------------------

    def score(self, unit: SupportUnit, evidence: EvidenceItem, ctx: QueryContext) -> float:
        role = self._unit_role(unit)

        # Backward compatibility
        if role == "relation":
            role = "relation_step"

        if role == "bridge_target":
            role = "bridge_requirement"

        if role == "answer_type":
            score = self._score_answer_type(unit, evidence)

        elif role in {"anchor", "comparison_target"}:
            score = self._score_anchor(unit, evidence)

        elif role == "relation_step":
            score = self._score_relation_step(unit, evidence)

        elif role == "bridge_requirement":
            score = self._score_bridge_requirement(unit, evidence)

        elif role == "comparison_attribute":
            score = self._score_comparison_attribute(unit, evidence)

        elif role == "constraint":
            score = self._score_constraint(unit, evidence)

        else:
            query = self._unit_query(unit)
            score = self._base_overlap_score(query, evidence)
            score += self._phrase_bonus(query, evidence)

        if self._v7_threshold_lift_enabled():
            score = self._v7_threshold_lift_score(unit, evidence, ctx, score)
        elif self._v6_lite_enabled():
            score = self._v6_lite_calibrate_score(unit, evidence, ctx, score)

        return round(min(1.0, max(0.0, score)), 4)

    def explain_top_units(
        self,
        evidence: EvidenceItem,
        ctx: QueryContext,
        top_k: int = 3,
    ) -> list[tuple[str, float]]:
        pairs = [(u.unit_id, self.score(u, evidence, ctx)) for u in ctx.support_units]
        pairs.sort(key=lambda x: x[1], reverse=True)

        if self.verbose:
            lines = [f"Evidence {evidence.evidence_id}: {evidence.short(90)}"]
            for uid, sc in pairs[:top_k]:
                unit = next((u for u in ctx.support_units if u.unit_id == uid), None)
                role = getattr(unit, "unit_role", None) or getattr(unit, "unit_type", "") if unit else ""
                text = unit.text if unit else ""
                lines.append(f"- supports {uid} role={role} score={sc:.3f} text={text}")
            print_block("SupportAligner", lines)

        return pairs[:top_k]