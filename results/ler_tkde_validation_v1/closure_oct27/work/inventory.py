"""Audit inventory of every printed number in a LaTeX file (method 1), with a second independent coverage method.

Fixes relative to the earlier supplement audit (alias_sensitivity_v1_variantB_supplement/supp_index.py):
  * numbers directly after \\pm (e.g. $0.5789\\pm0.0077$) were missed because the lookbehind rejected a preceding
    word character; the \\pm, \\times, \\approx, \\sim, \\le, \\ge commands are now replaced by spaces first;
  * a table label persisted after \\end{table}, so prose following a -hist table inherited "historical";
    labels now apply only inside their float.
Historical = inside a float whose label contains "-hist", or inside a (sub)section whose title starts with
"Historical", or inside the development-phase section.

    python inventory.py FILE.tex OUT.csv   -> one row per printed number + a coverage report on stderr
"""
from __future__ import annotations
import csv, re, sys
from pathlib import Path

NUM = re.compile(r"(?<![\w.\\])([-+−]?\d{1,3}(?:(?:\{,\}|,)\d{3})+(?:\.\d+)?(?!\d)|[-+−]?\d+\.\d+|[-+−]?\d+)(?![a-z_\d])")
CMDS = re.compile(r"\\(?:pm|times|approx|sim|le|ge|leq|geq|neq|ne|cdot|mid|to|rightarrow|leftarrow|dots|ldots|quad|qquad|,|;|!|:)\b|\\(?:pm|times|approx|sim)(?=[\d$(])")


def clean_line(raw: str) -> str:
    line = re.split(r"(?<!\\)%", raw)[0].replace("\\\\", " ")
    line = re.sub(r"\\(?:label|ref|cite|eqref|cref|Cref|url|href|path|texttt)\{[^}]*\}", " ", line)
    line = re.sub(r"\\(?:setlength\{[^}]*\}\{[^}]*\}|renewcommand\{[^}]*\}\{[^}]*\}|hspace\{[^}]*\}|vspace\{[^}]*\}|fontsize\{[^}]*\}\{[^}]*\})", " ", line)
    line = re.sub(r"p\{[0-9.]+\\(?:textwidth|columnwidth)\}|@\{[^}]*\}|\\multicolumn\{\d+\}|\\cmidrule(?:\([lr]+\))?\{\d+-\d+\}", " ", line)
    line = re.sub(r"\\begin\{tabular\*?\}\{[^}]*\}|\\begin\{tabular\*?\}", " ", line)
    line = re.sub(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{8,}\b", " ", line)             # hashes
    line = CMDS.sub(" ", line)
    line = line.replace("$-$", "-").replace("$+$", "+").replace("−", "-").replace("{\\pm}", " ").replace("\\pm", " ")
    line = re.sub(r"\\[A-Za-z]+\*?", " ", line)                                     # remaining commands
    return line


def numbers(tex: Path) -> list[dict]:
    out, in_tab, label, sec, sub, subsub, row, cell = [], False, None, "", "", "", 0, 0
    tikz = False
    for i, raw in enumerate(tex.read_text(encoding="utf-8").splitlines(), 1):
        if raw.lstrip().startswith("%"): continue
        src = re.split(r"(?<!\\)%", raw)[0]
        if re.search(r"\\begin\{tikzpicture\}", src): tikz = True
        if re.search(r"\\end\{tikzpicture\}", src): tikz = False; continue
        m = re.search(r"\\section\*?\{([^}]*)\}", src)
        if m: sec, sub, subsub = m.group(1), "", ""
        m = re.search(r"\\subsection\{([^}]*)\}", src)
        if m: sub, subsub = m.group(1), ""
        m = re.search(r"\\subsubsection\{([^}]*)\}", src)
        if m: subsub = m.group(1)
        if re.search(r"\\begin\{(table|figure|algorithm)", src): in_tab, label, row, cell = True, None, 0, 0
        m = re.search(r"\\label\{((?:tab|fig|alg)[^}]*)\}", src)
        if m and in_tab: label = m.group(1)
        if re.search(r"\\end\{(table|figure|algorithm)", src): in_tab, label = False, None; continue
        if tikz or re.search(r"\\(?:usepackage|documentclass|definecolor|node\[|draw\[|tikzpicture|newcommand|setlength|renewcommand)", src): continue
        clean = clean_line(src)
        amp = [mm.start() for mm in re.finditer(r"(?<!\\)&", clean)]
        hist = bool(in_tab and label and "-hist" in label) or sub.startswith("Historical") or subsub.startswith("Historical") or "Historical development" in sec
        for m in NUM.finditer(clean):
            s = m.group(1).replace("{,}", ",")
            core = s.replace(",", "").lstrip("+-")
            dec = len(core.split(".")[1]) if "." in core else 0
            out.append({"line": i, "label": label or "", "section": sec, "subsection": sub, "subsubsection": subsub, "historical": hist,
                        "in_table": in_tab, "printed": s, "value": float(s.replace(",", "")), "dec": dec,
                        "row": f"{label}#{row}" if in_tab else f"L{i}", "cell": cell + sum(1 for a in amp if a < m.start()) if in_tab else 0,
                        "text": src.strip()[:220]})
        if in_tab:
            cell += len(amp)
            if "\\\\" in clean or raw.rstrip().endswith("\\\\"): row, cell = row + 1, 0
    return out


def method2_decimals(tex: Path) -> list[tuple[int, str]]:
    """Independent coverage check: every decimal token on a non-comment, non-preamble line, found with a bare regex
    on the raw text (after stripping comments and hashes only)."""
    out = []; tikz = False
    for i, raw in enumerate(tex.read_text(encoding="utf-8").splitlines(), 1):
        if raw.lstrip().startswith("%"): continue
        src = re.split(r"(?<!\\)%", raw)[0]
        if "\\begin{tikzpicture}" in src: tikz = True
        if "\\end{tikzpicture}" in src: tikz = False; continue
        if tikz or re.search(r"\\(?:usepackage|documentclass|setlength|renewcommand|fontsize|definecolor)", src): continue
        src = re.sub(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{8,}\b", " ", src)
        src = re.sub(r"p\{[0-9.]+\\(?:textwidth|columnwidth)\}|\\begin\{tabular\*?\}\{[0-9.]+\\(?:textwidth|columnwidth)\}", " ", src)
        src = src.replace("{,}", ",")
        for m in re.finditer(r"(?<![\d,])\d{1,3}(?:,\d{3})+\.\d+|(?<![\d,.])\d+\.\d+", src): out.append((i, m.group(0).replace(",", "")))
    return out


def main() -> int:
    tex, out = Path(sys.argv[1]), Path(sys.argv[2])
    N = numbers(tex)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(N[0])); w.writeheader(); w.writerows(N)
    m2 = method2_decimals(tex)
    have = {(n["line"], n["printed"].replace(",", "").lstrip("+-")) for n in N}
    missing = [(l, s) for l, s in m2 if (l, s) not in have and (l, s.lstrip("0")) not in have]
    sys.stderr.write(f"{tex.name}: method1 numbers={len(N)} (decimals={sum(n['dec'] > 0 for n in N)}, historical={sum(n['historical'] for n in N)}); "
                     f"method2 decimals={len(m2)}; decimals found by method2 but not method1={len(missing)}\n")
    for l, s in missing[:40]: sys.stderr.write(f"  L{l} {s}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
