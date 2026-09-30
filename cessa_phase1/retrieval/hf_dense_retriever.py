from __future__ import annotations

import inspect
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

_RECOVER_HF_DENSE_MODEL_CACHE_V1 = {}

from ..schemas import EvidenceItem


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


class HFDenseRetriever:
    """
    HuggingFace AutoModel dense retriever.

    This is used for BGE-M3 with safetensors because the current
    SentenceTransformer loader hits a broken/incompatible pooling config.
    """

    def __init__(
        self,
        corpus,
        model_name: str,
        name: str = "semantic",
        device: str | None = None,
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        max_length: int = 512,
        verbose: bool = False,
        **kwargs,
    ):
        self.corpus = list(corpus or [])
        self.model_name = model_name
        self.name = name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.batch_size = int(batch_size)
        self.normalize_embeddings = bool(normalize_embeddings)
        self.max_length = int(max_length)
        self.verbose = verbose

        self.doc_ids: list[str] = []
        self.titles: list[str] = []
        self.texts: list[str] = []
        self.full_texts: list[str] = []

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

            self.doc_ids.append(doc_id)
            self.titles.append(title)
            self.texts.append(text)
            self.full_texts.append(full_text)

        if self.verbose:
            print(f"[HFDenseRetriever] Loading model: {model_name}")

        # Reuse the heavy HF dense retriever model across retriever instances.
        # The evaluation loop can instantiate retrievers repeatedly, so without
        # this cache the same model weights are loaded many times.
        cache_key = (str(model_name), str(self.device))

        if cache_key not in _RECOVER_HF_DENSE_MODEL_CACHE_V1:
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            model = AutoModel.from_pretrained(
                model_name,
                use_safetensors=True,
            ).to(self.device)
            model.eval()
            _RECOVER_HF_DENSE_MODEL_CACHE_V1[cache_key] = (tokenizer, model)

        self.tokenizer, self.model = _RECOVER_HF_DENSE_MODEL_CACHE_V1[cache_key]

        self.doc_embeddings = self._encode(self.full_texts)

        if self.verbose:
            print(
                f"[HFDenseRetriever] indexed {len(self.corpus)} docs "
                f"with embedding dim {self.doc_embeddings.shape[1] if len(self.doc_embeddings) else 0}"
            )

    def _encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)

        all_embs = []

        with torch.no_grad():
            for start in range(0, len(texts), self.batch_size):
                batch_texts = texts[start:start + self.batch_size]

                batch = self.tokenizer(
                    batch_texts,
                    padding=True,
                    truncation=True,
                    max_length=self.max_length,
                    return_tensors="pt",
                )
                batch = {k: v.to(self.device) for k, v in batch.items()}

                out = self.model(**batch)
                hidden = out.last_hidden_state
                mask = batch["attention_mask"].unsqueeze(-1).float()

                # Mean pooling over non-padding tokens.
                emb = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)

                if self.normalize_embeddings:
                    emb = F.normalize(emb, p=2, dim=1)

                all_embs.append(emb.detach().cpu().float().numpy())

        return np.concatenate(all_embs, axis=0)

    def search(self, query: str, top_k: int = 5):
        if not self.corpus:
            return []

        q = self._encode([query])[0]

        if self.normalize_embeddings:
            scores = self.doc_embeddings @ q
        else:
            denom = (
                np.linalg.norm(self.doc_embeddings, axis=1) * np.linalg.norm(q)
            )
            scores = (self.doc_embeddings @ q) / np.maximum(denom, 1e-9)

        order = np.argsort(-scores)[: int(top_k)]

        results = []
        for rank, idx in enumerate(order, start=1):
            score = float(scores[idx])
            doc_id = self.doc_ids[idx]
            title = self.titles[idx]
            text = self.texts[idx]

            ev = _make_evidence_item(
                evidence_id=f"{self.name}_{rank}_{doc_id}",
                source_doc_id=doc_id,
                text=text,
                retriever_source=self.name,
                score_sparse=0.0,
                score_semantic=score,
                score_theme=0.0,
                score_episode=0.0,
                metadata={
                    "title": title,
                    "title_clean": title,
                    "semantic_score": score,
                    "rank": rank,
                    "retriever": self.name,
                    "dense_model": self.model_name,
                },
            )
            results.append(ev)

        return results
