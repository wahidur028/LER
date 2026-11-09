"""Synthetic unit tests (CPU, no model, no evaluation data): Iter-RetGen cut/parse/query/prompt rules and the
title-free selector view. Writes work/unit_tests.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (str(HERE), str(ROOT / "RECOVER_ANCHORED_CASCADE_V1"), str(ROOT)):
    sys.path.insert(0, p)
import iterretgen_lib as L  # noqa: E402
from cessa_phase1.schemas import EvidenceItem  # noqa: E402
from cessa_phase1.evaluation.direct_and_rerank_baselines import _evidence_text  # noqa: E402
from reader import GroundedReader  # noqa: E402

R: list = []


def check(name, cond, detail=""):
    R.append({"test": name, "pass": bool(cond), "detail": str(detail)[:200]})


cases = [
    ("Paris is the capital.\nSo the answer is Paris.", ("Paris is the capital.\nSo the answer is Paris.", "marker"), "Paris"),
    ("A.\nSo the answer is 1979\n\n[1] x\nQuestion: Who?\nLet's think", ("A.\nSo the answer is 1979", "marker"), "1979"),
    ("**So the answer is: \"El Extraño Viaje\".**", ("**So the answer is: \"El Extraño Viaje\".**", "marker"), "El Extraño Viaje"),
    ("so the answer is   yes", ("so the answer is   yes", "marker"), "yes"),
    ("Reasoning only.\nFinal: Berlin\nQuestion: next", ("Reasoning only.\nFinal: Berlin", "no_marker"), ""),
    ("Luca Guadagnino", ("Luca Guadagnino", "no_marker"), "Luca Guadagnino"),
    ("Based on the provided text, the spouse of the actor is not mentioned.",
     ("Based on the provided text, the spouse of the actor is not mentioned.", "no_marker"), ""),
    ("", ("", "empty"), ""),
]
for raw, want_cut, want_ans in cases:
    got = L.cut_generation(raw)
    check(f"cut:{raw[:24]!r}", got == want_cut, got)
    check(f"parse:{raw[:24]!r}", L.parse_answer(*got) == want_ans, L.parse_answer(*got))
check("query t=1 is q", L.query_for("Q?", None) == "Q?")
check("query t>1 is y || q", L.query_for("Q?", "Y. So the answer is Z") == "Y. So the answer is Z Q?")

demos = L.load_demos()
items = [EvidenceItem(evidence_id=f"e{i}", text=("word " * (i * 300)).strip() or "short", source_doc_id=f"T{i}",
                      retriever_source="t", metadata={"title": f"T{i}"}) for i in range(5)]
gr = GroundedReader(client=None, legacy_agent=None, max_chars_per_doc=1800, max_docs=10 ** 6)
check("evidence format = GroundedReader.format_evidence", L.format_evidence(items) == gr.format_evidence(items))
for ds in ("hotpotqa", "2wiki", "musique"):
    pr = L.render_prompt(demos, ds, "Test question?", items)
    check(f"{ds}: no placeholder", "{Knowledge}" not in pr and "KNOWLEDGE" not in pr)
    check(f"{ds}: 3 demonstrations", pr.count("So the answer is") == 3 and pr.count("Question:") == 4, pr.count("Question:"))
    check(f"{ds}: ends with test block", pr.endswith("Question: Test question?\nLet's think step by step.\n"))
    check(f"{ds}: demo knowledge has 5 passages each",
          all(d["knowledge"].count("\n\n[") == 4 and d["knowledge"].startswith("[1] ") for d in demos["datasets"][ds]))

import dataclasses  # noqa: E402
it = EvidenceItem(evidence_id="x", text="Body text.", source_doc_id="Title", retriever_source="t", metadata={"title": "Title"})
view = dataclasses.replace(it, source_doc_id="", metadata={})
check("body view = body only", _evidence_text(view) == "Body text.", _evidence_text(view))
check("original keeps title", _evidence_text(it) == "Title. Body text." and it.metadata == {"title": "Title"})

out = {"all_pass": all(r["pass"] for r in R), "n": len(R), "results": R}
(HERE.parent / "work" / "unit_tests.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print("all_pass", out["all_pass"], out["n"], [r for r in R if not r["pass"]])
