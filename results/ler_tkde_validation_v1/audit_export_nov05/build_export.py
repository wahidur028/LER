#!/usr/bin/env python3
"""Copy-only export of existing records for GPT's independent audit (2026-11-05).

Writes four separate ZIPs to LER/GPT_Feedback/:
  1 four-policy matched selection   (repair + requests per cohort, frozen AV2_AV3 backbone per cohort)
  2 common-reader comparison        (rows + requests + run manifest for all nine executions)
  3 evaluation inputs, cohorts 2/3  (question/reference files, 2Wiki alias references)
  4 reranker tokenizer              (archived assets, loader code, settings with provenance status)

No inference, retrieval, encoding or scoring. The only model-library call is Part 4's CURRENT-environment
reference: the tokenizer alone is loaded on CPU, offline, and its result is labelled CURRENT; it is never
reported as the recorded setting. Every packaged byte copy is checked against every hash recorded for it
(run manifests, cohort manifest, protocol hash file, alias join report, Hugging Face download records);
any mismatch aborts the build. Existing ZIPs are never overwritten.

    /home/jovyan/anaconda3/envs/care/bin/python -I build_export.py
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
R = ROOT / "reports/ler_tkde_validation_v1"
COH = ROOT / "reports/recover_untouched_test_v1/cohorts"
OUT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/GPT_Feedback")
HERE = Path(__file__).resolve().parent
PREFIX = "LER_AUDIT_EXPORT_2026-11-05"
COHORTS = ("101", "102", "103")
DS = ("hotpotqa", "2wiki", "musique")
RERANKER = ROOT / "models/hf/bge-reranker-v2-m3-complete"
CARE_PY = "/home/jovyan/anaconda3/envs/care/bin/python"
SITE = Path("/home/jovyan/anaconda3/envs/care/lib/python3.10/site-packages")
BUILT = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --------------------------------------------------------------------------- hashing helpers
def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_blob_sha1(p: Path) -> str:
    b = p.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def count_lines(p: Path) -> int:
    n = 0
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            n += b.count(b"\n")
    return n


def relsrc(p: Path) -> str:
    s = os.path.abspath(p)
    r = str(ROOT) + "/"
    return s[len(r):] if s.startswith(r) else s


# --------------------------------------------------------------------------- recorded hashes
EXPECT: dict[str, list[tuple[str, str, str]]] = {}   # abs path -> [(algo, value, where)]


def expect(path: Path | str, value: str, where: str, algo: str = "sha256") -> None:
    EXPECT.setdefault(os.path.abspath(path), []).append((algo, value, where))


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def ds_files(cfg: dict) -> dict[str, Path]:
    out = {}
    for s in cfg.get("dataset_file") or []:
        k, v = s.split("=", 1)
        out[k] = ROOT / v
    return out


# AV2_AV3 manifests: cohort inputs and code
for c in COHORTS:
    mp = R / f"AV2_AV3/cohort{c}/run_manifest.json"
    m = load(mp)
    for ds in DS:
        expect(COH / f"seed{c}/{ds}_test500_seed{c}.jsonl", m["inputs"][ds], f"{relsrc(mp)}:inputs.{ds}")
    for k, v in m["code"].items():
        expect(ROOT / k, v, f"{relsrc(mp)}:code")

# four-policy manifests
FP = {}
for c in COHORTS:
    mp = R / f"review_closure_v1/four_policy/cohort{c}/run_manifest.json"
    m = load(mp); FP[c] = m
    assert m["config"]["backbone_run"] == f"reports/ler_tkde_validation_v1/AV2_AV3/cohort{c}", mp
    expect(ROOT / m["config"]["backbone_run"] / "backbone.jsonl", m["inputs"]["backbone"], f"{relsrc(mp)}:inputs.backbone")
    for ds, p in ds_files(m["config"]).items():
        expect(p, m["inputs"][ds], f"{relsrc(mp)}:inputs.{ds}")
    for k, v in m["code"].items():
        expect(ROOT / k, v, f"{relsrc(mp)}:code")

# common-reader manifests
CR = {}
for c in COHORTS:
    for e in (1, 2, 3):
        mp = R / f"common_reader_v1/c{c}_e{e}/run_manifest.json"
        m = load(mp); CR[(c, e)] = m
        assert m["config"]["cohort"] == c and int(m["config"]["execution"]) == e, mp
        assert m["config"]["backbone_run"] == f"reports/ler_tkde_validation_v1/AV2_AV3/cohort{c}", mp
        expect(ROOT / m["config"]["backbone_run"] / "backbone.jsonl", m["inputs"]["backbone"], f"{relsrc(mp)}:inputs.backbone")
        expect(ROOT / m["config"]["protocol"], m["inputs"]["protocol"], f"{relsrc(mp)}:inputs.protocol")
        for ds, p in ds_files(m["config"]).items():
            expect(p, m["inputs"][ds], f"{relsrc(mp)}:inputs.{ds}")
        for k, v in m["code"].items():
            expect(ROOT / k, v, f"{relsrc(mp)}:code")

# cohort manifest
cm_path = COH / "cohort_manifest.json"
for rp, meta in load(cm_path)["files"].items():
    expect(ROOT / rp, meta["sha256"], f"{relsrc(cm_path)}:files")

# CR-v1 protocol hash file
ps = R / "common_reader_v1/PROTOCOL.sha256"
expect(R / "common_reader_v1/PROTOCOL.md", ps.read_text().split()[0], relsrc(ps))

# analysis-time hashes of the raw records (four-policy analysis 2026-10-20; CR-v1 frozen analysis 2026-10-25)
rrh = R / "review_closure_v1/four_policy/analysis/raw_record_hashes.json"
for k, v in load(rrh).items():
    expect(v["server_path"], v["sha256"], f"{relsrc(rrh)}:{k}")
crv = R / "common_reader_v1/analysis/validation.json"
for run, d in load(crv)["inputs"].items():
    for kind, val in d.items():
        expect(R / f"common_reader_v1/{run}/{kind}.jsonl", val, f"{relsrc(crv)}:inputs.{run}.{kind}")
# CR-v1 frozen-file lists written before and after the alias scoring update (2026-10-26)
for lst in ("frozen_before.sha256", "frozen_after.sha256"):
    lp = R / "common_reader_v1_alias_scoring" / lst
    for line in lp.read_text().splitlines():
        if line.strip():
            val, rp = line.split(None, 1)
            expect(ROOT / rp.strip(), val, relsrc(lp))

# alias join report
MAPD = R / "alias_sensitivity_v1/mapping"
jr = load(MAPD / "join_report.json")
expect(MAPD / "alias_refs.json", jr["alias_refs_sha256"], f"{relsrc(MAPD / 'join_report.json')}:alias_refs_sha256")

# Hugging Face download records of the reranker directory
HFMETA = RERANKER / ".cache/huggingface/download"
HF = {}
for mf in sorted(HFMETA.glob("*.metadata")):
    lines = mf.read_text().splitlines()
    name = mf.name[: -len(".metadata")]
    HF[name] = {"revision": lines[0], "etag": lines[1], "downloaded_unix": float(lines[2]),
                "downloaded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(lines[2])))}
    algo = "sha256" if len(lines[1]) == 64 else "git_blob_sha1"
    expect(RERANKER / name, lines[1], f"{relsrc(mf)} (etag, revision {lines[0]})", algo)


# --------------------------------------------------------------------------- package writer
class Pkg:
    def __init__(self, suffix: str, title: str):
        self.name = f"{PREFIX}_{suffix}"
        self.title = title
        self.entries: list[dict] = []

    def copy(self, arc: str, src: Path, note: str = "") -> dict:
        src = Path(src)
        assert src.is_file() and not src.is_symlink(), src
        e = {"arc": arc, "kind": "byte_copy", "src": src, "note": note}
        self.entries.append(e)
        return e

    def gen(self, arc: str, data: bytes | str, note: str) -> None:
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.entries.append({"arc": arc, "kind": "generated", "data": data, "note": note})

    def check(self) -> list[dict]:
        rows = []
        for e in self.entries:
            if e["kind"] == "byte_copy":
                p = e["src"]
                sha = sha256_file(p)
                recs = EXPECT.get(os.path.abspath(p), [])
                results = []
                for algo, val, where in recs:
                    got = sha if algo == "sha256" else git_blob_sha1(p)
                    if got != val:
                        sys.exit(f"MISMATCH {p}: {algo} {got} != recorded {val} ({where})")
                    results.append(f"{algo} match: {where}")
                lines = count_lines(p) if p.suffix in (".jsonl", ".txt", ".csv") else ""
                rows.append({"packaged_path": e["arc"], "kind": "byte_copy", "source_path": relsrc(p),
                             "bytes": p.stat().st_size, "sha256": sha, "lines": lines,
                             "recorded_hash_checks": " | ".join(results) or "no recorded hash",
                             "note": e["note"]})
            else:
                d = e["data"]
                rows.append({"packaged_path": e["arc"], "kind": "generated", "source_path": "",
                             "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest(),
                             "lines": d.count(b"\n"), "recorded_hash_checks": "", "note": e["note"]})
        return rows

    def write(self, readme: str) -> Path:
        zpath = OUT / f"{self.name}.zip"
        if zpath.exists():
            sys.exit(f"refusing to overwrite {zpath}")
        self.gen("README.md", readme, "package description (written by build_export.py)")
        rows = self.check()
        buf = io.StringIO()
        cols = ["packaged_path", "kind", "source_path", "bytes", "sha256", "lines", "recorded_hash_checks", "note"]
        w = csv.DictWriter(buf, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)
        manifest = ("# source_path is relative to " + str(ROOT) + "/ unless absolute. Built " + BUILT +
                    " by audit_export_nov05/build_export.py (sha256 " + sha256_file(Path(__file__)) + ").\n" + buf.getvalue())
        tmp = zpath.with_suffix(".zip.partial")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for e in self.entries:
                if e["kind"] == "byte_copy":
                    z.write(e["src"], e["arc"])
                else:
                    z.writestr(e["arc"], e["data"])
            z.writestr("MANIFEST.tsv", manifest)
        tmp.rename(zpath)
        (OUT / f"{self.name}.zip.sha256").write_text(f"{sha256_file(zpath)}  {zpath.name}\n")
        (HERE / "manifests").mkdir(exist_ok=True)
        (HERE / "manifests" / f"{self.name}.MANIFEST.tsv").write_text(manifest)
        (HERE / "manifests" / f"{self.name}.README.md").write_text(readme)
        return zpath


def status(p: Path) -> dict:
    return dict(l.split("=", 1) for l in p.read_text().splitlines() if "=" in l)


COMMON_RULES = """
**Scope.** Byte copies of existing files plus a few generated descriptive files (kind `generated` in
`MANIFEST.tsv`). No inference, retrieval, encoding or scoring was run; no frozen code or result was changed;
no manuscript was edited; nothing was committed or pushed.

