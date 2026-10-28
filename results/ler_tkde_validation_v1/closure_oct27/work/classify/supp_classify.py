"""Supplement audit, part 2: classify every printed supplement number against variant A (single 2Wiki answer) and
variant B (official aliases and demonyms), both under the primary normaliser unless the stored path is an
official-scorer field (then the pair is C and D).

Matching is restricted to each table's (or text subsection's) own source files. A number matches a stored value when
the stored value, rounded to the printed decimals (or x100 for percentages), equals the printed number. Status:
  UPDATED_B     printed = B and B != A at print precision (already replaced in the supplement)
  STALE_A       printed = A and B != A: replacement = B at the printed precision
  UNCHANGED     printed = A = B at print precision
  AMBIGUOUS     candidate paths disagree (left for manual mapping; never auto-replaced)
  UNMATCHED     no stored or derived value matches (derived figure, text count, or not from these outputs)
  HISTORICAL    historical audit figure (label -hist, a "Historical ..." subsection or the development-phase
                section): keeps its original scoring; not matched
Derived values added to the index: E1 cohort means, sample SDs (n-1) and sums; confirmation three-block means.

    python supp_classify.py   -> supp_values.csv, supp_summary.json
"""
from __future__ import annotations
import csv, json, statistics
from collections import Counter, defaultdict
from pathlib import Path

import supp_index as S

