from __future__ import annotations

import re
from collections import Counter

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "in", "on", "at", "to", "for", "by", "with", "from", "that",
    "this", "these", "those", "what", "which", "who", "when", "where", "why",
    "how", "does", "do", "did", "and", "or", "but", "if", "then", "than",
    "into", "during", "while", "under", "over", "between", "through", "about"
}


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in STOPWORDS]


def jaccard(a: str, b: str) -> float:
    sa, sb = set(content_tokens(a)), set(content_tokens(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def overlap_ratio(a: str, b: str) -> float:
    sa, sb = set(content_tokens(a)), set(content_tokens(b))
    if not sa:
        return 0.0
    return len(sa & sb) / len(sa)


def gist_from_question(question: str, top_k: int = 8) -> str:
    toks = content_tokens(question)
    counts = Counter(toks)
    top = [w for w, _ in counts.most_common(top_k)]
    return " ".join(top)


def print_block(title: str, lines: list[str]) -> None:
    print(f"[{title}]")
    for line in lines:
        print(f"  {line}")
