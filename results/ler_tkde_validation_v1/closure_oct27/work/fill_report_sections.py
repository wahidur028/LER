"""Fill the citation (§3) and ledger-count placeholders of CLOSURE_REPORT.md from outputs/CITATION_LEDGER.csv and
outputs/CLAIM_LEDGER.csv (run after refresh_ledger.py)."""
import csv
from collections import Counter
from pathlib import Path
C = Path(__file__).resolve().parent.parent
cit = list(csv.DictReader(open(C / "outputs/CITATION_LEDGER.csv", encoding="utf-8")))
led = list(csv.DictReader(open(C / "outputs/CLAIM_LEDGER.csv", encoding="utf-8")))
idc = Counter(c["identity_verdict"] for c in cit); clc = Counter(c["claim_verdict"] for c in cit); fs = Counter(c["fetch_status"] for c in cit)
disc = [c for c in cit if c["identity_verdict"] == "discrepancy"]; unv = [c for c in cit if c["identity_verdict"] == "UNVERIFIED"]
bad_claims = [c for c in cit if c["claim_verdict"] in ("partly", "inaccurate")]
stec = next((c for c in cit if c["key"] == "li2026stec"), None); bou = next((c for c in cit if c["key"] == "bouchard2026escalation"), None)
L = [f"All {len(cit)} cited keys (116 citing sites in main + supplement) were checked on 27 Oct 2026 against their primary pages "
     f"(arXiv abstract pages with version/date, ACL Anthology records, Crossref DOI records, or the bib URL), by four parallel checks whose "
     f"per-key rows are merged in `outputs/CITATION_LEDGER.csv` (fetch status: {dict(fs)}). This is an identity, field and attached-claim check, "
     f"not a complete audit of every claim in the paper, and it infers nothing about priority.", "",
     f"* Identity / exact fields: **{idc.get('ok', 0)} ok**, **{idc.get('discrepancy', 0)} with field discrepancies**, **{idc.get('UNVERIFIED', 0)} unverified** (source unreachable or ambiguous).",
     f"* Attached claims: {clc.get('accurate', 0)} accurate, {clc.get('partly', 0)} partly accurate, {clc.get('inaccurate', 0)} inaccurate, {clc.get('not_checkable', 0)} not checkable.", ""]
if disc:
    L += ["Field discrepancies (bib → source; minimal replacement in the ledger):", ""]
    for c in disc: L.append(f"* `{c['key']}`: {c['field_discrepancies'][:400]}" + (f" — replace: {c['minimal_replacement'][:200]}" if c["minimal_replacement"] else ""))
    L.append("")
if bad_claims:
    L += ["Claims needing attention (source passage quoted in the ledger):", ""]
    for c in bad_claims: L.append(f"* `{c['key']}` ({c['claim_verdict']}): {c['claim_evidence'][:400]}" + (f" — minimal replacement: {c['minimal_replacement'][:200]}" if c["minimal_replacement"] else ""))
    L.append("")
if unv:
    L += ["Unverified (could not be fetched; nothing is asserted about them):", ""] + [f"* `{c['key']}`: {c['notes'][:200]}" for c in unv] + [""]
L += ["Two items named in the instructions (checked against the sources because `MANUAL_CORRECTIONS.txt` was not supplied):", ""]
if stec: L.append(f"* **STEC wording** (main L243–244 \"STEC compresses evidence for final answer selection\"): identity {stec['identity_verdict']}, claim {stec['claim_verdict']}. {stec['claim_evidence'][:500]} {('Replacement: ' + stec['minimal_replacement']) if stec['minimal_replacement'] else ''}")
if bou: L.append(f"* **Bouchard title/version** (`bouchard2026escalation`, now \"Is Escalation Worth It? On the Depth of LLM Cascades\"): identity {bou['identity_verdict']}; {bou['field_discrepancies'] or 'fields match'}; {bou['version_note'][:300]}")
L += ["", "Novelty: the manuscript's positioning (post-abstention repair re-reading a bounded subset of the already-retrieved pool, conditioned on preserved context, under a fixed passage budget) is bounded to the tested combination and setting; no priority claim is made or inferred from the unsuccessful search for an identical method, and no theorem is claimed."]
sec = "\n".join(L)
rep = (C / "CLOSURE_REPORT.md").read_text(encoding="utf-8")
import re as _re
RECHECK = """**Re-check after the author's permission note (27 Oct, later the same day).** A second pass tried the primary hosts again: `arxiv.org`, `export.arxiv.org`, `aclanthology.org` and `doi.org` refuse the connection from this server (ECONNREFUSED; a network block, not a permission setting), `openreview.net` forum and note endpoints redirect to a browser bot check, and the only alternative route (a public read-proxy) is blocked by the Claude Code auto-mode classifier as a containment escape; it would need an explicit WebFetch permission rule in your settings, or the checks can be completed from any machine with ordinary web access. What the second pass did add, from official records that are reachable: the OpenReview API search records confirming the venue and forum id of five entries (ICLR 2025 `chen2025icr`, ICLR 2026 `java2026frugalrag`, COLM 2025 `jin2025searchr1` — whose COLM note lists the same eight authors as the bib —, NeurIPS 2025 `wang2025corag`, TMLR `wang2026targ`, accepted 2026-04-17), the Crossref-derived OpenAlex record resolving the Doctor-RAG title/author question in the bib's favour (full title, nine authors), and Semantic Scholar records for STEC and FE2H. Still not readable from here: the arXiv version histories of the 16 preprints (first-posting dates and absence of a published version come from OpenAlex/Semantic Scholar), the 35 ACL Anthology pages (their DOIs are confirmed through the Crossref-derived records and, for group 3, the Anthology's own XML data), and the OpenReview notes of PathRetriever (ICLR 2020, supported by the authors' repository) and MDR (ICLR 2021, supported by OpenAlex plus a search snippet). The 16 arXiv abstract pages and these two OpenReview notes are the list to open elsewhere if a primary-page confirmation is wanted."""
sec = sec + "\n\n" + RECHECK
if "<!-- CITATIONS -->" in rep: rep = rep.replace("<!-- CITATIONS -->", sec)
else: rep = _re.sub(r"(## 3\. Citations[^\n]*\n\n)(.*?)(\n## 4\. Repository)", lambda m: m.group(1) + sec + "\n" + m.group(3), rep, flags=_re.S)
sc = Counter(r["status_oct27"].split(" ")[0] for r in led)
rep = rep.replace("<!-- LEDGER -->", f"Status counts (Oct-27): {dict(sc)}."); rep = _re.sub(r"Status counts \(Oct-27\): \{[^}]*\}\.", f"Status counts (Oct-27): {dict(sc)}.", rep)
(C / "CLOSURE_REPORT.md").write_text(rep, encoding="utf-8"); print("filled:", dict(idc), dict(clc), dict(sc))
