from __future__ import annotations

import os
import re
from ..schemas import SupportUnit


def learned_su_completion_enabled() -> bool:
    return os.environ.get("RECOVER_LEARNED_SU_COMPLETION", "0").lower() in {
        "1", "true", "yes", "on"
    }


def _norm(x: str) -> str:
    x = str(x or "").lower().strip()
    x = re.sub(r"[^a-z0-9À-ÖØ-öø-ÿ\s'.\-]", " ", x)
    x = re.sub(r"\s+", " ", x)
    return x.strip()


def _role(u) -> str:
    return str(getattr(u, "unit_role", None) or getattr(u, "unit_type", "") or "").lower()


def _unit_text(u) -> str:
    return f"{getattr(u, 'text', '')} {getattr(u, 'query_text', '')}"


def _max_hop(units) -> int:
    vals = []
    for u in units:
        try:
            vals.append(int(getattr(u, "hop_index", 0) or 0))
        except Exception:
            pass
    return max(vals) if vals else 0


def _next_id(units) -> str:
    nums = []
    for u in units:
        m = re.search(r"(\d+)$", str(getattr(u, "unit_id", "")))
        if m:
            nums.append(int(m.group(1)))
    return f"lu{(max(nums) if nums else len(units)) + 1}"


def _anchor(units, question: str) -> str:
    for u in units:
        if _role(u) == "anchor":
            q = getattr(u, "query_text", None) or getattr(u, "text", None)
            if q:
                return str(q)

    m = re.search(r"film\s+(.+?)(?:\?|$)", question, flags=re.I)
    if m:
        return m.group(1).strip(" ?.")

    return question


def _has_all(units, words) -> bool:
    words = [_norm(w) for w in words]
    for u in units:
        t = _norm(_unit_text(u))
        if all(w in t for w in words):
            return True
    return False


def _make_bridge(units, text: str, query: str, hop: int, relation: str, bridge_from: str, anchor: str):
    return SupportUnit(
        unit_id=_next_id(units),
        text=text,
        unit_type="bridge_requirement",
        weight=1.0,
        must_cover=True,
        parent_id=None,
        query_text=query,
        unit_role="bridge_requirement",
        hop_index=hop,
        metadata={
            "bridge_from": bridge_from,
            "bridge_relation": relation,
            "anchor": anchor,
            "source": "learned_su_completion",
        },
    )


def _make_relation(units, text: str, query: str, hop: int, relation: str, anchor: str):
    return SupportUnit(
        unit_id=_next_id(units),
        text=text,
        unit_type="relation_step",
        weight=1.0,
        must_cover=True,
        parent_id=None,
        query_text=query,
        unit_role="relation_step",
        hop_index=hop,
        metadata={
            "relation": relation,
            "anchor": anchor,
            "source": "learned_su_completion",
        },
    )


def _fill_relation_metadata(question: str, units: list[SupportUnit]) -> list[SupportUnit]:
    anchor = _anchor(units, question)
    qn = _norm(question)

    for u in units:
        role = _role(u)
        if role not in {"relation_step", "bridge_requirement"}:
            continue

        meta = dict(getattr(u, "metadata", None) or {})
        t = _norm(_unit_text(u))
        combined = f"{qn} {t}"

        if role == "relation_step":
            # For first-hop relation units.
            relation = meta.get("relation")

            if "maternal grandfather" in combined:
                relation = "mother"
            elif "paternal grandfather" in combined:
                relation = "father"
            elif "director" in combined:
                relation = "director"
            elif "mother" in combined:
                relation = "mother"
            elif "father" in combined:
                relation = "father"
            elif "grandfather" in combined:
                relation = "grandfather"
            elif "born" in combined or "birthplace" in combined:
                relation = "birthplace"
            elif "die" in combined or "died" in combined or "death" in combined:
                relation = "death date"
            elif "award" in combined or "won" in combined:
                relation = "award"

            if relation:
                meta["relation"] = relation
                meta.setdefault("anchor", anchor)

        elif role == "bridge_requirement":
            # For final-hop bridge units, override weak/wrong learned labels.
            relation = meta.get("bridge_relation") or meta.get("relation")
            bridge_from = meta.get("bridge_from") or anchor

            if "death date" in combined or "date of death" in combined or " died" in f" {combined}" or " death" in f" {combined}":
                relation = "death date"
                if "father" in combined:
                    bridge_from = f"father of {anchor}"
                elif "mother" in combined:
                    bridge_from = f"mother of {anchor}"

            elif "maternal grandfather" in combined:
                relation = "grandfather"
                bridge_from = f"mother of {anchor}"

            elif "paternal grandfather" in combined or ("father" in combined and "grandfather" in combined):
                relation = "grandfather"
                bridge_from = f"father of {anchor}"

            elif "birthplace" in combined or "born" in combined:
                relation = "birthplace"
                if "father" in combined:
                    bridge_from = f"father of {anchor}"
                elif "mother" in combined:
                    bridge_from = f"mother of {anchor}"
                elif "director" in combined:
                    bridge_from = f"director of {anchor}"

            elif "award" in combined or "won" in combined:
                relation = "award"
                if "director" in combined:
                    bridge_from = f"director of {anchor}"

            elif "mother" in combined:
                relation = "mother"
                if "director" in combined:
                    bridge_from = f"director of {anchor}"

            elif "father" in combined:
                relation = "father"

            if relation:
                meta["bridge_relation"] = relation
                meta["bridge_from"] = bridge_from
                meta.setdefault("anchor", anchor)

        u.metadata = meta

    return units


