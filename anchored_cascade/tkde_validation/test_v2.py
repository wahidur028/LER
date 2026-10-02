"""AV1 regression tests for LER-v2 (CPU only: fake cross-encoder, fake model server).

Positive tests check the corrected behaviour; NEGATIVE tests reproduce each historical defect on the
historical code, so the suite documents what changed and proves the old behaviour existed.
Reader-contract tests DOCUMENT the permissive policy P1 (they assert admissions the strict reading of
the old docstring would forbid) rather than enforcing a policy the method never ran.

    python tkde_validation/test_v2.py --root /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys, tempfile, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
RESULTS = []

def test(fn):
    try:
        fn(); RESULTS.append({"test": fn.__name__, "status": "PASS", "doc": (fn.__doc__ or "").strip()})
    except Exception as e:
        RESULTS.append({"test": fn.__name__, "status": "FAIL", "doc": (fn.__doc__ or "").strip(),
                        "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-800:]})
    return fn


class FakeItem:
    def __init__(self, title, text, eid=None):
        self.source_doc_id, self.text = title, text
        self.evidence_id = eid or title; self.metadata = {"title": title}
        self.retriever_source = "test"


class FakeExample:
    def __init__(self, qid, docs): self.example_id, self.context_docs = qid, docs


class FakeReranker:
    """Score = number of query words in the passage text (deterministic), ties broken by caller."""
    batch_size = 8
    def score(self, q, items):
        qs = set(re.findall(r"[a-z]+", q.lower()))
        return [float(len(qs & set(re.findall(r"[a-z]+", str(it.text).lower())))) for it in items]


def mk_pool():
    from v2_common import closed_pool_passages
    docs = [FakeItem("Paris", "Paris is the capital of France."),
            FakeItem("Paris", "Paris is a city in Texas, United States."),      # distinct passage, same title
            FakeItem("Eiffel Tower", "The Eiffel Tower stands in Paris and was finished in 1889."),
            FakeItem("France", "France is a country in Europe."),
            FakeItem("Gustave Eiffel", "Gustave Eiffel designed the tower; he was born in Dijon."),
            FakeItem("Dijon", "Dijon is a city in Burgundy."),
            FakeItem("St. Louis", "St. Louis is a city in Missouri."), FakeItem("St Louis", "St Louis is a river in Minnesota.")]
    return closed_pool_passages("toy", FakeExample("q1", docs))


@test
def same_title_passages_get_distinct_ids():
    """Distinct passages sharing a title keep distinct identities and their own text."""
    P = mk_pool()
    assert P[0].pid != P[1].pid and P[0].title == P[1].title and P[0].sha != P[1].sha

@test
def punctuation_collision_kept_distinct():
    """'St. Louis' and 'St Louis' normalize to the same tnorm title but remain two passages."""
    from v2_common import tnorm
    P = mk_pool(); a, b = P[6], P[7]
    assert tnorm(a.title) == tnorm(b.title) and a.pid != b.pid

@test
def same_title_passage_is_a_legitimate_candidate():
    """A passage whose title matches an incumbent is still a repair candidate if it is a different passage."""
    from v2_common import ler_select
    P = mk_pool(); e0 = [P[0], P[2], P[3], P[4]]
    sel = ler_select(FakeReranker(), "Which Paris city is in Texas, United States?", e0, P, k=2)
    cand = {r["pid"] for r in sel["ranking"]}
    assert P[1].pid in cand, "same-title passage wrongly excluded"
    assert P[1].pid in {p.pid for p in sel["added"]}

@test
def NEGATIVE_historical_excludes_same_title_candidate():
    """Historical LocalHopCompleter drops the same-title passage from the candidate set (the defect)."""
    from hop_completion import LocalHopCompleter
    P = mk_pool(); e0 = [P[0].item, P[2].item, P[3].item, P[4].item]
    res = LocalHopCompleter(FakeReranker()).complete("Which Paris city is in Texas?", e0, [p.item for p in P], 2)
    assert "Paris" not in res.ranked_ids, "expected the historical defect to reproduce"

@test
def NEGATIVE_historical_bymap_rebuilds_wrong_incumbent():
    """cascade_runner's title map keeps the LAST same-title passage, so E0 = first 'Paris' is rebuilt as the second."""
    P = mk_pool(); from hop_completion import tnorm
    bymap = {tnorm(p.item.source_doc_id): p.item for p in P}
    assert bymap["paris"].text == P[1].text != P[0].text