**Manifest.** `MANIFEST.tsv` maps every packaged file to its original source path (relative to
`/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/`), size, SHA-256 and line count, and lists every recorded hash
the file was checked against. The build stops on any mismatch, so every listed check passed.
"""


# --------------------------------------------------------------------------- 1 four-policy
def build_four_policy() -> Path:
    pk = Pkg("1_four_policy_matched_selection", "Four-policy matched selection")
    lines = []
    for c in COHORTS:
        fp = R / f"review_closure_v1/four_policy/cohort{c}"
        bb = R / f"AV2_AV3/cohort{c}"
        for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json", "status.txt"):
            pk.copy(f"cohort{c}/four_policy/{f}", fp / f, f"four-policy block, cohort {c}")
        for f in ("backbone.jsonl", "run_manifest.json", "status.txt"):
            pk.copy(f"cohort{c}/AV2_AV3_frozen_backbone/{f}", bb / f, f"frozen AV2_AV3 backbone read by the cohort-{c} block")
        s, sb = status(fp / "status.txt"), status(bb / "status.txt")
        lines.append(f"| {c} | {sb['QUESTIONS']} | {sb['TRIGGERS']} | {s['TRIGGERS']} | {s['ROWS']} | "
                     f"{count_lines(fp / 'requests.jsonl')} | {s['FINISHED']} |")
    pk.copy("shared/four_policy_PROTOCOL.md", R / "review_closure_v1/four_policy/PROTOCOL.md", "four-policy protocol, written before the runs")
    arms = ", ".join(FP["101"]["arms"])
    readme = f"""# Four-policy matched selection: original records