def complete_learned_support_units(question: str, units: list[SupportUnit]) -> list[SupportUnit]:
    if not learned_su_completion_enabled():
        return units

    units = list(units or [])
    units = _fill_relation_metadata(question, units)

    q = _norm(question)
    anchor = _anchor(units, question)
    hop = _max_hop(units) + 1
    additions = []

    # mother/father of the director of film X
    if "director" in q and ("mother" in q or "father" in q):
        rel = "mother" if "mother" in q else "father"
        if not _has_all(units, ["director", rel]):
            additions.append(_make_bridge(
                units + additions,
                text=f"{rel} of the director of {anchor}",
                query=f"{anchor} director {rel}",
                hop=hop,
                relation=rel,
                bridge_from=f"director of {anchor}",
                anchor=anchor,
            ))

    # where was the director of film X born?
    if "director" in q and ("born" in q or "birthplace" in q or "where was" in q):
        if not _has_all(units, ["director", "born"]):
            additions.append(_make_bridge(
                units + additions,
                text=f"birthplace of the director of {anchor}",
                query=f"{anchor} director born birthplace",
                hop=hop,
                relation="birthplace",
                bridge_from=f"director of {anchor}",
                anchor=anchor,
            ))

    # award won by the director of film X
    if "director" in q and ("award" in q or "won" in q):
        if not _has_all(units, ["director", "award"]):
            additions.append(_make_bridge(
                units + additions,
                text=f"award won by the director of {anchor}",
                query=f"{anchor} director award won",
                hop=hop,
                relation="award",
                bridge_from=f"director of {anchor}",
                anchor=anchor,
            ))

    # when did X's father die?
    if "father" in q and ("die" in q or "died" in q or "death" in q):
        if not _has_all(units, ["father", "death"]):
            additions.append(_make_bridge(
                units + additions,
                text=f"death date of the father of {anchor}",
                query=f"{anchor} father death date died",
                hop=hop,
                relation="death date",
                bridge_from=f"father of {anchor}",
                anchor=anchor,
            ))

    # maternal grandfather: anchor -> mother -> mother's father
    if "maternal grandfather" in q:
        if not _has_all(units + additions, ["mother"]):
            additions.append(_make_relation(
                units + additions,
                text=f"mother of {anchor}",
                query=f"{anchor} mother",
                hop=hop,
                relation="mother",
                anchor=anchor,
            ))
            hop += 1

        if not _has_all(units + additions, ["mother", "grandfather"]):
            additions.append(_make_bridge(
                units + additions,
                text=f"father of the mother of {anchor}",
                query=f"{anchor} mother father maternal grandfather",
                hop=hop,
                relation="grandfather",
                bridge_from=f"mother of {anchor}",
                anchor=anchor,
            ))
            hop += 1

    # paternal grandfather: anchor -> father -> father's father
    if "paternal grandfather" in q or ("father" in q and "grandfather" in q):
        if not _has_all(units + additions, ["father"]):
            additions.append(_make_relation(
                units + additions,
                text=f"father of {anchor}",
                query=f"{anchor} father",
                hop=hop,
                relation="father",
                anchor=anchor,
            ))
            hop += 1

        if not _has_all(units + additions, ["father", "grandfather"]):
            additions.append(_make_bridge(
                units + additions,
                text=f"father of the father of {anchor}",
                query=f"{anchor} father grandfather paternal grandfather",
                hop=hop,
                relation="grandfather",
                bridge_from=f"father of {anchor}",
                anchor=anchor,
            ))
            hop += 1

    # where was the father of X born?
    if "father" in q and ("born" in q or "where was" in q):
        if not _has_all(units, ["father", "born"]):
            additions.append(_make_bridge(
                units + additions,
                text=f"birthplace of the father of {anchor}",
                query=f"{anchor} father born birthplace",
                hop=hop,
                relation="birthplace",
                bridge_from=f"father of {anchor}",
                anchor=anchor,
            ))

    return units + additions