@test
def NEGATIVE_historical_backbone_dedup_drops_passage():
    """The backbone's _dedup keys on lower-cased title: two 'Paris' passages collapse to one before reranking."""
    from cessa_phase1.evaluation.direct_and_rerank_baselines import _dedup
    from cessa_phase1.schemas import EvidenceItem
    P = mk_pool()
    items = [EvidenceItem(evidence_id=p.pid, text=p.text, source_doc_id=p.title) for p in P]
    assert len(_dedup(items)) == len(items) - 1

@test
def incumbents_preserved_byte_for_byte_both_arms():
    """E0 passages appear first, in order, with identical content hashes, in both arms."""
    from v2_common import ler_select, pool_matched_evidence, ce_rank
    P = mk_pool(); q = "Who designed the Eiffel Tower and where was he born?"
    rank = ce_rank(FakeReranker(), q, P, 8); e0 = [p for p, _ in rank[:4]]
    ler = list(e0) + ler_select(FakeReranker(), q, e0, P, 2)["added"]
    pool = pool_matched_evidence(e0, rank)
    for ev in (ler, pool):
        assert [p.pid for p in ev[:4]] == [p.pid for p in e0]
        assert [p.sha for p in ev[:4]] == [p.sha for p in e0]

@test
def appended_passages_belong_to_frozen_pool_and_never_duplicate():
    """Closure: every appended passage is from the pool, none repeats an incumbent; POOL covers the pool exactly once."""
    from v2_common import ler_select, pool_matched_evidence, ce_rank
    P = mk_pool(); q = "Eiffel Tower designer birthplace"
    rank = ce_rank(FakeReranker(), q, P, 8); e0 = [p for p, _ in rank[:4]]
    added = ler_select(FakeReranker(), q, e0, P, 2)["added"]
    pids = {p.pid for p in P}
    assert all(p.pid in pids for p in added) and not ({p.pid for p in added} & {p.pid for p in e0})
    pool = pool_matched_evidence(e0, rank)
    assert sorted(p.pid for p in pool) == sorted(pids) and len(pool) == len(P)

@test
def deterministic_tie_break_on_pool_index():
    """Equal cross-encoder scores are ordered by pool index, never by hash() or dict order."""
    from v2_common import ce_rank
    class Flat(FakeReranker):
        def score(self, q, items): return [1.0] * len(items)
    P = mk_pool(); r = ce_rank(Flat(), "x", P, 8)
    assert [p.pool_index for p, _ in r] == list(range(len(P)))

@test
def link_first_then_score():
    """Linked candidates (title verbatim in E0 text) precede unlinked ones; score orders within groups."""
    from v2_common import ler_select
    P = mk_pool(); e0 = [P[4]]                       # mentions 'Dijon' and 'Eiffel'
    sel = ler_select(FakeReranker(), "Paris capital France Texas", e0, P, 3)
    flags = [r["linked"] for r in sel["ranking"]]
    assert flags == sorted(flags, reverse=True) and sel["ranking"][0]["title"] == "Dijon"

@test
def ranking_matches_historical_on_unique_title_pools():
    """On a pool without duplicate titles, LER-v2 selects exactly what the historical completer selected."""
    from v2_common import closed_pool_passages, ler_select
    from hop_completion import LocalHopCompleter
    docs = [FakeItem(t, x) for t, x in [("Eiffel Tower", "The Eiffel Tower is in Paris."),
            ("Gustave Eiffel", "Gustave Eiffel was born in Dijon."), ("Dijon", "Dijon is in Burgundy."),
            ("Lyon", "Lyon is in France."), ("Burgundy", "Burgundy is a wine region."), ("Nice", "Nice is coastal.")]]
    P = closed_pool_passages("toy", FakeExample("q2", docs)); q = "Where was the designer of the Eiffel Tower born?"
    e0 = P[:2]
    new = [p.title for p in ler_select(FakeReranker(), q, e0, P, 2)["added"]]
    old = [d.source_doc_id for d in LocalHopCompleter(FakeReranker()).complete(q, [p.item for p in e0], [p.item for p in P], 2).added]
    assert new == old, (new, old)

