"""r2 audit of the saved Iter-RetGen responses (CPU, read-only, no model, no gold answers).
Tests the HANDOVER.md claim that all 900 responses at each endpoint have the answer marker. Works from the raw text in the run
files and the request ledgers, not from the saved parse_status. The marker test and reparse below are written separately from
iterretgen_lib; the frozen parser then runs as a second check. Writes analysis/secondary/irg_response_audit.{json,csv}."""
from __future__ import annotations
import csv, hashlib, importlib.util, json, re
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; C = HERE.parent
RUNS = C / "runs/study3"; SEC = C / "analysis/secondary"
CLAIM = "All 900 responses at each endpoint have the answer marker (HANDOVER.md section 3)"
EXECS, ITERS = (1, 2, 3), (1, 2, 3)
FIND = re.compile(r"so the answer is", re.IGNORECASE)
NEW_Q = re.compile(r"\n\s*question\s*:", re.IGNORECASE)
LEFT, RIGHT = " \t\r\n\f\v\"'“‘*", " \t\r\n\f\v\"'”’*."
COUNTS = ("saved_records", "ledger_requests", "ledger_raw_equal", "marker_present", "marker_missing", "marker_exact_case",
          "several_markers_in_response", "empty_response", "fallback_used", "fallback_accepted", "fallback_rejected_empty",
          "marker_with_empty_answer", "empty_answer", "answer_over_10_words", "done_reason_stop", "done_reason_other",
          "context_overflow_risk", "saved_status_marker", "saved_status_no_marker", "saved_status_empty", "frozen_parser_mismatch",
          "independent_parser_mismatch", "endpoint_answer_mismatch", "per_question_csv_mismatch", "ce_pairs", "ce_pairs_truncated")