Arms (one execution per cohort, arm order rotated by trigger index): {arms}.

| Cohort | Backbone questions | Backbone triggers | Block triggers | Repair rows | Request records | Block finished |
|---|---|---|---|---|---|---|
""" + "\n".join(lines) + f"""

**Layout.** One directory per cohort; populations are never pooled.

* `cohortNNN/four_policy/`: `repair.jsonl` (one row per trigger, all four arms), `requests.jsonl` (every reader
  exchange: rendered prompt, options, raw response, token counts, durations), `run_manifest.json`, `status.txt`.
* `cohortNNN/AV2_AV3_frozen_backbone/`: the `backbone.jsonl` the block read (pool, cross-encoder ranking, E0,
  backbone answer, trigger), with that run's manifest and status.
* `shared/four_policy_PROTOCOL.md`.

**Backbone identity.** Each block's `run_manifest.json` records `config.backbone_run` =
`reports/ler_tkde_validation_v1/AV2_AV3/cohortNNN` and `inputs.backbone` = SHA-256 of its `backbone.jsonl`;
the packaged backbone matches that hash for all three cohorts (see `MANIFEST.tsv`).

**Raw-record identity.** Every `repair.jsonl` and `requests.jsonl` matches the hash written by the four-policy
analysis on 2026-10-20 (`review_closure_v1/four_policy/analysis/raw_record_hashes.json`). The runs themselves do
not hash their outputs.

