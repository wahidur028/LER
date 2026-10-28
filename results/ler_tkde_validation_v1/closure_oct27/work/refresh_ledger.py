"""Refresh the claim/issue ledger for the Oct-27 sources (closure item 5) and merge the citation checks.
Reads the Oct-26 ledger (48 rows), maps every 'L###' location to the Oct-27 line via a difflib line map, applies the
status updates established in this task, appends the new rows, and merges work/citations/agent_*.csv into
outputs/CITATION_LEDGER.csv (73 keys).  python refresh_ledger.py -> outputs/CLAIM_LEDGER.csv, outputs/CITATION_LEDGER.csv"""
import csv, difflib, glob, json, re
from pathlib import Path
from collections import Counter
C = Path(__file__).resolve().parent.parent; A = C.parent / "audit_v2_oct26"
old = {"main": A / "inputs/LER_manuscript_oct-26_V2.0.tex", "supp": A / "inputs/LER_supplementary_oct-26_V2.0.tex"}
new = {"main": C / "inputs/LER_manuscript_oct-27.tex", "supp": C / "inputs/LER_supplementary_oct-27_updated.tex"}
maps, unchanged = {}, {}
for d in old:
    o = old[d].read_text(encoding="utf-8").splitlines(); n = new[d].read_text(encoding="utf-8").splitlines(); m = {}; u = set()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, o, n, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1): m[i1 + k + 1] = j1 + k + 1; u.add(i1 + k + 1)
        else:
            for k in range(i1, i2): m[k + 1] = j1 + 1
    maps[d], unchanged[d] = m, u
labels = {d: {lab: i + 1 for i, l in enumerate(new[d].read_text(encoding="utf-8").splitlines()) for lab in re.findall(r"\\label\{(tab:[^}]+)\}", l)} for d in new}
def remap(loc):
    d = "main" if loc.startswith("main") else "supp"
    def f(mm):
        lo = int(mm.group(1)); hi = int(mm.group(2)) if mm.group(2) else None
        return f"L{maps[d].get(lo, lo)}" + (f"-{maps[d].get(hi, hi)}" if hi else "")
    out = re.sub(r"L(\d+)(?:-(\d+))?", f, loc)
    labs = re.findall(r"tab:[a-z0-9-]+", loc)
    if labs and not re.search(r"L\d+", out): out += " (" + ", ".join(f"{lab} L{labels[d].get(lab, '?')}" for lab in labs if lab in labels[d]) + ")"
    return out
def lines_unchanged(loc):
    d = "main" if loc.startswith("main") else "supp"; nums = [int(x) for x in re.findall(r"L(\d+)", loc)]
    if not nums: return ""
    rng = range(min(nums), max(nums) + 1); return "yes" if all(x in unchanged[d] for x in rng) else "no"