@test
def NEGATIVE_historical_random_arm_uses_process_hash():
    """The historical 'random' arm seeds from hash(question), which differs across interpreter processes."""
    src = (HERE.parent / "hop_completion.py").read_text()
    assert "hash(question)" in src
    outs = {subprocess.run([sys.executable, "-c", "print(hash('q'))"], capture_output=True, text=True,
                           env={"PYTHONHASHSEED": s}).stdout for s in ("1", "2")}
    assert len(outs) == 2

@test
def historical_oracle_is_fixed_budget():
    """The historical oracle always appends exactly k (gold first, then non-gold filler): a k-budgeted reference, not a ceiling."""
    from hop_completion import LocalHopCompleter
    P = mk_pool(); e0 = [P[0].item, P[2].item, P[3].item, P[4].item]
    res = LocalHopCompleter(FakeReranker(), mode="oracle").complete("q", e0, [p.item for p in P], 2, gold_doc_ids={"Dijon"})
    assert len(res.added) == 2 and res.added[0].source_doc_id == "Dijon"


class FakeClient:
    def __init__(self, outputs): self.outputs = list(outputs); self.prompts = []
    def generate(self, prompt, *a, **k): self.prompts.append(prompt); return self.outputs.pop(0)

class FakeLegacy:
    def _clean_answer(self, a): return a.strip() or "NOT_FOUND"
    def _canonicalize_answer_for_em(self, a, q, t): return a

def read(outputs, docs, q="Who designed the Eiffel Tower?"):
    from reader import GroundedReader
    return GroundedReader(FakeClient(outputs), FakeLegacy(), max_docs=10 ** 6).read(q, docs)

@test
def P1_admits_answer_without_quote_match():
    """P1 permissive: the quote is requested but not enforced; an answer present in the evidence is admitted."""
    P = mk_pool()
    r = read(["Support: this sentence is not in the evidence\nAnswer: Gustave Eiffel"], [p.item for p in P])
    assert r.answer == "Gustave Eiffel" and r.quote_found is False and r.reason == "answered_grounded"

@test
def P1_admits_named_option_without_evidence():
    """P1 permissive: an answer equal to a named option is grounded by construction, whatever the evidence says."""
    P = mk_pool()
    r = read(["Support: none\nAnswer: Zanzibar"], [p.item for p in P], q="Which is older, Zanzibar or Quxville?")
    assert r.answer == "Zanzibar" and r.grounded is True

@test
def P1_admits_yes_no_without_support():
    """P1 permissive: a yes/no answer is grounded by construction, even when its quote matches nothing and the evidence contradicts it."""
    P = mk_pool()
    r = read(["Support: no such sentence anywhere\nAnswer: yes"], [p.item for p in P], q="Was Gustave Eiffel born in Lyon?")
    assert r.answer == "yes" and r.grounded is True and r.quote_found is False and r.reason == "answered_grounded"

@test
def P1_rejects_answer_absent_from_evidence():
    """P1 still rejects a span answer that occurs nowhere in the evidence and is not a named option."""
    P = mk_pool()
    r = read(["Support: x\nAnswer: Napoleon", "Support: x\nAnswer: Napoleon"], [p.item for p in P])
    assert r.answer == "NOT_FOUND" and r.reason == "rejected_ungrounded"

@test
def P1_retry_once_on_refusal():
    """One retry is made after a NOT_FOUND; the second answer is used if it is not NOT_FOUND."""
    P = mk_pool()
    r = read(["Support:\nAnswer: NOT_FOUND", "Support: Gustave Eiffel designed the tower\nAnswer: Gustave Eiffel"], [p.item for p in P])
    assert r.answer == "Gustave Eiffel" and r.notes.get("recovered_by_retry") is True