HERE = Path(__file__).resolve().parent
import os
TEX = Path(os.environ.get("CLOSURE_SUPP_TEX", "/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/manuscript/LER_supplementary_oct-27_updated.tex"))
E1 = ["existing:E1/", "derived:E1", "derived:rate|existing:E1/", "derived:per-trigger|existing:E1/", "derived:diff|existing:E1/"]
AB = ["existing:E5/ablations_c101/"]
CONF = ["existing:E7/review_closure_v1/confirm/", "derived:confirm", "derived:tab_ablation_verified"]
PQ = "existing:E3a/root/reports/ler_tkde_validation_v1/AV6/post_queue/"
FP = ["existing:E2/four_policy/analysis/", "derived:csv-cohort-mean|existing:E2/", "derived:csv-cohort-sd|existing:E2/"]
CTX = ["existing:E5/context/", "existing:E7/review_closure_v1/context_policies/", "derived:rate|existing:E5/context/", "derived:diff|existing:E5/context/"]
S17 = ["tables_A:s17_results/"]
EXCL = ["tables_A:exclusion_results/"]
CRS = ["cr:"]
TABLE_SOURCES = {
    "tab:cr-accuracy": CRS, "tab:cr-populations": CRS, "tab:cr-executions": CRS, "tab:cr-resources": CRS,
    **{t: E1 for t in ("tab:v2-overall", "tab:v2-datasets", "tab:v2-contrasts", "tab:v2-taxonomy", "tab:v2-taxonomy-ds", "tab:v2-admissions",
                       "tab:v2-class-outcomes", "tab:v2-filter", "tab:v2-mechanism", "tab:v2-costs", "tab:v2-cost-totals", "tab:v2-marginal")},
    "tab:v2-visibility": E1 + [PQ + "visibility"], "tab:visibility-outcomes": E1 + [PQ + "visibility"],
    "tab:dataset-wholepool-contrasts": E1 + [PQ + "ler_minus_pool_per_dataset"],
    "tab:ranking-three-cohort": AB + CONF + ["existing:E7/review_closure_v1/closure_report/"],
    "tab:ranking-three-cohort-contrasts": AB + CONF + ["existing:E7/review_closure_v1/closure_report/"],
    "tab:ablfull": AB, "tab:ablfull-resources": AB, "tab:abldeltas": AB,
    **{t: ["existing:E7/review_closure_v1/mechanism/", PQ + "four_arm"] + AB for t in ("tab:factorial", "tab:factorial-dataset", "tab:factorial-dataset-contrasts")},
    "tab:qtype": [PQ + "question_types"], "tab:qtype-scores": [PQ + "question_types"],
    "tab:ksweep": ["existing:E5/ksweep_c102/"] + AB,
    "tab:e4ds": ["existing:E5/e4/", "derived:rate|existing:E5/e4/", "derived:diff|existing:E5/e4/"], "tab:e4cost": ["existing:E5/e4/"],
    "tab:qwends": ["existing:E5/qwen_c103/", "derived:rate|existing:E5/qwen_c103/", "derived:diff|existing:E5/qwen_c103/"],
    "tab:e3tax": ["existing:E6/"], "tab:e3ds": ["existing:E6/", "derived:rate|existing:E6/", "derived:diff|existing:E6/"],
    **{t: ["existing:E5/judge/"] for t in ("tab:judgematrix", "tab:judgefn", "tab:judgeexact")},
    **{t: FP for t in ("tab:four-policy-accuracy", "tab:four-policy-aggregate", "tab:four-policy-cohort-contrasts", "tab:four-policy-datasets",
                       "tab:four-policy-dataset-contrasts", "tab:four-policy-outcomes", "tab:four-policy-resources", "tab:four-policy-timing",
                       "tab:four-policy-full-cost", "tab:four-policy-profiles")},
    "tab:question-type-sensitivity": EXCL,
    **{t: CTX for t in ("tab:window", "tab:constraints", "tab:position", "tab:ksweepclean", "tab:aggregate", "tab:e1")},
    "tab:conditional-expansion": ["existing:E7/review_closure_v1/conditional_top8_analysis/", "existing:E7/review_closure_v1/closure_report/"],
    "tab:conditional-expansion-contrasts": ["existing:E7/review_closure_v1/conditional_top8_analysis/", "existing:E7/review_closure_v1/closure_report/"],
    **{t: S17 for t in ("tab:penalty-coverage", "tab:penalty-full", "tab:penalty-excluded", "tab:penalty-p2")},
}
SUB_SOURCES = {
    "Design and reader contract": CRS, "Scoring and statistical analysis": CRS, "Accuracy, execution variation and answer changes": CRS,
    "Resource accounting and serving conditions": CRS, "Validation and retained records": CRS,
    "Passage-faithful re-evaluation: scores and admissions": E1, "New admissions and exploratory evidence-class outcomes": E1,
    "Passage-level taxonomy and visibility": E1 + [PQ + "visibility"], "Selection-level mechanism diagnostic": E1,
    "Earlier ranking comparison across three cohorts": AB + CONF, "Complete ablation": AB + ["existing:E7/review_closure_v1/mechanism/", PQ + "four_arm"],
    "Question-type results": [PQ + "question_types"], "Development-fixed budget and its replication": ["existing:E5/ksweep_c102/"] + AB,
    "Primary passage-faithful matched comparison": ["existing:E5/e4/"], "Search-o1 protocol and execution checks": ["existing:E5/e4/"],
    "THOR protocol and execution checks": ["existing:E5/e4/"],
    ("Second-reader study", "Primary passage-faithful evaluation"): ["existing:E5/qwen_c103/"],
    ("Model-judge audit", "Primary passage-faithful evaluation"): ["existing:E5/judge/"],
    "Primary passage-faithful protocol and results": ["existing:E6/"],
    "Complete four-policy matched-selection comparison": FP + EXCL + S17,
    "Separate uniform initial-context audit": CTX, "Paired uniform top-eight comparison": CTX,
    "Earlier three-policy conditional-expansion execution": ["existing:E7/review_closure_v1/conditional_top8_analysis/", "existing:E7/review_closure_v1/closure_report/"] + CONF,
    "Passage-faithful matched costs": E1, "Context budget as shipped": CTX, "Aggregate cost on 300 questions": CTX + ["existing:E5/e4/"],
    "Error-penalty analysis": S17, "Retrospective acceptance sensitivity": S17 + E1,
}


