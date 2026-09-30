"""Grounded reader for the recovery branch.

Differences from the archived AnswerAgent (which is left untouched and is still used for the
backbone and for the `legacy` ablation arm):
  * full paragraphs are shown (no keyword sentence filter);
  * the answer type and question family from the heuristic extractor are always supplied;
  * for questions that name their options (comparison questions), the options are listed as
    admissible answers;
  * the model must quote the supporting sentence(s) verbatim; the answer is admitted only if
    the quote is found in the evidence AND the answer is grounded in the evidence or in the
    named options (cheap string-level grounding check, no extra LLM call);
  * optional second-pass verification call (yes/no) can be enabled.
Post-processing (cleaning + EM canonicalization) reuses the archived AnswerAgent helpers so
that answer formatting parity with the backbone is preserved.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any


def _norm(t: Any) -> str:
    t = str(t or "").lower().strip()
    t = re.sub(r"\b(a|an|the)\b", " ", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def is_not_found(v: Any) -> bool:
    return str(v or "").strip().upper() == "NOT_FOUND"


@dataclass
class ReadResult:
    answer: str = "NOT_FOUND"
    raw: str = ""
    quote: str = ""
    grounded: bool = False
    quote_found: bool = False
    verify_pass: bool | None = None
    generation_calls: int = 0
    latency_ms: float = 0.0
    reason: str = ""
    prompt_chars: int = 0
    notes: dict = field(default_factory=dict)


def question_options(question: str) -> list[str]:
    """Options named in the question, e.g. 'X or Y' in comparison questions."""
    q = str(question).strip().rstrip("?")
    m = re.search(r",\s*(.+?)\s+or\s+(.+)$", q)
    if not m:
        m = re.search(r"\b(?:between|either)\s+(.+?)\s+(?:and|or)\s+(.+)$", q)
    if not m:
        return []
    a, b = m.group(1).strip(" \"'"), m.group(2).strip(" \"'")
    if 1 <= len(a.split()) <= 12 and 1 <= len(b.split()) <= 12:
        return [a, b]
    return []


class GroundedReader:
    def __init__(self, client: Any, legacy_agent: Any, max_chars_per_doc: int = 1800,
                 max_docs: int = 8, verify: bool = False, allow_retry: bool = True):
        self.client = client                 # OllamaClient-compatible: .generate(prompt) -> str
        self.legacy = legacy_agent           # archived AnswerAgent instance (for post-processing parity)
        self.max_chars_per_doc = int(max_chars_per_doc)
        self.max_docs = int(max_docs)
        self.verify = bool(verify)
        self.allow_retry = bool(allow_retry)

    # ------------------------------------------------------------------
    def format_evidence(self, docs: list) -> str:
        blocks = []
        for i, d in enumerate(docs[: self.max_docs], start=1):
            text = str(getattr(d, "text", "") or "")
            if len(text) > self.max_chars_per_doc:
                text = text[: self.max_chars_per_doc] + "..."
            blocks.append(f"[{i}] {d.source_doc_id}\n{text}")
        return "\n\n".join(blocks) if blocks else "No evidence."

    def build_prompt(self, question: str, evidence: str, answer_type: str, family: str, options: list[str],
                     retry: bool = False) -> str:
        opt = ""
        if options:
            opt = ("This question asks you to choose between named options. The answer must be exactly one of: "
                   + " | ".join(options) + "\n")
        retry_line = ("A previous attempt answered NOT_FOUND. Re-read every document, combine facts across documents "
                      "(for example: find the person in one document, then find the fact about that person in another), "
                      "and answer if the evidence supports it.\n") if retry else ""
        return (
            "You are a careful multi-hop question answering system.\n"
            "Use ONLY the evidence documents below. Do not use outside knowledge.\n"
            "Most questions need facts from two or more documents combined.\n"
            f"{opt}{retry_line}"
            "First copy the sentence(s) from the evidence that support the answer, verbatim.\n"
            "Then give the shortest exact answer: a name, title, date, number, place, or yes/no.\n"
            "If the evidence really does not contain the answer, write NOT_FOUND as the answer.\n\n"
            "Output format (two lines, nothing else):\n"
            "Support: <verbatim sentence(s) from the evidence>\n"
            "Answer: <short answer or NOT_FOUND>\n\n"
            f"Expected answer type: {answer_type} ({family})\n\n"
            f"Question: {question}\n\n"
            f"Evidence:\n{evidence}\n\n"
            "Support:"
        )

    @staticmethod
    def parse(raw: str) -> tuple[str, str]:
        text = str(raw or "").strip()
        quote, answer = "", ""
        m = re.search(r"Answer\s*:\s*(.+)", text, flags=re.I | re.S)
        if m:
            answer = m.group(1).strip().splitlines()[0].strip()
            quote = text[: m.start()].strip()
        else:
            lines = [l for l in text.splitlines() if l.strip()]
            answer = lines[-1].strip() if lines else ""
            quote = "\n".join(lines[:-1])
        quote = re.sub(r"^\s*Support\s*:\s*", "", quote, flags=re.I).strip().strip('"')
        return quote, answer

    def grounding(self, answer: str, quote: str, evidence_text: str, options: list[str]) -> tuple[bool, bool]:
        ev = _norm(evidence_text)
        q = _norm(quote)
        quote_found = bool(q) and (q in ev or (len(q) > 60 and q[:60] in ev))
        a = _norm(answer)
        if a in {"yes", "no"}:
            return quote_found, True
        grounded = bool(a) and (a in ev or any(a == _norm(o) for o in options))
        return quote_found, grounded

    def verify_prompt(self, question: str, answer: str, quote: str) -> str:
        return (
            "You are a strict fact checker. Given a question, a proposed answer, and supporting sentences, "
            "answer yes only if the supporting sentences fully justify the proposed answer to the question. "
            "Otherwise answer no. Reply with exactly yes or no.\n\n"
            f"Question: {question}\nProposed answer: {answer}\nSupporting sentences: {quote}\nReply:"
        )

    # ------------------------------------------------------------------
    def read(self, question: str, docs: list, answer_type: str = "fact", family: str = "unknown") -> ReadResult:
        t0 = time.perf_counter()
        res = ReadResult()
        options = question_options(question)
        evidence = self.format_evidence(docs)
        ev_text = " ".join(f"{d.source_doc_id} {d.text}" for d in docs[: self.max_docs])
        prompt = self.build_prompt(question, evidence, answer_type, family, options)
        res.prompt_chars = len(prompt)
        raw = self.client.generate(prompt)
        res.generation_calls += 1
        quote, ans = self.parse(raw)
        ans = self.legacy._clean_answer(ans)
        ans = self.legacy._canonicalize_answer_for_em(ans, question, answer_type)
        if is_not_found(ans) and self.allow_retry:
            raw2 = self.client.generate(self.build_prompt(question, evidence, answer_type, family, options, retry=True))
            res.generation_calls += 1
            q2, a2 = self.parse(raw2)
            a2 = self.legacy._canonicalize_answer_for_em(self.legacy._clean_answer(a2), question, answer_type)
            if not is_not_found(a2):
                raw, quote, ans = raw2, q2, a2
                res.notes["recovered_by_retry"] = True
        res.raw, res.quote = raw, quote
        if is_not_found(ans):
            res.answer = "NOT_FOUND"; res.reason = "model_abstained"
        else:
            # snap to a named option when the model paraphrases one
            if options:
                for o in options:
                    if _norm(o) and (_norm(o) in _norm(ans) or _norm(ans) in _norm(o)):
                        ans = o; break
            qf, gr = self.grounding(ans, quote, ev_text, options)
            res.quote_found, res.grounded = qf, gr
            if not gr:
                res.answer = "NOT_FOUND"; res.reason = "rejected_ungrounded"; res.notes["rejected_answer"] = ans
            else:
                if self.verify:
                    v = self.client.generate(self.verify_prompt(question, ans, quote or evidence[:1500]))
                    res.generation_calls += 1
                    res.verify_pass = str(v).strip().lower().startswith("yes")
                    if not res.verify_pass:
                        res.answer = "NOT_FOUND"; res.reason = "rejected_by_verifier"; res.notes["rejected_answer"] = ans
                    else:
                        res.answer = ans; res.reason = "answered_verified"
                else:
                    res.answer = ans; res.reason = "answered_grounded"
        res.latency_ms = (time.perf_counter() - t0) * 1000.0
        return res
