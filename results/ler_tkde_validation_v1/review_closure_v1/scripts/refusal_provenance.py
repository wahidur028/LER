"""Review closure, section 3 (refusal provenance): replay the frozen backbone AnswerAgent on the recorded model
responses of the main evaluation (AV2_AV3 cohorts 101-103) and classify where each final NOT_FOUND came from.

Exact replay: the code files hashed in each cohort's run_manifest.json are checked first (answer_agent.py,
support_unit_extractor.py, v2_common.py, ler_v2_runner.py). Inputs are rebuilt as ler_v2_runner built them: the
question, the backbone support-unit extractor (PipelineConfig as in the runner), and E0's original EvidenceItems from
closed_pool_passages. OllamaClient.generate is replaced by a stub that serves only the recorded responses of that
question, in order, and fails on any prompt/system hash mismatch, an extra call, or an unconsumed record; no network
call is possible. _clean_answer, _canonicalize_answer_for_em and _resolve_candidate_answer are instrumented.
A question is classified only if its replayed final answer equals the recorded answer.

Categories for a final NOT_FOUND (definitions fixed here):
  explicit_sentinel        every model call's reply (first non-empty line, list/answer prefixes and quotes stripped)
                           is exactly NOT_FOUND
  lexical_abstention       every call's reply is mapped to NOT_FOUND by _clean_answer's abstention patterns, and at
                           least one is not the exact sentinel (e.g. "not found", "the evidence does not ...")
  postprocessing_rejection every call's reply is a non-abstention string, yet the final answer is NOT_FOUND (e.g. the
                           yes/no guardrail rejected a non-yes/no reply, or canonicalization emptied it)
  mixed                    some calls abstained and some were rejected after cleaning
  no_call                  NOT_FOUND without any model call
  unreplayable             the replay did not reproduce the recorded answer or request sequence
The published operational detector (score_v2: substring "not_found" in the last raw reply) is compared alongside.

    python tkde_validation/review_closure_v1/refusal_provenance.py
"""
from __future__ import annotations
import json, re
from collections import Counter
from rc_common import DATASETS, OUT, ROOT, V, jl, sha, write_csv, write_json

COH = {"cohort101": "seed101", "cohort102": "seed102", "cohort103": "seed103"}


class Mismatch(Exception):
    pass


def exact_sentinel(raw: str) -> bool:
    s = str(raw or "").strip()
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    s = lines[0] if lines else s
    s = re.sub(r"^\s*\d+\s*[.)]\s*", "", s); s = re.sub(r"^[-*]\s*", "", s)
    s = re.sub(r"^(answer|final answer|short answer|selected answer)\s*:\s*", "", s, flags=re.I)
    return s.strip(" \t\r\n\"'`.").upper() == "NOT_FOUND"