@test
def clipping_boundary_P1_vs_strict_visible():
    """P1 grounds against the full passage; the strict-visible filter grounds against the rendered (clipped) text."""
    from v2_common import closed_pool_passages, strict_verdict
    long = FakeItem("Long", "x " * 1000 + "the hidden answer is Quetzalcoatl")
    P = closed_pool_passages("toy", FakeExample("q3", [long]))
    r = read(["Support: whatever\nAnswer: Quetzalcoatl"], [P[0].item])
    assert r.answer == "Quetzalcoatl"                                   # admitted under P1
    sv = strict_verdict(r.answer, r.quote, P, 1800, None, [])
    assert sv["grounded_visible"] is False and sv["strict_admit"] is False

@test
def recorder_pins_options_and_logs_everything():
    """The recording patch sends temperature 0 / top-k 1 / seed / explicit num_ctx and logs done_reason and tokens."""
    import requests
    from v2_common import Recorder
    from cessa_phase1.llm.ollama_client import OllamaClient
    sent = {}
    class R:
        def raise_for_status(self): pass
        def json(self): return {"message": {"content": "Answer: X"}, "done_reason": "stop",
                                "prompt_eval_count": 11, "eval_count": 3}
    orig = requests.post
    requests.post = lambda url, json=None, timeout=None: (sent.update(json), R())[1]
    try:
        with Recorder(32768, "d", "http://x", "m") as rec:
            out = OllamaClient(model="m", base_url="http://x").generate("hello")
    finally:
        requests.post = orig
    assert out == "Answer: X" and sent["options"]["num_ctx"] == 32768 and sent["options"]["temperature"] == 0.0
    e = rec.log[0]
    assert e["done_reason"] == "stop" and e["prompt_eval_count"] == 11 and e["prompt"] == "hello"
    assert OllamaClient.generate.__name__ == "generate" and "Recorder" not in repr(OllamaClient.generate)

@test
def runner_never_reads_gold():
    """Static information-flow check: the inference runner never touches gold or answer fields of the benchmark."""
    src = (HERE / "ler_v2_runner.py").read_text()
    for banned in ("supporting_facts", "answer_aliases", "is_supporting", "e.answer", "ex.answer",
                   "gold_doc", "gold_idx", "gold_titles", "load_gold", "oracle"):
        assert banned not in src, f"runner references {banned!r}"
    assert '"gold_use": "none"' in src, "manifest must declare gold_use none"

@test
def runner_refuses_incompatible_resume():
    """A run directory whose manifest fingerprint differs is refused (exit 4) instead of being silently extended."""
    root = HERE.parents[1]
    with tempfile.TemporaryDirectory() as d:
        Path(d, "run_manifest.json").write_text(json.dumps({"fingerprint": "not-this-run"}))
        p = subprocess.run([sys.executable, str(HERE / "ler_v2_runner.py"), "--root", str(root), "--out", d,
                            "--mode", "e0-check"], capture_output=True, text=True, timeout=600)
        assert p.returncode == 4, (p.returncode, p.stderr[-400:])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None); a = ap.parse_args()
    sys.path.insert(0, str(a.root.resolve()))
    for r in RESULTS: pass
    # tests were registered at import time but executed before root was on sys.path; re-run cleanly
    fns = [v for k, v in globals().items() if callable(v) and getattr(v, "__module__", "") == __name__
           and k not in ("test", "main", "mk_pool", "read") and not isinstance(v, type)]
    RESULTS.clear()
    for f in fns: test(f)
    npass = sum(r["status"] == "PASS" for r in RESULTS)
    for r in RESULTS: print(f"{r['status']:4s}  {r['test']}" + (f"   <- {r['error']}" if r["status"] != "PASS" else ""))
    print(f"\n{npass}/{len(RESULTS)} passed")
    out = a.out or (a.root / "reports/ler_tkde_validation_v1/tests/AV1_REGRESSION_TESTS.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"passed": npass, "total": len(RESULTS), "results": RESULTS}, indent=1))
    return 0 if npass == len(RESULTS) else 1

if __name__ == "__main__":
    raise SystemExit(main())
