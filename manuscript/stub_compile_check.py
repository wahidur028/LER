"""Local LaTeX check for manuscript.tex and supplementary.tex where IEEEtran is not installed.

Replaces the IEEEtran class with a stubbed two-column article, swaps arrows.meta for the older arrows
library, uses the plain bibliography style, compiles in a scratch directory (pdflatex, bibtex, pdflatex
twice) and reports errors, undefined references or citations, and overfull boxes. Page counts from the
stub are NOT representative of IEEEtran: compile on Overleaf for length.

    python manuscript/stub_compile_check.py [--out /path/to/scratch]
"""
from __future__ import annotations
import argparse, re, shutil, subprocess, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUB = r"""\documentclass[10pt,twocolumn]{article}
\usepackage[margin=0.7in]{geometry}
\usepackage{float}
\newcommand{\IEEEcompsocitemizethanks}[1]{\footnote{#1}}
\newcommand{\IEEEcompsocthanksitem}{}
\newcommand{\IEEEtitleabstractindextext}[1]{#1}
\newcommand{\IEEEdisplaynontitleabstractindextext}{}
\newcommand{\IEEEpeerreviewmaketitle}{}
\newenvironment{IEEEkeywords}{\par\textbf{Keywords: }}{\par}
\newenvironment{algorithmic}[1][0]{\begin{list}{\arabic{enumi}:}{\usecounter{enumi}}}{\end{list}}
\newenvironment{algorithm}[1][t]{\begin{figure}[t]}{\end{figure}}
\newcommand{\Require}{\item[]\textbf{Require:} }
\newcommand{\Ensure}{\item[]\textbf{Ensure:} }
\newcommand{\State}{\item }
\newcommand{\Return}{\textbf{return} }
\newcommand{\Comment}[1]{\hfill\textit{// #1}}
\newcommand{\If}[1]{\item\textbf{if} #1 \textbf{then}}
\newcommand{\EndIf}{\item\textbf{end if}}
\newcommand{\ForAll}[1]{\item\textbf{for all} #1 \textbf{do}}
\newcommand{\EndFor}{\item\textbf{end for}}
"""


def stub(src: str) -> str:
    t = src.replace("\\documentclass[10pt,journal,compsoc]{IEEEtran}\n", STUB, 1)
    t = t.replace("\\usetikzlibrary{arrows.meta,positioning}\n\\usepackage{algorithm}\n\\usepackage{algpseudocode}\n",
                  "\\usetikzlibrary{arrows,positioning}\n", 1)
    return t.replace(">=Latex,", ">=latex',").replace("\\bibliographystyle{IEEEtran}", "\\bibliographystyle{plain}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", type=Path, default=None); a = ap.parse_args()
    out = a.out or Path(tempfile.mkdtemp(prefix="texcheck_")); out.mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "references.bib", out / "references.bib")
    ok = True
    for name in ("manuscript", "supplementary"):
        (out / f"{name}.tex").write_text(stub((HERE / f"{name}.tex").read_text()))
        run = lambda *c: subprocess.run(c, cwd=out, capture_output=True, text=True)
        run("pdflatex", "-interaction=nonstopmode", f"{name}.tex"); run("bibtex", name)
        run("pdflatex", "-interaction=nonstopmode", f"{name}.tex"); run("pdflatex", "-interaction=nonstopmode", f"{name}.tex")
        log = (out / f"{name}.log").read_text(errors="ignore")
        errors = len(re.findall(r"^!", log, flags=re.M))
        undefined = len(re.findall(r"(Reference|Citation) .* undefined", log))
        overfull = re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log)
        pages = re.search(r"Output written on .*?\((\d+) pages", log)
        print(f"{name}: errors={errors} undefined={undefined} overfull={len(overfull)}"
              f"{' (max ' + max(overfull, key=float) + 'pt)' if overfull else ''}"
              f" stub_pages={pages.group(1) if pages else '?'}")
        ok &= errors == 0 and undefined == 0
    print(f"scratch: {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
