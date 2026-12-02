#!/usr/bin/env python3
"""Cost and contribution of the repair reader's single retry in the main evaluation (AV2_AV3, LER_MATCHED), saved records only.

The no-retry counterfactual is exact, not estimated: the retry is sent only after the first repair request returns
NOT_FOUND, so without it that NOT_FOUND stands and every other answer is unchanged. Retry tokens are taken per request
from requests.jsonl (the second and later LER_MATCHED requests of a question). Scores: project EM/F1, variant-B references.
Also reports how often the first-pass (baseline) reader's own fallback request fired; its counterfactual would change
the trigger set and is not computed.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/retry_accounting.py
"""
import json
import sys
from pathlib import Path
from statistics import fmean, stdev

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
R = ROOT / "reports/ler_tkde_validation_v1"
OUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation")); sys.path.insert(0, str(ROOT))
from score_v2 import GoldV2, nf  # noqa: E402

DS = ("hotpotqa", "2wiki", "musique")
EXTRA = {str(k): [str(x) for x in v] for k, v in json.load(open(R / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
T = dict(questions=0, first_pass_retried=0, first_pass_answered_on_retry=0, first_pass_exact_on_retry=0,
         abstentions=0, ler_retried=0, retry_flag=0, admitted_via_retry=0, exact_via_retry=0, partial_via_retry=0,
         ler_admitted=0, ler_exact=0, ler_tokens=0, retry_tokens=0, retry_calls=0)
F1P, F1N, EMP, EMN = [], [], [], []
for c in ("101", "102", "103"):
    g = GoldV2([(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DS])
    for (ds, q), refs in g.refs.items():
        if ds == "2wiki" and q in EXTRA:
            refs.extend(a for a in EXTRA[q] if a not in refs)
    bb = {(b["dataset"], b["example_id"]): b for b in map(json.loads, open(R / f"AV2_AV3/cohort{c}/backbone.jsonl"))}
    rp = {(r["dataset"], r["example_id"]): r["arms"]["LER_MATCHED"] for r in map(json.loads, open(R / f"AV2_AV3/cohort{c}/repair.jsonl"))}
    reqs = {}
    for x in map(json.loads, open(R / f"AV2_AV3/cohort{c}/requests.jsonl")):
        if x.get("role") == "LER_MATCHED":
            reqs.setdefault(tuple(x["key"]), []).append(x)
    pub, nor = {}, {}
    for k, b in bb.items():
        T["questions"] += 1; pub[k] = nor[k] = b["answer"]
        if b["cost"]["generation_calls"] == 2:
            T["first_pass_retried"] += 1
            if not nf(b["answer"]):
                T["first_pass_answered_on_retry"] += 1; T["first_pass_exact_on_retry"] += g.score(k, b["answer"])[0] == 1
        if not b["trigger"]:
            continue
        a = rp[k]; T["abstentions"] += 1; pub[k] = nor[k] = a["answer"]
        rq = [r for r in reqs[k] if r["request_id"] in a["cost"]["request_ids"]]
        assert len(rq) == a["cost"]["generation_calls"], k
        T["ler_tokens"] += sum(r["prompt_eval_count"] + r["eval_count"] for r in rq)
        e, f = g.score(k, a["answer"]); T["ler_admitted"] += not nf(a["answer"]); T["ler_exact"] += e == 1
        if len(rq) >= 2:
            T["ler_retried"] += 1; T["retry_calls"] += len(rq) - 1
            T["retry_tokens"] += sum(r["prompt_eval_count"] + r["eval_count"] for r in rq[1:])
            if (a.get("notes") or {}).get("recovered_by_retry"):
                T["retry_flag"] += 1                      # retry returned an answer (before the acceptance check)
                if not nf(a["answer"]):
                    T["admitted_via_retry"] += 1; T["exact_via_retry"] += e == 1; T["partial_via_retry"] += (e < 1 and f > 0)
                    nor[k] = "NOT_FOUND"                  # without the retry the first request's NOT_FOUND stands
    m = lambda ans, i: fmean(fmean(g.score(k, ans[k])[i] for k in bb if k[0] == d) for d in DS)
    F1P.append(m(pub, 1)); F1N.append(m(nor, 1)); EMP.append(m(pub, 0)); EMN.append(m(nor, 0))

ms = lambda v: f"{fmean(v):.4f} ± {stdev(v):.4f}"
L = ["# Repair-reader retry: frequency, cost and contribution (main evaluation, 3 cohorts, variant-B scoring)", "",
     "| Quantity | Value |", "|---|---|",
     f"| First-pass reader: questions with a fallback request | {T['first_pass_retried']:,} / {T['questions']:,} |",
     f"| First-pass reader: answered on the fallback request (exact) | {T['first_pass_answered_on_retry']} ({T['first_pass_exact_on_retry']}) |",
     f"| LER repair: abstentions retried | {T['ler_retried']} / {T['abstentions']} ({100 * T['ler_retried'] / T['abstentions']:.1f}%) |",
     f"| Retry returned an answer (before the acceptance check) | {T['retry_flag']} |",
     f"| Admitted via retry: total / exact / partial | {T['admitted_via_retry']} / {T['exact_via_retry']} / {T['partial_via_retry']} |",
     f"| LER admitted / exact repairs (all) | {T['ler_admitted']} / {T['ler_exact']} |",
     f"| Exact share: retry-admitted vs all LER-admitted | {100 * T['exact_via_retry'] / T['admitted_via_retry']:.1f}% vs {100 * T['ler_exact'] / T['ler_admitted']:.1f}% |",
     f"| Retry tokens / LER repair tokens | {T['retry_tokens']:,} / {T['ler_tokens']:,} ({100 * T['retry_tokens'] / T['ler_tokens']:.1f}%) |",
     f"| Retry tokens per question (all {T['questions']:,}) | {T['retry_tokens'] / T['questions']:.0f} |",
     f"| Retry tokens per retry-recovered exact answer | {T['retry_tokens'] / T['exact_via_retry']:,.0f} |",
     f"| LER repair tokens per exact repair (all) | {T['ler_tokens'] / T['ler_exact']:,.0f} |",
     f"| End-to-end F1: published vs without retry | {ms(F1P)} vs {ms(F1N)} (diff {fmean(F1P) - fmean(F1N):+.4f}) |",
     f"| End-to-end EM: published vs without retry | {ms(EMP)} vs {ms(EMN)} (diff {fmean(EMP) - fmean(EMN):+.4f}) |", "",
     "The no-retry counterfactual is exact: the retry follows a first-request NOT_FOUND, which stands without it. "
     "Tokens = Ollama prompt_eval_count + eval_count (output includes hidden reasoning). One execution per cohort."]
(OUT / "outputs").mkdir(parents=True, exist_ok=True)
(OUT / "outputs/retry_accounting.md").write_text("\n".join(L) + "\n")
(OUT / "outputs/retry_accounting.json").write_text(json.dumps({"totals": T, "f1_published": F1P, "f1_no_retry": F1N,
                                                               "em_published": EMP, "em_no_retry": EMN}, indent=1))
print("\n".join(L))