def derived(idx: dict) -> dict:
    out = {}
    e1 = defaultdict(dict)
    for (f, k), v in idx.items():
        if f.startswith("existing:E1/cohort10") and f.endswith("scores.json"): e1[k][f] = v
    for k, d in e1.items():
        if len(d) == 3:
            A = [x[0] for x in d.values()]; B = [x[1] for x in d.values()]
            out[("derived:E1-mean", k)] = (statistics.fmean(A), statistics.fmean(B))
            out[("derived:E1-sd", k)] = (statistics.stdev(A), statistics.stdev(B))
            out[("derived:E1-sum", k)] = (sum(A), sum(B))
    bl = defaultdict(dict)
    for (f, k), v in idx.items():
        if f.endswith("confirm/confirmation_comparison.json") and "/per_block/" in k:
            pre, rest = k.split("/per_block/", 1); b, tail = rest.split("/", 1); bl[(pre, tail)][b] = v
    for (pre, tail), d in bl.items():
        if len(d) == 3:
            out[("derived:confirm-blockmean", f"{pre}/per_block/*/{tail}")] = (statistics.fmean(x[0] for x in d.values()), statistics.fmean(x[1] for x in d.values()))
    # generic derivations inside one file (same structure under A and B)
    files = defaultdict(dict)
    for (f, k), v in idx.items(): files[f][k] = v
    for f, d in files.items():
        for k, v in d.items():
            # abstention rates: .../abstentions / .../n, per_dataset_abstentions/ds / per_dataset_n/ds
            if k.endswith("/abstentions") and k[:-len("abstentions")] + "n" in d:
                q = d[k[:-len("abstentions")] + "n"]; out[(f"derived:rate|{f}", k)] = (v[0] / q[0], v[1] / q[1])
            if "/per_dataset_abstentions/" in k:
                q = d.get(k.replace("per_dataset_abstentions", "per_dataset_n"))
                if q: out[(f"derived:rate|{f}", k)] = (v[0] / q[0], v[1] / q[1])
            # per-trigger costs: costs/per_arm_on_triggers/ARM/x / triggers
            if "/costs/per_arm_on_triggers/" in k and "/triggers" in d:
                q = d["/triggers"]; out[(f"derived:per-trigger|{f}", k)] = (v[0] / q[0], v[1] / q[1])
            # per-dataset policy differences
            for a_, b_ in (("/end_to_end/LER/project", "/end_to_end/BACKBONE/project"), ("/end_to_end/LER/project", "/end_to_end/POOL/project"),
                           ("/end_to_end/POOL/project", "/end_to_end/BACKBONE/project"), ("/end_to_end/project", "/backbone_end_to_end/project"),
                           ("/end_to_end/LER/official", "/end_to_end/BACKBONE/official"), ("/end_to_end/official", "/backbone_end_to_end/official")):
                if k.startswith(a_ + "/"):
                    q = d.get(b_ + k[len(a_):])
                    if q: out[(f"derived:diff|{f}", f"{k} - {b_}")] = (v[0] - q[0], v[1] - q[1])
    # CSV cohort rows: mean and sample SD over the three cohorts, per other key
    import re as _re
    grp = defaultdict(dict)
    for (f, k), v in idx.items():
        m = _re.match(r"(.*?)cohort=(10[123])(.*)", k)
        if f.endswith(".csv") and m: grp[(f, m.group(1) + "cohort=*" + m.group(3))][m.group(2)] = v
    for (f, k), d in grp.items():
        if len(d) == 3:
            A = [x[0] for x in d.values()]; B = [x[1] for x in d.values()]
            out[("derived:csv-cohort-mean|" + f, k)] = (statistics.fmean(A), statistics.fmean(B))
            out[("derived:csv-cohort-sd|" + f, k)] = (statistics.stdev(A), statistics.stdev(B))
    # verified tab:ablation / ranking values (tab_ablation_B/verify_tab_ablation_B.py, checked against the raw records)
    tv = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1_variantB_main/tab_ablation_B/tab_ablation_B_values.csv")
    for r in csv.DictReader(open(tv)):
        out[("derived:tab_ablation_verified", r["cell"])] = (float(r["A_recomputed"]), float(r["B_unrounded"]))
    return out


def rnd(x: float, d: int) -> float: return float(f"{x:.{d}f}")


def fmt_like(printed: str, x: float, d: int) -> str:
    s = f"{abs(x):,.{d}f}" if "," in printed else f"{abs(x):.{d}f}"
    if x < 0 and rnd(x, d) != 0: return "-" + s
    return ("+" + s) if printed.startswith("+") else s


def sources_for(n: dict) -> list[str] | None:
    if n["label"]: return TABLE_SOURCES.get(n["label"])
    return SUB_SOURCES.get((n["section"], n["subsection"])) or SUB_SOURCES.get(n["subsection"])