def sha(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()
def jl(p: Path) -> list: return [json.loads(x) for x in p.open()]


def frozen_parser():
    spec = importlib.util.spec_from_file_location("iterretgen_lib", C / "code/iterretgen_lib.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod


def reparse(raw: str) -> tuple[str, str]:
    """(status, answer), from the rule in PROTOCOL.md section 4 and the corrected ledger entry IRG-11."""
    text = str(raw or "").strip()
    if not text: return "empty", ""
    hit = FIND.search(text)
    if hit:
        line = text[hit.end():].split("\n", 1)[0].strip()
        status, ans = "marker", line[1:] if line.startswith(":") else line
    else:
        nq = NEW_Q.search(text); y = text if nq is None else text[:nq.start()]
        lines = [x for x in y.split("\n") if x.strip()]
        status, ans = "no_marker", lines[0] if len(lines) == 1 and len(lines[0].split()) <= 10 else ""
    return status, ans.lstrip(LEFT).rstrip(RIGHT)


def audit_cell(e: int, t: int, rec: list, requests: dict, saved_csv: dict, L) -> tuple[dict, list]:
    c = Counter({k: 0 for k in COUNTS}); problems = []
    for d in rec:
        it = d["iterations"][t - 1]; key = (d["dataset"], d["example_id"]); assert it["t"] == t
        raw, ans, status = it["raw"], it["answer"], it["parse_status"]
        req = requests.get((*key, t)); text = str(raw or "").strip(); hits = len(FIND.findall(text)); y, s = L.cut_generation(raw)
        new_status, new_ans = reparse(raw)
        c.update(saved_records=1, ledger_requests=req is not None, ledger_raw_equal=req is not None and req["raw"] == raw,
                 marker_present=hits > 0, marker_missing=hits == 0, marker_exact_case="So the answer is" in text,
                 several_markers_in_response=hits > 1, empty_response=not text, fallback_used=status == "no_marker",
                 fallback_accepted=status == "no_marker" and bool(ans), fallback_rejected_empty=status == "no_marker" and not ans,
                 marker_with_empty_answer=status == "marker" and not ans, empty_answer=not ans, answer_over_10_words=len(ans.split()) > 10,
                 done_reason_stop=req is not None and req["done_reason"] == "stop", done_reason_other=req is None or req["done_reason"] != "stop",
                 context_overflow_risk=req is not None and bool(req["context_overflow_risk"]),
                 frozen_parser_mismatch=(y, s, L.parse_answer(y, s)) != (it["y"], status, ans),
                 independent_parser_mismatch=(new_status, new_ans) != (status, ans),
                 endpoint_answer_mismatch=d["endpoints"][f"T{t}"]["answer"] != ans,
                 per_question_csv_mismatch=saved_csv[(*key, e, t)] != ans,
                 ce_pairs=it["ce_pairs"], ce_pairs_truncated=it["ce_pairs_truncated"])
        c.update({f"saved_status_{status}": 1})
        if hits == 0 or not ans: problems.append({"exec": e, "T": t, "dataset": key[0], "example_id": key[1], "parse_status": status, "answer": ans})
    return dict(c), problems


def total(cells: list) -> dict:
    return {k: sum(x[k] for x in cells) for k in COUNTS}


def main() -> int:
    L = frozen_parser()
    listed = {l.split("  ", 1)[1]: l.split("  ", 1)[0] for l in (C / "analysis/RUN_FILE_HASHES.sha256").read_text().splitlines() if l.strip()}
    saved_csv = {(r["dataset"], r["example_id"], int(r["exec"]), int(r["policy"][-1])): r["answer"]
                 for r in csv.DictReader((SEC / "per_question_study3.csv").open(newline="")) if r["policy"].startswith("IRG_T")}
    cells, problems, inputs = [], [], {}
    for e in EXECS:
        d = RUNS / f"exec{e}/iterretgen"
        for name in ("iterretgen.jsonl", "requests.jsonl"):
            rel = f"runs/study3/exec{e}/iterretgen/{name}"; h = sha(d / name)
            assert h == listed[rel], rel
            inputs[rel] = h
        rec = jl(d / "iterretgen.jsonl")
        reqs = {(*r["key"], int(r["role"].rsplit("t", 1)[1])): r for r in jl(d / "requests.jsonl")}
        for t in ITERS:
            cell, bad = audit_cell(e, t, rec, reqs, saved_csv, L)
            cells.append({"exec": e, "T": t, **cell}); problems += bad
    by_t = [{"exec": "all", "T": t, **total([x for x in cells if x["T"] == t])} for t in ITERS]
    all_ = {"exec": "all", "T": "all", **total(cells)}
    claim_true = all(x["saved_records"] == 900 and x["marker_present"] == 900 for x in by_t)
    disagree = sum(all_[k] for k in ("frozen_parser_mismatch", "independent_parser_mismatch", "endpoint_answer_mismatch", "per_question_csv_mismatch"))
    report = {"schema_version": "addexp_v1_oct28_r2.irg_response_audit.v1", "claim": CLAIM, "verdict": "TRUE" if claim_true else "FALSE",
              "marker": "case-insensitive 'so the answer is' in the raw response; marker_exact_case counts the exact 'So the answer is'",
              "unit": "one saved response: 300 questions x 3 iterations x 3 executions = 2,700; 900 at each endpoint T",
              "responses_with_no_marker_or_empty_answer": problems,
              "effect_on_saved_answers": {"saved_answers_that_disagree_with_a_reparse_or_downstream_copy": disagree,
                                          "answers_affected_by_a_missing_marker": all_["marker_missing"],
                                          "answers_from_the_fallback": all_["fallback_accepted"],
                                          "answers_empty_because_of_parsing": all_["marker_with_empty_answer"] + all_["fallback_rejected_empty"] + all_["empty_response"]},
              "total": all_, "by_iteration": by_t, "by_iteration_and_execution": cells, "inputs_sha256": inputs,
              "scope": "Presence of the marker and parser agreement only. This audit does not judge whether an extracted answer is correct."}
    (SEC / "irg_response_audit.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    with (SEC / "irg_response_audit.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["exec", "T", *COUNTS]); w.writeheader(); w.writerows([*cells, *by_t, all_])
    print(report["verdict"], {k: all_[k] for k in ("saved_records", "marker_present", "marker_missing", "empty_response", "fallback_used", "several_markers_in_response", "answer_over_10_words")}, "disagreements", disagree)
    return 0 if claim_true and not disagree else 1


if __name__ == "__main__":
    raise SystemExit(main())
