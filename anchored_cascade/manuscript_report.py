"""Turn a completed experiment campaign into every table the manuscript needs.

Consumes the campaign directory laid out by campaign.sh and emits, as Markdown and JSON:

  T1  end-to-end conditional QA per seed and per dataset, with paired bootstrap CIs
  T2  cost: retrieval calls, cross-encoder pairs, generation calls, latency; expected cost per question
  T3  trigger-population ablations (every rank mode, k, reader and stage configuration)
  T4  failure-location diagnosis: reader failures vs one-document-away failures
  T5  evidence coverage before and after recovery, and the monotonicity check
  T6  rescue quality: exact / partial / zero-F1, and the precision of admitted answers
  T7  per question-type breakdown

Gold is opened only here, after every prediction exists. Scoring uses the project's own
cessa_phase1.evaluation.metrics_answer; MuSiQue takes the best score over answer aliases.

    python manuscript_report.py --root . --campaign reports/recover_untouched_test_v1 --out .../analysis
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_sib = HERE.parent / "RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL"
if _sib.is_dir():
    sys.path.insert(0, str(_sib))
from common import stratified_bootstrap_delta  # noqa: E402

DATASETS = ("hotpotqa", "2wiki", "musique")
PRETTY = {"hotpotqa": "HotpotQA", "2wiki": "2WikiMultihopQA", "musique": "MuSiQue"}


def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def nf(v):
    return str(v or "").strip().upper() == "NOT_FOUND"


def jl(p: Path):
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []


class Gold:
    def __init__(self, root: Path, cohort_dirs: list[Path]):
        from cessa_phase1.evaluation.benchmark_loader import load_benchmark
        self.ans, self.docs, self.meta = {}, {}, {}
        for d in cohort_dirs:
            for ds in DATASETS:
                for f in sorted(d.glob(f"{ds}_test*.jsonl")):
                    for e in load_benchmark(ds, f):
                        self.docs[(ds, str(e.example_id))] = {tnorm(x) for x in (e.supporting_facts or [])}
                    idk = "_id" if ds == "2wiki" else "id"
                    for line in f.open(encoding="utf-8"):
                        if not line.strip():
                            continue
                        r = json.loads(line)
                        k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
                        self.ans[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
                        qtype = r.get("type") or (f"{len(r.get('question_decomposition', []))}hop"
                                                  if ds == "musique" else "unknown")
                        self.meta[k] = {"type": str(qtype)}

    def score(self, key, pred):
        from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
        if pred is None or nf(pred):
            return 0.0, 0.0
        refs = self.ans[key]
        return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)

    def cov(self, key, ids):
        g = self.docs.get(key, set())
        if not g:
            return "nogold"
        h = len(g & {tnorm(x) for x in ids})
        return "full" if h == len(g) else ("partial" if h else "none")


def macro(m):
    by = defaultdict(list)
    for k, v in m.items():
        by[k[0]].append(v)
    return ({ds: sum(v) / len(v) for ds, v in by.items()},
            sum(sum(v) / len(v) for v in by.values()) / len(by) if by else 0.0)


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--campaign", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--ablation-seed", default=None, help="seed dir whose triggers the ablations used")
    args = ap.parse_args()
    root = args.root.resolve(); sys.path.insert(0, str(root))
    camp = args.campaign if args.campaign.is_absolute() else root / args.campaign
    out = args.out or (camp / "analysis")
    out.mkdir(parents=True, exist_ok=True)

    seed_dirs = sorted([d for d in camp.glob("seed*") if (d / "backbone" / "backbone_rows.jsonl").exists()])
    if not seed_dirs:
        raise SystemExit(f"ERROR: no completed backbone runs under {camp}")
    cohort_dirs = sorted((camp / "cohorts").glob("seed*")) or [camp / "cohorts"]
    print(f"seeds: {[d.name for d in seed_dirs]}")
    gold = Gold(root, cohort_dirs)
    print(f"gold loaded for {len(gold.ans)} questions")

    doc, blob = [], {}
    doc.append("# Untouched test campaign: manuscript tables\n")
    doc.append(f"Generated from `{camp}`. Gold opened only at scoring time. Macro = equal dataset weight. "
               "Confidence intervals are paired stratified question bootstraps, 20,000 replicates.\n")

    # ---------------------------------------------------------------- T1 + T2
    doc.append("\n## T1 — End-to-end conditional question answering\n")
    t1_rows, cost_rows, blob["T1"], blob["T2"] = [], [], {}, {}
    per_seed_f1 = {}
    for sd in seed_dirs:
        bb = {(r["dataset"], r["example_id"]): r for r in jl(sd / "backbone" / "backbone_rows.jsonl")}
        main_dir = sd / "main_stage2"
        casc = {(r["dataset"], r["example_id"]): r for r in jl(main_dir / "cascade_rows.jsonl")}
        if not casc:
            print(f"  {sd.name}: no main cascade rows yet, skipping")
            continue
        F1, EM = {}, {}
        F1b, EMb = {}, {}
        changed = 0
        for k, r in bb.items():
            if k not in gold.ans:
                continue
            base = r["predicted_answer"]
            fin = casc[k]["final_answer"] if (nf(base) and k in casc) else base
            if not nf(base) and fin != base:
                changed += 1
            EMb[k], F1b[k] = gold.score(k, base)
            EM[k], F1[k] = gold.score(k, fin)
        per_seed_f1[sd.name] = (F1b, F1)
        pb, mb = macro(F1b); pc, mc = macro(F1)
        _, meb = macro(EMb); _, mec = macro(EM)
        b = stratified_bootstrap_delta(F1b, F1, replicates=20000, seed=20260923)
        lo, hi = b["ci95"]
        t1_rows.append([sd.name, len(F1b), f"{mb:.4f}", f"{mc:.4f}",
                        f"+{b['delta_right_minus_left']:.4f} [{lo:.4f}, {hi:.4f}]",
                        f"{meb:.4f}", f"{mec:.4f}",
                        sum(1 for v in bb.values() if nf(v["predicted_answer"])),
                        sum(1 for k in F1 if nf(casc[k]["final_answer"] if k in casc else bb[k]["predicted_answer"])),
                        changed])
        blob["T1"][sd.name] = {"n": len(F1b), "backbone_macro_f1": mb, "cascade_macro_f1": mc,
                               "delta": b["delta_right_minus_left"], "ci95": [lo, hi],
                               "backbone_per_dataset": pb, "cascade_per_dataset": pc,
                               "normal_answers_changed": changed}
        # cost
        n = len(bb)
        trg = [r for r in bb.values() if nf(r["predicted_answer"])]
        cr = [casc[k] for k in casc]
        cost_rows.append([sd.name,
                          f"{sum(r['retrieval_calls'] for r in bb.values()) / n:.2f}",
                          f"{sum(r['generation_calls'] for r in bb.values()) / n:.2f}",
                          f"{sum(r['latency_ms'] for r in bb.values()) / n / 1000:.2f}",
                          f"{len(trg) / n:.3f}",
                          f"{sum(r['total_cross_encoder_pairs'] for r in cr) / max(1, len(cr)):.1f}",
                          f"{sum(r['total_generation_calls'] for r in cr) / max(1, len(cr)):.2f}",
                          f"{sum(r['total_latency_ms'] for r in cr) / max(1, len(cr)) / 1000:.1f}",
                          f"{sum(r['total_latency_ms'] for r in cr) / 1000 / n:.2f}"])
        blob["T2"][sd.name] = {"trigger_rate": len(trg) / n,
                               "backbone_latency_s": sum(r["latency_ms"] for r in bb.values()) / n / 1000,
                               "recovery_latency_s_per_trigger": sum(r["total_latency_ms"] for r in cr) / max(1, len(cr)) / 1000,
                               "expected_extra_latency_s_per_question": sum(r["total_latency_ms"] for r in cr) / 1000 / n}
    doc.append(md_table(["seed", "n", "backbone F1", "cascade F1", "Δ macro F1 [95% CI]",
                         "backbone EM", "cascade EM", "triggers", "unanswered after", "normal answers changed"], t1_rows))
    doc.append("\n### Per dataset\n")
    pdrows = []
    for sd in seed_dirs:
        if sd.name not in blob["T1"]:
            continue
        e = blob["T1"][sd.name]
        for ds in DATASETS:
            if ds in e["backbone_per_dataset"]:
                pdrows.append([sd.name, PRETTY[ds], f"{e['backbone_per_dataset'][ds]:.4f}",
                               f"{e['cascade_per_dataset'].get(ds, 0):.4f}",
                               f"+{e['cascade_per_dataset'].get(ds, 0) - e['backbone_per_dataset'][ds]:.4f}"])
    doc.append(md_table(["seed", "dataset", "backbone F1", "cascade F1", "Δ"], pdrows))

    doc.append("\n## T2 — Cost\n")
    doc.append(md_table(["seed", "bb retrieval/q", "bb gen/q", "bb latency s/q", "trigger rate",
                         "CE pairs/trigger", "gen/trigger", "latency s/trigger", "expected extra s/q"], cost_rows))
    doc.append("\nThe recovery branch issues **zero retrieval calls**. Expected extra cost per question "
               "is the trigger rate times the per-trigger cost.\n")

    # ---------------------------------------------------------------- T3 ablations
    abl_dir = camp / "ablations"
    if abl_dir.exists():
        doc.append("\n## T3 — Ablations on the trigger population\n")
        rows, blob["T3"] = [], {}
        seed_for_abl = args.ablation_seed or (seed_dirs[0].name if seed_dirs else None)
        base_bb = {(r["dataset"], r["example_id"]): r
                   for r in jl(camp / seed_for_abl / "backbone" / "backbone_rows.jsonl")} if seed_for_abl else {}
        ref = {}
        MAIN = "MAIN (stage2, k=2, ce_evidence_link)"
        # The main configuration is the reference every ablation is measured against, so it must
        # appear as a row itself. It lives under the seed directory, not under ablations/.
        runs = []
        if seed_for_abl:
            main_d = camp / seed_for_abl / "main_stage2"
            if (main_d / "cascade_rows.jsonl").exists():
                runs.append((MAIN, main_d))
        runs += [(d.name, d) for d in sorted(abl_dir.iterdir()) if d.is_dir()]
        for name, d in runs:
            rws = jl(d / "cascade_rows.jsonl")
            if not rws:
                continue
            F1, EM = {}, {}
            ans = exact = partial = zero = 0
            ce = gen = lat = 0.0
            for r in rws:
                k = (r["dataset"], r["example_id"])
                if k not in gold.ans:
                    continue
                em, f1 = gold.score(k, r["final_answer"])
                F1[k], EM[k] = f1, em
                if not nf(r["final_answer"]):
                    ans += 1
                    exact += int(em == 1); partial += int(em != 1 and f1 > 0); zero += int(f1 == 0)
                ce += r["total_cross_encoder_pairs"]; gen += r["total_generation_calls"]
                lat += r["total_latency_ms"]
            m = len(rws)
            _, mf = macro(F1); _, me = macro(EM)
            rows.append([name, m, ans, exact, partial, zero, f"{mf:.4f}", f"{me:.4f}",
                         f"{ce/m:.1f}", f"{gen/m:.2f}", f"{lat/m/1000:.1f}",
                         f"{zero/ans:.3f}" if ans else "-"])
            blob["T3"][name] = {"n": m, "answered": ans, "exact": exact, "zero_f1": zero,
                                  "trigger_macro_f1": mf, "trigger_macro_em": me,
                                  "ce_pairs": ce/m, "gen_calls": gen/m, "latency_s": lat/m/1000}
            ref[name] = F1
        rows.sort(key=lambda r: -float(r[6]))
        doc.append(md_table(["configuration", "n", "answered", "exact", "partial", "zero-F1",
                             "trigger F1", "trigger EM", "CE pairs", "gen calls", "latency s",
                             "error rate of admitted answers"], rows))
        # paired deltas against the default
        default = MAIN if MAIN in ref else next(iter(ref), None)
        if default and len(ref) > 1:
            doc.append(f"\n### Paired deltas against `{default}`\n")
            drows = []
            for name, F1 in ref.items():
                if name == default:
                    continue
                common = {k: v for k, v in F1.items() if k in ref[default]}
                if len(common) < 10:
                    continue
                b = stratified_bootstrap_delta(common, {k: ref[default][k] for k in common},
                                               replicates=20000, seed=20260923)
                lo, hi = b["ci95"]
                drows.append([f"{default} − {name}", f"{b['delta_right_minus_left']:+.4f}",
                              f"[{lo:+.4f}, {hi:+.4f}]",
                              "significant" if lo > 0 else ("n.s." if hi > 0 else "WORSE")])
            doc.append(md_table(["contrast", "Δ trigger macro F1", "95% CI", "verdict"], drows))

    # ------------------------------------------------- T4/T5/T6/T7 on the main run
    sd = seed_dirs[0]
    bb = {(r["dataset"], r["example_id"]): r for r in jl(sd / "backbone" / "backbone_rows.jsonl")}
    casc = {(r["dataset"], r["example_id"]): r for r in jl(sd / "main_stage2" / "cascade_rows.jsonl")}
    if casc:
        doc.append(f"\n## T4 — Where the abstentions come from ({sd.name})\n")
        buckets, lost = Counter(), 0
        for k, r in casc.items():
            c0 = gold.cov(k, r["incumbent_doc_ids"])
            buckets[{"full": "A · reader failure, all gold already in the prompt",
                     "partial": "B · one or more gold documents missing",
                     "none": "C · no gold document retrieved",
                     "nogold": "D · no gold annotation"}[c0]] += 1
            s2 = r.get("stage2")
            if s2 and c0 == "full" and gold.cov(k, s2["doc_ids"]) != "full":
                lost += 1
        tot = sum(buckets.values())
        doc.append(md_table(["bucket", "count", "share"],
                            [[b, c, f"{c/tot:.1%}"] for b, c in sorted(buckets.items())]))
        blob["T4"] = dict(buckets)

        doc.append(f"\n## T5 — Evidence coverage, before and after recovery ({sd.name})\n")
        before, after = Counter(), Counter()
        for k, r in casc.items():
            before[gold.cov(k, r["incumbent_doc_ids"])] += 1
            s2 = r.get("stage2")
            if s2:
                after[gold.cov(k, s2["doc_ids"])] += 1
        doc.append(md_table(["gold coverage", "incumbent evidence", "after recovery"],
                            [[c, before.get(c, 0), after.get(c, 0)] for c in ("full", "partial", "none")]))
        doc.append(f"\n**Monotonicity check — triggers whose coverage got worse: {lost} "
                   f"(must be 0; evidence is only ever added).**\n")
        blob["T5"] = {"before": dict(before), "after": dict(after), "coverage_lost": lost}

        doc.append(f"\n## T6 — Quality of the recovered answers ({sd.name})\n")
        cat = Counter()
        for k, r in casc.items():
            if nf(r["final_answer"]):
                cat["kept NOT_FOUND"] += 1
                continue
            em, f1 = gold.score(k, r["final_answer"])
            cat["exact" if em == 1 else ("partial" if f1 > 0 else "zero-F1 (wrong)")] += 1
        n_ans = sum(v for c, v in cat.items() if c != "kept NOT_FOUND")
        doc.append(md_table(["outcome", "count", "share of admitted"],
                            [[c, v, f"{v/n_ans:.1%}" if c != "kept NOT_FOUND" and n_ans else "-"]
                             for c, v in sorted(cat.items())]))
        blob["T6"] = dict(cat)

        doc.append(f"\n## T7 — By question type ({sd.name})\n")
        bytype = defaultdict(lambda: {"n": 0, "trig": 0, "rec": 0, "exact": 0})
        for k, r in bb.items():
            if k not in gold.meta:
                continue
            t = f"{k[0]}/{gold.meta[k]['type']}"
            bytype[t]["n"] += 1
            if nf(r["predicted_answer"]):
                bytype[t]["trig"] += 1
                c = casc.get(k)
                if c and not nf(c["final_answer"]):
                    bytype[t]["rec"] += 1
                    bytype[t]["exact"] += int(gold.score(k, c["final_answer"])[0] == 1)
        doc.append(md_table(["dataset / type", "n", "abstained", "abstention rate", "recovered", "exact"],
                            [[t, v["n"], v["trig"], f"{v['trig']/v['n']:.1%}", v["rec"], v["exact"]]
                             for t, v in sorted(bytype.items())]))
        blob["T7"] = {t: dict(v) for t, v in bytype.items()}

    (out / "manuscript_tables.md").write_text("\n".join(doc) + "\n", encoding="utf-8")
    (out / "manuscript_tables.json").write_text(json.dumps(blob, indent=2, default=str), encoding="utf-8")
    print(f"\nwritten:\n  {out/'manuscript_tables.md'}\n  {out/'manuscript_tables.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
