"""Build the official 2WikiMultihopQA alias references for the frozen 2Wiki questions (CPU only; no fuzzy matching).

    python build_alias_map.py --zip ../downloads/data_ids.zip --out ../mapping

Inputs: data_ids.zip from the authors' December 8, 2020 update (dev.json with answer_id, id_aliases.json).
For each of the 1,500 frozen 2Wiki questions (cohorts 101-103; the E1 and E4 subsets are inside them):
  join by exact _id to the official dev.json; require exact question text and exact original answer;
  extra references = (aliases + demonyms of the record's answer_id in id_aliases.json) minus the original answer,
  exactly as 2wikimultihop_evaluate_v1.1.py builds gold_answers.
Classes: matched_with_aliases / matched_no_additional_aliases (answer_id absent from id_aliases.json, or its alias and
demonym lists are empty, or they add nothing beyond the answer) / join_failure (no _id, or duplicate _id in dev.json) /
text_discrepancy (question or answer differs) / missing_answer_id (record without an answer_id field).
Writes alias_refs.json ({_id: [extra refs]} for matched questions), reference_mapping.csv, join_report.json. Exits 1 if
any frozen question is not cleanly matched (no silent fallback).
"""
from __future__ import annotations
import argparse, csv, hashlib, json, sys, zipfile
from collections import Counter
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
SOURCE = {"repository": "https://github.com/Alab-NII/2wikimultihop",
          "release": "Update on December 8, 2020 (README line 22): dataset with evidences_id and answer_id; id_aliases.json used for evaluation",
          "url": "https://www.dropbox.com/s/7ep3h8unu2njfxv/data_ids.zip", "evaluator": "2wikimultihop_evaluate_v1.1.py (commit 209e761834d1, 2020-12-08)"}


def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--zip", type=Path, required=True); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dev-member", default=None, help="path of dev.json inside the zip (auto-detected if omitted)")
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    zbytes = a.zip.read_bytes(); z = zipfile.ZipFile(a.zip)
    names = [n for n in z.namelist() if not n.startswith("__MACOSX/")]      # skip macOS resource-fork entries
    dev_name = a.dev_member or next((n for n in names if n.endswith("dev.json")), None)
    ali_name = next((n for n in names if n.endswith("id_aliases.json")), None)
    report = {"source": SOURCE, "zip_sha256": sha(zbytes), "zip_members": names, "dev_member": dev_name, "alias_member": ali_name}
    if not dev_name or not ali_name:
        report["error"] = "dev.json or id_aliases.json not found in the zip"; (a.out / "join_report.json").write_text(json.dumps(report, indent=1)); print(report["error"]); return 1
    dev_b, ali_b = z.read(dev_name), z.read(ali_name)
    report.update(dev_sha256=sha(dev_b), alias_sha256=sha(ali_b))
    dev = json.loads(dev_b)
    ids = Counter(r["_id"] for r in dev); dups = {k for k, v in ids.items() if v > 1}
    by_id = {r["_id"]: r for r in dev}
    aliases, ali_dup = {}, 0
    for line in ali_b.decode("utf-8").splitlines():
        if not line.strip(): continue
        j = json.loads(line)
        if j["Q_id"] in aliases: ali_dup += 1
        aliases[j["Q_id"]] = {"aliases": list(j.get("aliases") or []), "demonyms": list(j.get("demonyms") or [])}
    report.update(dev_records=len(dev), dev_duplicate_ids=len(dups), alias_entries=len(aliases), alias_duplicate_qids=ali_dup)
    rows, refs, cls = [], {}, Counter()
    for c in ("101", "102", "103"):
        for line in open(ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/2wiki_test500_seed{c}.jsonl", encoding="utf-8"):
            r = json.loads(line); qid = r["_id"]; row = {"cohort": c, "_id": qid, "frozen_answer": r["answer"]}
            o = by_id.get(qid)
            if o is None or qid in dups:
                k = "join_failure"
            elif o.get("question") != r["question"] or o.get("answer") != r["answer"]:
                k = "text_discrepancy"; row.update(question_equal=o.get("question") == r["question"], answer_equal=o.get("answer") == r["answer"],
                                                   official_answer=o.get("answer"))
            elif "answer_id" not in o:
                k = "missing_answer_id"
            else:
                aid = o["answer_id"]; e = aliases.get(aid)
                gold = {r["answer"]} | (set(e["aliases"] + e["demonyms"]) if e and (e["aliases"] or e["demonyms"]) else set())
                extra = sorted(gold - {r["answer"]})
                row.update(answer_id=aid, in_id_aliases=e is not None, n_aliases=len(e["aliases"]) if e else 0,
                           n_demonyms=len(e["demonyms"]) if e else 0, n_extra_refs=len(extra), extra_refs=json.dumps(extra, ensure_ascii=False))
                k = "matched_with_aliases" if extra else "matched_no_additional_aliases"
                refs[qid] = extra
            row["class"] = k; cls[k] += 1; rows.append(row)
    report["classes"] = dict(cls); report["frozen_questions"] = len(rows)
    report["questions_with_extra_refs"] = sum(1 for v in refs.values() if v)
    report["extra_refs_total"] = sum(len(v) for v in refs.values())
    ok = cls.get("join_failure", 0) == 0 and cls.get("text_discrepancy", 0) == 0 and cls.get("missing_answer_id", 0) == 0 and len(rows) == 1500
    report["status"] = "PASS" if ok else "FAIL (unresolved joins; no experiment may use these references until resolved)"
    (a.out / "alias_refs.json").write_text(json.dumps(refs, indent=0, ensure_ascii=False))
    with open(a.out / "reference_mapping.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), restval=""); w.writeheader(); w.writerows(rows)
    report["alias_refs_sha256"] = sha((a.out / "alias_refs.json").read_bytes())
    (a.out / "join_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps({k: report[k] for k in ("status", "classes", "questions_with_extra_refs", "extra_refs_total", "dev_records", "alias_entries")}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