**Cohort question files.** Recorded in each manifest (`inputs.hotpotqa|2wiki|musique`). Cohort-2/3 files are in
package 3; cohort-1 files are not part of this export.

**Not included.** The smoke block (`four_policy/_smoke/`), derived analysis tables, profiles and logs.
""" + COMMON_RULES
    return pk.write(readme)


# --------------------------------------------------------------------------- 2 common reader
def build_common_reader() -> Path:
    pk = Pkg("2_common_reader_comparison", "Common-reader comparison (CR-v1)")
    lines = []
    for c in COHORTS:
        for e in (1, 2, 3):
            d = R / f"common_reader_v1/c{c}_e{e}"
            for f in ("rows.jsonl", "requests.jsonl", "run_manifest.json", "status.txt"):
                pk.copy(f"cohort{c}/execution{e}/{f}", d / f, f"CR-v1 cohort {c}, execution {e}")
            s = status(d / "status.txt")
            m = CR[(c, e)]
            bbsha = sha256_file(R / f"AV2_AV3/cohort{c}/backbone.jsonl")
            assert m["inputs"]["backbone"] == bbsha
            lines.append(f"| {c} | {e} | {s['QUESTIONS']} | {s['ROWS']} | {s['READER_CALLS']} | "
                         f"{count_lines(d / 'requests.jsonl')} | {m['started']} | {s['FINISHED']} |")
    pk.copy("shared/PROTOCOL.md", R / "common_reader_v1/PROTOCOL.md", "CR-v1 protocol v1.1 (frozen)")
    pk.copy("shared/PROTOCOL.sha256", R / "common_reader_v1/PROTOCOL.sha256", "freeze hash of PROTOCOL.md")
    m0 = CR[("101", 1)]
    readme = f"""# Common-reader comparison (CR-v1): original records for all nine executions

Units per question: LER_UNIT, TOP6, TOP8; one GroundedReader for all; six unit orders
(`run_manifest.json` `orders`); Ollama {m0.get('ollama_version')}; reader digest {m0['model_digest'][:12]}….

| Cohort | Execution | Questions | Rows | Reader calls (status) | Request records | Started | Finished |
|---|---|---|---|---|---|---|---|
""" + "\n".join(lines) + f"""

**Layout.** `cohortNNN/executionE/` holds `rows.jsonl`, `requests.jsonl`, `run_manifest.json` and `status.txt`.
Cohorts and executions are kept separate; nothing is pooled or averaged here.

**Backbone identity.** Every manifest records `config.backbone_run` = `reports/ler_tkde_validation_v1/AV2_AV3/cohortNNN`
and `inputs.backbone`. All nine recorded hashes equal the AV2_AV3 `backbone.jsonl` packaged in package 1 (checked
at build time). The protocol hash `inputs.protocol` equals `shared/PROTOCOL.md` (see `MANIFEST.tsv`).

**Raw-record identity.** Every `rows.jsonl` and `requests.jsonl` matches the hash recorded by the frozen CR-v1
analysis on 2026-10-25 (`common_reader_v1/analysis/validation.json`, `inputs`) and the frozen-file lists written
before and after the 2026-10-26 alias scoring update (`common_reader_v1_alias_scoring/frozen_{{before,after}}.sha256`).
The runs themselves do not hash their outputs.

