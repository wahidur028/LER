"""Analysis-only closure report (existing records only; no inference; nothing modified).
Writes review_closure_v1/closure_report/{1_..5_}*.csv and sources.json.

1 matched selection: LER vs Append two (Q_NOLINK) vs Title only (LINK_ONLY) per execution, cohort, block and dataset:
  end-to-end F1/EM levels and paired differences with 95% intervals (campaign bootstrap, re-implemented bit-exactly;
  per-dataset intervals are exploratory). Executions are kept separate: cohort-1 ablation execution (17 arms,
  2026-10-05), cohort-1 control execution (2026-10-08; has Q_TOP8_CONDITIONAL, no Title only), cohort-2/3 blocks 1-3.
2 execution stability: block-level estimates, range, direction; block-averaged question-bootstrap interval kept apart.
3 evidence-selection diagnosis: per policy, class A / class B triggers (denominators), answered, benchmark-exact,
  annotated-support completion (every gold group intersects E0 + added passages); gold read offline only.
4 resources: prompt tokens, completion tokens, generations, cross-encoder pairs/seconds, request latency (sum of
  client-side request wall times), and latency including reranking, per policy and scope.
5 provenance: trained components, use in the current pipeline, overlap of training/evaluation ids with the test
  cohorts, checkpoint hashes and quantization.
"""
from __future__ import annotations
import json, random, statistics
from collections import Counter
from pathlib import Path
from rc_common import DATASETS, OUT, ROOT, V, gold, jl, macro, score_all, sha, write_csv, write_json
from common import mean

REP = OUT / "closure_report"
COH = {"101": "seed101", "102": "seed102", "103": "seed103"}
NAMES = {"LER_k2": "LER", "Q_NOLINK": "Append two", "LINK_ONLY": "Title only", "Q_TOP8_CONDITIONAL": "Append four (8 total)",
         "LER_MATCHED": "LER (main evaluation)", "POOL_MATCHED": "Whole-pool re-read (main evaluation)"}
EXEC = [("cohort-1 ablation execution (17 arms, 2026-10-05)", "101", None, V / "FULL_V2/ablations_c101", ["LER_k2", "Q_NOLINK", "LINK_ONLY"]),
        ("cohort-1 control execution (2026-10-08)", "101", None, OUT / "conditional_top8", ["LER_k2", "Q_NOLINK", "Q_TOP8_CONDITIONAL"])] + \
       [(f"cohort-{c[-1]} confirmation block {b} (2026-10-16/17)", c, b, OUT / "confirm" / f"cohort{c}" / f"block{b}", ["LER_k2", "Q_NOLINK", "LINK_ONLY"])
        for c in ("102", "103") for b in (1, 2, 3)]
SOURCES = {}


def boot(left, right, replicates=20000, seed=20261002):
    common = sorted(set(left) & set(right)); by = {}
    for k in common: by.setdefault(k[0], []).append((float(left[k]), float(right[k])))
    observed = mean([mean(r - l for l, r in v) for v in by.values()])
    rng = random.Random(seed); s = []
    for _ in range(replicates):
        s.append(mean(mean(r - l for l, r in [v[rng.randrange(len(v))] for _ in v]) for v in by.values()))
    s.sort(); n = len(s)
    return observed, s[max(0, int(0.025 * (n - 1)))], s[min(n - 1, int(0.975 * (n - 1)))], s[max(0, int(0.0125 * (n - 1)))], s[min(n - 1, int(0.9875 * (n - 1)))]


