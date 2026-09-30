"""Local hop completion: find the missing evidence document inside the already-retrieved pool.

Anchored and monotone: the incumbent documents are never removed. Candidates are the pool documents not
already selected. No retrieval call and no LLM call is made.

Ranking modes (the ablation axis). The default reproduces the published method.

    ce_evidence_link  cross-encoder on (question + incumbent snippet), title-linked candidates first  [DEFAULT]
    ce_evidence       same, without the title-link reordering          -> isolates the link rule
    ce_question_link  cross-encoder on the question alone, link first  -> isolates the conditioning
    ce_question       cross-encoder on the question alone, no link     -> a plain reranker baseline
    link_only         title-linked candidates only, no cross-encoder   -> is the neural model needed?
    random            k random candidates                              -> floor
    oracle            the gold documents                               -> ceiling; REQUIRES gold, never a real run

`oracle` is the only mode that touches labels. It must be handed gold ids explicitly by the caller and
the caller is responsible for recording that the run used gold.
"""
from __future__ import annotations

import random as _random
import re
import time
from dataclasses import dataclass, field
from typing import Any

MODES = ("ce_evidence_link", "ce_evidence", "ce_question_link", "ce_question",
         "link_only", "random", "oracle")
NEEDS_GOLD = ("oracle",)
USES_CROSS_ENCODER = ("ce_evidence_link", "ce_evidence", "ce_question_link", "ce_question")


def tnorm(t: Any) -> str:
    t = str(t or "").lower()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class HopResult:
    added: list = field(default_factory=list)          # EvidenceItems added
    ranked_ids: list = field(default_factory=list)     # pool doc ids in final rank order
    linked_ids: list = field(default_factory=list)     # candidates whose title appears in the incumbent text
    cross_encoder_pairs: int = 0
    latency_ms: float = 0.0
    query: str = ""
    mode: str = ""
    scores: dict = field(default_factory=dict)         # doc id -> raw cross-encoder score


class LocalHopCompleter:
    def __init__(self, reranker: Any, snippet_chars: int = 220, link_first: bool = True,
                 mode: str = "ce_evidence_link", seed: int = 42):
        if mode not in MODES:
            raise ValueError(f"unknown rank mode {mode!r}; expected one of {MODES}")
        self.reranker = reranker
        self.snippet_chars = int(snippet_chars)
        self.mode = mode
        # explicit link_first=False still forces the no-link variant of a link mode
        self.link_first = bool(link_first) and mode.endswith("_link")
        self.seed = int(seed)

    def build_query(self, question: str, incumbents: list) -> str:
        if self.mode in ("ce_question", "ce_question_link"):
            return question
        snippet = " ".join(f"{d.source_doc_id}: {str(d.text)[: self.snippet_chars]}" for d in incumbents)
        return f"{question}\nAlready known: {snippet}"

    @staticmethod
    def linked_candidates(incumbents: list, candidates: list) -> set:
        inc_text = tnorm(" ".join(str(d.text) for d in incumbents))
        return {tnorm(d.source_doc_id) for d in candidates
                if tnorm(d.source_doc_id) and tnorm(d.source_doc_id) in inc_text}

    def complete(self, question: str, incumbents: list, pool: list, k_add: int,
                 gold_doc_ids: set | None = None) -> HopResult:
        t0 = time.perf_counter()
        inc_ids = {tnorm(d.source_doc_id) for d in incumbents}
        candidates = [d for d in pool if tnorm(d.source_doc_id) not in inc_ids]
        res = HopResult(mode=self.mode, query=self.build_query(question, incumbents))
        if not candidates or k_add <= 0:
            res.latency_ms = (time.perf_counter() - t0) * 1000.0
            return res

        linked = self.linked_candidates(incumbents, candidates)
        res.linked_ids = sorted(linked)

        if self.mode == "oracle":
            if gold_doc_ids is None:
                raise ValueError("oracle mode requires gold_doc_ids")
            gold = {tnorm(g) for g in gold_doc_ids}
            order = ([d for d in candidates if tnorm(d.source_doc_id) in gold] +
                     [d for d in candidates if tnorm(d.source_doc_id) not in gold])
        elif self.mode == "random":
            order = candidates[:]
            _random.Random(self.seed + abs(hash(question)) % 100000).shuffle(order)
        elif self.mode == "link_only":
            # linked candidates first (pool order among them), then nothing else is preferred
            order = ([d for d in candidates if tnorm(d.source_doc_id) in linked] +
                     [d for d in candidates if tnorm(d.source_doc_id) not in linked])
        else:
            scores = self.reranker.score(res.query, candidates)
            res.cross_encoder_pairs = len(candidates)
            res.scores = {str(d.source_doc_id): float(s) for d, s in zip(candidates, scores)}
            order = [d for _, d in sorted(zip(scores, candidates), key=lambda x: -x[0])]
            if self.link_first and linked:
                order = ([d for d in order if tnorm(d.source_doc_id) in linked] +
                         [d for d in order if tnorm(d.source_doc_id) not in linked])

        res.ranked_ids = [str(d.source_doc_id) for d in order]
        res.added = order[:k_add]
        res.latency_ms = (time.perf_counter() - t0) * 1000.0
        return res
