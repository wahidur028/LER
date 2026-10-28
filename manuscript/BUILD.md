# Building the manuscript and supplement

## Required TeX environment

Tested environment: Ubuntu 22.04, pdfTeX 3.141592653-2.6-1.40.22 (TeX Live 2022/dev/Debian), BibTeX 0.99d, with these
standard Ubuntu packages, all version 2021.20220204-1:

| Package | Provides here (checked with `kpsewhich` and `dpkg -S`) |
|---|---|
| `texlive-base` | `amssymb` |
| `texlive-latex-base` | LaTeX kernel, `graphicx`, `array`, `url`, `fontenc`, `inputenc`, `amsmath`, `amsthm`, `textcomp`, `verbatim`, `tabularx`, `hyperref` |
| `texlive-latex-recommended` | `booktabs`, `cite`, `subfig`, `xcolor` |
| `texlive-latex-extra` | `placeins`, `stfloats`, `tcolorbox`, `multirow` |
| `texlive-fonts-recommended` | Palatino and Symbol fonts used by the IEEEtran `compsoc` option |
| `texlive-pictures` | `tikz` with `arrows.meta` and `positioning` |
| `texlive-publishers` | `IEEEtran.cls`, `IEEEtran.bst` |
| `texlive-science` | `algorithm.sty` (algorithms bundle), `algpseudocode.sty` (algorithmicx) |

Any TeX Live 2021 or later with the CTAN packages `ieeetran`, `algorithms` and `algorithmicx` should work.
Only the configuration above has been tested.

## Build

With root:

```bash
sudo apt-get install texlive-base texlive-latex-base texlive-latex-recommended texlive-latex-extra \
  texlive-fonts-recommended texlive-pictures texlive-publishers texlive-science
manuscript/build.sh --out build/
```

Without root, on a machine that has the first six packages but lacks `texlive-publishers` and `texlive-science`:

```bash
manuscript/fetch_tex_deps.sh "$HOME/.cache/ler-texdeps"
manuscript/build.sh --texdeps "$HOME/.cache/ler-texdeps" --out build/
```

`fetch_tex_deps.sh` downloads the two pinned jammy packages from the Ubuntu archive. It checks their sha256 against the
values in the signed jammy index, and checks the archive signature when `gpgv` and the Ubuntu keyring are present. It
unpacks them into the given directory and installs nothing.

`build.sh` copies `manuscript.tex`, `supplementary.tex` and `references.bib` into the build directory. It runs pdflatex,
bibtex, pdflatex and pdflatex for each document. It fails on any LaTeX error or undefined reference or citation.

## What is built

* `supplementary.tex` is the canonical supplement, the author's 28 October revision.
* `manuscript.tex` is the main manuscript as last committed on 2 October. The author's current main manuscript is a
  separate, uncommitted working file.