def main() -> int:
    N = S.numbers(TEX); idx = S.index(); idx.update(derived(idx))
    by_file = defaultdict(list)
    for (f, k), v in idx.items(): by_file[f].append((k, v))
    def parent_field(f, k):
        """Record = file + the first two path levels (a cohort's contrast, an arm, a CSV row); field = the rest."""
        if "::" in k: rk, fld = k.split("::", 1); return (f, rk), fld
        parts = [x for x in k.split("/") if x]; cut = min(2, len(parts) - 1)
        return (f, "/".join(parts[:cut])), "/".join(parts[cut:])

    C = {}                                   # number index -> candidates
    for i, n in enumerate(N):
        if n["historical"] or (n["dec"] == 0 and abs(n["value"]) < 20 and not (n["label"] and n["label"] in TABLE_SOURCES)): continue
        src = sources_for(n); files = [f for f in by_file if (src is None or any(f.startswith(p) for p in src))]
        v, d = n["value"], n["dec"]; cands = []
        for f in files:
            for k, (a, b) in by_file[f]:
                for scale in ((1, 100) if d <= 2 else (1,)):
                    A_, B_ = a * scale, b * scale; ra, rb = rnd(A_, d), rnd(B_, d)
                    if ra == v or rb == v: cands.append((f, k, scale, A_, B_, ra, rb))
        C[i] = cands
    # structural weights: shared record (parent) within a row, shared field within a table column
    rowp, colf = defaultdict(Counter), defaultdict(Counter)
    for i, cands in C.items():
        if not cands: continue
        n = N[i]; ps = {parent_field(c[0], c[1])[0] for c in cands}; fs = {parent_field(c[0], c[1])[1] for c in cands}
        for p_ in ps: rowp[n["row"]][p_] += 1 / len(ps)
        if n["label"]:
            for f_ in fs: colf[(n["label"], n["cell"])][f_] += 1 / len(fs)

    rows = []
    for i, n in enumerate(N):
        base = {k: n[k] for k in ("line", "label", "section", "subsection", "historical", "printed", "text")}
        if n["historical"]:
            rows.append({**base, "status": "HISTORICAL", "replacement": "", "A": "", "B": "", "candidates": 0, "selected": 0, "b_options": 0, "source": "", "mapped": "", "support": ""}); continue
        src = sources_for(n); mapped = "restricted" if src else "unrestricted"
        if i not in C:
            rows.append({**base, "status": "SMALL_INT_NOT_CHECKED", "replacement": "", "A": "", "B": "", "candidates": 0, "selected": 0, "b_options": 0, "source": "", "mapped": mapped, "support": ""}); continue
        v, d, cands = n["value"], n["dec"], C[i]
        sel = cands
        if len(cands) > 1 and src is not None:
            pf = [parent_field(c[0], c[1]) for c in cands]
            own_p, own_f = 1 / len({x[0] for x in pf}), 1 / len({x[1] for x in pf})     # this number's own contribution
            def score(j):
                p_, f_ = pf[j]; s = rowp[n["row"]][p_] - own_p
                if n["label"]: s += colf[(n["label"], n["cell"])][f_] - own_f
                return round(s, 9)
            sc = [score(j) for j in range(len(cands))]; best = max(sc); sel = [c for c, s in zip(cands, sc) if s == best]
        st, rep, A, B = "UNMATCHED", "", "", ""
        if sel:
            stale = {c[6] for c in sel if c[5] == v and c[6] != v}
            upd = [c for c in sel if c[6] == v and c[5] != v]
            same = [c for c in sel if c[5] == v and c[6] == v]
            if stale and not upd and not same and len(stale) == 1:
                st = "STALE_A"; c = next(c for c in sel if c[5] == v); rep = fmt_like(n["printed"], c[4], d); A, B = c[3], c[4]
            elif upd and not stale and not same:
                st = "UPDATED_B"; c = upd[0]; A, B = c[3], c[4]
            elif same and not stale and not upd:
                st = "UNCHANGED"; c = same[0]; A, B = c[3], c[4]
            else:
                st = "AMBIGUOUS"; c = sel[0]; A, B = c[3], c[4]
                rep = "; ".join(sorted({fmt_like(n["printed"], x[4], d) for x in sel if x[5] == v}))
        if st == "UNMATCHED" and d == 0 and abs(v) < 20: st = "UNMATCHED_SMALL_INT"
        support = ""
        if sel and src is not None:
            p_, f_ = parent_field(sel[0][0], sel[0][1])
            rs = rowp[n["row"]][p_] - (1 / len({parent_field(x[0], x[1])[0] for x in cands}))
            cs = (colf[(n["label"], n["cell"])][f_] - (1 / len({parent_field(x[0], x[1])[1] for x in cands}))) if n["label"] else 0
            support = "row+col" if rs >= 0.99 and cs >= 0.99 else "row" if rs >= 0.99 else "col" if cs >= 0.99 else "none"
        b_opts = len({c[6] for c in cands if c[5] == v})                       # distinct B among all A-matching candidates
        rows.append({**base, "status": st, "replacement": rep, "A": A, "B": B, "candidates": len(cands), "selected": len(sel), "b_options": b_opts,
                     "source": " || ".join(sorted({f"{c[0]}:{c[1]}" + (" x100" if c[2] == 100 else "") for c in sel})[:3]), "mapped": mapped, "support": support})
    # ---- small integers in tables: accept only structurally supported data cells, never labels
    import re as _re
    for n, r in zip(N, rows):
        if r["status"] == "HISTORICAL" or not (n["dec"] == 0 and abs(n["value"]) < 20 and n["label"]): continue
        if r["status"] in ("SMALL_INT_NOT_CHECKED", "UNCHANGED"): continue
        label_like = n["cell"] < 2 or n["row"].endswith("#0") or _re.search(r"[A-Za-z=]\s?\$?\s?" + _re.escape(n["printed"].lstrip("+")) + r"(?!\d)", n["text"])
        if r["status"] in ("STALE_A", "UPDATED_B") and r["support"] in ("row+col", "row") and not label_like: continue
        r.update(status="SMALL_INT_NOT_CHECKED", replacement="", source="", support="label or unsupported small integer")
    OLD_TEXT = {}
    for r_ in csv.DictReader(open(Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1_variantB_supplement/supp_values.csv"))):
        OLD_TEXT.setdefault(int(r_["line"]), r_["text"])
    NEW_TEXT = {}
    for n in N: NEW_TEXT.setdefault(n["line"], n["text"])
    # ---- part 3: forced scoring-independent tables, constants, explicit overrides (supp_overrides.py)
    import supp_overrides as OV
    byf = defaultdict(dict)
    for (f_, k_), v_ in idx.items(): byf[f_][k_] = v_
    def g(f, k):
        """Exact key, or for CSV keys the unique row whose key contains every given part, same column."""
        if (f, k) in idx: return idx[(f, k)]
        if "::" in k:
            parts, col = k.split("::")[0].split("|"), k.split("::")[1]
            hit = [kk for kk in byf.get(f, {}) if kk.endswith("::" + col) and all(p_ in kk.split("::")[0].split("|") for p_ in parts)]
            if len(hit) == 1: return byf[f][hit[0]]
            raise KeyError(f"{f} :: {k} ({len(hit)} matches)")
        raise KeyError(f"{f} :: {k}")
    for n, r in zip(N, rows):
        if r["status"] == "HISTORICAL": continue
        if n["label"] in OV.INDEPENDENT_TABLES and r["status"] != "SMALL_INT_NOT_CHECKED":
            r.update(status="UNCHANGED_INDEPENDENT", replacement="", source="scoring-independent table", support="table rule")
        elif r["status"] in ("UNMATCHED", "AMBIGUOUS", "UNMATCHED_SMALL_INT"):
            if n["printed"] in OV.CONSTANT_VALUES: r.update(status="CONSTANT", replacement="", source="design constant or sample size", support="rule")
            elif n["line"] in OV.INDEPENDENT_LINES: r.update(status="UNCHANGED_INDEPENDENT", replacement="", source="scoring-independent passage", support="line rule")
    for n, r in zip(N, rows):
        if r["status"] == "HISTORICAL": continue
        if n["printed"] in OV.ALWAYS_CONSTANT: r.update(status="CONSTANT", replacement="", source="design level", support="rule")
        elif n["line"] in OV.FORCE_LINES and r["status"] != "SMALL_INT_NOT_CHECKED":
            r.update(status=OV.FORCE_LINES[n["line"]], replacement="", source="reviewed: metadata, constant or scoring-independent", support="reviewed line")
        elif n["label"] in OV.FORCE_CELLS and n["cell"] in OV.FORCE_CELLS[n["label"]]:
            r.update(status="UNCHANGED_INDEPENDENT", replacement="", source="scoring-independent column", support="reviewed cell")
    for n, r in zip(N, rows):
        if n["label"] == "tab:cr-accuracy" and n["cell"] in (1, 2) and r["status"] == "STALE_A":
            r.update(status="INTENTIONAL_A_COLUMN", replacement="", source="tab:cr-accuracy A columns (original references, shown on purpose)", support="table rule")
    cells = defaultdict(dict)
    for n in N:
        if n["label"] == "tab:aggregate": cells[n["line"]][n["cell"]] = n["printed"]
    applied, problems, text_changes = 0, [], []
    for line, printed, kind, fn, note in OV.OVERRIDES + OV.agg_rows(cells) + OV.table_rows(N):
        try: A_, B_ = fn(g)
        except KeyError as e: problems.append({"line": line, "printed": printed, "problem": f"source missing: {e}"}); continue
        if kind == "TEXT_CHANGE": text_changes.append({"line": line, "printed": printed, "A": A_, "B": B_, "change": note})
        near = [i for i, n in enumerate(N) if abs(n["line"] - line) <= 2 and n["printed"] == printed and not n["historical"]]
        best = min((abs(N[i]["line"] - line) for i in near), default=None)
        tg = [i for i in near if abs(N[i]["line"] - line) == best]
        if not tg:
            # V2.0: the printed A value may already have been replaced by B; look for the B display nearby
            dB = len(printed.replace(",", "").lstrip("+-").split(".")[1]) if "." in printed else 0
            bdisp = fmt_like(printed, B_, dB) if kind != "TEXT_CHANGE" else None
            nb = [i for i, n in enumerate(N) if abs(n["line"] - line) <= 3 and n["printed"] == bdisp and not n["historical"]] if bdisp else []
            if nb:
                for i in nb: rows[i].update(status="UPDATED_B", replacement="", A=A_, B=B_, source="explicit: " + note, support="explicit")
                applied += 1; continue
            # V2.0 line drift: locate the old line's text (earlier audit inventory) in the new file by similarity
            import difflib
            old_text = OLD_TEXT.get(line)
            if old_text:
                best, bl = 0.0, None
                for ln, tx in NEW_TEXT.items():
                    r_ = difflib.SequenceMatcher(None, old_text[:80], tx[:80]).ratio()
                    if r_ > best: best, bl = r_, ln
                if best >= 0.55:
                    na = [i for i, n in enumerate(N) if abs(n["line"] - bl) <= 1 and n["printed"] == printed and not n["historical"]]
                    nb = [i for i, n in enumerate(N) if abs(n["line"] - bl) <= 1 and n["printed"] == bdisp and not n["historical"]] if bdisp else []
                    if na and kind != "TEXT_CHANGE":
                        d_ = N[na[0]]["dec"]; st_ = "STALE_A" if rnd(B_, d_) != N[na[0]]["value"] else "UNCHANGED"
                        for i in na: rows[i].update(status=st_, replacement=fmt_like(printed, B_, d_) if st_ == "STALE_A" else "", A=A_, B=B_, source="explicit (re-keyed to L%d): " % bl + note, support="explicit")
                        applied += 1; continue
                    if nb:
                        for i in nb: rows[i].update(status="UPDATED_B", replacement="", A=A_, B=B_, source="explicit (re-keyed to L%d): " % bl + note, support="explicit")
                        applied += 1; continue
                    if kind != "TEXT_CHANGE": problems.append({"line": line, "printed": printed, "problem": f"re-keyed to L{bl} (sim {best:.2f}) but neither A nor B display there", "new_text": NEW_TEXT[bl][:100]})
                    continue
            if kind != "TEXT_CHANGE": problems.append({"line": line, "printed": printed, "problem": "neither A nor B display found near this line"})
            continue
        d, v = N[tg[0]]["dec"], N[tg[0]]["value"]
        if rnd(A_, d) == v: st = "STALE_A" if rnd(B_, d) != v else "UNCHANGED"
        elif rnd(B_, d) == v: st = "UPDATED_B"
        else: st = "OVERRIDE_MISMATCH"; problems.append({"line": line, "printed": printed, "problem": f"A={A_} B={B_} reproduce neither"})
        for i in tg:
            rows[i].update(status=st, replacement=fmt_like(printed, B_, d) if st == "STALE_A" else "", A=A_, B=B_, source="explicit: " + note, support="explicit")
        applied += 1
    (HERE / "supp_override_log.json").write_text(json.dumps({"applied": applied, "problems": problems, "text_changes": text_changes}, indent=1, default=str))
    print("overrides applied", applied, "problems", len(problems), "text changes", len(text_changes))
    with open(HERE / "supp_values.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ = {"numbers": len(rows), "status": dict(Counter(r["status"] for r in rows)),
            "by_label": {lab: dict(Counter(r["status"] for r in rows if (r["label"] or f"text:{r['subsection']}") == lab))
                         for lab in dict.fromkeys(r["label"] or f"text:{r['subsection']}" for r in rows)}}
    (HERE / "supp_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ["status"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
