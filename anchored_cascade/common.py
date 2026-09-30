"""Small dependency-free utilities used by the RECOVER final handoff."""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable


EXPECTED_CONTROLS = {
    "same_evidence_retry",
    "bge_evidence_learned_context",
    "larger_bge_pool",
    "query_rewrite_bge",
    "current_recover",
}

REQUIRED_CONTROL_FIELDS = {
    "dataset",
    "example_id",
    "control",
    "answer",
    "evidence_source",
    "context_kind",
    "attempts",
    "retrieval_calls",
    "generation_calls",
}


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_number}: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"Expected JSON object at {path}:{line_number}")
            rows.append(value)
    return rows


def write_jsonl(path: str | Path, rows: Iterable[dict[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def canonical_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def question_hash(value: Any) -> str:
    return hashlib.sha256(canonical_text(value).encode("utf-8")).hexdigest()


def normalize_answer(value: Any) -> str:
    """SQuAD-style normalization used for the independent audit.

    The project-specific official scorer remains authoritative for official
    results. This implementation is intentionally simple and is used only for
    reproducible post-prediction diagnostics when the official scorer is not
    importable.
    """

    text = canonical_text(value)
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def is_not_found(value: Any) -> bool:
    return str(value or "").strip().upper() == "NOT_FOUND"


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value or "").strip().lower() in {"1", "true", "yes", "y", "on"}


def exact_match(prediction: Any, reference: Any) -> float:
    if is_not_found(prediction):
        return 0.0
    return float(normalize_answer(prediction) == normalize_answer(reference))


def token_f1(prediction: Any, reference: Any) -> float:
    if is_not_found(prediction):
        return 0.0
    pred_tokens = normalize_answer(prediction).split()
    ref_tokens = normalize_answer(reference).split()
    if not pred_tokens or not ref_tokens:
        return float(pred_tokens == ref_tokens)
    overlap: dict[str, int] = {}
    for token in pred_tokens:
        overlap[token] = overlap.get(token, 0) + 1
    common = 0
    remaining: dict[str, int] = {}
    for token in ref_tokens:
        remaining[token] = remaining.get(token, 0) + 1
    for token, count in overlap.items():
        common += min(count, remaining.get(token, 0))
    if common == 0:
        return 0.0
    precision = common / len(pred_tokens)
    recall = common / len(ref_tokens)
    return 2.0 * precision * recall / (precision + recall)


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * q
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def mean(values: Iterable[float]) -> float:
    vals = [float(v) for v in values]
    return sum(vals) / len(vals) if vals else 0.0


def stratified_bootstrap_delta(
    left: dict[tuple[str, str], float],
    right: dict[tuple[str, str], float],
    *,
    replicates: int = 20_000,
    seed: int = 20260910,
) -> dict[str, Any]:
    """Paired bootstrap for right-left, equally weighting datasets.

    Keys must identify the same question in both systems. Each dataset is
    resampled separately, then dataset means are averaged so a large dataset
    cannot dominate the macro result.
    """

    common = sorted(set(left) & set(right))
    by_dataset: dict[str, list[tuple[float, float]]] = {}
    for key in common:
        by_dataset.setdefault(key[0], []).append((float(left[key]), float(right[key])))
    if not by_dataset or any(not vals for vals in by_dataset.values()):
        return {"n": len(common), "replicates": 0, "ci95": [None, None], "delta": None}

    observed = mean(
        [mean(r - l for l, r in values) for values in by_dataset.values()]
    )
    rng = random.Random(seed)
    samples: list[float] = []
    for _ in range(int(replicates)):
        dataset_deltas = []
        for values in by_dataset.values():
            draw = [values[rng.randrange(len(values))] for _ in values]
            dataset_deltas.append(mean(r - l for l, r in draw))
        samples.append(mean(dataset_deltas))
    samples.sort()
    low_index = max(0, int(0.025 * (len(samples) - 1)))
    high_index = min(len(samples) - 1, int(0.975 * (len(samples) - 1)))
    return {
        "n": len(common),
        "datasets": {name: len(values) for name, values in by_dataset.items()},
        "replicates": int(replicates),
        "seed": int(seed),
        "delta_right_minus_left": observed,
        "ci95": [samples[low_index], samples[high_index]],
    }


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
