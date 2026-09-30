from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from cessa_phase1.schemas import BenchmarkExample, EvidenceItem


def _clean_title(x: str) -> str:
    s = str(x).strip().replace("_", " ")
    s = re.sub(r"\s+", " ", s)
    return s


def _ensure_list_of_sentences(x: Any) -> list[str]:
    if x is None:
        return []
    if isinstance(x, list):
        out = []
        for v in x:
            if v is None:
                continue
            out.append(str(v))
        return out
    if isinstance(x, str):
        return [x]
    return [str(x)]


def _join_sentences(x: Any) -> str:
    return " ".join(_ensure_list_of_sentences(x)).strip()


def _context_to_docs(context: Any) -> list[EvidenceItem]:
    docs: list[EvidenceItem] = []

    if context is None:
        return docs

    if isinstance(context, str):
        try:
            parsed = json.loads(context)
            return _context_to_docs(parsed)
        except Exception:
            return [
                EvidenceItem(
                    evidence_id="context_0",
                    source_doc_id="context",
                    text=context,
                    retriever_source="benchmark_context",
                    metadata={"title": "context"},
                )
            ]

    if isinstance(context, dict):
        if "context" in context:
            return _context_to_docs(context["context"])

        titles = context.get("title", context.get("titles", None))
        sentences = context.get("sentences", context.get("text", context.get("paragraphs", None)))

        if isinstance(titles, list) and isinstance(sentences, list):
            n = min(len(titles), len(sentences))
            for i in range(n):
                title_clean = _clean_title(titles[i])
                docs.append(
                    EvidenceItem(
                        evidence_id=f"{title_clean}__{i}",
                        source_doc_id=title_clean,
                        text=_join_sentences(sentences[i]),
                        retriever_source="benchmark_context",
                        metadata={"title": titles[i], "title_clean": title_clean},
                    )
                )
            return docs

        title = context.get("title", context.get("name", "context"))
        title_clean = _clean_title(title)
        sents = context.get("sentences", context.get("text", context.get("paragraphs", [])))
        return [
            EvidenceItem(
                evidence_id=f"{title_clean}__0",
                source_doc_id=title_clean,
                text=_join_sentences(sents),
                retriever_source="benchmark_context",
                metadata={"title": title, "title_clean": title_clean},
            )
        ]

    if isinstance(context, list):
        for i, item in enumerate(context):
            if isinstance(item, (list, tuple)):
                if len(item) >= 2:
                    title = item[0]
                    title_clean = _clean_title(title)
                    docs.append(
                        EvidenceItem(
                            evidence_id=f"{title_clean}__{i}",
                            source_doc_id=title_clean,
                            text=_join_sentences(item[1]),
                            retriever_source="benchmark_context",
                            metadata={"title": title, "title_clean": title_clean},
                        )
                    )
                elif len(item) == 1:
                    docs.append(
                        EvidenceItem(
                            evidence_id=f"context__{i}",
                            source_doc_id="context",
                            text=_join_sentences(item[0]),
                            retriever_source="benchmark_context",
                            metadata={"title": "context"},
                        )
                    )
                continue

            if isinstance(item, dict):
                title = item.get("title", item.get("name", f"context_{i}"))
                title_clean = _clean_title(title)
                sents = item.get("sentences", item.get("text", item.get("paragraphs", [])))
                docs.append(
                    EvidenceItem(
                        evidence_id=f"{title_clean}__{i}",
                        source_doc_id=title_clean,
                        text=_join_sentences(sents),
                        retriever_source="benchmark_context",
                        metadata={"title": title, "title_clean": title_clean},
                    )
                )
                continue

            docs.append(
                EvidenceItem(
                    evidence_id=f"context__{i}",
                    source_doc_id="context",
                    text=str(item),
                    retriever_source="benchmark_context",
                    metadata={"title": "context"},
                )
            )

        return docs

    return [
        EvidenceItem(
            evidence_id="context_0",
            source_doc_id="context",
            text=str(context),
            retriever_source="benchmark_context",
            metadata={"title": "context"},
        )
    ]


def _supporting_facts_to_titles(supporting_facts: Any) -> list[str]:
    titles: list[str] = []

    if supporting_facts is None:
        return titles

    # NEW: parse JSON string support facts
    if isinstance(supporting_facts, str):
        try:
            parsed = json.loads(supporting_facts)
            return _supporting_facts_to_titles(parsed)
        except Exception:
            return titles

    # list form like:
    # [["Polish-Russian War (film)", 1], ["Xawery Żuławski", 2]]
    if isinstance(supporting_facts, list):
        for item in supporting_facts:
            if isinstance(item, (list, tuple)) and len(item) >= 1:
                title = _clean_title(item[0])
                if title not in titles:
                    titles.append(title)
            elif isinstance(item, dict) and "title" in item:
                title = _clean_title(item["title"])
                if title not in titles:
                    titles.append(title)

    # dict form like:
    # {"title": [...], ...}
    elif isinstance(supporting_facts, dict):
        if "title" in supporting_facts and isinstance(supporting_facts["title"], list):
            for x in supporting_facts["title"]:
                title = _clean_title(x)
                if title not in titles:
                    titles.append(title)

    return titles


def load_twowiki_examples(path: str | Path) -> list[BenchmarkExample]:
    path = Path(path)
    examples: list[BenchmarkExample] = []

    with path.open("r", encoding="utf-8") as f:
        for line_idx, line in enumerate(f):
            line = line.strip()
            if not line:
                continue

            row = json.loads(line)
            metadata = row.get("metadata", {})
            question = row.get("question", "")
            answer = row.get("answer", "")

            raw_context = row.get("context", metadata.get("context", []))
            docs = _context_to_docs(raw_context)

            raw_sf = row.get("supporting_facts", metadata.get("supporting_facts", []))
            support_titles = _supporting_facts_to_titles(raw_sf)

            example_id = (
                row.get("_id")
                or row.get("id")
                or metadata.get("_id")
                or f"twowiki_{line_idx}"
            )

            examples.append(
                BenchmarkExample(
                    example_id=str(example_id),
                    question=str(question),
                    answer=str(answer),
                    supporting_facts=support_titles,
                    context_docs=docs,
                    metadata=row,
                )
            )

    return examples