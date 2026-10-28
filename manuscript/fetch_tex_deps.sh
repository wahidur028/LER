#!/usr/bin/env bash
# Fetch the two standard TeX Live packages that a stock Ubuntu 22.04 LaTeX install lacks for this manuscript
# (IEEEtran from texlive-publishers; algorithm/algpseudocode from texlive-science), verify them, and unpack them
# into a local directory WITHOUT installing anything system-wide (no root needed).
#
#   manuscript/fetch_tex_deps.sh DEST_DIR
#
# Then build with:  manuscript/build.sh --texdeps DEST_DIR
# With root you can instead run:  sudo apt-get install texlive-publishers texlive-science   (and skip --texdeps).
#
# Pinned to the Ubuntu 22.04 (jammy) builds that match its TeX Live 2021.20220204; the sha256 values are those
# listed in the signed jammy universe package index on 2026-10-28.
set -euo pipefail
DEST=${1:?usage: fetch_tex_deps.sh DEST_DIR}
MIRROR=${UBUNTU_MIRROR:-http://archive.ubuntu.com/ubuntu}
mkdir -p "$DEST/debs" "$DEST/root"
declare -A SHA=(
  [texlive-publishers_2021.20220204-1_all.deb]=bc8208d62072eb376ff0419f722b2d0637779fcef384c945422ceb556eb56002
  [texlive-science_2021.20220204-1_all.deb]=656b59321821e55bc4c4a8390911aeeed76bfbc842c195cec5709dfa036a4a89
)
for deb in "${!SHA[@]}"; do
  out="$DEST/debs/$deb"
  [ -s "$out" ] || curl -fsS --retry 3 -o "$out" "$MIRROR/pool/universe/t/texlive-extra/$deb"
  echo "${SHA[$deb]}  $out" | sha256sum -c --quiet - || { echo "sha256 mismatch for $deb" >&2; exit 1; }
  if command -v dpkg-deb >/dev/null; then dpkg-deb -x "$out" "$DEST/root"
  else (cd "$DEST/root" && ar p "$out" data.tar.xz | tar -xJ); fi
  echo "ok: $deb"
done
# optional: confirm the pins against the signed archive index when gpgv and the Ubuntu keyring are present
if command -v gpgv >/dev/null && [ -r /usr/share/keyrings/ubuntu-archive-keyring.gpg ]; then
  curl -fsS -o "$DEST/InRelease" "$MIRROR/dists/jammy/InRelease"
  gpgv --keyring /usr/share/keyrings/ubuntu-archive-keyring.gpg "$DEST/InRelease" 2>&1 | grep -q 'Good signature' \
    && echo "ok: jammy InRelease signature" || { echo "InRelease signature check failed" >&2; exit 1; }
fi
TD="$DEST/root/usr/share/texlive/texmf-dist"
for f in tex/latex/ieeetran/IEEEtran.cls bibtex/bst/ieeetran/IEEEtran.bst tex/latex/algorithms/algorithm.sty tex/latex/algorithmicx/algpseudocode.sty; do
  [ -s "$TD/$f" ] || { echo "missing after unpack: $f" >&2; exit 1; }
done
echo "TeX dependencies ready in $TD"
