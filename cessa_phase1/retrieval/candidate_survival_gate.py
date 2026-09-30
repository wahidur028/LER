from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy.sparse import hstack, csr_matrix


def _norm_text(x: Any) -> str:
    return " ".join(str(x or "").lower().strip().split())


def _simple_tokens(x: Any) -> set[str]:
    stop = {
        "the", "a", "an", "of", "in", "on", "for", "to", "by", "with",
        "and", "or", "is", "are", "was", "were", "who", "what", "which",
        "where", "when", "did", "does", "do", "from", "same", "both",
        "film", "movie", "album", "series", "book", "person", "people",
    }
    out = set()
    cur = []
    for ch in _norm_text(x):
        if ch.isalnum():
            cur.append(ch)
        else:
            if cur:
                t = "".join(cur)
                if len(t) > 2 and t not in stop:
                    out.add(t)
                cur = []
    if cur:
        t = "".join(cur)
        if len(t) > 2 and t not in stop:
            out.add(t)
    return out


def _overlap_ratio(a: Any, b: Any) -> float:
    aa, bb = _simple_tokens(a), _simple_tokens(b)
    if not aa or not bb:
        return 0.0
    return len(aa & bb) / max(1, len(aa))


def _title_list_text(x: Any) -> str:
    if isinstance(x, list):
        return " ".join(str(v) for v in x)
    return str(x or "")


def _build_text(row: dict) -> str:
    return (
        f"[QUESTION] {row.get('question','')} "
        f"[SUPPORT_UNITS] {row.get('support_units_text','')} "
        f"[CURRENT_TITLES] {_title_list_text(row.get('current_evidence_titles', []))} "
        f"[CURRENT_EVIDENCE] {row.get('current_evidence_text','')} "
        f"[CANDIDATE_TITLE] {row.get('candidate_title','')} "
        f"[CANDIDATE_TEXT] {row.get('candidate_text','')}"
    )


def _numeric_features(row: dict) -> list[float]:
    q = row.get("question", "")
    su = row.get("support_units_text", "")
    cur = row.get("current_evidence_text", "")
    cand_title = row.get("candidate_title", "")
    cand_text = row.get("candidate_text", "")

    step_idx = float(row.get("step_idx", 0) or 0)
    n_gold_total = float(row.get("n_gold_total", 0) or 0)
    n_selected = float(row.get("n_selected", 0) or 0)
    n_missing = float(row.get("n_missing", 0) or 0)
    source_idx = float(row.get("candidate_source_index", 999) or 999)
    pool_size = float(row.get("candidate_pool_size", 1) or 1)
    rank_fraction = source_idx / max(1.0, pool_size)
    missing_fraction = n_missing / max(1.0, n_gold_total)

    nt = _norm_text(cand_title)
    nq = _norm_text(q)
    ns = _norm_text(su)
    nc = _norm_text(cur)

    return [
        step_idx,
        n_gold_total,
        n_selected,
        n_missing,
        source_idx,
        pool_size,
        rank_fraction,
        missing_fraction,
        _overlap_ratio(q, cand_title),
        _overlap_ratio(q, cand_text),
        _overlap_ratio(su, cand_title),
        _overlap_ratio(su, cand_text),
        _overlap_ratio(cur, cand_title),
        _overlap_ratio(cur, cand_text),
        float(len(nt.split())),
        math.log1p(len(str(cand_text))),
        math.log1p(len(str(cur))),
        1.0 if nt and nt in nq else 0.0,
        1.0 if nt and nt in ns else 0.0,
        1.0 if nt and nt in nc else 0.0,
    ]


def _get_attr(obj: Any, names: list[str], default: Any = "") -> Any:
    for n in names:
        if hasattr(obj, n):
            v = getattr(obj, n)
            if v is not None:
                return v
    return default


def _candidate_title(candidate: Any) -> str:
    return str(_get_attr(candidate, ["title", "source_doc_id", "doc_id", "id"], ""))


def _candidate_text(candidate: Any) -> str:
    return str(_get_attr(candidate, ["text", "content", "passage", "body"], ""))


def _selected_items(state: Any) -> list[Any]:
    for name in ["selected", "selected_evidence", "evidence", "items"]:
        v = getattr(state, name, None)
        if isinstance(v, list):
            return v
    return []


def _support_units_text(ctx: Any) -> str:
    units = getattr(ctx, "support_units", None) or getattr(ctx, "requirements", None) or []
    parts = []
    for u in units:
        if isinstance(u, str):
            parts.append(u)
        else:
            parts.append(str(_get_attr(u, ["x", "text", "requirement", "query", "r"], "")))
    out = " ".join(p for p in parts if p)
    if not out:
        out = str(getattr(ctx, "question", "") or "")
    return out


class CandidateSurvivalGate:
    def __init__(self, artifact: dict):
        self.word_vec = artifact["word_vec"]
        self.char_vec = artifact["char_vec"]
        self.scaler = artifact["scaler"]
        self.clf = artifact["clf"]
        self.metrics = artifact.get("metrics", {})

    @classmethod
    def load(cls, path: str | Path) -> "CandidateSurvivalGate":
        artifact = joblib.load(path)
        if not isinstance(artifact, dict):
            artifact = {
                "word_vec": artifact.word_vec,
                "char_vec": artifact.char_vec,
                "scaler": artifact.scaler,
                "clf": artifact.clf,
                "metrics": getattr(artifact, "metrics", {}),
            }
        return cls(artifact)

    def predict_rows(self, rows: list[dict]) -> np.ndarray:
        texts = [_build_text(r) for r in rows]
        x_word = self.word_vec.transform(texts)
        x_char = self.char_vec.transform(texts)
        x_num = np.asarray([_numeric_features(r) for r in rows], dtype=np.float32)
        x_num = self.scaler.transform(x_num)
        x = hstack([x_word, x_char, csr_matrix(x_num)], format="csr")
        return self.clf.predict_proba(x)[:, 1]

    def make_row(self, ctx: Any, state: Any, candidate: Any) -> dict:
        selected = _selected_items(state)
        selected_titles = [_candidate_title(x) for x in selected]
        selected_text = " ".join(_candidate_text(x) for x in selected)

        meta = getattr(candidate, "metadata", None) or {}
        if not isinstance(meta, dict):
            meta = {}

        candidate_source_index = (
            meta.get("candidate_source_index")
            if meta.get("candidate_source_index") is not None
            else meta.get("rank", meta.get("source_index", meta.get("candidate_rank", 0)))
        )
        candidate_pool_size = meta.get("candidate_pool_size", meta.get("pool_size", 10))

        n_selected = len(selected)
        n_total = len(getattr(ctx, "support_units", []) or []) or int(meta.get("n_gold_total", 2) or 2)
        n_missing = max(1, n_total - n_selected)

        return {
            "dataset": getattr(ctx, "dataset", ""),
            "question": getattr(ctx, "question", ""),
            "support_units_text": _support_units_text(ctx),
            "step_idx": n_selected,
            "n_gold_total": n_total,
            "n_selected": n_selected,
            "n_missing": n_missing,
            "current_evidence_titles": selected_titles,
            "current_evidence_text": selected_text,
            "candidate_title": _candidate_title(candidate),
            "candidate_text": _candidate_text(candidate),
            "candidate_source_index": candidate_source_index,
            "candidate_pool_size": candidate_pool_size,
        }

    def score(self, ctx: Any, state: Any, candidate: Any) -> float:
        row = self.make_row(ctx, state, candidate)
        return float(self.predict_rows([row])[0])
