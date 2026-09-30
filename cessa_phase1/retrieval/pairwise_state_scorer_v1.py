from __future__ import annotations

import hashlib
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F


ARTIFACT_TYPE = "RECOVER_PairwiseStateScorer_v1"


def clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def sha256_text(text: str) -> str:
    return hashlib.sha256(
        text.encode("utf-8", errors="ignore")
    ).hexdigest()


def question_key(question: str) -> str:
    return sha256_text(
        "QUESTION\n" + clean(question)
    )


def make_document_text(
    title: str,
    text: str,
) -> str:
    return (
        f"Title: {clean(title)}\n"
        f"Evidence: {clean(text)}"
    )


def document_key(
    title: str,
    text: str,
) -> str:
    return sha256_text(
        "DOCUMENT\n"
        + make_document_text(title, text)
    )


class PairwiseStateScorerV1(nn.Module):
    """
    Question-conditioned evidence-state scalar scorer.

    Inputs
    ------
    question_embeddings:
        [B, D]

    document_embeddings:
        [B, K, D]

    document_mask:
        [B, K], True for actual documents

    Returns
    -------
    scalar state scores:
        [B]
    """

    def __init__(
        self,
        *,
        embedding_dim: int = 1024,
        interaction_hidden_dim: int = 512,
        state_dim: int = 256,
        num_heads: int = 8,
        num_set_layers: int = 2,
        ff_dim: int = 512,
        dropout: float = 0.1,
    ):
        super().__init__()

        self.embedding_dim = int(embedding_dim)
        self.state_dim = int(state_dim)

        interaction_input_dim = (
            embedding_dim * 4 + 1
        )

        self.interaction_mlp = nn.Sequential(
            nn.Linear(
                interaction_input_dim,
                interaction_hidden_dim,
            ),
            nn.LayerNorm(
                interaction_hidden_dim
            ),
            nn.GELU(),
            *(
                [nn.Dropout(dropout)]
                if dropout > 0.0
                else []
            ),
            nn.Linear(
                interaction_hidden_dim,
                state_dim,
            ),
            nn.LayerNorm(state_dim),
            nn.GELU(),
        )

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=state_dim,
            nhead=num_heads,
            dim_feedforward=ff_dim,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )

        self.set_encoder = nn.TransformerEncoder(
            encoder_layer,
            num_layers=num_set_layers,
            enable_nested_tensor=False,
        )

        self.attention_pool = nn.Sequential(
            nn.Linear(state_dim, 128),
            nn.Tanh(),
            *(
                [nn.Dropout(dropout)]
                if dropout > 0.0
                else []
            ),
            nn.Linear(128, 1),
        )

        # Structural features:
        #
        # 1. normalized evidence size
        # 2. mean question-document cosine
        # 3. max question-document cosine
        # 4. min question-document cosine
        # 5. mean pairwise document cosine
        # 6. max pairwise document cosine
        structural_dim = 6

        self.score_head = nn.Sequential(
            nn.Linear(
                state_dim + structural_dim,
                128,
            ),
            nn.GELU(),
            *(
                [nn.Dropout(dropout)]
                if dropout > 0.0
                else []
            ),
            nn.Linear(128, 1),
        )

    def _structural_features(
        self,
        question_embeddings: torch.Tensor,
        document_embeddings: torch.Tensor,
        document_mask: torch.Tensor,
    ) -> torch.Tensor:

        q = question_embeddings
        docs = document_embeddings
        mask = document_mask

        mask_f = mask.float()

        n_docs = (
            mask_f
            .sum(dim=1)
            .clamp_min(1.0)
        )

        q_doc_sim = torch.einsum(
            "bd,bkd->bk",
            q,
            docs,
        )

        mean_qdoc = (
            (q_doc_sim * mask_f)
            .sum(dim=1)
            / n_docs
        )

        max_qdoc = (
            q_doc_sim
            .masked_fill(
                ~mask,
                float("-inf"),
            )
            .max(dim=1)
            .values
        )

        min_qdoc = (
            q_doc_sim
            .masked_fill(
                ~mask,
                float("inf"),
            )
            .min(dim=1)
            .values
        )

        pair_sim = torch.matmul(
            docs,
            docs.transpose(1, 2),
        )

        _, max_docs, _ = pair_sim.shape

        valid_pair = (
            mask.unsqueeze(2)
            & mask.unsqueeze(1)
        )

        upper_triangle = torch.triu(
            torch.ones(
                max_docs,
                max_docs,
                dtype=torch.bool,
                device=docs.device,
            ),
            diagonal=1,
        )

        valid_pair = (
            valid_pair
            & upper_triangle.unsqueeze(0)
        )

        pair_count = (
            valid_pair
            .float()
            .sum(dim=(1, 2))
        )

        pair_sum = (
            pair_sim
            .masked_fill(
                ~valid_pair,
                0.0,
            )
            .sum(dim=(1, 2))
        )

        mean_pair = torch.where(
            pair_count > 0,
            pair_sum
            / pair_count.clamp_min(1.0),
            torch.zeros_like(pair_sum),
        )

        max_pair_raw = (
            pair_sim
            .masked_fill(
                ~valid_pair,
                float("-inf"),
            )
            .flatten(1)
            .max(dim=1)
            .values
        )

        max_pair = torch.where(
            pair_count > 0,
            max_pair_raw,
            torch.zeros_like(
                max_pair_raw
            ),
        )

        normalized_size = n_docs / 8.0

        return torch.stack(
            [
                normalized_size,
                mean_qdoc,
                max_qdoc,
                min_qdoc,
                mean_pair,
                max_pair,
            ],
            dim=1,
        )

    def forward(
        self,
        question_embeddings: torch.Tensor,
        document_embeddings: torch.Tensor,
        document_mask: torch.Tensor,
    ) -> torch.Tensor:

        q = F.normalize(
            question_embeddings.float(),
            dim=-1,
        )

        docs = F.normalize(
            document_embeddings.float(),
            dim=-1,
        )

        _, max_docs, _ = docs.shape

        q_expanded = (
            q.unsqueeze(1)
            .expand(
                -1,
                max_docs,
                -1,
            )
        )

        cosine = (
            q_expanded
            * docs
        ).sum(
            dim=-1,
            keepdim=True,
        )

        interaction = torch.cat(
            [
                q_expanded,
                docs,
                q_expanded * docs,
                torch.abs(
                    q_expanded - docs
                ),
                cosine,
            ],
            dim=-1,
        )

        tokens = self.interaction_mlp(
            interaction
        )

        encoded = self.set_encoder(
            tokens,
            src_key_padding_mask=(
                ~document_mask
            ),
        )

        attention_logits = (
            self.attention_pool(encoded)
            .squeeze(-1)
        )

        attention_logits = (
            attention_logits.masked_fill(
                ~document_mask,
                float("-inf"),
            )
        )

        attention_weights = torch.softmax(
            attention_logits,
            dim=1,
        )

        state_vector = torch.sum(
            encoded
            * attention_weights.unsqueeze(-1),
            dim=1,
        )

        structural = (
            self._structural_features(
                q,
                docs,
                document_mask,
            )
        )

        combined = torch.cat(
            [
                state_vector,
                structural,
            ],
            dim=1,
        )

        return (
            self.score_head(combined)
            .squeeze(-1)
        )


def pairwise_ranknet_loss(
    better_scores: torch.Tensor,
    worse_scores: torch.Tensor,
) -> torch.Tensor:

    margin = (
        better_scores
        - worse_scores
    )

    return F.softplus(
        -margin
    ).mean()