UPD = {  # id -> (status_oct27, verification_in_this_task, note_add)
 "C09": ("VERIFIED", "author fix confirmed; all 12 cells re-derived from AV2_AV3 rows via classAB rows_recovery.csv (visibility x outcome) — identical to A-1 replacement", "A-1 applied in Oct-27 source"),
 "C21": ("VERIFIED", "recomputed 2026-10-27 from FULL_V2/ablations_c101 (outputs/interaction_2wiki.json): -0.1033 [-0.1789, -0.0289]; identical under A and B", "B-2 closed; exploratory, unadjusted"),
 "C27": ("VERIFIED", "author fix confirmed (L2338, L2342 now 0.3070/0.3370/+0.0300 and 0.2974/0.3588/+0.0614 = audit recomputation)", "A-2 applied"),
 "C34": ("VERIFIED", "paragraph checked line by line against analyze_common_reader.py (sha 9741e47b…); intervals reproduced from the 54,000 tracked scored rows (outputs/two_stage_tracked.json): [0.0597, 0.0800] and [0.0166, 0.0354]", "B-1 closed; exploratory 5,000-rep analysis does not replace the primary"),
 "C39": ("VERIFIED", "recomputed 2026-10-27 from FULL_V2/ksweep_c102 rows (outputs/ksweep.json): 32/32 printed values match; 2,305 requests, all done_reason=stop, 0 errors, ledger reconciles", "B-3 closed"),
 "C40": ("VERIFIED", "recomputed 2026-10-27: tab:ranking-three-cohort(+contrasts, completion) 24/24 cells (outputs/ranking.json); tab:v2-costs/-cost-totals/-marginal + prose all cells (outputs/v2_costs.json); tab:aggregate + tab:e1 + prose 159 cells/contrasts (outputs/aggregate.json; Lat. = request latency + CE time)", "B-4 closed; tab_ablation_B/verification.json covered the 69/30 accuracy cells of the ranking tables only"),
 "C44": ("SEE CITATION_LEDGER", "73 cited keys checked against primary sources 2026-10-27 (outputs/CITATION_LEDGER.csv)", "B-5"),
 "C45": ("AUTHOR ACTION", "acknowledgment rewritten by the author (main L2227-2236): names ChatGPT and Claude Code, drafting + code/analysis assistance; no human-validation claim. Factual issue: it names an 'Impact Statement' that the manuscript does not contain. Tool/section attribution must still be confirmed by the author", "A-3 partially resolved"),
 "C46": ("RESOLVED IN WORKING COPY", "README §4 rewritten (uncommitted) to separate tracked / private-archive / clean-checkout-reproducible", "D-1"),
 "C47": ("VERIFIED (disclosed)", "supp L145-148 now states thinking text is not logged and that token counts and latencies include thinking; main tab:common-reader caption 'Output tokens include thinking'", "B-7 closed"),
 "C48": ("VERIFIED", "author fix confirmed (L949 53 / 27); all 24 cells of tab:v2-class-outcomes re-derived from classAB rows_recovery.csv", "A-4 applied"),
}
NEW = [
 ("C49", "supp sup:classab tab:classab-outcomes/-contrasts/-contributions + prose (L2985-3121)", "Class-A/B exploratory results", "as printed", "23 checks vs classAB_v2_oct26/values.json: all match (outputs/classab_cells_check.json)", "VERIFIED", "new 2026-10-27; values from the deterministic v2 package (three PYTHONHASHSEED runs identical)", "Class-B contrasts supported; Class-A and adjusted Class-B Append-four uncertain; no class interaction inferred"),
 ("C50", "main L1196-1224 (24.3%, 7.75%, 96.0%, Class-A/B sentences)", "overall gains across all 4,500 questions incl. both classes; 96.0% of the Append-two gain attributed to Class B (exploratory)", "as printed", "24.3% = complete-policy gain over all questions (C01); 96.0 = contributions share (values.json)", "VERIFIED", "new 2026-10-27", "wording keeps 24.3% as an all-question complete-policy gain, not Class-B-only or pure selection"),
 ("C51", "supp L3137-3139", "exclusion draw stream: strata by cohort then dataset (2Wiki, HotpotQA, MuSiQue), sorted ids", "as printed", "matches the order needed to reproduce the exclusion CIs in the Oct-26 audit (recompute_fp.py)", "VERIFIED", "new 2026-10-27", "D-3 closed"),
 ("C52", "main L1917-1919; supp L1877-1879; main tab:common-reader caption L1664-1666; supp S18 resource paragraph", "timing denominators: adapted-baseline 'recorded time' = request latency + logged CE time, omits LER reranking; CR policy time includes selection + CE", "as printed", "baseline recorded times reproduced (audit e4_qwen_ds.json); CR timing statements checked against analyze_common_reader.py; the two are stated separately, not equated", "VERIFIED", "re-read 2026-10-27", "D-2 closed"),
 ("C53", "main L2227-2236 Acknowledgment", "names an 'Impact Statement' section", "as printed", "no such section exists in the main manuscript (grep: only the acknowledgment mentions it)", "INCORRECT (factual)", "new 2026-10-27", "author action: delete 'Impact Statement,' or add the section; acknowledgment discussion otherwise deferred"),
 ("C54", "main L241-244 (STEC)", "STEC compresses evidence for final answer selection", "as printed", "see CITATION_LEDGER li2026stec", "SEE CITATION_LEDGER", "citation check 2026-10-27", "MANUAL_CORRECTIONS.txt was not supplied; the Oct-27 wording is the one checked"),
 ("C55", "references.bib bouchard2026escalation", "title 'Is Escalation Worth It? On the Depth of LLM Cascades' (changed from the Oct-26 title)", "as printed", "see CITATION_LEDGER bouchard2026escalation", "SEE CITATION_LEDGER", "citation check 2026-10-27", ""),
 ("C56", "main 'Supplement S#' pointers (25 sites)", "cross-document section numbers", "as printed", "all 25 pointers resolve to the matching Oct-27 supplement section (compiled aux: S1 impl, S3 heldout, S5 baselines, S6 qwen, S7 open domain, S8 audit, S9 context/four-policy/classab, S10 cost, S14 validation, S16 related, S17 penalty, S18 common reader)", "VERIFIED", "new 2026-10-27", ""),
 ("C57", "supp tab:cr-executions / tab:cr-populations / four-policy tables flagged STALE_A by the classifier (33 numbers)", "coincidental matches with variant-A values of other cells", "as printed", "all 33 reviewed: each equals the variant-B value of its own cell (tab_ablation_B B_display, classAB values.json, today's recomputations or the Oct-26 CR recomputation); 0 stale values remain", "VERIFIED", "classification 2026-10-27 (classify/supp_values.csv)", "Oct-26 run had 26 flags of which 5 were real (A-2); Oct-27: 0 real"),
 ("C58", "repository README.md L6-9, L136-170, L176", "every prediction committed / all tables rebuild offline", "as printed (HEAD)", "corrected text in the working copy; clean-copy offline run logged (repo/CLEAN_COPY_OFFLINE_LOG.txt)", "RESOLVED IN WORKING COPY", "2026-10-27", "uncommitted; author to review and commit"),
]
rows = list(csv.DictReader(open(A / "CLAIM_LEDGER.csv"))); out = []
for r in rows:
    loc27 = remap(r["location"]); st, ver, add = UPD.get(r["id"], (r["status"], "verified 2026-10-26; provenance unchanged" if lines_unchanged(r["location"]) != "no" else "verified 2026-10-26; source lines changed since — see note", ""))
    out.append({"id": r["id"], "location_oct26": r["location"], "location_oct27": loc27, "source_lines_unchanged": lines_unchanged(r["location"]), "claim": r["claim"], "printed": r["printed"], "recomputed": r["recomputed"],
                "status_oct26": r["status"], "status_oct27": st, "verification_in_this_task": ver, "evidence": r["evidence"], "note": (r["note"] + ("; " + add if add else ""))})
