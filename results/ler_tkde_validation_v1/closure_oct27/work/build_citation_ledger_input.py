"""Extract, for every cited key, the BibTeX entry fields and every citing sentence (file, line, text).
    python build_citation_ledger_input.py -> citations_input.json, citations_input.csv"""
import re, json, csv, sys
from pathlib import Path
C = Path(__file__).resolve().parent.parent
M = C / "inputs/LER_manuscript_oct-27.tex"; S = C / "inputs/LER_supplementary_oct-27_updated.tex"; B = C / "inputs/references.bib"
bib = B.read_text(encoding="utf-8")
entries = {}
for m in re.finditer(r'@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}', bib, re.S):
    typ, key, body = m.group(1), m.group(2), m.group(3)
    fields = {}
    for fm in re.finditer(r'(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|"[^"]*"|[^,\n]+)', body):
        fields[fm.group(1).lower()] = fm.group(2).strip().strip('{}').strip('"').strip()
    entries[key] = {"type": typ, **fields}
def sentences(path, tag):
    out = []
    lines = path.read_text(encoding="utf-8").splitlines()
    clean = [(l.split('%')[0] if not l.lstrip().startswith('%') else '') for l in lines]
    text = '\n'.join(clean)
    starts = [0]
    for l in clean: starts.append(starts[-1] + len(l) + 1)
    import bisect
    for cm in re.finditer(r'\\cite[tp]?\*?(?:\[[^\]]*\])?\{([^}]*)\}', text, re.S):
        i = bisect.bisect_right(starts, cm.start())
        for k in cm.group(1).split(','):
            k = k.strip()
            if k:
                ctx = ' '.join(x.strip() for x in clean[max(0, i-3):i+2])
                out.append((k, tag, i, ctx[:700]))
    return out
cites = sentences(M, "main") + sentences(S, "supp")
keys = sorted({k for k, *_ in cites})
rows = []
for k in keys:
    e = entries.get(k, {})
    rows.append({"key": k, "type": e.get("type", "MISSING"), "author": e.get("author", ""), "title": e.get("title", ""), "year": e.get("year", ""),
                 "venue": e.get("booktitle") or e.get("journal") or e.get("howpublished") or "", "eprint": e.get("eprint", ""), "doi": e.get("doi", ""),
                 "url": e.get("url", ""), "pages": e.get("pages", ""), "volume": e.get("volume", ""), "note": e.get("note", ""),
                 "citing_contexts": [{"file": t, "line": i, "text": c} for kk, t, i, c in cites if kk == k]})
json.dump(rows, open(C / "work/citations_input.json", "w"), indent=1, ensure_ascii=False)
with open(C / "work/citations_input.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["key", "type", "author", "title", "year", "venue", "eprint", "doi", "url", "pages", "n_citing_sites"])
    for r in rows: w.writerow([r["key"], r["type"], r["author"], r["title"], r["year"], r["venue"], r["eprint"], r["doi"], r["url"], r["pages"], len(r["citing_contexts"])])
print(len(rows), "keys;", sum(len(r["citing_contexts"]) for r in rows), "citing sites;", sum(1 for r in rows if r["type"] == "MISSING"), "missing")
