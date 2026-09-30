from __future__ import annotations

from dataclasses import replace
from typing import Iterable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..schemas import EvidenceItem
from ..utils import print_block


def _evidence_text(e: EvidenceItem) -> str:
    meta = e.metadata or {}
    title = str(meta.get("title_clean") or meta.get("title") or e.source_doc_id or "").strip()
    body = str(e.text or "").strip()
    if title and body:
        return f"{title}. {body}"
    return title or body


class TfidfRetriever:
    def __init__(
        self,
        corpus: list[EvidenceItem],
        name: str = "tfidf",
        analyzer: str = "word",
        ngram_range=(1, 2),
        verbose: bool = True,
    ):
        self.corpus = corpus
        self.name = name
        self.verbose = verbose
        self.vectorizer = TfidfVectorizer(analyzer=analyzer, ngram_range=ngram_range)
        self.matrix = self.vectorizer.fit_transform([_evidence_text(e) for e in corpus])

    def search(self, query: str, top_k: int = 5) -> list[EvidenceItem]:
        qv = self.vectorizer.transform([query])
        sims = cosine_similarity(qv, self.matrix)[0]
        order = sims.argsort()[::-1][:top_k]
        items = []
        for idx in order:
            item = replace(self.corpus[idx])
            if self.name == "sparse":
                item.score_sparse = float(sims[idx])
            else:
                item.score_semantic = float(sims[idx])
            item.retriever_source = self.name
            items.append(item)

        if self.verbose:
            lines = [f"Retriever={self.name}", f"Query={query}", f"Top-k={top_k}"]
            for it in items[:3]:
                lines.append(
                    f"- {it.evidence_id}: sparse={it.score_sparse:.3f} "
                    f"semantic={it.score_semantic:.3f} text={it.short(70)}"
                )
            print_block("BaseRetriever", lines)

        return items


_RECOVER_ST_RETRIEVER_MODEL_CACHE_V1 = {}

class SentenceTransformerRetriever:
    def __init__(
        self,
        corpus: list[EvidenceItem],
        model_name: str = "sentence-transformers/all-mpnet-base-v2",
        name: str = "semantic",
        device: str | None = None,
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        verbose: bool = True,
    ):
        self.corpus = corpus
        self.name = name
        self.model_name = model_name
        self.device = device
        self.batch_size = batch_size
        self.normalize_embeddings = normalize_embeddings
        self.verbose = verbose

        try:
            from sentence_transformers import SentenceTransformer
        except Exception as e:
            raise ImportError(
                "sentence-transformers is required for SentenceTransformerRetriever. "
                "Install it with: pip install sentence-transformers"
            ) from e

        cache_key = (str(model_name), str(device))
        if cache_key not in _RECOVER_ST_RETRIEVER_MODEL_CACHE_V1:
            _RECOVER_ST_RETRIEVER_MODEL_CACHE_V1[cache_key] = SentenceTransformer(model_name, device=device)
        self.model = _RECOVER_ST_RETRIEVER_MODEL_CACHE_V1[cache_key]
        self.corpus_texts = [_evidence_text(e) for e in corpus]
        self.embeddings = self.model.encode(
            self.corpus_texts,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=normalize_embeddings,
            show_progress_bar=verbose,
        ).astype(np.float32)

    def search(self, query: str, top_k: int = 5) -> list[EvidenceItem]:
        q_emb = self.model.encode(
            [query],
            batch_size=1,
            convert_to_numpy=True,
            normalize_embeddings=self.normalize_embeddings,
            show_progress_bar=False,
        ).astype(np.float32)[0]

        sims = self.embeddings @ q_emb
        order = np.argsort(sims)[::-1][:top_k]

        items = []
        for idx in order:
            item = replace(self.corpus[int(idx)])
            item.score_semantic = float(sims[idx])
            item.retriever_source = self.name
            items.append(item)

        if self.verbose:
            lines = [
                f"Retriever={self.name}",
                f"Model={self.model_name}",
                f"Query={query}",
                f"Top-k={top_k}",
            ]
            for it in items[:3]:
                lines.append(
                    f"- {it.evidence_id}: semantic={it.score_semantic:.3f} text={it.short(70)}"
                )
            print_block("DenseRetriever", lines)

        return items