for n in NEW:
    out.append({"id": n[0], "location_oct26": "", "location_oct27": n[1], "source_lines_unchanged": "", "claim": n[2], "printed": n[3], "recomputed": n[4], "status_oct26": "", "status_oct27": n[5], "verification_in_this_task": n[6], "evidence": "", "note": n[7]})
# citations
cit = []
for f in sorted(glob.glob(str(C / "work/citations/agent_*.csv"))):
    cit += list(csv.DictReader(open(f, encoding="utf-8")))
inp = {r["key"]: r for r in json.load(open(C / "work/citations_input.json"))}
seen = {c["key"] for c in cit}
for k in sorted(inp):
    if k not in seen: cit.append({"key": k, "source_url_checked": "", "fetch_status": "not_checked", "identity_verdict": "UNVERIFIED", "field_discrepancies": "", "version_note": "", "claim_verdict": "not_checkable", "claim_evidence": "", "minimal_replacement": "", "notes": "no agent result"})
for c in cit:
    e = inp.get(c["key"], {}); c["bib_type"] = e.get("type", ""); c["bib_title"] = e.get("title", ""); c["bib_year"] = e.get("year", ""); c["citing_sites"] = len(e.get("citing_contexts", []))
cit.sort(key=lambda c: c["key"])
fields = ["key", "bib_type", "bib_title", "bib_year", "citing_sites", "source_url_checked", "fetch_status", "identity_verdict", "field_discrepancies", "version_note", "claim_verdict", "claim_evidence", "minimal_replacement", "notes"]
with open(C / "outputs/CITATION_LEDGER.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(cit)
idc = Counter(c["identity_verdict"] for c in cit); clc = Counter(c["claim_verdict"] for c in cit)
summary = f"{len(cit)} keys: identity {dict(idc)}; claims {dict(clc)}"
for r in out:
    if r["id"] == "C44": r["recomputed"] = summary; r["status_oct27"] = "VERIFIED (identity ok)" if idc.get("ok", 0) == len(cit) else f"DISCREPANCY ({idc.get('discrepancy', 0)} of {len(cit)} keys; {idc.get('UNVERIFIED', 0)} unverified; see CITATION_LEDGER.csv)"
    if r["id"] in ("C54", "C55"):
        k = "li2026stec" if r["id"] == "C54" else "bouchard2026escalation"; c = next((x for x in cit if x["key"] == k), None)
        if c: r["recomputed"] = f"identity={c['identity_verdict']}; claim={c['claim_verdict']}; {c['field_discrepancies'] or c['claim_evidence']}"[:400]; r["status_oct27"] = "VERIFIED" if c["identity_verdict"] == "ok" and c["claim_verdict"] == "accurate" else f"CHECK ({c['identity_verdict']}/{c['claim_verdict']})"
with open(C / "outputs/CLAIM_LEDGER.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), "ledger rows;", Counter(r["status_oct27"].split(" ")[0] for r in out)); print("citations:", summary)
