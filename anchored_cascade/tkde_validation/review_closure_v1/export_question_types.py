"""Export the 2WikiMultihopQA question-type map for the four-policy comparison (CPU only, no model calls).

Labels are the benchmark's own `type` field, copied verbatim; nothing is inferred from question wording.

1. Resolve the frozen 2Wiki question file of each cohort (101, 102, 103) from the executed four-policy run
   manifests (`four_policy/cohort10X/run_manifest.json`, `config.dataset_file`), and check its SHA-256 against
   the run manifest (`inputs.2wiki`) and the cohort manifest.
2. Read `type` from every frozen row, and cross-check it by exact `_id` against the original benchmark split the
   cohorts were drawn from (`build_test_cohort.py`: data/benchmarks/full_validation/2wiki_validation.jsonl).
3. Write question_type_map.csv (cohort,dataset,example_id,question_type) and metadata.json.
4. Validate against the completed four-policy analysis/policy_scores.csv, and compare the counts with the
   earlier question-type report (AV6/post_queue/question_types.json, 329 bridge_comparison questions).

Normalization: identity. The source labels already use the underscore form (`bridge_comparison`); a hyphenated
form would be a check failure, not something rewritten. Existing results are only read; outputs go to
reports/ler_tkde_validation_v1/review_closure_v1/question_types/.

    python3 export_question_types.py
"""
from __future__ import annotations
import csv, hashlib, json, platform, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = ROOT / "reports/ler_tkde_validation_v1"
FP = V / "review_closure_v1/four_policy"
OUT = V / "review_closure_v1/question_types"
COHORTS = ("101", "102", "103")
DS = "2wiki"
SOURCE = ROOT / "data/benchmarks/full_validation/2wiki_validation.jsonl"      # build_test_cohort.SOURCES["2wiki"]
COHORT_MANIFEST = ROOT / "reports/recover_untouched_test_v1/cohorts/cohort_manifest.json"
POLICY_SCORES = FP / "analysis/policy_scores.csv"
PRIOR_REPORT = V / "AV6/post_queue/question_types.json"
PRIOR_SCRIPT = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/post_queue_analysis.py"
BUILDER = ROOT / "RECOVER_ANCHORED_CASCADE_V1/build_test_cohort.py"
DOWNLOADER = ROOT / "download_hf_benchmarks.py"
OFFICIAL_TYPES = ("comparison", "bridge_comparison", "compositional", "inference")
POLICIES = ("LER", "Append two", "Append four", "Title only")


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def main() -> int:
    checks, sources = {}, {}

    def check(name, ok, detail=None):
        checks[name] = {"pass": bool(ok), **({"detail": detail} if detail is not None else {})}

    def src(label, p: Path, **extra):
        sources[label] = {"path": str(p), "sha256": sha(p), **extra}

    cm = json.loads(COHORT_MANIFEST.read_text())
    src("cohort_manifest", COHORT_MANIFEST)

    # 1-2. Frozen files from the executed run manifests; labels copied verbatim.
    frozen_rows, frozen_counts = [], {}
    for c in COHORTS:
        mp = FP / f"cohort{c}/run_manifest.json"; m = json.loads(mp.read_text())
        src(f"run_manifest_cohort{c}", mp)
        entries = [e.split("=", 1)[1] for e in m["config"]["dataset_file"] if e.startswith(f"{DS}=")]
        check(f"cohort{c}: one {DS} dataset_file in run manifest", len(entries) == 1, entries)
        fp = ROOT / entries[0]; h = sha(fp)
        check(f"cohort{c}: frozen file sha256 = run manifest inputs.{DS}", h == m["inputs"][DS], h)
        check(f"cohort{c}: frozen file sha256 = cohort manifest", h == cm["files"].get(entries[0], {}).get("sha256"))
        rows = [json.loads(l) for l in open(fp, encoding="utf-8") if l.strip()]
        ids = [r["_id"] for r in rows]
        check(f"cohort{c}: 500 rows", len(rows) == 500, len(rows))
        check(f"cohort{c}: unique _id", len(set(ids)) == len(ids))
        check(f"cohort{c}: every row has a non-empty type",
              all(isinstance(r.get("type"), str) and r["type"].strip() for r in rows))
        sources[f"frozen_{DS}_cohort{c}"] = {"path": str(fp), "relative_path": entries[0], "sha256": h, "rows": len(rows),
                                             "resolved_from": f"{rel(mp)}: config.dataset_file"}
        frozen_counts[c] = Counter(r.get("type") for r in rows)
        frozen_rows += [{"cohort": c, "dataset": DS, "example_id": r["_id"], "question_type": r.get("type"),
                         "_question": r.get("question")} for r in rows]

    keys = [(r["cohort"], r["example_id"]) for r in frozen_rows]
    check("map: 1,500 rows, unique (cohort, example_id)", len(keys) == 1500 and len(set(keys)) == 1500, len(set(keys)))
    check("map: example_id unique across cohorts (cohorts disjoint)",
          len({r["example_id"] for r in frozen_rows}) == 1500)

    # Cross-check against the original benchmark split, by exact _id.
    srcmap, src_counts, dup = {}, Counter(), 0
    for l in open(SOURCE, encoding="utf-8"):
        if not l.strip(): continue
        r = json.loads(l); dup += r["_id"] in srcmap
        srcmap[r["_id"]] = (r.get("type"), r.get("question")); src_counts[r.get("type")] += 1
    src("original_benchmark", SOURCE, rows=len(srcmap), duplicate_ids=dup, type_counts=dict(src_counts),
        drawn_by=rel(BUILDER), downloaded_by=f"{rel(DOWNLOADER)} (default dataset id xanhho/2WikiMultihopQA, split validation)")
    src("cohort_builder", BUILDER); src("downloader", DOWNLOADER)
    missing = [r["example_id"] for r in frozen_rows if r["example_id"] not in srcmap]
    tdiff = [r["example_id"] for r in frozen_rows if r["example_id"] in srcmap and srcmap[r["example_id"]][0] != r["question_type"]]
    qdiff = [r["example_id"] for r in frozen_rows if r["example_id"] in srcmap and srcmap[r["example_id"]][1] != r["_question"]]
    check("benchmark: source _id unique", dup == 0, dup)
    check("benchmark: every frozen _id found in the source", not missing, missing[:10])
    check("benchmark: frozen type == source type (verbatim)", not tdiff, tdiff[:10])
    check("benchmark: frozen question == source question (join sanity)", not qdiff, qdiff[:10])
    labels = sorted({r["question_type"] for r in frozen_rows})
    check("labels: subset of the four official 2Wiki types", set(labels) <= set(OFFICIAL_TYPES), labels)
    check("labels: no hyphenated form present", not any("-" in x for x in labels) and not any("-" in str(x) for x in src_counts))

    # 4. Validation against the completed four-policy scores.
    sc = Counter(); per_policy = {p: set() for p in POLICIES}
    with open(POLICY_SCORES, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["dataset"] != DS: continue
            k = (r["cohort"], r["example_id"]); sc[k] += 1; per_policy.setdefault(r["policy"], set()).add(k)
    src("policy_scores", POLICY_SCORES, rows_2wiki=sum(sc.values()))
    sk = set(sc); mk = set(keys); kc = Counter(keys)
    check("scores: exactly 1,500 unique 2Wiki keys", len(sk) == 1500, len(sk))
    check("scores: exactly 500 2Wiki keys per cohort",
          all(sum(1 for k in sk if k[0] == c) == 500 for c in COHORTS), {c: sum(1 for k in sk if k[0] == c) for c in COHORTS})
    check("scores: no duplicate key within a policy", sum(sc.values()) == sum(len(v) for v in per_policy.values()))
    check("scores: every policy covers all 1,500 keys", all(per_policy[p] == sk for p in POLICIES),
          {p: len(per_policy[p]) for p in per_policy})
    check("join: every evaluated 2Wiki key matches exactly one map row",
          all(kc[k] == 1 for k in sk) and sk <= mk, len(sk - mk))
    check("join: every map row is an evaluated key", mk <= sk, len(mk - sk))
    check("join: no missing labels", all(r["question_type"] for r in frozen_rows))

    by_cohort = {c: {t: frozen_counts[c].get(t, 0) for t in OFFICIAL_TYPES} for c in COHORTS}
    overall = {t: sum(by_cohort[c][t] for c in COHORTS) for t in OFFICIAL_TYPES}
    prior = json.loads(PRIOR_REPORT.read_text())
    prior_counts = {t: prior.get(f"{DS}|{t}", {}).get("questions") for t in OFFICIAL_TYPES}
    src("prior_question_type_report", PRIOR_REPORT, produced_by=rel(PRIOR_SCRIPT),
        scope="AV2/AV3 cohorts 101-103, same frozen cohort files, type field read per row")
    src("prior_question_type_script", PRIOR_SCRIPT)
    agree = prior_counts == overall
    check("prior report: bridge_comparison = 329", overall["bridge_comparison"] == 329, overall["bridge_comparison"])
    check("prior report: all four type counts agree", agree, {"prior": prior_counts, "now": overall})

    ok = all(v["pass"] for v in checks.values())
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {
        "schema": "ler.question_type_map.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "script": {"path": str(Path(__file__).resolve()), "sha256": sha(Path(__file__).resolve()),
                   "python": sys.version.split()[0], "platform": platform.platform()},
        "scope": "2WikiMultihopQA questions of the four-policy comparison, cohorts 101/102/103, 500 each",
        "columns": {"cohort": "cohort seed as in policy_scores.csv (101, 102, 103)", "dataset": "2wiki",
                    "example_id": "benchmark _id, as policy_scores.csv example_id",
                    "question_type": "benchmark `type` field, verbatim"},
        "label_source": "the `type` field of the frozen cohort files, cross-checked by exact _id against the original "
                        "benchmark split; no label is inferred from question wording or assigned by a model",
        "normalization": {"rule": "identity (no relabelling)", "raw_values_seen_in_frozen_files": labels,
                          "raw_values_seen_in_source": sorted(map(str, src_counts)),
                          "note": "The benchmark already writes bridge_comparison with an underscore; no hyphenated "
                                  "form occurs, so no mapping was needed."},
        "sources": sources,
        "counts": {"by_cohort": by_cohort, "overall": overall, "prior_report_overall": prior_counts,
                   "prior_report_agrees": agree},
        "validation": {"all_pass": ok, "checks": checks},
        "not_done": "no inference, no cohort regeneration, no existing result modified",
    }
    (OUT / "metadata.json").write_text(json.dumps(meta, indent=2))
    if not ok:
        print("VALIDATION FAILED:", [k for k, v in checks.items() if not v["pass"]]); return 1
    with open(OUT / "question_type_map.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cohort", "dataset", "example_id", "question_type"], extrasaction="ignore")
        w.writeheader(); w.writerows(frozen_rows)
    print("PASS", len(checks), "checks;", json.dumps({"by_cohort": by_cohort, "overall": overall}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
