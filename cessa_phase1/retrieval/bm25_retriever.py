from __future__ import annotations

import inspect
import math
import re
from collections import Counter
from typing import Any

from ..schemas import EvidenceItem


_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(str(text or "").lower())


def _get_any(obj: Any, names: list[str], default: Any = "") -> Any:
    if isinstance(obj, dict):
        for n in names:
            if n in obj and obj[n] is not None:
                return obj[n]
        return default

    for n in names:
        if hasattr(obj, n):
            val = getattr(obj, n)
            if val is not None:
                return val

    return default


def _make_evidence_item(**kwargs):
    sig = inspect.signature(EvidenceItem)
    allowed = set(sig.parameters.keys())
    filtered = {k: v for k, v in kwargs.items() if k in allowed}
    return EvidenceItem(**filtered)


class BM25Retriever:
    """
    Lightweight BM25 retriever with search(query, top_k), compatible with RECOVER's CandidateGenerator.
    """

    def __init__(
        self,
        corpus,
        name: str = "bm25",
        k1: float = 1.5,
        b: float = 0.75,
        verbose: bool = False,
        **kwargs,
    ):
        self.corpus = list(corpus or [])
        self.name = name
        self.k1 = float(k1)
        self.b = float(b)
        self.verbose = verbose

        self.doc_ids: list[str] = []
        self.titles: list[str] = []
        self.texts: list[str] = []
        self.doc_tf: list[Counter] = []
        self.doc_len: list[int] = []

        df = Counter()

        for i, doc in enumerate(self.corpus):
            doc_id = str(
                _get_any(
                    doc,
                    ["source_doc_id", "doc_id", "id", "title", "title_clean"],
                    f"doc_{i}",
                )
            )
            title = str(_get_any(doc, ["title", "title_clean"], ""))
            text = str(_get_any(doc, ["text", "content", "body", "paragraph"], ""))

            full_text = f"{title}. {text}" if title else text
            toks = _tokenize(full_text)
            tf = Counter(toks)

            for t in tf:
                df[t] += 1

            self.doc_ids.append(doc_id)
            self.titles.append(title)
            self.texts.append(text)
            self.doc_tf.append(tf)
            self.doc_len.append(len(toks))

        self.n_docs = len(self.corpus)
        self.avgdl = sum(self.doc_len) / max(1, self.n_docs)

        self.idf = {}
        for term, freq in df.items():
            self.idf[term] = math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))

        if self.verbose:
            print(f"[BM25Retriever] indexed {self.n_docs} docs | avgdl={self.avgdl:.2f}")

    def _score_doc(self, query_terms: list[str], idx: int) -> float:
        tf = self.doc_tf[idx]
        dl = self.doc_len[idx]
        score = 0.0

        for term in query_terms:
            f = tf.get(term, 0)
            if f <= 0:
                continue

            idf = self.idf.get(term, 0.0)
            denom = f + self.k1 * (1.0 - self.b + self.b * dl / max(1e-9, self.avgdl))
            score += idf * (f * (self.k1 + 1.0)) / max(1e-9, denom)

        return float(score)

    def search(self, query: str, top_k: int = 5):
        q_terms = _tokenize(query)

        if not q_terms or not self.corpus:
            return []

        scored = []
        for i in range(self.n_docs):
            score = self._score_doc(q_terms, i)
            if score > 0.0:
                scored.append((score, i))

        scored.sort(key=lambda x: x[0], reverse=True)
        scored = scored[: int(top_k)]

        results = []
        for rank, (score, i) in enumerate(scored, start=1):
            doc_id = self.doc_ids[i]
            title = self.titles[i]
            text = self.texts[i]

            ev = _make_evidence_item(
                evidence_id=f"{self.name}_{rank}_{doc_id}",
                source_doc_id=doc_id,
                text=text,
                retriever_source=self.name,
                score_sparse=float(score),
                score_semantic=0.0,
                score_theme=0.0,
                score_episode=0.0,
                metadata={
                    "title": title,
                    "title_clean": title,
                    "bm25_score": float(score),
                    "rank": rank,
                    "retriever": self.name,
                },
            )
            results.append(ev)

        return results
