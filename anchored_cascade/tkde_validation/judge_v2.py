"""Independent-model audit of admitted repair answers, with the evidence the reader actually saw (LER-v2.0).

Corrects the historical judge (E5), which looked passages up by title across the cohort (wrong text on 31/184)
and cut each to 1,200 characters. Here the evidence is the verbatim evidence block of the logged request whose
answer was admitted (the retry's request when the retry recovered the answer), so the judge sees exactly what
the reader saw. Prompt and verdict parser are the historical ones (imported from exp_e5_judge, unchanged).
The judge never sees the gold answer; this runner never reads gold (score_full_v2.py joins verdicts with the
benchmark score afterwards).

    python tkde_validation/judge_v2.py --root . --run reports/.../AV2_AV3/cohort101 --arm LER_MATCHED --out ...
"""
from __future__ import annotations
import argparse, json, platform, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import Recorder, append_jsonl, is_nf, sha_file, sha_text  # noqa: E402


def evidence_block(prompt: str) -> str:
    """The evidence section of a GroundedReader prompt (between 'Evidence:' and 'Support:')."""
    i = prompt.find("\nEvidence:\n"); j = prompt.find("\n\nSupport:", i + 1)
    if i < 0: raise ValueError("no evidence block in prompt")
    return prompt[i + len("\nEvidence:\n"): j if j > 0 else None].strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--run", type=Path, action="append", required=True, help="AV2-style run dir (repair.jsonl + requests.jsonl)")
    ap.add_argument("--arm", default="LER_MATCHED")
    ap.add_argument("--judge-model", default="qwen3:30b")
    ap.add_argument("--expected-digest", default="ad815644918f0eaab341c12b67837cc6dd4562342cdaf118f83d5d554cb37226")
    ap.add_argument("--ollama-base-url", default="http://localhost:11434"); ap.add_argument("--num-ctx", type=int, default=32768)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    from cessa_phase1.llm.ollama_client import OllamaClient
    from exp_e5_judge import JUDGE_PROMPT, parse_verdict
    runs = [r if r.is_absolute() else root / r for r in a.run]
    src = {"config": {"arm": a.arm, "judge_model": a.judge_model, "num_ctx": a.num_ctx, "runs": [str(r) for r in runs]},
           "code": {p.name: sha_file(p) for p in (HERE / "judge_v2.py", HERE.parent / "exp_e5_judge.py")},
           "inputs": {str(r): sha_file(r / "repair.jsonl") for r in runs}}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.judge_model); digest = rec.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.judge_v2_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "none (judge never sees gold; scorer joins later)",
                                  "evidence_source": "verbatim evidence block of the logged request whose answer was admitted",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    items = []
    for r in runs:
        Q = {x["request_id"]: x for x in map(json.loads, (r / "requests.jsonl").open()) if x.get("role") == a.arm}
        BQ = {(x["dataset"], x["example_id"]): x["question"] for x in map(json.loads, (r / "backbone.jsonl").open())}
        for row in map(json.loads, (r / "repair.jsonl").open()):
            arm = row["arms"][a.arm]
            if is_nf(arm["answer"]): continue
            reqs = [Q[i] for i in arm["cost"]["request_ids"] if i in Q]
            used = reqs[-1] if (arm.get("notes") or {}).get("recovered_by_retry") else reqs[0]
            items.append({"run": r.name, "dataset": row["dataset"], "example_id": row["example_id"], "answer": arm["answer"],
                          "question": BQ[(row["dataset"], row["example_id"])],
                          "evidence": evidence_block(used["prompt"]), "source_request_id": used["request_id"]})
    if a.limit: items = items[: a.limit]
    rows_path, rq_path = out / "judgements.jsonl", out / "requests.jsonl"
    done = {(x["run"], x["dataset"], x["example_id"]) for x in map(json.loads, rows_path.open())} if rows_path.exists() else set()
    client = OllamaClient(model=a.judge_model, base_url=a.ollama_base_url, timeout=900)
    with rec:
        for it in items:
            k = (it["run"], it["dataset"], it["example_id"])
            if k in done: continue
            mk = rec.mark()
            raw = str(client.generate(JUDGE_PROMPT.format(question=it["question"], answer=it["answer"], evidence=it["evidence"])))
            reqs = rec.since(mk)
            for x in reqs: x["role"] = "judge"; x["key"] = list(k); append_jsonl(rq_path, x)
            v = parse_verdict(raw)
            append_jsonl(rows_path, {**{kk: it[kk] for kk in ("run", "dataset", "example_id", "answer", "question", "source_request_id")},
                                     "evidence_chars": len(it["evidence"]), "judge_correct": v["correct"],
                                     "judge_supported": v["supported"], "judge_why": v["why"], "raw": raw[:2000],
                                     "request_ids": [x["request_id"] for x in reqs]})
            done.add(k); print(f"PROGRESS {len(done)}/{len(items)} {k[1]} {k[2]} correct={v['correct']} supported={v['supported']}", flush=True)
    n = sum(1 for _ in rows_path.open()) if rows_path.exists() else 0
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if n == len(items) else 'INCOMPLETE'}\nITEMS={len(items)}\nROWS={n}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if n == len(items) else 3


if __name__ == "__main__":
    raise SystemExit(main())