**Not included.** Smoke runs (`_smoke`, `_smoke_v1.0`), the frozen analysis outputs, profiles and logs.
""" + COMMON_RULES
    return pk.write(readme)


# --------------------------------------------------------------------------- 3 evaluation inputs
def build_eval_inputs() -> Path:
    pk = Pkg("3_evaluation_inputs_cohorts102_103", "Evaluation inputs, cohorts 2 and 3")
    refs = load(MAPD / "alias_refs.json")
    with open(MAPD / "reference_mapping.csv", newline="", encoding="utf-8") as f:
        rdr = csv.DictReader(f)
        mapcols = rdr.fieldnames
        maprows = list(rdr)
    lines = []
    for c in ("102", "103"):
        d = COH / f"seed{c}"
        for ds in DS:
            pk.copy(f"cohort{c}/{ds}_test500_seed{c}.jsonl", d / f"{ds}_test500_seed{c}.jsonl", f"cohort {c} question/reference file")
            pk.copy(f"cohort{c}/{ds}_ids_seed{c}.txt", d / f"{ds}_ids_seed{c}.txt", f"cohort {c} question ids")
        ids = [l.strip() for l in (d / f"2wiki_ids_seed{c}.txt").read_text().splitlines() if l.strip()]
        file_ids = [json.loads(l)["_id"] for l in open(d / f"2wiki_test500_seed{c}.jsonl", encoding="utf-8")]
        assert ids == file_ids, f"2wiki id order differs, cohort {c}"
        missing = [i for i in ids if i not in refs]
        assert not missing, f"{len(missing)} 2wiki ids lack alias entries, cohort {c}"
        sub = {i: refs[i] for i in ids}
        pk.gen(f"cohort{c}/2wiki_alias_refs_seed{c}.json", json.dumps(sub, indent=0, ensure_ascii=False),
               f"DERIVED: entries of shared/2wiki_alias_mapping/alias_refs.json whose _id is in 2wiki_ids_seed{c}.txt, in that order; values unchanged")
        mrows = [r for r in maprows if r["cohort"] == c]
        assert [r["_id"] for r in mrows] and set(r["_id"] for r in mrows) == set(ids), f"mapping rows, cohort {c}"
        b = io.StringIO()
        w = csv.DictWriter(b, fieldnames=mapcols, lineterminator="\n")
        w.writeheader()
        for r in mrows:
            w.writerow(r)
        pk.gen(f"cohort{c}/2wiki_reference_mapping_seed{c}.csv", b.getvalue(),
               f"DERIVED: rows of shared/2wiki_alias_mapping/reference_mapping.csv with cohort == {c}; values unchanged")
        n_extra = sum(1 for i in ids if refs[i])
        mus = [json.loads(l) for l in open(d / f"musique_test500_seed{c}.jsonl", encoding="utf-8")]
        n_mal = sum(1 for r in mus if r.get("answer_aliases"))
        lines.append(f"| {c} | 500 / 500 / 500 | {n_extra} of 500 have extra 2Wiki references | {n_mal} of 500 MuSiQue questions have `answer_aliases` |")
    pk.copy("shared/cohort_manifest.json", cm_path, "cohort construction manifest (all three seeds)")
    for f in ("alias_refs.json", "reference_mapping.csv", "join_report.json"):
        pk.copy(f"shared/2wiki_alias_mapping/{f}", MAPD / f, "2Wiki alias mapping for cohorts 101-103 (byte copy)")
    pk.copy("reference_code/score_v2.py", ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py",
            "reference only: GoldV2 (reference strings, support groups)")
    pk.copy("reference_code/alias_patch.py", R / "alias_sensitivity_v1/code/alias_patch.py",
            "reference only: how alias_refs.json extends the GoldV2 references (variants B and D)")
    readme = f"""# Evaluation inputs for cohorts 2 and 3 (seeds 102 and 103)

| Cohort | Questions (HotpotQA / 2Wiki / MuSiQue) | 2Wiki alias references | MuSiQue aliases |
|---|---|---|---|
""" + "\n".join(lines) + f"""

**What each file holds** (original fields and identifiers, unchanged):

* HotpotQA (`id`): question, `answer`, `supporting_facts`, `context` (titles and sentences), `type`, `level`.
* 2Wiki (`_id`): question, `answer`, `supporting_facts`, `evidences`, `context` (stored as JSON-encoded strings
  in the original file), `type`.
* MuSiQue (`id`): question, `answer`, `answer_aliases`, `paragraphs` (with `is_supporting`),
  `question_decomposition`, `answerable`.
* `*_ids_seedNNN.txt`: question ids in file order.

**2Wiki aliases.** The cohort files carry only the 2Wiki `answer`. The alias references used by the adopted
scoring (variant B) come from the official 2Wiki release (`data_ids.zip`, SHA-256 {jr['zip_sha256']}) through
`shared/2wiki_alias_mapping/alias_refs.json` ({{_id: [extra reference strings]}}); `reference_mapping.csv` gives
per-question provenance (answer_id, alias and demonym counts). These two files cover cohorts 101-103 together.
To keep populations separate, `cohortNNN/2wiki_alias_refs_seedNNN.json` and
`cohortNNN/2wiki_reference_mapping_seedNNN.csv` are per-cohort subsets (kind `generated`, values unchanged).
`data_ids.zip` itself is not included.

**Hash checks.** Every question file matches the hash in `cohort_manifest.json` and the `inputs` hashes of every
AV2_AV3, four-policy and CR-v1 run of its cohort; `alias_refs.json` matches `join_report.json`. 2Wiki id order in
each `_ids_` file equals the order in the question file. See `MANIFEST.tsv`.

**Reference code** (not inputs): `score_v2.py` (GoldV2) and `alias_patch.py`.
""" + COMMON_RULES
    return pk.write(readme)


# --------------------------------------------------------------------------- 4 reranker tokenizer
def current_resolution() -> dict:
    code = r"""
