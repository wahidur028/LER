from __future__ import annotations

import re
from typing import Any

from ..schemas import SupportUnit
from ..utils import gist_from_question, content_tokens, print_block


class HeuristicSupportUnitExtractor:
    """
    Deterministic requirement extractor for CARE-Core.

    Public API is unchanged:
        extract(question) -> (units, gist, signature)

    Main goal:
    - convert a question into structured retrieval requirements:
      answer_type, anchor, relation_step, bridge_requirement,
      comparison_target, comparison_attribute, and constraint.
    """

    def __init__(
        self,
        verbose: bool = True,
        unit_weights: dict[str, float] | None = None,
        max_constraint_phrases: int = 3,
        max_bridge_targets: int = 2,
        question_content_words: int = 12,
    ):
        self.verbose = verbose
        self.unit_weights = unit_weights or {
            "answer_type": 0.30,
            "anchor": 0.90,
            "relation_step": 1.00,
            "bridge_requirement": 0.90,
            "comparison_target": 0.90,
            "comparison_attribute": 1.00,
            "constraint": 0.60,
            "fallback_relation": 0.80,
        }
        self.max_constraint_phrases = max_constraint_phrases
        self.max_bridge_targets = max_bridge_targets
        self.question_content_words = question_content_words

    # ---------------------------------------------------------------------
    # basic helpers
    # ---------------------------------------------------------------------

    def _clean_question(self, question: str) -> str:
        q = question.strip()
        q = re.sub(r"\s+", " ", q)
        q = q.rstrip("?").strip()
        return q

    def _clean_span(self, text: str) -> str:
        text = str(text).strip()
        text = text.strip(" ,.;:\"'")
        text = re.sub(r"\s+", " ", text)
        return text

    def _answer_type(self, question: str) -> str:
        q = question.lower().strip()

        if q.startswith("who lived longer"):
            return "person"

        if q.startswith("who"):
            return "person"

        if q.startswith("when"):
            return "time"

        if q.startswith("where does") and " work" in q:
            return "organization"

        if q.startswith("where") or "place of death" in q or "place of birth" in q:
            return "location"

        if q.startswith("which film"):
            return "title"

        if q.startswith("which"):
            return "entity"

        if "award" in q:
            return "award"

        if "league" in q:
            return "organization"

        if "country" in q:
            return "country"

        return "fact"

    def _question_family(self, question: str) -> str:
        q = question.lower().strip()
        for prefix in ["who", "what", "when", "where", "why", "how", "which"]:
            if q.startswith(prefix):
                return prefix
        return "other"

    def _make_unit(
        self,
        uid: int,
        text: str,
        role: str,
        must_cover: bool,
        query_text: str | None = None,
        hop_index: int | None = None,
        metadata: dict[str, Any] | None = None,
        parent_id: str | None = None,
        unit_type: str | None = None,
    ) -> SupportUnit:
        text = self._clean_span(text)
        query_text = self._clean_span(query_text or text)

        return SupportUnit(
            unit_id=f"u{uid}",
            text=text,
            unit_type=unit_type or role,
            weight=self.unit_weights.get(role, 0.75),
            must_cover=must_cover,
            parent_id=parent_id,
            query_text=query_text,
            unit_role=role,
            hop_index=hop_index,
            metadata=metadata or {},
        )

    def _add_answer_type(self, units: list[SupportUnit], uid: int, answer_type: str) -> int:
        units.append(
            self._make_unit(
                uid=uid,
                text=f"answer type should be {answer_type}",
                role="answer_type",
                must_cover=False,
                query_text=answer_type,
                hop_index=0,
                metadata={"answer_type": answer_type},
            )
        )
        return uid + 1

    def _is_bad_anchor(self, span: str) -> bool:
        s = self._clean_span(span)
        low = s.lower()

        bad_exact = {
            "who",
            "what",
            "when",
            "where",
            "which",
            "which american",
            "which film",
            "what league",
            "a japanese",
            "an american",
            "the american",
            "american",
            "japanese",
            "film",
            "person",
            "team",
            "country",
            "league",
            "director",
            "host",
            "hosted",
            "writer",
            "spouse",
            "mother",
            "father",
            "fathers",
        }

        if low in bad_exact:
            return True

        bad_prefixes = (
            "which ",
            "what ",
            "who ",
            "where ",
            "when ",
            "a ",
            "an ",
            "the ",
        )

        if low.startswith(bad_prefixes) and len(s.split()) <= 3:
            return True

        if len(s) <= 2:
            return True

        return False

    def _dedup_units(self, units: list[SupportUnit]) -> list[SupportUnit]:
        seen = set()
        deduped = []

        for u in units:
            key = (
                (u.unit_role or u.unit_type),
                u.text.lower(),
                getattr(u, "hop_index", None),
            )

            if key in seen:
                continue

            seen.add(key)
            deduped.append(u)

        return deduped

    # ---------------------------------------------------------------------
    # pattern-specific decomposition
    # ---------------------------------------------------------------------

    def _decompose_nested_of_chain(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^who is the (?P<rel2>.+?) of the (?P<rel1>.+?) of (?P<anchor>.+)$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        rel1 = self._clean_span(m.group("rel1"))
        rel2 = self._clean_span(m.group("rel2"))
        anchor = self._clean_span(m.group("anchor"))

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(
                uid,
                anchor,
                role="anchor",
                must_cover=True,
                query_text=anchor,
                hop_index=0,
                metadata={"anchor": anchor},
            )
        )
        uid += 1

        step1_text = f"{rel1} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                role="relation_step",
                must_cover=True,
                query_text=step1_text,
                hop_index=1,
                metadata={"relation": rel1, "anchor": anchor},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"{rel2} of {rel1} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                role="relation_step",
                must_cover=True,
                query_text=step2_text,
                hop_index=2,
                parent_id=step1_id,
                metadata={"relation": rel2, "depends_on": step1_text},
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                role="bridge_requirement",
                must_cover=True,
                query_text=step1_text,
                hop_index=1,
                parent_id=step1_id,
                metadata={"bridge_from": anchor, "bridge_relation": rel1},
            )
        )
        uid += 1

        return units, uid

    def _decompose_maternal_grandfather(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^who is the maternal grandfather of (?P<anchor>.+)$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        anchor = self._clean_span(m.group("anchor"))
        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, anchor, "anchor", True, anchor, 0, {"anchor": anchor})
        )
        uid += 1

        step1_text = f"mother of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                step1_text,
                1,
                {"relation": "mother", "anchor": anchor},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"father of mother of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                step2_text,
                2,
                {"relation": "father", "depends_on": step1_text},
                parent_id=step1_id,
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                step1_text,
                1,
                {"bridge_relation": "mother", "bridge_from": anchor},
                parent_id=step1_id,
            )
        )
        uid += 1

        return units, uid

    def _decompose_director_birth_or_death(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        birth = re.match(
            r"^where was the director of (?:film )?(?P<title>.+?) born$",
            q,
            flags=re.I,
        )

        death = re.match(
            r"^where was the place of death of the director of (?:film )?(?P<title>.+)$",
            q,
            flags=re.I,
        )

        if not birth and not death:
            return None

        title = self._clean_span((birth or death).group("title"))
        final_relation = "birthplace" if birth else "place of death"

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, title, "anchor", True, title, 0, {"anchor": title, "entity_type": "film"})
        )
        uid += 1

        step1_text = f"director of {title}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                step1_text,
                1,
                {"relation": "director", "anchor": title},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"{final_relation} of director of {title}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                step2_text,
                2,
                {"relation": final_relation, "depends_on": step1_text},
                parent_id=step1_id,
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                step1_text,
                1,
                {"bridge_relation": "director", "bridge_from": title},
                parent_id=step1_id,
            )
        )
        uid += 1

        return units, uid

    def _decompose_parent_death_date(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^when did (?P<anchor>.+?)'s (?P<parent>mother|father) die$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        anchor = self._clean_span(m.group("anchor"))
        parent = self._clean_span(m.group("parent")).lower()

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, anchor, "anchor", True, anchor, 0, {"anchor": anchor})
        )
        uid += 1

        step1_text = f"{parent} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                step1_text,
                1,
                {"relation": parent, "anchor": anchor},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"death date of {parent} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                step2_text,
                2,
                {"relation": "death date", "depends_on": step1_text},
                parent_id=step1_id,
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                step1_text,
                1,
                {"bridge_relation": parent, "bridge_from": anchor},
                parent_id=step1_id,
            )
        )
        uid += 1

        return units, uid

    def _decompose_spouse_workplace(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^where does (?P<anchor>.+?)'s (?P<spouse>husband|wife|spouse) work(?: at)?$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        anchor = self._clean_span(m.group("anchor"))
        spouse = self._clean_span(m.group("spouse")).lower()

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, anchor, "anchor", True, anchor, 0, {"anchor": anchor})
        )
        uid += 1

        step1_text = f"{spouse} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                query_text=f"{anchor} {spouse} spouse married",
                hop_index=1,
                metadata={"relation": spouse, "anchor": anchor},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"workplace of {spouse} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                query_text=f"{anchor} {spouse} workplace work organization",
                hop_index=2,
                metadata={"relation": "workplace", "depends_on": step1_text},
                parent_id=step1_id,
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                query_text=f"{anchor} {spouse} spouse",
                hop_index=1,
                metadata={"bridge_relation": spouse, "bridge_from": anchor},
                parent_id=step1_id,
            )
        )
        uid += 1

        return units, uid

    def _decompose_song_performer_award(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^what is the award that the performer of song (?P<title>.+?) earned$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        title = self._clean_span(m.group("title"))
        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, title, "anchor", True, title, 0, {"anchor": title, "entity_type": "song"})
        )
        uid += 1

        step1_text = f"performer of song {title}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                query_text=f"{title} song performer artist",
                hop_index=1,
                metadata={"relation": "performer", "anchor": title},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"award earned by performer of song {title}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                query_text=f"{title} performer award Grammy",
                hop_index=2,
                metadata={"relation": "award", "depends_on": step1_text},
                parent_id=step1_id,
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                query_text=f"{title} performer artist",
                hop_index=1,
                metadata={"bridge_relation": "performer", "bridge_from": title},
                parent_id=step1_id,
            )
        )
        uid += 1

        return units, uid

    def _decompose_release_date_comparison(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^which film came out first,\s*(?P<a>.+?)\s+or\s+(?P<b>.+)$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        a = self._clean_span(m.group("a"))
        b = self._clean_span(m.group("b"))

        units: list[SupportUnit] = []

        for target in [a, b]:
            units.append(
                self._make_unit(
                    uid,
                    target,
                    "comparison_target",
                    True,
                    query_text=target,
                    hop_index=0,
                    metadata={"target": target, "entity_type": "film"},
                )
            )
            uid += 1

            units.append(
                self._make_unit(
                    uid,
                    f"release date of {target}",
                    "comparison_attribute",
                    True,
                    query_text=f"{target} release date came out",
                    hop_index=1,
                    metadata={"target": target, "attribute": "release_date"},
                )
            )
            uid += 1

        units.append(
            self._make_unit(
                uid,
                "choose film with earlier release date",
                "constraint",
                False,
                query_text="earlier release date came out first",
                hop_index=2,
                metadata={"operation": "argmin", "attribute": "release_date"},
            )
        )
        uid += 1

        return units, uid

    def _decompose_lifespan_comparison(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^who lived longer,\s*(?P<a>.+?)\s+or\s+(?P<b>.+)$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        a = self._clean_span(m.group("a"))
        b = self._clean_span(m.group("b"))

        units: list[SupportUnit] = []

        for target in [a, b]:
            units.append(
                self._make_unit(
                    uid,
                    target,
                    "comparison_target",
                    True,
                    query_text=target,
                    hop_index=0,
                    metadata={"target": target, "entity_type": "person"},
                )
            )
            uid += 1

            units.append(
                self._make_unit(
                    uid,
                    f"lifespan of {target}",
                    "comparison_attribute",
                    True,
                    query_text=f"{target} born died lifespan",
                    hop_index=1,
                    metadata={"target": target, "attribute": "lifespan"},
                )
            )
            uid += 1

        units.append(
            self._make_unit(
                uid,
                "choose person with longer lifespan",
                "constraint",
                False,
                query_text="lived longer lifespan born died",
                hop_index=2,
                metadata={"operation": "argmax", "attribute": "lifespan"},
            )
        )
        uid += 1

        return units, uid

    def _decompose_director_death_comparison(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^which film has the director died first,\s*(?P<a>.+?)\s+or\s+(?P<b>.+)$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        a = self._clean_span(m.group("a"))
        b = self._clean_span(m.group("b"))

        units: list[SupportUnit] = []

        for target in [a, b]:
            units.append(
                self._make_unit(
                    uid,
                    target,
                    "comparison_target",
                    True,
                    query_text=target,
                    hop_index=0,
                    metadata={"target": target, "entity_type": "film"},
                )
            )
            uid += 1

            step1_text = f"director of {target}"
            units.append(
                self._make_unit(
                    uid,
                    step1_text,
                    "relation_step",
                    True,
                    query_text=f"{target} director",
                    hop_index=1,
                    metadata={"target": target, "relation": "director"},
                )
            )
            uid += 1

            units.append(
                self._make_unit(
                    uid,
                    f"death date of director of {target}",
                    "comparison_attribute",
                    True,
                    query_text=f"{target} director died death date",
                    hop_index=2,
                    metadata={"target": target, "attribute": "director_death_date"},
                )
            )
            uid += 1

        units.append(
            self._make_unit(
                uid,
                "choose film whose director died earlier",
                "constraint",
                False,
                query_text="director died first earlier death date",
                hop_index=3,
                metadata={"operation": "argmin", "attribute": "director_death_date"},
            )
        )
        uid += 1

        return units, uid

    def _decompose_event_host(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^which (?P<constraint>.+?) hosted the (?P<event>.+?)(?: in (?P<year>\d{4}))?$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        constraint = self._clean_span(m.group("constraint"))
        event = self._clean_span(m.group("event"))
        year = self._clean_span(m.group("year") or "")

        event_query = f"{event} {year}".strip() if year and year not in event else event

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(
                uid,
                event_query,
                "anchor",
                True,
                query_text=event_query,
                hop_index=0,
                metadata={"anchor": event_query, "entity_type": "event"},
            )
        )
        uid += 1

        relation_text = f"host of {event_query}"
        units.append(
            self._make_unit(
                uid,
                relation_text,
                "relation_step",
                True,
                query_text=f"{event_query} host hosted",
                hop_index=1,
                metadata={"relation": "host", "anchor": event_query},
            )
        )
        uid += 1

        if constraint:
            units.append(
                self._make_unit(
                    uid,
                    constraint,
                    "constraint",
                    False,
                    query_text=constraint,
                    hop_index=1,
                    metadata={"constraint": constraint},
                )
            )
            uid += 1

        return units, uid

    def _decompose_stadium_team_league(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^what league does the team that plays in (?P<stadium>.+?) play for$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        stadium = self._clean_span(m.group("stadium"))
        units: list[SupportUnit] = []

        units.append(
            self._make_unit(
                uid,
                stadium,
                "anchor",
                True,
                query_text=stadium,
                hop_index=0,
                metadata={"anchor": stadium, "entity_type": "stadium"},
            )
        )
        uid += 1

        step1_text = f"team that plays in {stadium}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                query_text=f"{stadium} home stadium team plays",
                hop_index=1,
                metadata={"relation": "home_team", "anchor": stadium},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"league of team that plays in {stadium}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                query_text=f"{stadium} team league plays for",
                hop_index=2,
                parent_id=step1_id,
                metadata={"relation": "league", "depends_on": step1_text},
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                query_text=f"{stadium} home team",
                hop_index=1,
                parent_id=step1_id,
                metadata={"bridge_relation": "team", "bridge_from": stadium},
            )
        )
        uid += 1

        return units, uid

    def _decompose_writer_education(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^where was the person who wrote about (?P<topic>.+?) educated$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        topic = self._clean_span(m.group("topic"))
        units: list[SupportUnit] = []

        caps = re.findall(r"\b[A-Z][A-Za-z0-9\-]*(?:\s+[A-Z][A-Za-z0-9\-]*)*", topic)
        caps = [self._clean_span(c) for c in caps if not self._is_bad_anchor(c)]
        anchor = caps[-1] if caps else topic

        units.append(
            self._make_unit(
                uid,
                anchor,
                "anchor",
                True,
                query_text=anchor,
                hop_index=0,
                metadata={"anchor": anchor, "topic": topic},
            )
        )
        uid += 1

        step1_text = f"person who wrote about {topic}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                query_text=f"{topic} wrote author",
                hop_index=1,
                metadata={"relation": "writer", "topic": topic},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"education place of person who wrote about {topic}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                query_text=f"{topic} writer educated education university",
                hop_index=2,
                parent_id=step1_id,
                metadata={"relation": "education", "depends_on": step1_text},
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                query_text=f"{topic} writer author",
                hop_index=1,
                parent_id=step1_id,
                metadata={"bridge_relation": "writer", "bridge_from": topic},
            )
        )
        uid += 1

        return units, uid

    def _decompose_spouse_born(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^(where|when) was the spouse of (?P<anchor>.+?) born$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        wh = m.group(1).lower()
        anchor = self._clean_span(m.group("anchor"))
        final_relation = "birthplace" if wh == "where" else "birth date"

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, anchor, "anchor", True, anchor, 0, {"anchor": anchor})
        )
        uid += 1

        step1_text = f"spouse of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                query_text=f"{anchor} spouse married wife husband",
                hop_index=1,
                metadata={"relation": "spouse", "anchor": anchor},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"{final_relation} of spouse of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                query_text=f"{anchor} spouse born {final_relation}",
                hop_index=2,
                parent_id=step1_id,
                metadata={"relation": final_relation, "depends_on": step1_text},
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                query_text=f"{anchor} spouse",
                hop_index=1,
                parent_id=step1_id,
                metadata={"bridge_relation": "spouse", "bridge_from": anchor},
            )
        )
        uid += 1

        return units, uid

    def _decompose_parent_country(self, question: str, uid: int) -> tuple[list[SupportUnit], int] | None:
        q = self._clean_question(question)

        m = re.match(
            r"^what country (?:was|is) (?P<anchor>.+?)'s (?P<parent>mother|father)(?: from)?$",
            q,
            flags=re.I,
        )
        if not m:
            return None

        anchor = self._clean_span(m.group("anchor"))
        parent = self._clean_span(m.group("parent")).lower()

        units: list[SupportUnit] = []

        units.append(
            self._make_unit(uid, anchor, "anchor", True, anchor, 0, {"anchor": anchor})
        )
        uid += 1

        step1_text = f"{parent} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step1_text,
                "relation_step",
                True,
                query_text=f"{anchor} {parent}",
                hop_index=1,
                metadata={"relation": parent, "anchor": anchor},
            )
        )
        step1_id = f"u{uid}"
        uid += 1

        step2_text = f"country of {parent} of {anchor}"
        units.append(
            self._make_unit(
                uid,
                step2_text,
                "relation_step",
                True,
                query_text=f"{anchor} {parent} country nationality",
                hop_index=2,
                parent_id=step1_id,
                metadata={"relation": "country", "depends_on": step1_text},
            )
        )
        uid += 1

        units.append(
            self._make_unit(
                uid,
                step1_text,
                "bridge_requirement",
                True,
                query_text=f"{anchor} {parent}",
                hop_index=1,
                parent_id=step1_id,
                metadata={"bridge_relation": parent, "bridge_from": anchor},
            )
        )
        uid += 1

        return units, uid

    # ---------------------------------------------------------------------
    # fallback
    # ---------------------------------------------------------------------

    def _fallback_decomposition(self, question: str, uid: int) -> tuple[list[SupportUnit], int]:
        q = self._clean_question(question)
        units: list[SupportUnit] = []

        caps = re.findall(
            r"\b[A-Z][A-Za-z0-9\-]*(?:\s+[A-Z][A-Za-z0-9\-]*)*",
            q,
        )

        caps = [self._clean_span(c) for c in caps]
        caps = [c for c in caps if c and not self._is_bad_anchor(c)]

        cleaned_caps = []
        for c in caps:
            c = re.sub(
                r"^(Who|What|When|Where|Which)\s+",
                "",
                c,
                flags=re.I,
            ).strip()

            c = re.sub(
                r"^(A|An|The)\s+(American|Japanese|British|French|Italian|German|Canadian|Indian|Norwegian)\s+",
                "",
                c,
                flags=re.I,
            ).strip()

            if c and not self._is_bad_anchor(c):
                cleaned_caps.append(c)

        seen = set()
        anchors = []
        for c in cleaned_caps:
            key = c.lower()
            if key not in seen:
                anchors.append(c)
                seen.add(key)

        anchors = sorted(anchors, key=lambda x: (len(x.split()), len(x)), reverse=True)

        for anchor in anchors[:2]:
            units.append(
                self._make_unit(
                    uid,
                    anchor,
                    "anchor",
                    True,
                    query_text=anchor,
                    hop_index=0,
                    metadata={"fallback": True},
                )
            )
            uid += 1

        relation_text = " ".join(content_tokens(question)[: self.question_content_words])

        if relation_text:
            units.append(
                self._make_unit(
                    uid,
                    relation_text,
                    "relation_step",
                    True,
                    query_text=relation_text,
                    hop_index=1,
                    metadata={"fallback": True},
                )
            )
            uid += 1

        return self._dedup_units(units), uid

    # ---------------------------------------------------------------------
    # main public API
    # ---------------------------------------------------------------------

    def extract(self, question: str) -> tuple[list[SupportUnit], str, dict[str, Any]]:
        gist = gist_from_question(question)
        answer_type = self._answer_type(question)
        q_family = self._question_family(question)

        units: list[SupportUnit] = []
        uid = 1

        uid = self._add_answer_type(units, uid, answer_type)

        decomposers = [
            self._decompose_nested_of_chain,
            self._decompose_maternal_grandfather,
            self._decompose_director_birth_or_death,
            self._decompose_parent_death_date,
            self._decompose_spouse_workplace,
            self._decompose_song_performer_award,
            self._decompose_release_date_comparison,
            self._decompose_lifespan_comparison,
            self._decompose_director_death_comparison,

            # Added from observed small-batch failures
            self._decompose_event_host,
            self._decompose_stadium_team_league,
            self._decompose_writer_education,
            self._decompose_spouse_born,
            self._decompose_parent_country,
        ]

        matched = False

        for decomposer in decomposers:
            result = decomposer(question, uid)
            if result is not None:
                new_units, uid = result
                units.extend(new_units)
                matched = True
                break

        if not matched:
            fallback_units, uid = self._fallback_decomposition(question, uid)
            units.extend(fallback_units)

        units = self._dedup_units(units)

        signature = {
            "answer_type": answer_type,
            "question_family": q_family,
            "num_units": len(units),
            "gist": gist,
            "content_words": content_tokens(question)[: self.question_content_words],
            "num_hard_units": sum(1 for u in units if u.must_cover),
            "decomposition_mode": "deterministic_requirement_v1",
            "unit_roles": [u.unit_role or u.unit_type for u in units],
            "anchors": [
                u.text for u in units
                if (u.unit_role or u.unit_type) in {"anchor", "comparison_target"}
            ],
            "relation_steps": [
                u.text for u in units
                if (u.unit_role or u.unit_type) == "relation_step"
            ],
        }

        if self.verbose:
            lines = [
                f"Question: {question}",
                f"Support units found: {len(units)}",
            ]

            for u in units:
                lines.append(
                    " - "
                    f"{u.unit_id} "
                    f"(role={u.unit_role}, type={u.unit_type}, hop={u.hop_index}, "
                    f"must_cover={u.must_cover}, weight={u.weight}): "
                    f"text='{u.text}' | query='{u.query_text}'"
                )

            lines.append(f"Query gist: {gist}")
            lines.append(f"Query signature: {signature}")
            print_block("SupportUnitExtractor", lines)

        return units, gist, signature