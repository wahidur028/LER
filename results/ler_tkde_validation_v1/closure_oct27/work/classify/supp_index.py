"""Supplement audit, part 1: every printed number in the supplement, and every stored result value under A and B.

numbers(tex)  -> one record per printed number: line, table label (if inside a table), section/subsection, whether the
                 location is historical (label ending -hist, a "Historical ..." subsection, or the development-phase
                 section), the printed string, its decimals, and the line text.
index()       -> {(source, key): (A value, B value)} over the archived alias-sensitivity outputs (existing = A,
                 aliases = B; tables_A/tables_B), aggregate files only: per-question files are excluded so that
                 printed numbers are matched to stored results, not to individual question scores.
"""
from __future__ import annotations
import csv, json, os, re
from collections import Counter
from pathlib import Path

V = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1")
O = V / "alias_sensitivity_v1/outputs"
PER_QUESTION = ("policy_scores", "confirmation_scores", "changed_scores", "evidence_transitions", "request_ledger", "_items",
                "per_question", "repair_outputs", "human_audit", "scores.csv", "run_log", "question_type_map", "reference_mapping")
NUM = re.compile(r"(?<![\w.\\{])([-+−]?\d{1,3}(?:(?:\{,\}|,)\d{3})+(?:\.\d+)?(?!\d)|[-+−]?\d+\.\d+|[-+−]?\d+)(?![\w}])")
SKIP_CMD = re.compile(r"\\(?:setlength|renewcommand|arraystretch|tabcolsep|hspace|vspace|label|ref|cite|includegraphics|"
                      r"cmidrule|multicolumn\{\d+\}|begin\{tabular\*?\}|textwidth|columnwidth|p\{|fontsize|footnotesize)")


def _numbers_old(tex: Path) -> list[dict]:
    out, label, in_tab, sec, sub, hist_sec = [], None, False, "", "", False
    subsub = ""
    row, cell = 0, 0
    for i, raw in enumerate(tex.read_text(encoding="utf-8").splitlines(), 1):
        line = re.split(r"(?<!\\)%", raw)[0]                                # strip comments, keep escaped \%
        if not line.strip(): continue
        m = re.search(r"\\section\{([^}]*)\}", line)
        if m: sec, sub, subsub = m.group(1), "", ""; hist_sec = "Historical development" in sec
        m = re.search(r"\\subsection\{([^}]*)\}", line)
        if m: sub, subsub = m.group(1), ""
        m = re.search(r"\\subsubsection\{([^}]*)\}", line)
        if m: subsub = m.group(1)
        if re.search(r"\\begin\{table", line): in_tab, label, row, cell = True, None, 0, 0
        m = re.search(r"\\label\{((?:tab|stab)[^}]*)\}", line)
        if m and in_tab: label = m.group(1)
        if re.search(r"\\end\{table", line): in_tab = False; continue
        clean = re.sub(r"\\(?:label|ref|cite|eqref|cref|Cref|url|href)\{[^}]*\}", " ", line)
        clean = re.sub(r"\\(?:setlength\{[^}]*\}\{[^}]*\}|renewcommand\{[^}]*\}\{[^}]*\}|hspace\{[^}]*\}|vspace\{[^}]*\})", " ", clean)
        clean = re.sub(r"p\{[0-9.]+\\(?:textwidth|columnwidth)\}|@\{[^}]*\}|\{[lrcp|@{}\s\\extracolsep\fill]*\}", " ", clean)
        clean = re.sub(r"\\multicolumn\{\d+\}|\\cmidrule(?:\([lr]+\))?\{\d+-\d+\}|\\fontsize\{[^}]*\}\{[^}]*\}", " ", clean)
        clean = re.sub(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{8,}\b", " ", clean)   # hashes (need a hex letter)
        clean = clean.replace("$-$", "-").replace("$+$", "+").replace("−", "-").replace("$\\pm$", " ").replace("{\\pm}", " ")
        amp = [mm.start() for mm in re.finditer(r"(?<!\\)&", clean)]
        for m in NUM.finditer(clean):
            s = m.group(1).replace("{,}", ",").replace("−", "-")
            c_here = cell + sum(1 for a_ in amp if a_ < m.start())
            core = s.replace(",", "").lstrip("+-")
            dec = len(core.split(".")[1]) if "." in core else 0
            hist = bool(label and "-hist" in label) or sub.startswith("Historical") or subsub.startswith("Historical") or hist_sec
            out.append({"line": i, "label": label if in_tab else "", "section": sec, "subsection": sub, "historical": hist,
                        "printed": s, "value": float(s.replace(",", "")), "dec": dec, "text": raw.strip()[:200],
                        "row": f"{label}#{row}" if in_tab else f"L{i}", "cell": c_here if in_tab else 0, "subsub": subsub})
        if in_tab:
            cell += len(amp)
            if "\\\\" in clean: row, cell = row + 1, 0
    return out


def _flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from _flat(v, f"{p}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from _flat(v, f"{p}[{i}]")
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        yield p, float(o)


def _csv(p: Path):
    rows = list(csv.DictReader(open(p, newline="", encoding="utf-8")))
    if not rows: return
    cols = list(rows[0])
    num = lambda x: re.fullmatch(r"[-+]?\d+(\.\d+)?(e[-+]?\d+)?", x or "") is not None
    ids = {"cohort", "block", "execution", "seed", "k", "penalty", "P", "pool_size", "position", "order_index", "budget", "unit", "replicates"}
    keycols = [c for c in cols if (c in ids or not all(num(r[c]) or r[c] == "" for r in rows)) and not any((r[c] or "").startswith("[") for r in rows)]
    seen = Counter()
    for r in rows:
        k = "|".join(f"{c}={r[c]}" for c in keycols); seen[k] += 1
        if seen[k] > 1: k = f"{k}|#{seen[k]}"
        for c in cols:
            if c not in keycols and num(r[c]): yield f"{k}::{c}", float(r[c])


def _leaves(p: Path):
    try:
        if p.suffix == ".json": yield from _flat(json.loads(p.read_text()))
        elif p.suffix == ".csv": yield from _csv(p)
    except Exception:
        return


def index() -> dict:
    """{(relpath, key): (A, B)} for files present in both trees."""
    pairs = []
    CRA = V / "common_reader_v1/analysis"; CRB = V / "common_reader_v1_alias_scoring/outputs/aliases/analysis"
    for a_root, b_root in ((O / "existing", O / "aliases"), (O / "tables_A", O / "tables_B"), (CRA, CRB)):
        for root, dirs, files in os.walk(a_root):
            if "logs" in root or "s17_inputs" in root: continue
            for fn in files:
                pa = Path(root) / fn
                if pa.is_symlink() or pa.suffix not in (".json", ".csv") or any(t in fn for t in PER_QUESTION): continue
                rel = pa.relative_to(a_root); pb = b_root / rel
                if pb.exists(): pairs.append((("cr:" if a_root == CRA else f"{a_root.name}:") + str(rel), pa, pb))
    idx = {}
    for name, pa, pb in pairs:
        A = dict(_leaves(pa)); B = dict(_leaves(pb))
        for k, a in A.items():
            if k in B: idx[(name, k)] = (a, B[k])
    return idx


import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("audit_inventory", str(Path(__file__).resolve().parent.parent / "inventory.py"))
_inv = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_inv)
numbers = _inv.numbers
