"""AV0 + AV1 static verification for the TKDE validation campaign (CPU only, no model inference).

Reproduces, from stored predictions and inputs, each audit observation listed in
GPT_Feedback/editonal_experimnts.md section 2.2, plus the issues found while re-reading the code.
Every count printed here is computed from the historical rows; nothing is modified.

Outputs (under reports/ler_tkde_validation_v1/):
  AV0/AV0_INPUT_MANIFEST.json      inputs, SHA-256, recorded-vs-observed hashes, server/repo presence
  AV1/AV1_CASE_LEDGER.csv          one row per historical trigger (cohorts 101-103)
  AV1/av1_counts.json              every aggregate the reports quote
  AV1/av1_open_domain.json         union-corpus construction and sparse-first fusion evidence

    python tkde_validation/av01_audit.py --root /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")
SEEDS = (101, 102, 103)
CLIP = 1800          # GroundedReader.max_chars_per_doc
READER_MAX_DOCS = 8  # GroundedReader.max_docs default (historical)


# ---- the three normalisations that coexist in the historical code -------------------------------
def tnorm(t):        # hop_completion.tnorm / cascade_runner bymap / manuscript_report gold
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()

def lnorm(t):        # direct_and_rerank_baselines._ev_key (backbone dedup)
    return str(t or "").strip().lower()

def rnorm(t):        # reader._norm (grounding / quote check)
    t = str(t or "").lower().strip(); t = re.sub(r"\b(a|an|the)\b", " ", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()

def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
def jl(p): return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def question_options(question):  # verbatim copy of reader.question_options
    q = str(question).strip().rstrip("?")
    m = re.search(r",\s*(.+?)\s+or\s+(.+)$", q)
    if not m:
        m = re.search(r"\b(?:between|either)\s+(.+?)\s+(?:and|or)\s+(.+)$", q)
    if not m: return []
    a, b = m.group(1).strip(" \"'"), m.group(2).strip(" \"'")
    return [a, b] if 1 <= len(a.split()) <= 12 and 1 <= len(b.split()) <= 12 else []


class Q:
    """One question: passages exactly as the pipeline loader built them, plus passage-level gold."""
    __slots__ = ("ds", "qid", "question", "passages", "gold_idx", "gold_titles_loader", "answers")


def load_cohort(root: Path, files: list[tuple[str, Path]]) -> dict:
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    out = {}
    for ds, f in files:
        raw = {}
        for line in f.open(encoding="utf-8"):
            if not line.strip(): continue
            r = json.loads(line); raw[str(r.get("_id") or r.get("id"))] = r
        for e in load_benchmark(ds, f):
            r = raw[str(e.example_id)]
            q = Q(); q.ds, q.qid, q.question = ds, str(e.example_id), e.question
            q.passages = [(i, str(d.source_doc_id), str(d.text), str(d.evidence_id)) for i, d in enumerate(e.context_docs)]
            q.gold_titles_loader = [str(x) for x in (e.supporting_facts or [])]
            q.answers = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
            gold = set()
            if ds == "musique":
                for i, p in enumerate(r.get("paragraphs", [])):
                    if p.get("is_supporting"): gold.add(i)
            else:
                sf = r["supporting_facts"]
                if isinstance(sf, str): sf = json.loads(sf)
                titles = sf["title"] if isinstance(sf, dict) else [x[0] for x in sf]
                ts = {lnorm(t) for t in titles}
                # passage-level gold = every passage carrying a supporting title (ambiguous if >1)
                for i, ti, _, _ in q.passages:
                    if lnorm(ti) in ts: gold.add(i)
            q.gold_idx = gold
            out[(ds, q.qid)] = q
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root)); sys.path.insert(0, str(root / "RECOVER_ANCHORED_CASCADE_V1"))
    U = root / "reports/recover_untouched_test_v1"; E = root / "reports/experiments"
    OUT = root / "reports/ler_tkde_validation_v1"
    counts: dict = {}

    # =========================================================================== AV0: inputs
    man = json.loads((U / "cohorts/cohort_manifest.json").read_text())
    inputs = {"cohort_files": [], "other_inputs": []}
    cohort_files = {}
    for s in SEEDS:
        cohort_files[s] = []
        for ds in DATASETS:
            rel = f"reports/recover_untouched_test_v1/cohorts/seed{s}/{ds}_test500_seed{s}.jsonl"
            p = root / rel; cohort_files[s].append((ds, p))
            rec = man["files"].get(rel, {})
            obs = sha256(p) if p.exists() else None
            inputs["cohort_files"].append({"path": rel, "present_on_server": p.exists(),
                "recorded_sha256": rec.get("sha256"), "observed_sha256": obs,
                "hash_status": ("MATCH" if obs and obs == rec.get("sha256") else "MISMATCH" if obs else "MISSING"),
                "recorded_n": rec.get("n"), "observed_n": sum(1 for l in p.open() if l.strip()) if p.exists() else None,
                "in_public_repo": False, "repo_substitute": "data/heldout_cohorts/ id lists + recorded SHA-256"})
    for rel in [f"reports/experiments/e4_cohort/{ds}_e4.jsonl" for ds in DATASETS] + \
               [f"reports/experiments/e3_backbone_P{P}/corpus_{ds}.jsonl" for P in (20, 50) for ds in DATASETS] + \
               [f"reports/recover_untouched_test_v1/exposure_cascade/exposure_{ds}.txt" for ds in DATASETS]:
        p = root / rel
        inputs["other_inputs"].append({"path": rel, "present_on_server": p.exists(),
                                       "sha256": sha256(p) if p.exists() else None,
                                       "lines": sum(1 for l in p.open(encoding="utf-8") if l.strip()) if p.exists() else None})

    # cohort disjointness + exposure overlap
    ids = {s: {ds: {json.loads(l).get("_id") or json.loads(l).get("id") for l in (U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl").open() if l.strip()} for ds in DATASETS} for s in SEEDS}
    expo = {ds: {l.strip() for l in (U / f"exposure_cascade/exposure_{ds}.txt").open() if l.strip()} for ds in DATASETS}
    inputs["disjointness"] = {f"{s1}-{s2}": {ds: len(ids[s1][ds] & ids[s2][ds]) for ds in DATASETS}
                              for i, s1 in enumerate(SEEDS) for s2 in SEEDS[i+1:]}
    inputs["exposure_overlap"] = {str(s): {ds: len(ids[s][ds] & expo[ds]) for ds in DATASETS} for s in SEEDS}
    (OUT / "AV0/AV0_INPUT_MANIFEST.json").write_text(json.dumps(inputs, indent=1))
    counts["av0_inputs"] = {"cohort_hash_status": Counter(x["hash_status"] for x in inputs["cohort_files"]),
                            "disjointness": inputs["disjointness"], "exposure_overlap": inputs["exposure_overlap"]}
    print("AV0 cohort hashes:", dict(counts["av0_inputs"]["cohort_hash_status"]),
          "| pairwise overlap:", inputs["disjointness"], "| exposure overlap:", inputs["exposure_overlap"])

    # =========================================================================== bookkeeping
    book = {}
    cohorts = {}
    for s in SEEDS:
        cohorts[s] = load_cohort(root, cohort_files[s])
        bb = jl(U / f"seed{s}/backbone/backbone_rows.jsonl")
        trig = jl(U / f"seed{s}/backbone/trigger_manifest.jsonl")
        casc = jl(U / f"seed{s}/main_stage2/cascade_rows.jsonl")
        bbk = Counter((r["dataset"], r["example_id"]) for r in bb)
        bb_nf = {(r["dataset"], r["example_id"]) for r in bb if nf(r["predicted_answer"])}
        tk = {(r["dataset"], r["example_id"]) for r in trig}
        ck = {(r["dataset"], r["example_id"]) for r in casc}
        book[s] = {"backbone_rows": len(bb), "backbone_dupes": sum(1 for v in bbk.values() if v > 1),
                   "backbone_missing_vs_cohort": len(set(cohorts[s]) - set(bbk)),
                   "backbone_NOT_FOUND": len(bb_nf), "trigger_manifest": len(tk),
                   "trigger_eq_backbone_NF": tk == bb_nf, "cascade_rows": len(casc), "cascade_eq_triggers": ck == tk,
                   "admitted": sum(1 for r in casc if not nf(r["final_answer"])),
                   "remaining": sum(1 for r in casc if nf(r["final_answer"]))}
    counts["bookkeeping"] = book
    tot = {k: sum(book[s][k] for s in SEEDS) for k in ("backbone_rows", "trigger_manifest", "admitted", "remaining")}
    counts["bookkeeping_totals"] = tot
    print("BOOKKEEPING per cohort:", {s: (b["backbone_rows"], b["trigger_manifest"], b["admitted"], b["remaining"], b["trigger_eq_backbone_NF"], b["cascade_eq_triggers"]) for s, b in book.items()}, "| totals", tot)

    # =========================================================================== AV1 ledger
    ledger = []
    agg = Counter()
    for s in SEEDS:
        bbmap = {(r["dataset"], r["example_id"]): r for r in jl(U / f"seed{s}/backbone/backbone_rows.jsonl")}
        for r in jl(U / f"seed{s}/main_stage2/cascade_rows.jsonl"):
            k = (r["dataset"], r["example_id"]); q = cohorts[s][k]; b = bbmap[k]
            P = q.passages; n = len(P)
            by_l, by_t = defaultdict(list), defaultdict(list)
            for i, ti, tx, _ in P:
                by_l[lnorm(ti)].append(i); by_t[tnorm(ti)].append(i)
            dup_l = sum(1 for v in by_l.values() if len(v) > 1)
            dup_t = sum(1 for v in by_t.values() if len(v) > 1)
            punct = sum(1 for v in by_t.values() if len({lnorm(P[i][1]) for i in v}) > 1)
            bb_dropped = n - len(by_l)                       # passages the backbone CE never scored
            inc = b["selected_doc_ids"]
            inc_missing = [t for t in inc if tnorm(t) not in by_t]
            inc_amb = [t for t in inc if len(by_t.get(tnorm(t), [])) > 1]
            # what the historical cascade actually used: bymap keeps the LAST passage per tnorm title
            hist_inc = [by_t[tnorm(t)][-1] for t in inc if tnorm(t) in by_t]
            inc_t = {tnorm(t) for t in inc}
            excluded_distinct = sum(len(by_t[t]) - 1 for t in inc_t if t in by_t)
            cls = "MISMATCH" if inc_missing else ("AMBIGUOUS" if inc_amb else "UNAMBIGUOUS_RECONSTRUCTION")
            # gold
            gold = q.gold_idx; gold_t = {tnorm(t) for t in q.gold_titles_loader}
            gold_title_amb = any(len(by_t.get(t, [])) > 1 for t in gold_t)
            gold_in_dedup_group = any(len(by_l[lnorm(P[i][1])]) > 1 for i in gold)
            # published (title-level) taxonomy, as manuscript_report computed it
            inc_tn = {tnorm(t) for t in inc}
            pool_tn = set(by_t)
            if gold_t and gold_t <= inc_tn: tax = "A"
            elif gold_t and gold_t <= pool_tn: tax = "B"
            else: tax = "C"
            missing_titles = len(gold_t - inc_tn)
            psi2_title = int(bool(gold_t) and gold_t <= pool_tn and missing_titles <= 2)
            # passage-level (true identity) using the cascade's historical incumbents
            hist_inc_set = set(hist_inc)
            miss_pass = len(gold - hist_inc_set)
            s2 = r.get("stage2") or {}
            admitted = not nf(r["final_answer"])
            row = {"cohort": s, "dataset": k[0], "example_id": k[1], "pool_n": n, "dup_lower_groups": dup_l,
                   "dup_tnorm_groups": dup_t, "punct_only_collisions": punct, "backbone_dedup_dropped": bb_dropped,
                   "incumbent_titles": "|".join(inc), "incumbent_ambiguous": len(inc_amb), "incumbent_missing": len(inc_missing),
                   "ledger_class": cls, "candidates_excluded_same_title": excluded_distinct,
                   "gold_passages": len(gold), "gold_title_ambiguous": int(gold_title_amb),
                   "gold_in_backbone_dedup_group": int(gold_in_dedup_group),
                   "taxonomy_title_level": tax, "gold_titles_missing_from_E0": missing_titles, "psi2_title": psi2_title,
                   "gold_passages_missing_from_hist_E0": miss_pass,
                   "admitted": int(admitted), "final_answer": r["final_answer"],
                   "reason": s2.get("reason", ""), "quote_found": s2.get("quote_found", ""), "grounded": s2.get("grounded", ""),
                   "added": "|".join(s2.get("added_doc_ids", []))}
            # ---- reader contract audit (admitted answers) ----
            if admitted and s2:
                ans = s2["answer"]; a = rnorm(ans); opts = question_options(q.question)
                row["answer_kind"] = ("yes_no" if a in {"yes", "no"} else
                                      "named_option" if any(a == rnorm(o) for o in opts) else "span")
                # reconstruct the texts the historical reader saw: incumbents via bymap(last), added by title
                cand = [p for p in P if tnorm(p[1]) not in inc_t]
                docs = [P[i] for i in hist_inc]
                add_amb = 0
                for t in s2.get("added_doc_ids", []):
                    m = [p for p in cand if p[1] == t]
                    if len(m) > 1: add_amb += 1
                    if m: docs.append(m[0])
                row["added_title_ambiguous"] = add_amb
                vis = " ".join(f"{p[1]} {p[2][:CLIP]}" for p in docs[:READER_MAX_DOCS])
                full = " ".join(f"{p[1]} {p[2]}" for p in docs[:READER_MAX_DOCS])
                row["any_doc_clipped"] = int(any(len(p[2]) > CLIP for p in docs[:READER_MAX_DOCS]))
                row["grounded_in_visible_text"] = int(row["answer_kind"] != "span" or a in rnorm(vis))
                row["grounded_in_full_text"] = int(row["answer_kind"] != "span" or a in rnorm(full))
                qn = rnorm(s2.get("quote", ""))
                row["quote_found_recomputed_visible"] = int(bool(qn) and (qn in rnorm(vis) or (len(qn) > 60 and qn[:60] in rnorm(vis))))
            ledger.append(row)
    # write ledger
    cols = sorted({c for r in ledger for c in r}, key=lambda c: list(ledger[0]).index(c) if c in ledger[0] else 999)
    with (OUT / "AV1/AV1_CASE_LEDGER.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in ledger]

    def tally(rows, pred): return sum(1 for r in rows if pred(r))
    L = ledger
    by_ds = lambda f: {ds: tally([r for r in L if r["dataset"] == ds], f) for ds in DATASETS}
    adm = [r for r in L if r["admitted"]]
    c = {
      "triggers": len(L),
      "ledger_class": dict(Counter(r["ledger_class"] for r in L)),
      "ledger_class_by_dataset": {ds: dict(Counter(r["ledger_class"] for r in L if r["dataset"] == ds)) for ds in DATASETS},
      "triggers_with_any_dup_tnorm_title_in_pool": tally(L, lambda r: r["dup_tnorm_groups"] > 0),
      "triggers_with_any_dup_tnorm_title_by_dataset": by_ds(lambda r: r["dup_tnorm_groups"] > 0),
      "triggers_with_any_dup_lower_title_in_pool": tally(L, lambda r: r["dup_lower_groups"] > 0),
      "triggers_with_punct_only_collision": tally(L, lambda r: r["punct_only_collisions"] > 0),
      "triggers_backbone_dedup_dropped_passages": tally(L, lambda r: r["backbone_dedup_dropped"] > 0),
      "passages_dropped_by_backbone_dedup_total": sum(r["backbone_dedup_dropped"] for r in L),
      "triggers_candidates_excluded_same_title": tally(L, lambda r: r["candidates_excluded_same_title"] > 0),
      "triggers_gold_title_ambiguous": tally(L, lambda r: r["gold_title_ambiguous"]),
      "triggers_gold_in_backbone_dedup_group": tally(L, lambda r: r["gold_in_backbone_dedup_group"]),
      "taxonomy_title_level": dict(Counter(r["taxonomy_title_level"] for r in L)),
      "psi2_title_level": tally(L, lambda r: r["psi2_title"]),
      "admitted": len(adm),
      "admitted_quote_found_false": tally(adm, lambda r: r["quote_found"] is False),
      "admitted_quote_found_false_by_kind": dict(Counter(r["answer_kind"] for r in adm if r["quote_found"] is False)),
      "admitted_by_kind": dict(Counter(r["answer_kind"] for r in adm)),
      "admitted_any_doc_clipped": tally(adm, lambda r: r.get("any_doc_clipped")),
      "admitted_grounded_full_not_visible": tally(adm, lambda r: r.get("grounded_in_full_text") and not r.get("grounded_in_visible_text")),
      "admitted_added_title_ambiguous": tally(adm, lambda r: r.get("added_title_ambiguous", 0) > 0),
      "admitted_reason": dict(Counter(r["reason"] for r in adm)),
    }
    counts["av1_ledger"] = c
    print("\nAV1 LEDGER:", json.dumps(c, indent=1, default=str))

    # =========================================================================== oracle arm
    orc = jl(U / "ablations/rank_oracle/cascade_rows.jsonl") if (U / "ablations/rank_oracle/cascade_rows.jsonl").exists() else []
    if orc:
        q101 = cohorts[101]
        added_n = Counter(len((r.get("stage2") or {}).get("added_doc_ids", [])) for r in orc)
        full_after = 0; need_more = 0
        for r in orc:
            k = (r["dataset"], r["example_id"]); q = q101[k]
            gt = {tnorm(t) for t in q.gold_titles_loader}
            after = {tnorm(t) for t in (r.get("stage2") or {}).get("doc_ids", [])}
            before = {tnorm(t) for t in r["incumbent_doc_ids"]}
            if gt and gt <= after: full_after += 1
            if len(gt - before) > 2: need_more += 1
        counts["oracle"] = {"rows": len(orc), "added_count_distribution": dict(added_n),
                            "full_gold_coverage_after": full_after, "triggers_missing_more_than_2_gold_titles": need_more}
        print("\nORACLE:", counts["oracle"])
    else:
        print("\nORACLE: rows not found at", U / "ablations/rank_oracle")

    # =========================================================================== judge (E5)
    J = jl(E / "e5_judge/judgements.jsonl")
    jc = Counter((("exact" if r["benchmark_em"] == 1 else "zero" if r["benchmark_f1"] == 0 else "partial"), r["judge_correct"]) for r in J)
    counts["judge"] = {"n": len(J), "judge_correct": dict(Counter(r["judge_correct"] for r in J)),
                       "matrix": {f"{a}|{b}": v for (a, b), v in jc.items()},
                       "claimed_5.4pct_numerator": jc[("zero", "no")], "all_judge_incorrect": sum(v for (a, b), v in jc.items() if b == "no")}
    print("\nJUDGE:", counts["judge"])

    # the judge and annotation items used a GLOBAL title->text map over the whole cohort file
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    glob_text = {}
    for ds, f in cohort_files[101]:
        for e in load_benchmark(ds, f):
            for d in e.context_docs:
                glob_text[(ds, tnorm(d.source_doc_id))] = str(d.text)
    casc101 = {(r["dataset"], r["example_id"]): r for r in jl(U / "seed101/main_stage2/cascade_rows.jsonl")}
    led101 = {(r["dataset"], r["example_id"]): r for r in L if r["cohort"] == 101}
    def reader_seen_docs(k):
        q = cohorts[101][k]; P = q.passages; r = casc101[k]
        by_t = defaultdict(list)
        for p in P: by_t[tnorm(p[1])].append(p)
        inc = [by_t[tnorm(t)][-1] for t in r["incumbent_doc_ids"] if tnorm(t) in by_t]
        inc_t = {tnorm(t) for t in r["incumbent_doc_ids"]}
        cand = [p for p in P if tnorm(p[1]) not in inc_t]
        add = []
        for t in (r.get("stage2") or {}).get("added_doc_ids", []):
            m = [p for p in cand if p[1] == t]
            if m: add.append(m[0])
        return inc + add
    judge_text_mismatch = 0
    for jr in J:
        k = (jr["dataset"], str(jr["example_id"])); seen = reader_seen_docs(k)
        if any(glob_text.get((k[0], tnorm(p[1]))) != p[2] for p in seen): judge_text_mismatch += 1
    counts["judge"]["items_where_judge_saw_a_different_passage_text"] = judge_text_mismatch

    # annotation items (141)
    items = json.load(open(E / "e5_judge/human_annotation/items_with_text.json"))["items"]
    key = {row["item_id"]: row for row in csv.DictReader(open(E / "e5_judge/human_annotation/key.csv"))}
    it_mis = it_quote_bad = it_quote_ok_reader = 0; bad_ids = []
    for it in items:
        kk = key[it["item_id"]]; k = (kk["dataset"], kk["example_id"]); seen = reader_seen_docs(k)
        shown = " ".join(f"{e['title']} {e['text']}" for e in it["evidence"])
        real = " ".join(f"{p[1]} {p[2]}" for p in seen)
        if [e["text"] for e in it["evidence"]] != [p[2] for p in seen]: it_mis += 1
        qq = rnorm((casc101[k].get("stage2") or {}).get("quote", ""))
        in_shown = bool(qq) and (qq in rnorm(shown) or (len(qq) > 60 and qq[:60] in rnorm(shown)))
        in_real = bool(qq) and (qq in rnorm(real) or (len(qq) > 60 and qq[:60] in rnorm(real)))
        if in_real and not in_shown: it_quote_bad += 1; bad_ids.append(it["item_id"])
        if in_real: it_quote_ok_reader += 1
    counts["annotation_items"] = {"n": len(items), "items_with_text_differing_from_reader_input": it_mis,
                                  "items_quote_found_in_reader_input_but_not_in_shown_evidence": it_quote_bad,
                                  "such_item_ids": bad_ids, "items_quote_found_in_reader_input": it_quote_ok_reader}
    print("ANNOTATION ITEMS:", counts["annotation_items"])

    # =========================================================================== cost arithmetic
    agg_cost = json.load(open(root / "reports/e11b_aggregate_cost.json")) if (root / "reports/e11b_aggregate_cost.json").exists() else None
    counts["cost"] = {"ler_tokens": 761493, "k16_tokens": 885511, "reduction_pct": round(100 * (1 - 761493 / 885511), 2),
                      "e11b_json_present": agg_cost is not None}
    print("\nCOST:", counts["cost"])

    # =========================================================================== cohort-102 two runs
    m102 = {(r["dataset"], r["example_id"]): r for r in jl(U / "seed102/main_stage2/cascade_rows.jsonl")}
    e6 = {(r["dataset"], r["example_id"]): r for r in jl(E / "e6_k2_seed102/cascade_rows.jsonl")}
    man_main = json.loads((U / "seed102/main_stage2/run_manifest.json").read_text())
    man_e6 = json.loads((E / "e6_k2_seed102/run_manifest.json").read_text())
    cfg_keys = ("rank_mode", "k_add", "reader", "retry", "verify", "stages", "link_first", "ollama_model", "seed")
    diff_ans = sum(1 for k in m102 if k in e6 and m102[k]["final_answer"] != e6[k]["final_answer"])
    diff_inc = sum(1 for k in m102 if k in e6 and m102[k]["incumbent_doc_ids"] != e6[k]["incumbent_doc_ids"])
    diff_add = sum(1 for k in m102 if k in e6 and (m102[k].get("stage2") or {}).get("added_doc_ids") != (e6[k].get("stage2") or {}).get("added_doc_ids"))
    counts["cohort102_two_runs"] = {"same_trigger_set": set(m102) == set(e6),
        "config_main": {x: man_main.get(x) for x in cfg_keys}, "config_e6": {x: man_e6.get(x) for x in cfg_keys},
        "admitted_main": sum(1 for r in m102.values() if not nf(r["final_answer"])),
        "admitted_e6": sum(1 for r in e6.values() if not nf(r["final_answer"])),
        "final_answer_differs": diff_ans, "incumbents_differ": diff_inc, "added_docs_differ": diff_add}
    print("\nCOHORT 102 TWO RUNS:", json.dumps(counts["cohort102_two_runs"], indent=1))

    (OUT / "AV1/av1_counts.json").write_text(json.dumps(counts, indent=1, default=str))
    print("\nwritten:", OUT / "AV1/av1_counts.json", "and AV1_CASE_LEDGER.csv,", "AV0_INPUT_MANIFEST.json")


if __name__ == "__main__":
    main()