def main():
    from v2_common import closed_pool_passages, sha_text
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.config import PipelineConfig
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.llm import ollama_client
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from cessa_phase1.schemas import QueryContext, SearchState
    import requests

    def no_network(*a, **k): raise RuntimeError("network call attempted during replay")
    requests.post = no_network; requests.get = no_network

    queue: list = []

    def stub_generate(self, prompt: str, system: str = "", seed: int = 42) -> str:
        if not queue: raise Mismatch("extra model call")
        r = queue.pop(0)
        if sha_text(prompt) != r["prompt_sha256"] or (system or "") != (r.get("system") or ""): raise Mismatch("prompt/system hash mismatch")
        return r["raw"]
    ollama_client.OllamaClient.generate = stub_generate

    pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=4) \
        if "enable_theme" in PipelineConfig.__dataclass_fields__ else PipelineConfig()
    ex = HeuristicSupportUnitExtractor(verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
                                       max_constraint_phrases=pcfg.max_constraint_phrases, max_bridge_targets=pcfg.max_bridge_targets,
                                       question_content_words=pcfg.question_content_words)
    agent = AnswerAgent(verbose=False, use_ollama=True, model="gemma4:latest", base_url="http://replay.invalid")
    trace: list = []
    for name in ("_clean_answer", "_canonicalize_answer_for_em", "_resolve_candidate_answer"):
        orig = getattr(agent, name)
        def wrap(*a, _o=orig, _n=name, **k):
            out = _o(*a, **k); trace.append((_n, str(a[0])[:200] if a else "", out)); return out
        setattr(agent, name, wrap)

    res, rows, problems = {}, [], []
    for c, seed in COH.items():
        d = V / "AV2_AV3" / c; man = json.loads((d / "run_manifest.json").read_text())
        code_ok = {f: sha(ROOT / f) == h for f, h in man["code"].items()}
        if not all(code_ok.values()): problems.append(f"{c}: code differs from the manifest: {[f for f, ok in code_ok.items() if not ok]}")
        files = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/{seed}/{ds}_test500_{seed}.jsonl" for ds in DATASETS}
        Q = {q["request_id"]: q for q in jl(d / "requests.jsonl")}
        B = jl(d / "backbone.jsonl")
        items = {}
        for ds in DATASETS:
            for e in load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False):
                items[(ds, str(e.example_id))] = (str(e.question), {p.pid: p for p in closed_pool_passages(ds, e)})
        cat, det, replay = Counter(), Counter(), Counter()
        for b in B:
            k = (b["dataset"], b["example_id"]); q, pid2p = items[k]
            recs = [Q[i] for i in b["cost"]["request_ids"]]
            queue[:] = list(recs); trace.clear()
            units, gist, sig = ex.extract(q)
            ctx = QueryContext(query_id=k[1], question=q, support_units=units, query_gist=gist, query_signature=sig)
            try:
                r = agent.answer(ctx, SearchState(selected=[pid2p[x].item for x in b["e0"]]))
                ans = str(getattr(r, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                if queue: raise Mismatch(f"{len(queue)} recorded calls not consumed")
                ok = ans == b["answer"]; reason = str(getattr(r, "reasoning", ""))
            except Mismatch as m:
                ok, ans, reason = False, None, f"MISMATCH: {m}"
            replay["exact" if ok else "not_reproduced"] += 1
            if not b["trigger"]: continue
            raws = [x.get("raw", "") for x in recs]
            cleaned = [agent._clean_answer.__wrapped__(x) if hasattr(agent._clean_answer, "__wrapped__") else None for x in raws]
            from cessa_phase1.agents.answer_agent import AnswerAgent as _A
            cleaned = [_A._clean_answer(agent, x) for x in raws]
            if not ok: cls = "unreplayable"
            elif not recs: cls = "no_call"
            else:
                sent = [exact_sentinel(x) for x in raws]; abst = [cl == "NOT_FOUND" for cl in cleaned]
                if all(sent): cls = "explicit_sentinel"
                elif all(abst): cls = "lexical_abstention"
                elif not any(abst): cls = "postprocessing_rejection"
                else: cls = "mixed"
            cat[cls] += 1
            dcls = "no_model_call" if not recs else ("raw_refusal" if "not_found" in str(recs[-1].get("raw", "")).lower().replace(" ", "_")
                                                      else "postprocess_rejection")
            det[(dcls, cls)] += 1
            rows.append({"cohort": c, "dataset": k[0], "example_id": k[1], "calls": len(recs), "mode": ";".join(
                         m for m in ("yes_no_mode", "candidate_mode", "direct_candidate", "free_extractive_mode", "recovered_by_retry") if m in reason),
                         "replayed_exactly": ok, "category": cls, "published_detector": dcls,
                         "raw_replies": " || ".join(x.replace("\n", " ")[:160] for x in raws),
                         "cleaned_replies": " || ".join(str(x) for x in cleaned)})
        res[c] = {"code_hashes_match_manifest": code_ok, "replay_all_questions": dict(replay), "trigger_categories": dict(cat),
                  "published_detector_vs_category": {f"{a} -> {b}": n for (a, b), n in sorted(det.items())},
                  "published_trigger_provenance": json.loads((d / "scores/scores.json").read_text()).get("trigger_provenance")}
        if replay["not_reproduced"]: problems.append(f"{c}: {replay['not_reproduced']} questions not reproduced exactly")
    tot = Counter()
    for v in res.values(): tot.update(v["trigger_categories"])
    out = {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems, "cohorts": res,
           "pooled_trigger_categories": dict(tot)}
    write_json(OUT / "refusal_provenance.json", out); write_csv(OUT / "refusal_provenance_triggers.csv", rows)
    print(json.dumps({"status": out["status"], "problems": problems, "pooled": dict(tot),
                      "per_cohort": {c: {"replay": v["replay_all_questions"], "cats": v["trigger_categories"],
                                         "detector": v["published_detector_vs_category"]} for c, v in res.items()}}, indent=1))


if __name__ == "__main__":
    main()
