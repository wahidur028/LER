"""Iter-RetGen, closed-pool adaptation (Shao et al. 2023): prompt rendering, retrieval query and answer parsing.

Frozen resolutions (see PROTOCOL.md and SOURCE_AND_ADAPTATION_LEDGER.csv):
  * query: q at t = 1; y_{t-1} + " " + q afterwards (paper Eq. 1, "y_{t-1} || q"; separator unspecified);
  * evidence: the top-5 of the question's own pool under the shared cross-encoder, replaced (not accumulated) each
    iteration, rendered exactly as GroundedReader.format_evidence renders reader evidence;
  * prompt: the paper's 3-shot CoT demonstrations (Tables 12/16/20) with every {Knowledge} slot filled by the frozen
    top-5 of that demonstration's own source context, then the test block ending in "Let's think step by step.";
  * y_t: the response up to the end of its first "So the answer is" line (the rest is a continuation of the few-shot
    pattern, never the answer), or up to the first new "Question:" block when the marker is absent;
  * answer: the text after the marker; absent marker -> a direct answer only when y_t is one line of at most
    DIRECT_MAX_WORDS words, otherwise absent ('', scored 0) so reasoning text is never scored (declared, no gold);
  * chat adaptation: SYSTEM asks the chat model to keep the demonstrated format (added 2026-10-28 after the first
    development smoke run, where 77 of 108 responses had no marker; see SMOKE_REPORT.md).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
DEMO_FILE = CAMPAIGN / "PROMPTS" / "iterretgen" / "demo_knowledge.json"
TOP_K = 5
T_MAX = 3
MAX_CHARS_PER_DOC = 1800                          # GroundedReader default
DIRECT_MAX_WORDS = 10
SYSTEM = ("Answer the last question in the same format as the examples: think step by step, "
          "then end with \"So the answer is\" followed by the answer.")
MARKER = re.compile(r"so the answer is\s*:?\s*(.*)", re.IGNORECASE)
NEXT_Q = re.compile(r"\n\s*Question\s*:", re.IGNORECASE)


def format_evidence(docs: list) -> str:
    """Identical to GroundedReader.format_evidence (max_docs only bounds the list; TOP_K = 5 < 8)."""
    blocks = []
    for i, d in enumerate(docs, start=1):
        text = str(getattr(d, "text", "") or "")
        if len(text) > MAX_CHARS_PER_DOC:
            text = text[:MAX_CHARS_PER_DOC] + "..."
        blocks.append(f"[{i}] {d.source_doc_id}\n{text}")
    return "\n\n".join(blocks) if blocks else "No evidence."


def block(knowledge: str, question: str, rationale: str | None = None, answer: str | None = None) -> str:
    head = f"{knowledge}\nQuestion: {question}\nLet's think step by step.\n"
    return head if rationale is None else head + f"{rationale}\nSo the answer is {answer}"


def load_demos(path: Path = DEMO_FILE) -> dict:
    return json.loads(Path(path).read_text())


def demo_prefix(demos: dict, dataset: str) -> str:
    return "\n\n".join(block(d["knowledge"], d["question"], d["rationale"], d["answer"])
                       for d in demos["datasets"][dataset])


def render_prompt(demos: dict, dataset: str, question: str, docs: list) -> str:
    assert "{Knowledge}" not in demo_prefix(demos, dataset)
    return demo_prefix(demos, dataset) + "\n\n" + block(format_evidence(docs), question)


def query_for(question: str, prev_y: str | None) -> str:
    return question if prev_y is None else f"{prev_y} {question}"


def cut_generation(raw: str) -> tuple[str, str]:
    """(y_t, status). status: 'marker' | 'no_marker' | 'empty'."""
    text = str(raw or "").strip()
    if not text:
        return "", "empty"
    m = MARKER.search(text)
    if m:
        end = text.find("\n", m.start())
        return (text if end < 0 else text[:end]).strip(), "marker"
    n = NEXT_Q.search(text)
    return (text if n is None else text[:n.start()]).strip(), "no_marker"


def parse_answer(y: str, status: str) -> str:
    if status == "marker":
        ans = MARKER.findall(y)[-1]
    else:
        lines = [x for x in y.splitlines() if x.strip()]
        ans = lines[0] if len(lines) == 1 and len(lines[0].split()) <= DIRECT_MAX_WORDS else ""
    return re.sub(r"^[\s\"'“‘*]+|[\s\"'”’*.]+$", "", ans)       # surrounding quotes, emphasis, final period
