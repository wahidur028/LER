#!/usr/bin/env bash
# Build the main manuscript and the supplement with their committed bibliography.
#
#   manuscript/build.sh [--texdeps DIR] [--out DIR] [DOC ...]
#
#   --texdeps DIR  directory filled by manuscript/fetch_tex_deps.sh (omit when texlive-publishers and
#                  texlive-science are installed system-wide)
#   --out DIR      build directory (default: a new temporary directory); sources are copied there
#   DOC            documents to build, default: manuscript supplementary
#
# Each document: pdflatex, bibtex, pdflatex, pdflatex. Exits non-zero on a LaTeX error or an undefined
# reference/citation in the final pass.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
TEXDEPS=""; OUT=""; DOCS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --texdeps) TEXDEPS=$2; shift 2 ;;
    --out) OUT=$2; shift 2 ;;
    *) DOCS+=("$1"); shift ;;
  esac
done
[ ${#DOCS[@]} -gt 0 ] || DOCS=(manuscript supplementary)
OUT=${OUT:-$(mktemp -d)}; mkdir -p "$OUT"
if [ -n "$TEXDEPS" ]; then
  TD=$(cd "$TEXDEPS" && pwd)/root/usr/share/texlive/texmf-dist
  export TEXINPUTS="$TD/tex//:${TEXINPUTS:-}" BSTINPUTS="$TD/bibtex/bst//:${BSTINPUTS:-}"
fi
for f in IEEEtran.cls IEEEtran.bst algorithm.sty algpseudocode.sty; do
  kpsewhich "$f" >/dev/null || { echo "TeX file not found: $f (install texlive-publishers/texlive-science or pass --texdeps)" >&2; exit 2; }
done
cp "$HERE/references.bib" "$OUT/"
status=0
for d in "${DOCS[@]}"; do
  cp "$HERE/$d.tex" "$OUT/"
  ( cd "$OUT"
    pdflatex -interaction=nonstopmode -halt-on-error "$d.tex" > "$d.pass1.log" 2>&1 || true
    bibtex "$d" > "$d.bibtex.log" 2>&1 || true
    pdflatex -interaction=nonstopmode "$d.tex" > "$d.pass2.log" 2>&1 || true
    pdflatex -interaction=nonstopmode "$d.tex" > "$d.pass3.log" 2>&1 || true )
  log="$OUT/$d.pass3.log"
  pages=$(grep -o 'Output written on [^ ]* ([0-9]* pages' "$log" | grep -o '[0-9]* pages' || echo "no PDF")
  err=$(grep -c '^!' "$log" || true)
  undef=$(grep -c -E 'Citation .* undefined|Reference .* undefined|There were undefined' "$log" || true)
  bibw=$(grep -c -i 'warning' "$OUT/$d.bibtex.log" || true)
  echo "$d: $pages; errors $err; undefined references/citations $undef; bibtex warnings $bibw; pdf $OUT/$d.pdf"
  if [ "$err" -ne 0 ] || [ "$undef" -ne 0 ] || [ "$pages" = "no PDF" ]; then status=1; fi
done
exit $status