import json, transformers, tokenizers
from transformers import AutoTokenizer
from transformers.tokenization_utils_base import TruncationStrategy
t = AutoTokenizer.from_pretrained(%r)
enc = t("Q", "P")
print(json.dumps({"transformers": transformers.__version__, "tokenizers": tokenizers.__version__,
  "class": type(t).__module__ + "." + type(t).__name__, "mro": [c.__name__ for c in type(t).__mro__][:4],
  "is_fast": getattr(t, "is_fast", None), "truncation_side": t.truncation_side, "padding_side": t.padding_side,
  "model_max_length": t.model_max_length, "vocab_len": len(t),
  "truncation_True_maps_to": "longest_first (tokenization_utils_base: truncation is True -> TruncationStrategy.LONGEST_FIRST)",
  "pair_tokens_for_Q_P": t.convert_ids_to_tokens(enc["input_ids"]), "pair_ids_for_Q_P": enc["input_ids"]}))
""" % str(RERANKER)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    r = subprocess.run([CARE_PY, "-I", "-c", code], capture_output=True, text=True, env=env, cwd="/tmp", timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def install_records() -> dict:
    out = {}
    for pat in ("transformers-*.dist-info", "tokenizers-*.dist-info", "sentencepiece-*.dist-info",
                "safetensors-*.dist-info", "huggingface_hub-*.dist-info", "torch-*.egg-info"):
        for p in sorted(SITE.glob(pat)):
            out[p.name] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(p.stat().st_mtime))
    cm = Path("/home/jovyan/anaconda3/envs/care/conda-meta")
    for p in sorted(cm.glob("pytorch-*.json")):
        out["conda-meta/" + p.name] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(p.stat().st_mtime))
    hist = [l[4:].strip() for l in (cm / "history").read_text().splitlines() if l.startswith("==> ")]
    return {"definition": "Modification times of install records in the care environment, read " + BUILT +
            ". They indicate when each package was last installed; they are not run-time records.",
            "records_mtime_utc": out, "conda_history_last_entry": hist[-1] if hist else None,
            "conda_history_entries_on_or_after_2026-09-01": [h for h in hist if h >= "2026-09-01"]}


def build_tokenizer() -> Path:
    pk = Pkg("4_reranker_tokenizer", "Reranker tokenizer")
    assets = ("tokenizer_config.json", "special_tokens_map.json", "tokenizer.json", "sentencepiece.bpe.model",
              "config.json", "README.md", ".gitattributes")
    for f in assets:
        pk.copy(f"assets/{f}", RERANKER / f, "byte copy from the reranker directory named in every run manifest")
    for mf in sorted(HFMETA.glob("*.metadata")):
        pk.copy(f"assets/hf_download_metadata/{mf.name}", mf, "Hugging Face download record: revision, etag, unix time")
    loader = ROOT / "cessa_phase1/evaluation/direct_and_rerank_baselines.py"
    pk.copy("loader/direct_and_rerank_baselines.py", loader, "ManualCrossEncoderReranker (tokenizer load and encode call)")
    pk.copy("environment_records/protocol_frozen.json", R / "protocol_frozen.json",
            "ARCHIVED 2026-10-02 02:22Z, before AV2_AV3 (reranker path, max_length, batch sizes)")
    pk.copy("environment_records/run_environment_2026-10-08.json", R / "review_closure_v1/run_environment.json",
            "2026-10-08 environment record; marks library versions CURRENT (not archived by the runs)")
    pk.copy("environment_records/care_pip_freeze_2026-10-27.txt", R / "closure_oct27/env/care_pip_freeze.txt",
            "2026-10-27 pip freeze of the care environment (after all runs; not a run-time record)")
    inst = install_records()
    pk.gen("environment_records/install_records_2026-11-05.json", json.dumps(inst, indent=1),
           "GENERATED: install-record modification times (not run-time records)")
    cur = current_resolution()
    pk.gen("environment_records/CURRENT_tokenizer_resolution_2026-11-05.json",
           json.dumps({"status": "CURRENT", "warning": "Queried " + BUILT + " in the care environment by loading the "
                       "tokenizer only (CPU, offline). This is the present environment, NOT the recorded run-time environment.",
                       **cur}, indent=1), "GENERATED: CURRENT environment reference, not a run-time record")

    tc = load(RERANKER / "tokenizer_config.json")
    tj = load(RERANKER / "tokenizer.json")
    pp = tj["post_processor"]
    def tmpl(seq):
        return " ".join(x["SpecialToken"]["id"] if "SpecialToken" in x else x["Sequence"]["id"] for x in seq)
    special = {k: tc[k] for k in ("bos_token", "eos_token", "cls_token", "sep_token", "pad_token", "unk_token", "mask_token")}
    ids = {v["content"]: int(k) for k, v in tc["added_tokens_decoder"].items()}
    w_sha = HF.get("model.safetensors", {}).get("etag")
    used_by = {
        "AV2_AV3 backbone (E0 selection) and LER repair, cohorts 101-103": [relsrc(R / f"AV2_AV3/cohort{c}/run_manifest.json") for c in COHORTS],
        "four-policy repair arms, cohorts 101-103": [relsrc(R / f"review_closure_v1/four_policy/cohort{c}/run_manifest.json") for c in COHORTS],
        "CR-v1 question-only ranking and LER selection, nine executions": [relsrc(R / f"common_reader_v1/c{c}_e{e}/run_manifest.json") for c in COHORTS for e in (1, 2, 3)],
    }
    loader_sha = sha256_file(loader)
    rec_loader = [w for a, v, w in EXPECT.get(os.path.abspath(loader), [])]
    settings = [
        {"setting": "tokenizer/model directory", "value": "models/hf/bge-reranker-v2-m3-complete", "status": "ARCHIVED",
         "source": "config.reranker_model in all 15 run manifests listed under used_by; protocol_frozen.json reranker.path"},
        {"setting": "tokenizer asset bytes", "value": {f: sha256_file(RERANKER / f) for f in assets[:5]}, "status": "UNVERIFIED",
         "source": "No run recorded hashes of the reranker tokenizer files.",
         "supporting_evidence": f"Hugging Face download records: revision {HF['tokenizer.json']['revision']}, downloaded "
                                f"{HF['tokenizer.json']['downloaded_utc']}; every asset's current bytes match its download etag "
                                "(SHA-256 for LFS files, git blob SHA-1 otherwise; see MANIFEST.tsv); file modification times are "
                                "2026-06-11, before the first run (2026-10-02). This shows the files are unchanged since download, "
                                "not that a run recorded them."},
        {"setting": "loader call", "value": "AutoTokenizer.from_pretrained(<directory>) with no keyword arguments (library default for use_fast); "
                                            "constructors in ler_v2_runner.py, arms_v2_runner.py and cr_runner.py pass model_name, device and batch_size only",
         "status": "ARCHIVED (code)" if rec_loader else "UNVERIFIED",
         "source": f"loader/direct_and_rerank_baselines.py sha256 {loader_sha}; recorded in {len(rec_loader)} run manifests "
                   "(AV2_AV3 x3, CR-v1 x9). The four-policy manifests do not list this file; the same hash is recorded before "
                   "(2026-10-02) and after (2026-10-21) the four-policy runs."},
        {"setting": "encode call", "value": "tokenizer(pairs, padding=True, truncation=True, max_length=512, return_tensors='pt'); "
                                            "pair = (question, or the LER query for conditioned scoring; passage text rendered as '<title>. <body>')",
         "status": "ARCHIVED (code)", "source": "ManualCrossEncoderReranker.score and _evidence_text in the loader file"},
        {"setting": "max_length", "value": 512, "status": "ARCHIVED", "source": "constructor default (no runner overrides it); protocol_frozen.json reranker.max_length"},
        {"setting": "truncation strategy", "value": "truncation=True", "status": "argument ARCHIVED; resolved strategy UNVERIFIED",
         "source": "encode call; resolution depends on the library version, which was not recorded",
         "current_environment": cur["truncation_True_maps_to"]},
        {"setting": "truncation side", "value": None, "status": "UNVERIFIED",
         "source": "Not set in tokenizer_config.json, special_tokens_map.json, tokenizer.json (truncation: null) or the call; "
                   "the effective value is the library class default, and the library version was not recorded.",
         "current_environment": cur["truncation_side"]},
        {"setting": "padding side", "value": None, "status": "UNVERIFIED", "source": "as for truncation side (padding: null in tokenizer.json)",
         "current_environment": cur["padding_side"]},
        {"setting": "tokenizer class (configured)", "value": tc.get("tokenizer_class"), "status": "ASSET", "source": "tokenizer_config.json tokenizer_class"},
        {"setting": "tokenizer class (resolved at run time)", "value": None, "status": "UNVERIFIED", "source": "not recorded by any run",
         "current_environment": f"{cur['class']} (MRO {cur['mro']}, is_fast {cur['is_fast']})"},
        {"setting": "tokenizer model", "value": {"model": tj["model"]["type"], "byte_fallback": tj["model"].get("byte_fallback"),
                                                 "unk_id": tj["model"].get("unk_id"), "pre_tokenizer": tj.get("pre_tokenizer"),
                                                 "normalizer": [n["type"] for n in tj["normalizer"].get("normalizers", [])] if tj.get("normalizer") else None,
                                                 "vocab_size_config": load(RERANKER / "config.json").get("vocab_size")},
         "status": "ASSET", "source": "tokenizer.json, config.json"},
        {"setting": "special tokens", "value": {k: [v, ids.get(v)] for k, v in special.items()}, "status": "ASSET",
         "source": "tokenizer_config.json (added_tokens_decoder) and special_tokens_map.json; <mask> has lstrip true"},
        {"setting": "pair template", "value": {"single": tmpl(pp["single"]), "pair": tmpl(pp["pair"]), "type": pp["type"]}, "status": "ASSET",
         "source": "tokenizer.json post_processor", "current_environment": " ".join(cur["pair_tokens_for_Q_P"])},
        {"setting": "model_max_length", "value": tc.get("model_max_length"), "status": "ASSET", "source": "tokenizer_config.json; the call's max_length=512 applies"},
        {"setting": "clean_up_tokenization_spaces", "value": tc.get("clean_up_tokenization_spaces"), "status": "ASSET", "source": "tokenizer_config.json (decoding only)"},
        {"setting": "library versions", "value": None, "status": "UNVERIFIED", "source": "not recorded by any AV2_AV3, four-policy or CR-v1 run",
         "supporting_evidence": "install records (environment_records/install_records_2026-11-05.json) predate the runs; snapshots on "
                                "2026-10-08 (run_environment.json, itself marked CURRENT), 2026-10-27 (pip freeze) and 2026-11-05 agree "
                                "(transformers 5.7.0, tokenizers 0.22.2, sentencepiece 0.2.1, safetensors 0.7.0, huggingface_hub 1.18.0, torch 2.5.1). "
                                "None is a run-time record.",
         "current_environment": {"transformers": cur["transformers"], "tokenizers": cur["tokenizers"]}},
        {"setting": "python and platform", "value": "Python 3.10.19; Linux-5.4.0-135-generic-x86_64-with-glibc2.35", "status": "ARCHIVED", "source": "python/platform in every run manifest"},
        {"setting": "weights", "value": {"model.safetensors_etag_sha256": w_sha}, "status": "not included; run-time identity UNVERIFIED",
         "source": "Hugging Face download record; weights are not part of this export"},
    ]
    doc = {"status_legend": {
        "ARCHIVED": "recorded by the runs, or fixed by code whose hash the runs recorded",
        "ASSET": "content of the packaged tokenizer files; whether these exact bytes were loaded at run time is UNVERIFIED (see 'tokenizer asset bytes')",
        "UNVERIFIED": "not established by any run-time record",
        "CURRENT": "present environment, queried " + BUILT + "; never a substitute for the recorded setting"},
        "used_by": used_by, "hf_download_records": HF, "settings": settings}
    pk.gen("TOKENIZER_SETTINGS.json", json.dumps(doc, indent=1, ensure_ascii=False), "GENERATED: each setting with value, status and source")
    rows = "\n".join(f"| {s['setting']} | {json.dumps(s['value'], ensure_ascii=False)[:120] if s['value'] is not None else '—'} | "
                     f"{s['status']} | {str(s.get('current_environment', ''))[:90]} |" for s in settings)
    readme = f"""# Reranker tokenizer (bge-reranker-v2-m3, `models/hf/bge-reranker-v2-m3-complete`)

The cross-encoder tokenizer used by the AV2_AV3 backbone and repair, the four-policy arms and CR-v1.
Full detail, with the source of every value: `TOKENIZER_SETTINGS.json`.

| Setting | Recorded or asset value | Status | Current environment (not historical) |
|---|---|---|---|
{rows}

**Main limitation.** No run recorded the tokenizer file hashes, the library versions, the resolved tokenizer class
or the truncation and padding sides. These are marked UNVERIFIED. The current environment's values are given
only as a labelled reference (`environment_records/CURRENT_tokenizer_resolution_2026-11-05.json`).

**Layout.** `assets/` (tokenizer and config files, model card, Hugging Face download records), `loader/`
(the code that loads and calls the tokenizer), `environment_records/` (dated records, each labelled with what it is).
Weights (`model.safetensors`, 2.27 GB) are not included; their download etag is listed.
""" + COMMON_RULES
    return pk.write(readme)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    built = [build_four_policy(), build_common_reader(), build_eval_inputs(), build_tokenizer()]
    for z in built:
        print(z.name, z.stat().st_size, (OUT / f"{z.name}.sha256").read_text().split()[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
