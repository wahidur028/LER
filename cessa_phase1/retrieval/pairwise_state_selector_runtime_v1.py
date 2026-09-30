from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from .pairwise_state_scorer_v1 import PairwiseStateScorerV1


_RUNTIME_CACHE: dict[tuple[str, str, str, int, int], "PairwiseStateSelectorRuntimeV1"] = {}


def _env_on(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _norm_title(value: Any) -> str:
    text = str(value or "").lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^a-z0-9가-힣 ]+", "", text)
    return text.strip()


class PairwiseStateSelectorRuntimeV1:
    """Frozen pairwise chain-state scorer used only for pre-repair final-state selection."""

    def __init__(
        self,
        *,
        checkpoint_path: str | Path,
        encoder_path: str | Path,
        device: str = "cuda",
        batch_size: int = 256,
        text_max_chars: int = 700,
    ) -> None:
        self.checkpoint_path = str(checkpoint_path)
        self.encoder_path = str(encoder_path)
        self.device = torch.device(device)
        self.batch_size = int(batch_size)
        self.text_max_chars = int(text_max_chars)

        checkpoint_file = Path(self.checkpoint_path)
        encoder_dir = Path(self.encoder_path)

        if not checkpoint_file.exists():
            raise FileNotFoundError(checkpoint_file)
        if not encoder_dir.exists():
            raise FileNotFoundError(encoder_dir)
        if self.device.type == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA requested for pairwise state selector but CUDA is unavailable.")

        checkpoint = torch.load(
            checkpoint_file,
            map_location="cpu",
            weights_only=False,
        )

        if "model_config" not in checkpoint or "model_state_dict" not in checkpoint:
            raise RuntimeError(
                "Pairwise scorer checkpoint must contain model_config and model_state_dict."
            )

        self.model = PairwiseStateScorerV1(**checkpoint["model_config"])
        self.model.load_state_dict(checkpoint["model_state_dict"], strict=True)
        self.model.to(self.device)
        self.model.eval()

        self.encoder = SentenceTransformer(
            self.encoder_path,
            device=str(self.device),
        )
        self.encoder.max_seq_length = 512

        embedding_dim = int(self.encoder.get_sentence_embedding_dimension())
        if embedding_dim != 1024:
            raise RuntimeError(
                f"Expected BGE embedding dim 1024, got {embedding_dim}."
            )

        self.best_epoch = checkpoint.get("best_epoch")
        self.selection_metric_value = checkpoint.get("selection_metric_value")

    def _title(self, evidence) -> str:
        meta = getattr(evidence, "metadata", None) or {}
        return str(
            meta.get("title_clean")
            or meta.get("title")
            or meta.get("doc_title")
            or getattr(evidence, "source_doc_id", "")
            or getattr(evidence, "evidence_id", "")
            or ""
        ).strip()

    def _text(self, evidence) -> str:
        text = str(getattr(evidence, "text", "") or "")
        return text[: self.text_max_chars]

    def _document_input(self, evidence) -> str:
        return f"Title: {self._title(evidence)}\nEvidence: {self._text(evidence)}"

    def _canonical_state(self, state) -> tuple[str, ...]:
        docs = []
        for evidence in list(getattr(state, "selected", []) or []):
            title = _norm_title(self._title(evidence))
            if title:
                docs.append(title)
        return tuple(sorted(set(docs)))

    def _dedup_states(self, states: list) -> list:
        seen = set()
        out = []
        for state in states:
            key = self._canonical_state(state)
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(state)
        return out

    def _encode_fp16_roundtrip(self, texts: list[str]) -> np.ndarray:
        arr = self.encoder.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=False,
        )
        arr = np.asarray(arr, dtype=np.float32)
        # Training/listwise validation caches were stored as fp16 then read as fp32.
        return arr.astype(np.float16).astype(np.float32)

    @torch.no_grad()
    def select(self, ctx, states: list, current_state):
        pool = self._dedup_states(list(states or []))

        if not pool:
            return current_state, {
                "status": "no_pool",
                "pool_size": 0,
                "changed": False,
                "current_score": None,
                "selected_score": None,
            }

        question = str(getattr(ctx, "question", "") or "")
        if not question:
            raise RuntimeError("Pairwise state selector received an empty question.")

        q_emb = self._encode_fp16_roundtrip([question])[0]

        doc_input_to_index: dict[str, int] = {}
        unique_doc_inputs: list[str] = []
        state_doc_indices: list[list[int]] = []

        for state in pool:
            indices = []
            for evidence in list(getattr(state, "selected", []) or []):
                doc_input = self._document_input(evidence)
                if doc_input not in doc_input_to_index:
                    doc_input_to_index[doc_input] = len(unique_doc_inputs)
                    unique_doc_inputs.append(doc_input)
                indices.append(doc_input_to_index[doc_input])

            if not indices:
                raise RuntimeError("Reachable final state has no selected evidence.")

            state_doc_indices.append(indices)

        doc_embeddings = self._encode_fp16_roundtrip(unique_doc_inputs)

        scores: list[float] = []
        for start in range(0, len(pool), self.batch_size):
            end = min(start + self.batch_size, len(pool))
            batch_indices = state_doc_indices[start:end]
            batch_n = len(batch_indices)
            max_docs = max(len(x) for x in batch_indices)

            q_values = np.repeat(q_emb[None, :], batch_n, axis=0).astype(np.float32)
            doc_values = np.zeros((batch_n, max_docs, q_emb.shape[0]), dtype=np.float32)
            mask_values = np.zeros((batch_n, max_docs), dtype=np.bool_)

            for row_i, indices in enumerate(batch_indices):
                n_docs = len(indices)
                doc_values[row_i, :n_docs] = doc_embeddings[indices]
                mask_values[row_i, :n_docs] = True

            q_tensor = torch.from_numpy(q_values).to(self.device, non_blocking=True)
            doc_tensor = torch.from_numpy(doc_values).to(self.device, non_blocking=True)
            mask_tensor = torch.from_numpy(mask_values).to(self.device, non_blocking=True)

            batch_scores = self.model(q_tensor, doc_tensor, mask_tensor)
            batch_scores = batch_scores.detach().float().cpu().numpy().reshape(-1)

            if not np.isfinite(batch_scores).all():
                raise RuntimeError("Non-finite pairwise state score detected.")

            scores.extend(float(x) for x in batch_scores)

        if len(scores) != len(pool):
            raise RuntimeError(
                f"State score count mismatch: {len(scores)} != {len(pool)}"
            )

        current_key = self._canonical_state(current_state)
        current_score = None
        for state, score in zip(pool, scores):
            if self._canonical_state(state) == current_key:
                current_score = float(score)
                break

        ranked = list(zip(pool, scores))
        ranked.sort(
            key=lambda pair: (
                float(pair[1]),
                -len(self._canonical_state(pair[0])),
                self._canonical_state(pair[0]),
            ),
            reverse=True,
        )

        selected_state, selected_score = ranked[0]
        selected_key = self._canonical_state(selected_state)
        changed = selected_key != current_key

        audit = {
            "status": "selected",
            "pool_size": len(pool),
            "changed": bool(changed),
            "current_score": current_score,
            "selected_score": float(selected_score),
            "score_margin_vs_current": (
                float(selected_score) - float(current_score)
                if current_score is not None
                else None
            ),
            "current_doc_ids": list(current_key),
            "selected_doc_ids": list(selected_key),
            "best_epoch": self.best_epoch,
            "selection_metric_value": self.selection_metric_value,
        }

        # OFFICIAL_SELECTOR_HARM_GATE_DUAL_BRANCH_V2_RUNTIME
        # The raw neural scorer still proposes the top state.  When the
        # official gate is enabled, the frozen answer-harm model decides
        # whether that proposal may replace the current RECOVER state.
        if _env_on("RECOVER_OFFICIAL_SELECTOR_HARM_GATE", "0"):
            from .selector_harm_gate_official_dual_branch_v2 import (
                apply_official_harm_gate,
            )

            return apply_official_harm_gate(
                current_state=current_state,
                neural_state=selected_state,
                audit=audit,
            )

        return selected_state, audit

    def append_audit(self, *, question: str, audit: dict[str, Any]) -> None:
        path = os.environ.get("RECOVER_PAIRWISE_STATE_SELECTOR_AUDIT_PATH", "").strip()
        if not path:
            return

        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "question": question,
            **audit,
        }
        with output.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def get_pairwise_state_selector_runtime_v1() -> PairwiseStateSelectorRuntimeV1:
    checkpoint_path = os.environ.get(
        "RECOVER_PAIRWISE_STATE_SCORER_CHECKPOINT",
        "reports/pairwise_state_scorer_v1/full_training_seed13/best_checkpoint.pt",
    )
    encoder_path = os.environ.get(
        "RECOVER_PAIRWISE_STATE_ENCODER",
        "models/bge-large-en-v1.5",
    )
    device = os.environ.get("RECOVER_PAIRWISE_STATE_DEVICE", "cuda")
    batch_size = int(os.environ.get("RECOVER_PAIRWISE_STATE_BATCH_SIZE", "256"))
    text_max_chars = int(
        os.environ.get("RECOVER_PAIRWISE_STATE_TEXT_MAX_CHARS", "700")
    )

    key = (
        str(Path(checkpoint_path).resolve()),
        str(Path(encoder_path).resolve()),
        device,
        batch_size,
        text_max_chars,
    )

    if key not in _RUNTIME_CACHE:
        _RUNTIME_CACHE[key] = PairwiseStateSelectorRuntimeV1(
            checkpoint_path=checkpoint_path,
            encoder_path=encoder_path,
            device=device,
            batch_size=batch_size,
            text_max_chars=text_max_chars,
        )

    return _RUNTIME_CACHE[key]


def pairwise_state_selector_enabled() -> bool:
    return _env_on("RECOVER_PAIRWISE_STATE_SELECTOR", "0")