def files_for(c):
    return {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/{COH[c]}/{ds}_test500_{COH[c]}.jsonl" for ds in DATASETS}


def main():
    REP.mkdir(parents=True, exist_ok=True)
    G = {c: gold(files_for(c)) for c in COH}
    BB = {c: {(b["dataset"], b["example_id"]): b for b in jl(V / "AV2_AV3" / f"cohort{c}" / "backbone.jsonl")} for c in COH}
    for c in COH: SOURCES[f"backbone cohort {c}"] = str(V / "AV2_AV3" / f"cohort{c}" / "backbone.jsonl")
    lv, ct, stab, evid, res = [], [], [], [], []
    avg = {}   # (cohort, arm) -> per-question F1/EM lists over blocks

    def classify(c, k, e0):
        groups = G[c].groups[k]; pool = {p["pid"] for p in BB[c][k]["pool"]}; e0 = set(e0)
        if not groups: return "nogold", []
        missing = [g for g in groups if not g & e0]
        if not missing: return "A", missing
        return ("B" if all(g & pool for g in groups) else "C"), missing

    def evidence_rows(label, c, b, arm, R, pol_name):
        cnt = {cl: Counter() for cl in ("A", "B", "C", "nogold")}
        for k, r in R.items():
            a = r["arms"][arm]; cl, missing = classify(c, k, r["e0"])
            ev = {e["pid"] for e in a.get("evidence", [])} or (set(r["e0"]) | set(a.get("added", [])))
            ans = str(a["answer"]).strip().upper() != "NOT_FOUND"
            em, _ = G[c].score(k, a["answer"], "project")
            cnt[cl]["triggers"] += 1; cnt[cl]["answered"] += ans; cnt[cl]["exact"] += em == 1
            cnt[cl]["support_complete_after_repair"] += all(g & ev for g in G[c].groups[k])
            cnt[cl]["added_covers_all_missing"] += bool(missing) and all(g & ev for g in missing)
        for cl, x in cnt.items():
            if x["triggers"]:
                evid.append({"execution": label, "cohort": c, "block": b or "", "policy": pol_name, "class": cl, "triggers_denominator": x["triggers"],
                             "answered": x["answered"], "benchmark_exact": x["exact"], "support_complete_after_repair": x["support_complete_after_repair"],
                             "all_missing_groups_added": x["added_covers_all_missing"] if cl != "A" else "n/a (nothing missing)"})

    def resource_rows(label, c, b, pol_name, scope, n, costs, ce_s_known, extra=None):
        pt = sum(x.get("prompt_tokens", 0) or 0 for x in costs); ctk = sum(x.get("completion_tokens", 0) or 0 for x in costs)
        gen = sum(x.get("generation_calls", 0) or 0 for x in costs); ce = sum(x.get("ce_pairs", 0) or 0 for x in costs)
        ces = sum(x.get("ce_s", 0.0) or 0.0 for x in costs) if ce_s_known else None
        lat = sum(x.get("summed_request_latency_s", 0.0) or 0.0 for x in costs)
        res.append({"execution": label, "cohort": c, "block": b or "", "policy": pol_name, "scope": scope, "units": n,
                    "prompt_tokens": pt, "completion_tokens": ctk, "generation_calls": gen, "cross_encoder_pairs": ce,
                    "cross_encoder_seconds": ces if ces is not None else "MISSING (not recorded per arm; arm wall time includes selection)",
                    "request_latency_s_sum_of_wall": round(lat, 3), "latency_incl_reranking_s": round(lat + ces, 3) if ces is not None else "MISSING",
                    **(extra or {})})

    # ---- sections 1-4 over the selection executions
    for label, c, b, d, arms in EXEC:
        R = {(r["dataset"], r["example_id"]): r for r in jl(d / "repair.jsonl")}; SOURCES[label] = str(d / "repair.jsonl")
        S = {}
        for arm in arms:
            ans = {k: (R[k]["arms"][arm]["answer"] if k in R else bb["answer"]) for k, bb in BB[c].items()}
            S[arm] = score_all(G[c], ans)
            for ds in list(DATASETS) + ["macro"]:
                f1 = S[arm]["project"]["per_dataset_f1"][ds] if ds != "macro" else S[arm]["project"]["macro_f1"]
                em = S[arm]["project"]["per_dataset_em"][ds] if ds != "macro" else S[arm]["project"]["macro_em"]
                lv.append({"execution": label, "cohort": c, "block": b or "", "dataset": ds, "policy": NAMES[arm], "end_to_end_f1": f1, "end_to_end_em": em,
                           "questions": 500 if ds != "macro" else 1500, "abstentions": S[arm]["per_dataset_abstentions"][ds] if ds != "macro" else S[arm]["abstentions"]})
            if b:
                for k in BB[c]:
                    avg.setdefault((c, arm, k), []).append((S[arm]["project"]["_f1"][k], S[arm]["project"]["_em"][k]))
            evidence_rows(label, c, b, arm, R, NAMES[arm])
            resource_rows(label, c, b, NAMES[arm], "repair stage only (triggers)", len(R),
                          [dict(R[k]["arms"][arm]["cost"], ce_pairs=R[k]["arms"][arm].get("ce_pairs", 0)) for k in R], False,
                          {"arm_wall_time_s_incl_selection": round(sum(R[k]["arms"][arm].get("arm_wall_s", 0.0) for k in R), 3)})
        for ctrl in [a for a in arms if a != "LER_k2"]:
            for ds in list(DATASETS) + ["macro"]:
                sub = (lambda dct: {k: v for k, v in dct.items() if k[0] == ds}) if ds != "macro" else (lambda dct: dct)
                f = boot(sub(S[ctrl]["project"]["_f1"]), sub(S["LER_k2"]["project"]["_f1"]))
                e = boot(sub(S[ctrl]["project"]["_em"]), sub(S["LER_k2"]["project"]["_em"]))
                ct.append({"execution": label, "cohort": c, "block": b or "", "dataset": ds, "contrast": f"LER minus {NAMES[ctrl]}",
                           "delta_f1": f[0], "f1_ci95_lo": f[1], "f1_ci95_hi": f[2], "delta_em": e[0], "em_ci95_lo": e[1], "em_ci95_hi": e[2],
                           "paired_questions": 500 if ds != "macro" else 1500, "note": "exploratory (per dataset)" if ds != "macro" else "pre-registered" if b else "secondary/exploratory (cohort 1)"})
    # ---- section 2: stability from blocks + block-averaged
    for c in ("102", "103"):
        for ctrl in ("Q_NOLINK", "LINK_ONLY"):
            rows = [r for r in ct if r["cohort"] == c and r["block"] and r["dataset"] == "macro" and r["contrast"] == f"LER minus {NAMES[ctrl]}"]
            deltas = [r["delta_f1"] for r in sorted(rows, key=lambda r: r["block"])]
            A = {k: mean(v[0] for v in avg[(c, "LER_k2", k)]) for k in BB[c]}; Bm = {k: mean(v[0] for v in avg[(c, ctrl, k)]) for k in BB[c]}
            Ae = {k: mean(v[1] for v in avg[(c, "LER_k2", k)]) for k in BB[c]}; Be = {k: mean(v[1] for v in avg[(c, ctrl, k)]) for k in BB[c]}
            f = boot(Bm, A); e = boot(Be, Ae)
            stab.append({"cohort": c, "contrast": f"LER minus {NAMES[ctrl]}", "block1_delta_f1": deltas[0], "block2_delta_f1": deltas[1], "block3_delta_f1": deltas[2],
                         "block_mean": mean(deltas), "block_min": min(deltas), "block_max": max(deltas), "block_range": max(deltas) - min(deltas),
                         "direction_consistent": all(x > 0 for x in deltas) or all(x < 0 for x in deltas),
                         "blocks_with_own_95ci_excluding_zero": sum(1 for r in rows if r["f1_ci95_lo"] > 0 or r["f1_ci95_hi"] < 0),
                         "block_averaged_delta_f1": f[0], "question_bootstrap_ci95_lo": f[1], "question_bootstrap_ci95_hi": f[2],
                         "bonferroni_97_5_lo": f[3], "bonferroni_97_5_hi": f[4], "block_averaged_delta_em": e[0], "em_ci95_lo": e[1], "em_ci95_hi": e[2],
                         "note": "execution variation = block columns (repeated executions, not independent samples); question-sampling uncertainty = bootstrap columns"})
            for ds in DATASETS:
                sub = lambda dct: {k: v for k, v in dct.items() if k[0] == ds}
                f = boot(sub(Bm), sub(A)); e = boot(sub(Be), sub(Ae))
                ct.append({"execution": f"cohort-{c[-1]} confirmation, block-averaged (3 blocks)", "cohort": c, "block": "avg", "dataset": ds,
                           "contrast": f"LER minus {NAMES[ctrl]}", "delta_f1": f[0], "f1_ci95_lo": f[1], "f1_ci95_hi": f[2], "delta_em": e[0],
                           "em_ci95_lo": e[1], "em_ci95_hi": e[2], "paired_questions": 500, "note": "exploratory (per dataset)"})
    c1 = [r for r in ct if r["cohort"] == "101" and r["dataset"] == "macro" and r["contrast"] == "LER minus Append two"]
    for r in c1:
        stab.append({"cohort": "101", "contrast": "LER minus Append two", "block1_delta_f1": "", "block2_delta_f1": "", "block3_delta_f1": "",
                     "block_mean": r["delta_f1"], "block_min": "", "block_max": "", "block_range": "", "direction_consistent": "",
                     "blocks_with_own_95ci_excluding_zero": int(r["f1_ci95_lo"] > 0), "block_averaged_delta_f1": r["delta_f1"],
                     "question_bootstrap_ci95_lo": r["f1_ci95_lo"], "question_bootstrap_ci95_hi": r["f1_ci95_hi"], "bonferroni_97_5_lo": "", "bonferroni_97_5_hi": "",
                     "block_averaged_delta_em": r["delta_em"], "em_ci95_lo": r["em_ci95_lo"], "em_ci95_hi": r["em_ci95_hi"], "note": f"single execution: {r['execution']}"})
    rv = json.load(open(V / "AV6/post_queue/rerun_variability.json")); SOURCES["serving variation"] = str(V / "AV6/post_queue/rerun_variability.json")
    stab.append({"cohort": "reference", "contrast": "same LER k=2 configuration executed twice (serving variation)", "block1_delta_f1": "", "block2_delta_f1": "",
                 "block3_delta_f1": "", "block_mean": "", "block_min": "", "block_max": "", "block_range": "", "direction_consistent": "",
                 "blocks_with_own_95ci_excluding_zero": "", "block_averaged_delta_f1": "", "question_bootstrap_ci95_lo": "", "question_bootstrap_ci95_hi": "",
                 "bonferroni_97_5_lo": "", "bonferroni_97_5_hi": "", "block_averaged_delta_em": "", "em_ci95_lo": "", "em_ci95_hi": "",
                 "note": "see AV6/post_queue/rerun_variability.json: final answers differ on 46/496 (cohort 2) and 31/473 (cohort 1) triggers between executions; e2e F1 0.6189 vs 0.6170 and 0.6219 vs 0.6224"})
    # ---- sections 3-4 for the main evaluation policies and uniform runs
    for c in COH:
        R = {(r["dataset"], r["example_id"]): r for r in jl(V / "AV2_AV3" / f"cohort{c}" / "repair.jsonl")}; SOURCES[f"main evaluation cohort {c}"] = str(V / "AV2_AV3" / f"cohort{c}" / "repair.jsonl")
        for arm in ("LER_MATCHED", "POOL_MATCHED"):
            evidence_rows(f"main evaluation (2026-10-02)", c, None, arm, R, NAMES[arm])
            resource_rows("main evaluation (2026-10-02)", c, None, NAMES[arm], "repair stage only (triggers)", len(R),
                          [dict(R[k]["arms"][arm]["cost"], ce_pairs=R[k]["arms"][arm].get("ce_pairs", 0), ce_s=R[k]["arms"][arm].get("ce_s", 0.0) or 0.0) for k in R], True)
        resource_rows("main evaluation (2026-10-02)", c, None, "Backbone (cross-encoder top-4 + reader)", "all questions", len(BB[c]), [bb["cost"] for bb in BB[c].values()], True)
    for run in ("top4_shipped", "top6_shipped", "top8_shipped", "top4_unconstrained", "top8_unconstrained", "top16_unconstrained", "all_unconstrained"):
        rows = jl(V / "FULL_V2/context" / run / "backbone.jsonl"); SOURCES[f"context study {run}"] = str(V / "FULL_V2/context" / run / "backbone.jsonl")
        resource_rows("context study, 300-question set (2026-10-05/06)", "E1", None, f"uniform {run}", "all questions", len(rows), [r["cost"] for r in rows], True)
    for run, arm in (("ler_on_top4_shipped", "LER_k2"), ("ler_on_top4_unconstrained", "LER_k2")):
        rows = jl(V / "FULL_V2/context" / run / "repair.jsonl"); SOURCES[f"context study {run}"] = str(V / "FULL_V2/context" / run / "repair.jsonl")
        resource_rows("context study, 300-question set (2026-10-05/06)", "E1", None, f"{run} + LER k=2", "repair stage only (triggers)", len(rows),
                      [dict(r["arms"][arm]["cost"], ce_pairs=r["arms"][arm].get("ce_pairs", 0)) for r in rows], False)
    for m, nm in (("ircot", "IRCoT (pool adaptation)"), ("adaptive_rag", "Adaptive-RAG-style"), ("search_o1", "Search-o1 (pool adaptation)"), ("thor", "THOR (pool adaptation)")):
        rows = jl(V / "FULL_V2/e4" / m / "baseline_rows.jsonl"); SOURCES[f"baseline {m}"] = str(V / "FULL_V2/e4" / m / "baseline_rows.jsonl")
        resource_rows("matched baselines, 300-question set", "E4", None, nm, "all questions", len(rows), [r["cost"] for r in rows], True)
    # ---- section 5: provenance
    test = {ds: set() for ds in DATASETS}
    for c in COH:
        for ds in DATASETS:
            for l in open(files_for(c)[ds]):
                r = json.loads(l); test[ds].add(str(r.get("_id") or r.get("id")))
    raw = ROOT / "reports/RECOVER_EXACT_REPRO_20260818_075224/04_DATA/learned_su/raw_splits"
    overlap = {}
    for p in sorted(raw.glob("*")) if raw.exists() else []:
        if p.suffix != ".jsonl": continue
        ids = set()
        for l in open(p):
            if l.strip():
                r = json.loads(l); ids.add(str(r.get("_id") or r.get("id") or ""))
        ds = next((x for x in DATASETS if x in p.name), None)
        overlap[p.name] = {"ids": len(ids), "overlap_with_test": len(ids & test[ds]) if ds else {x: len(ids & test[x]) for x in DATASETS}}
    SOURCES["raw dev-set splits of the historical learned extractor"] = str(raw)
    train1000 = {}
    for ds in DATASETS:
        p = ROOT / f"data/learned_su/teacher_audit/qwen3_30b_train1000_v3_split/{ds}_train_su.jsonl"
        ids = {str(json.loads(l)["id"]) for l in open(p) if l.strip()}; train1000[ds] = (len(ids), len(ids & test[ds]))
    exp = {}
    for ds in DATASETS:
        e = {l.strip() for l in open(V.parent / "recover_untouched_test_v1/exposure_cascade" / f"exposure_{ds}.txt") if l.strip()}
        exp[ds] = (len(e), len(e & test[ds]))
    SOURCES["exposure registry"] = str(V.parent / "recover_untouched_test_v1/exposure_cascade")
    ce_cfg = json.load(open(ROOT / "models/hf/bge-reranker-v2-m3-complete/config.json"))
    su_cfg = json.load(open(ROOT / "models/recover_su_flan_t5_large_qwen30b_train1000_v3/config.json"))
    prov = [
        {"component": "Learned support-unit extractor (FLAN-T5-large fine-tuned, 'recover_su_flan_t5_large_qwen30b_train1000_v3')", "role": "historical prior system only",
         "trained_on": "2,696 benchmark questions (898 HotpotQA / 900 2Wiki / 898 MuSiQue from data/benchmarks/official_pilot/train1000, i.e. benchmark TRAIN splits) with Qwen3-30B-labelled targets; 300 dev; earlier raw splits carved from the benchmark DEV sets exist (reports/RECOVER_EXACT_REPRO_20260818_075224/04_DATA/learned_su/raw_splits)",
         "used_in_current_pipeline": "NO: ler_v2_runner.py, arms_v2_runner.py and uniform_v2_runner.py build HeuristicSupportUnitExtractor; no reference to LearnedSupportUnitExtractor in the LER-v2.0 code",
         "overlap_with_test_cohorts": f"train1000 training ids vs 4,500 test ids: {sum(v[1] for v in train1000.values())} (per dataset {train1000}); raw dev-set splits vs test ids: {overlap}",
         "checkpoint": str(ROOT / "models/recover_su_flan_t5_large_qwen30b_train1000_v3/model.safetensors"), "sha256": "7df13e2aa09c454c59d316494882d3e51a6a28bd190dcb1aaa568d36b3d1aec8",
         "dtype_or_quantization": su_cfg.get("torch_dtype", "unknown")},
        {"component": "google/flan-t5-large (base of the above)", "role": "historical", "trained_on": "public instruction tuning (vendor); not benchmark-specific here",
         "used_in_current_pipeline": "NO", "overlap_with_test_cohorts": "n/a", "checkpoint": str(ROOT / "models/hf/google_flan_t5_large/model.safetensors"),
         "sha256": "a9dd06ce490f139af36e9eb77dd3758b4fd07a08a73d5a1abe5ff2591e2d388e", "dtype_or_quantization": "float32 (vendor)"},
        {"component": "BAAI/bge-reranker-v2-m3 (cross-encoder)", "role": "CURRENT: backbone ranking (top-4) and LER conditioned ranking; search tool of every matched baseline",
         "trained_on": "vendor fine-tuning on bge-m3-data + Quora + FEVER train data (local model card README.md lines 333-337); bge-m3-data lists HotpotQA, NQ, TriviaQA, SQuAD, MS MARCO among others (external documentation snapshot in closure_report/); which HotpotQA split and whether any 2Wiki/MuSiQue question was used is NOT stated",
         "used_in_current_pipeline": "YES (never fine-tuned in this project)",
         "overlap_with_test_cohorts": "NOT RECOVERABLE from local records: the training archive (bge-m3-data.tar.gz) is not on the server; no local file lists its question ids",
         "checkpoint": str(ROOT / "models/hf/bge-reranker-v2-m3-complete/model.safetensors"), "sha256": "d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286",
         "dtype_or_quantization": f"{ce_cfg.get('torch_dtype')} weights; run in fp32 (ManualCrossEncoderReranker, max_length 512)"},
        {"component": "BAAI/bge-m3 (dense retriever)", "role": "CURRENT only in the corrected open-domain study (AV4); not loaded in the closed-pool pipeline",
         "trained_on": "same bge-m3-data (see above)", "used_in_current_pipeline": "open-domain pools only (AV4); historical runs loaded it without its tokenizer (scores uninformative)",
         "overlap_with_test_cohorts": "NOT RECOVERABLE (as above)", "checkpoint": str(ROOT / "models/hf/bge-m3-safetensors-complete/model.safetensors"),
         "sha256": "993b2248881724788dcab8c644a91dfd63584b6e5604ff2037cb5541e1e38e7e", "dtype_or_quantization": "float32 weights"},
        {"component": "gemma4:latest (Ollama; Gemma 4, 8.0B)", "role": "CURRENT primary reader (backbone and repair) and every baseline's reader", "trained_on": "vendor pretraining/instruction tuning (undisclosed here)",
         "used_in_current_pipeline": "YES", "overlap_with_test_cohorts": "NOT RECOVERABLE (vendor training data)", "checkpoint": "/home/jovyan/.ollama/models/blobs/sha256-4c27e0f5b5adf02ac956c7322bd2ee7636fe3f45a8512c9aba5385242cb6e09a",
         "sha256": "4c27e0f5b5adf02ac956c7322bd2ee7636fe3f45a8512c9aba5385242cb6e09a (GGUF blob); Ollama manifest digest c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb pinned by every run manifest",
         "dtype_or_quantization": "GGUF Q4_K_M (file_type 15), 7,996,157,674 parameters, context_length 131072; served num_ctx 32768"},
        {"component": "qwen3:30b (Ollama; Qwen3-30B-A3B)", "role": "CURRENT second reader (cohort 3) and judge", "trained_on": "vendor (undisclosed here)", "used_in_current_pipeline": "second-reader and judge studies only",
         "overlap_with_test_cohorts": "NOT RECOVERABLE", "checkpoint": "/home/jovyan/.ollama/models/blobs/sha256-58574f2e94b99fb9e4391408b57e5aeaaaec10f6384e9a699fc2cb43a5c8eabf",
         "sha256": "58574f2e94b99fb9e4391408b57e5aeaaaec10f6384e9a699fc2cb43a5c8eabf (GGUF blob); manifest digest ad815644918f0eaab341c12b67837cc6dd4562342cdaf118f83d5d554cb37226",
         "dtype_or_quantization": "GGUF Q4_K_M, 30.5B total / 3.3B active"},
        {"component": "Exposure registry (held-out cohort construction)", "role": "protocol", "trained_on": "n/a",
         "used_in_current_pipeline": "defines the test cohorts", "overlap_with_test_cohorts": f"test ids in the cascade exposure lists: {exp} (0 expected); the registry's PROVENANCE.md states the test questions are disjoint from every question used to develop or evaluate the method, but not from the dev-set carve used to train the prior system's extractor, which the pipeline does not use",
         "checkpoint": str(V.parent / "recover_untouched_test_v1/exposure_cascade/PROVENANCE.md"), "sha256": sha(V.parent / "recover_untouched_test_v1/exposure_cascade/PROVENANCE.md"), "dtype_or_quantization": "n/a"}]
    write_csv(REP / "1_matched_selection_levels.csv", lv); write_csv(REP / "1_matched_selection_contrasts.csv", ct)
    write_csv(REP / "2_execution_stability.csv", stab); write_csv(REP / "3_evidence_selection.csv", evid)
    write_csv(REP / "4_resources.csv", res); write_csv(REP / "5_provenance.csv", prov)
    write_json(REP / "sources.json", {"definition": __doc__, "sources": SOURCES, "timing_semantics": {
        "request_latency_s_sum_of_wall": "sum over requests of the client-side wall time of one /api/chat call (v2_common.Recorder); excludes cross-encoder time",
        "cross_encoder_seconds": "time of the cross-encoder scoring calls where recorded per row (backbone, main-evaluation LER arm, uniform runs, e4 baselines); NOT recorded per arm in arms_v2_runner executions (only arm wall time incl. selection)",
        "published 'Lat.' columns (RESULTS_SUMMARY.md, score files)": "request latency + cross-encoder seconds (score_full_v2.cost_sum)",
        "latency_incl_reranking_s": "request latency + cross-encoder seconds, where the latter is recorded"}})
    print(json.dumps({"levels": len(lv), "contrasts": len(ct), "stability": len(stab), "evidence": len(evid), "resources": len(res), "provenance": len(prov),
                      "stability_macro": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k not in ("note",)} for r in stab if r["cohort"] in ("102", "103")]}, indent=1))


if __name__ == "__main__":
    main()
