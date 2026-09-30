from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSeq2SeqLM, T5Tokenizer

_RECOVER_LEARNED_SU_MODEL_CACHE_V1 = {}

from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor


ROLES = {
    "anchor",
    "relation_step",
    "bridge_requirement",
    "comparison_target",
    "comparison_attribute",
    "constraint",
    "answer_type",
}

ROLE_LIST = (
    "anchor, relation_step, bridge_requirement, comparison_target, "
    "comparison_attribute, constraint, answer_type"
)


def make_input(question: str) -> str:
    return (
        "Task: Extract role-aware support units for multi-hop question answering.\n"
        "Output ONLY a valid JSON array. Do not answer the question.\n"
        "Each JSON object must contain exactly these keys: role, query, text.\n"
        f"Allowed roles: {ROLE_LIST}.\n"
        "Example output: "
        "[{\"role\":\"anchor\",\"query\":\"entity name\",\"text\":\"entity name\"},"
        "{\"role\":\"relation_step\",\"query\":\"relation to retrieve\",\"text\":\"relation to retrieve\"}]\n"
        f"Question: {question}\n"
        "JSON array:"
    )


def clean_json_text(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text, flags=re.I).strip()
    text = re.sub(r"```$", "", text).strip()
    m = re.search(r"\[.*\]", text, flags=re.S)
    return m.group(0).strip() if m else text


def normalize_units(raw: Any) -> list[dict[str, str]]:
    if isinstance(raw, dict):
        raw = raw.get("support_units", raw.get("units", []))

    if not isinstance(raw, list):
        return []

    out = []
    for u in raw:
        if not isinstance(u, dict):
            continue

        role = str(u.get("role") or u.get("unit_role") or "relation_step").strip()
        if role not in ROLES:
            role = "relation_step"

        query = str(u.get("query") or u.get("query_text") or u.get("text") or "").strip()
        text = str(u.get("text") or query).strip()

        if query or text:
            out.append({
                "role": role,
                "query": query or text,
                "text": text or query,
            })

    return out[:6]


def repair_flat_kv_output(text: str) -> list[dict[str, str]]:
    """
    Repairs model outputs like:
    ["role": "answer_type", "query": "fact", "text": "...", "role": "anchor", ...]
    """
    pairs = re.findall(
        r'"(role|unit_role|query|query_text|text)"\s*:\s*"((?:\\.|[^"\\])*)"',
        text,
    )

    if not pairs:
        return []

    units = []
    cur = {}

    for key, value in pairs:
        if key in {"role", "unit_role"}:
            if cur:
                units.append(cur)
            cur = {"role": value}
        elif key in {"query", "query_text"}:
            cur["query"] = value
        elif key == "text":
            cur["text"] = value

    if cur:
        units.append(cur)

    return normalize_units(units)


def parse_model_output(text: str) -> tuple[list[dict[str, str]], str]:
    try:
        parsed = json.loads(clean_json_text(text))
        units = normalize_units(parsed)
        if units:
            return units, "json"
    except Exception:
        pass

    repaired = repair_flat_kv_output(text)
    if repaired:
        return repaired, "flat_kv_repair"

    return [], "failed"


class LearnedSupportUnitExtractor:
    """
    RECOVER-compatible learned support-unit extractor.

    For debug pipeline creation:
    - uses fine-tuned FLAN-T5 output when parseable
    - falls back to HeuristicSupportUnitExtractor if parsing fails

    For final experiments:
    - train on official train data
    - report parse/fallback rate
    - optionally set fallback_to_heuristic=False for a strict learned-only ablation
    """

    def __init__(
        self,
        model_dir: str | Path,
        device: str | None = None,
        max_input_length: int = 512,
        max_new_tokens: int = 384,
        num_beams: int = 4,
        fallback_to_heuristic: bool = True,
        verbose: bool = False,
    ):
        self.model_dir = str(model_dir)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.max_input_length = max_input_length
        self.max_new_tokens = max_new_tokens
        self.num_beams = num_beams
        self.fallback_to_heuristic = fallback_to_heuristic
        self.verbose = verbose

        # Reuse the heavy T5 support-unit extractor across instances.
        # The evaluation loop can instantiate the extractor repeatedly, so without
        # this cache the same weights are loaded many times.
        cache_key = (str(self.model_dir), str(self.device))

        if cache_key not in _RECOVER_LEARNED_SU_MODEL_CACHE_V1:
            tokenizer = T5Tokenizer.from_pretrained(self.model_dir)
            model = AutoModelForSeq2SeqLM.from_pretrained(self.model_dir).to(self.device)
            model.eval()
            _RECOVER_LEARNED_SU_MODEL_CACHE_V1[cache_key] = (tokenizer, model)

        self.tokenizer, self.model = _RECOVER_LEARNED_SU_MODEL_CACHE_V1[cache_key]

        self.heuristic = HeuristicSupportUnitExtractor(verbose=verbose)

        # Infer the project's actual SupportUnit class from the existing heuristic extractor.
        # This avoids hard-coding a schema import path that may differ across RECOVER versions.
        probe_units, _, _ = self.heuristic.extract("What is the capital of France?")
        if not probe_units:
            raise RuntimeError("Could not infer SupportUnit class from HeuristicSupportUnitExtractor.")
        self.SupportUnitClass = type(probe_units[0])

        self.last_raw_output = ""
        self.last_parse_mode = "none"
        self.last_used_fallback = False

    def _make_support_unit(self, idx: int, unit: dict[str, str]):
        role = unit["role"]
        query = unit["query"]
        text = unit["text"]

        must_cover = role != "answer_type"
        weight = 0.3 if role == "answer_type" else (0.9 if role == "anchor" else 1.0)

        return self.SupportUnitClass(
            unit_id=f"lu{idx}",
            text=text,
            query_text=query,
            unit_type=role,
            unit_role=role,
            hop_index=max(0, idx - 1),
            must_cover=must_cover,
            weight=weight,
        )

    def extract(self, question: str):
        self.last_used_fallback = False

        input_text = make_input(question)
        enc = self.tokenizer(
            input_text,
            return_tensors="pt",
            truncation=True,
            max_length=self.max_input_length,
        ).to(self.device)

        with torch.no_grad():
            gen = self.model.generate(
                **enc,
                max_new_tokens=self.max_new_tokens,
                num_beams=self.num_beams,
            )

        raw = self.tokenizer.decode(gen[0], skip_special_tokens=True)
        self.last_raw_output = raw

        parsed, parse_mode = parse_model_output(raw)
        self.last_parse_mode = parse_mode

        if parsed:
            units = [self._make_support_unit(i, u) for i, u in enumerate(parsed, start=1)]
            signature = {
                "source": "learned_su",
                "num_units": len(units),
                "parse_mode": parse_mode,
                "raw_output": raw,
                "used_fallback": False,
            }
            return units, question, signature

        if self.fallback_to_heuristic:
            self.last_used_fallback = True
            units, gist, signature = self.heuristic.extract(question)
            signature = dict(signature or {})
            signature.update({
                "source": "learned_su_with_heuristic_fallback",
                "parse_mode": parse_mode,
                "raw_output": raw,
                "used_fallback": True,
            })
            return units, gist, signature

        return [], question, {
            "source": "learned_su_failed",
            "parse_mode": parse_mode,
            "raw_output": raw,
            "used_fallback": False,
        }
