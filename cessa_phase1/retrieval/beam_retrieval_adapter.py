from __future__ import annotations

import ast
import csv
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..schemas import BenchmarkExample, EvidenceItem, QueryContext


def _norm(s: str) -> str:
    return " ".join(str(s).strip().lower().replace("_", " ").split())


def _try_list(value: Any) -> list[Any]:
    if value is None:
        return []

    if isinstance(value, list):
        return value

    if isinstance(value, tuple):
        return list(value)

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []

        # JSON / Python-style list string
        if (text.startswith("[") and text.endswith("]")) or (text.startswith("(") and text.endswith(")")):
            try:
                out = ast.literal_eval(text)
                if isinstance(out, (list, tuple)):
                    return list(out)
            except Exception:
                pass

        # delimiter fallbacks
        for sep in ["|||", "||", "\t", ";", ","]:
            if sep in text:
                return [x.strip() for x in text.split(sep) if x.strip()]

        return [text]

    return [value]


def _pick_first(row: dict[str, Any], keys: list[str]) -> Any:
    for k in keys:
        if k in row and row[k] not in (None, "", []):
            return row[k]
    return None


class BeamRetrievalAdapter:
    """
    Adapter for external Beam Retrieval outputs.

    It:
    1) loads precomputed ranked docs from an external file,
    2) aligns them to the current benchmark context docs,
    3) replays the selected docs through the existing scorer
       to produce comparable CARE-style diagnostics.
    """

    _CACHE: dict[str, dict[str, dict[str, Any]]] = {}

    def __init__(
        self,
        pipeline,
        result_path: str | Path,
        final_top_k: int | None = None,
        verbose: bool = False,
    ):
        self.pipeline = pipeline
        self.result_path = Path(result_path)
        self.final_top_k = final_top_k or int(self.pipeline.pipeline_settings.max_evidence)
        self.verbose = verbose

        cache_key = str(self.result_path.resolve())
        if cache_key not in self._CACHE:
            self._CACHE[cache_key] = self._load_records(self.result_path)
        self.records = self._CACHE[cache_key]

    def _read_rows(self, path: Path) -> list[dict[str, Any]]:
        suffix = path.suffix.lower()

        if suffix == ".jsonl":
            rows = []
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    rows.append(json.loads(line))
            return rows

        if suffix == ".json":
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [dict(x) for x in data]
            if isinstance(data, dict):
                # allow {"rows":[...]} or {"data":[...]}
                for key in ["rows", "data", "examples", "records"]:
                    if key in data and isinstance(data[key], list):
                        return [dict(x) for x in data[key]]
            raise ValueError(f"Unsupported JSON structure in {path}")

        if suffix == ".csv":
            with path.open("r", encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))

        raise ValueError(f"Unsupported Beam Retrieval file type: {path.suffix}")

    def _normalize_record(self, row: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        example_id = _pick_first(row, ["example_id", "query_id", "id", "qid"])
        if example_id is None:
            raise ValueError(f"Beam output row missing example identifier: {row}")

        doc_ids = _pick_first(
            row,
            [
                "ranked_doc_ids",
                "selected_doc_ids",
                "pred_doc_ids",
                "predicted_doc_ids",
                "doc_ids",
                "titles",
            ],
        )

        docs_field = row.get("docs")
        scores_field = _pick_first(row, ["scores", "ranked_scores", "doc_scores"])

        parsed_doc_ids: list[str] = []
        parsed_scores: list[float] = []

        if doc_ids is not None:
            parsed_doc_ids = [str(x) for x in _try_list(doc_ids)]

        elif docs_field is not None:
            docs_list = _try_list(docs_field)
            for item in docs_list:
                if isinstance(item, dict):
                    did = _pick_first(item, ["doc_id", "title", "source_doc_id", "id"])
                    if did is not None:
                        parsed_doc_ids.append(str(did))
                    sc = _pick_first(item, ["score", "rank_score", "retrieval_score"])
                    if sc is not None:
                        try:
                            parsed_scores.append(float(sc))
                        except Exception:
                            pass
                else:
                    parsed_doc_ids.append(str(item))

        if not parsed_scores and scores_field is not None:
            for x in _try_list(scores_field):
                try:
                    parsed_scores.append(float(x))
                except Exception:
                    pass

        return str(example_id), {
            "doc_ids": parsed_doc_ids,
            "scores": parsed_scores,
            "raw": row,
        }

    def _load_records(self, path: Path) -> dict[str, dict[str, Any]]:
        if not path.exists():
            raise FileNotFoundError(f"Beam Retrieval results file not found: {path}")

        out: dict[str, dict[str, Any]] = {}
        for row in self._read_rows(path):
            example_id, record = self._normalize_record(row)
            out[example_id] = record
            out[_norm(example_id)] = record
        return out

    def _build_context(self, question: str) -> QueryContext:
        if hasattr(self.pipeline, "build_context"):
            return self.pipeline.build_context(question)

        units, gist, signature = self.pipeline.support_extractor.extract(question)
        return QueryContext(
            query_id=f"q_{abs(hash(question)) % 10**8}",
            question=question,
            support_units=units,
            query_gist=gist,
            query_signature=signature,
        )

    def _corpus_index(self) -> tuple[dict[str, EvidenceItem], dict[str, EvidenceItem]]:
        raw_index: dict[str, EvidenceItem] = {}
        norm_index: dict[str, EvidenceItem] = {}

        for ev in self.pipeline.corpus:
            key = str(ev.source_doc_id)
            raw_index[key] = ev
            norm_index[_norm(key)] = ev

            meta = ev.metadata or {}
            title = str(meta.get("title", "")).strip()
            if title:
                raw_index.setdefault(title, ev)
                norm_index.setdefault(_norm(title), ev)

        return raw_index, norm_index

    def retrieve(self, example: BenchmarkExample):
        key = str(example.example_id)
        record = self.records.get(key) or self.records.get(_norm(key))
        if record is None:
            raise KeyError(
                f"Beam Retrieval output missing example_id={example.example_id} in {self.result_path}"
            )

        ctx = self._build_context(example.question)
        raw_index, norm_index = self._corpus_index()

        selected: list[EvidenceItem] = []
        missing: list[str] = []
        doc_ids = list(record.get("doc_ids", []))
        scores = list(record.get("scores", []))

        for rank, doc_id in enumerate(doc_ids[: self.final_top_k]):
            ev = raw_index.get(str(doc_id)) or norm_index.get(_norm(str(doc_id)))
            if ev is None:
                missing.append(str(doc_id))
                continue

            cand = replace(ev)
            cand.metadata = dict(cand.metadata or {})
            cand.metadata["external_source"] = "Beam_Retrieval"
            cand.metadata["external_rank"] = rank + 1

            if rank < len(scores):
                try:
                    cand.score_semantic = max(float(cand.score_semantic), float(scores[rank]))
                except Exception:
                    cand.score_semantic = max(float(cand.score_semantic), 1.0 / (rank + 1))
            else:
                cand.score_semantic = max(float(cand.score_semantic), 1.0 / (rank + 1))

            selected.append(cand)

        state = self.pipeline.beam_search._empty_state(ctx)
        for ev in selected:
            state = self.pipeline.scorer.expand_state(ev, ctx, state)

        state.feasible = self.pipeline.scorer.check_feasible(ctx, state, final=True)

        notes = dict(state.notes or {})
        notes["external_baseline"] = "Beam_Retrieval"
        if missing:
            notes["missing_external_doc_ids"] = missing
        state.notes = notes

        return ctx, state