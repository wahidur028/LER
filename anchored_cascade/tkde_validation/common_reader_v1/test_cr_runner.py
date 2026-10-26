"""CPU functional tests of the CR-v1 runner against mock_ollama.py (no model, never results).

    python tkde_validation/common_reader_v1/test_cr_runner.py --root . --work /tmp/cr_tests

T1 smoke: fixed question list, record checks (displayed passages, E0 first, LER preservation, trigger definition,
   no flush, server metadata per request, unit timing, no answers in progress lines).
T2 limited execution completes; rerunning the same command resumes with nothing left to do.
T3 interruption after two questions, then resume: no duplicate rows, discarded requests identifiable.
T4 changed configuration on an existing output refuses to resume (exit 4).
T5 reader-call budget stop (exit 5, STATUS=STOPPED_BUDGET).
T6 schedule: six unit orders, overall balance per execution; the nine actual schedules (schedule_check.py) hold the
   per-execution balance; per-question distinctness across executions is reported, not guaranteed.
"""
from __future__ import annotations
import argparse, collections, json, os, shutil, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
FAILS: list[str] = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""), flush=True)
    if not ok: FAILS.append(name)


def jl(p: Path):
    return [json.loads(l) for l in p.open() if l.strip()] if p.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--port", type=int, default=11500); a = ap.parse_args()
    root = a.root.resolve(); work = a.work.resolve()
    if work.exists(): shutil.rmtree(work)
    work.mkdir(parents=True)
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    mock = subprocess.Popen([PY, str(HERE.parent / "mock_ollama.py"), "--port", str(a.port)],
                            stdout=(work / "mock.log").open("w"), stderr=subprocess.STDOUT, cwd=root)
    time.sleep(3)
    V = "reports/ler_tkde_validation_v1"; c = "101"; d = f"reports/recover_untouched_test_v1/cohorts/seed{c}"
    base = [PY, str(HERE / "cr_runner.py"), "--root", str(root), "--cohort", c, "--backbone-run", f"{V}/AV2_AV3/cohort{c}",
            "--dataset-file", f"hotpotqa={d}/hotpotqa_test500_seed{c}.jsonl", "--dataset-file", f"2wiki={d}/2wiki_test500_seed{c}.jsonl",
            "--dataset-file", f"musique={d}/musique_test500_seed{c}.jsonl", "--protocol", f"{V}/common_reader_v1/PROTOCOL_DRAFT.md",
            "--ollama-base-url", f"http://localhost:{a.port}", "--device", "cpu"]
    def run(args, out, log, kill_after=None):
        cmd = base + args + ["--out", str(work / out)]
        with (work / log).open("w") as lf:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=root, env=env, text=True)
            n = 0
            for line in p.stdout:
                lf.write(line)
                if line.startswith("PROGRESS"):
                    n += 1
                    if kill_after and n >= kill_after: p.send_signal(signal.SIGKILL); break
            return p.wait()
    try:
        # ---------------- T1 smoke -------------------------------------------------------------------------
        rc = run(["--execution", "0", "--question-ids", f"{V}/common_reader_v1/smoke_questions.json"], "smoke", "smoke.log")
        check("T1 smoke exits 0", rc == 0, rc)
        rows = jl(work / "smoke/rows.jsonl"); reqs = jl(work / "smoke/requests.jsonl")
        ids = {tuple(x) for x in json.loads((root / V / "common_reader_v1/smoke_questions.json").read_text())}
        check("T1 rows = fixed smoke list", {(r["dataset"], r["example_id"]) for r in rows} == ids and len(rows) == len(ids))
        bb = {(b["dataset"], b["example_id"]): b for b in jl(root / V / f"AV2_AV3/cohort{c}/backbone.jsonl")}
        ok_disp = ok_e0 = ok_pres = ok_trig = ok_time = True
        for r in rows:
            b = bb[(r["dataset"], r["example_id"])]; rk = [x["pid"] for x in b["ranking"]]; st = r["steps"]
            for s, K in (("TOP4", 4), ("TOP6", 6), ("TOP8", 8)):
                ok_disp &= [e["pid"] for e in st[s]["evidence"]] == rk[:K] and st[s]["displayed_passages"] == min(K, len(rk))
            rp = st["LER_REPAIR"]
            ok_trig &= rp["triggered"] == (st["TOP4"]["answer"] == "NOT_FOUND")
            if rp["triggered"]:
                ev = [e["pid"] for e in rp["evidence"]]
                ok_e0 &= ev[:len(b["e0"])] == b["e0"] and not set(rp["added"]) & set(b["e0"]) and len(rp["added"]) <= 2
                ok_pres &= r["LER"]["answer"] == rp["answer"]
            else:
                ok_pres &= r["LER"]["answer"] == st["TOP4"]["answer"]
            ut = r["unit_wall_s"]
            ok_time &= ut["LER"] >= ut["TOP4"] and all(ut[u] > 0 for u in ("TOP4", "LER", "TOP6", "TOP8"))
        check("T1 displayed passages = recorded ranking[:K], count min(K, pool)", ok_disp)
        check("T1 LER repair only when TOP4 final answer is NOT_FOUND", ok_trig)
        check("T1 LER evidence = E0 first + <=2 added outside E0", ok_e0)
        check("T1 LER answer = TOP4 answer unless repaired", ok_pres)
        check("T1 unit clocks: LER unit >= its TOP4 part, all positive", ok_time)
        small = [r for r in rows if r["shared"]["pool_size"] < 4]
        check("T1 small-pool question present and displayed whole", bool(small) and all(r["steps"]["TOP8"]["displayed_passages"] == r["shared"]["pool_size"] for r in small))
        check("T1 no flush file written (protocol v1.1)", not (work / "smoke/flush.jsonl").exists())
        check("T1 unit positions recorded = the unit order", all(r["unit_positions"] == {u: r["order"].index(u) + 1 for u in r["order"]} for r in rows))
        roles = collections.Counter(x["role"] for x in reqs)
        check("T1 warm-up = 3 requests and no cache-probe request", roles["warmup"] == 3 and roles.get("cache_probe", 0) == 0, dict(roles))
        ref = {rid for r in rows for s in r["steps"].values() if "cost" in s for rid in s["cost"]["request_ids"]}
        scored = [x for x in reqs if x["role"] in ("TOP4", "TOP6", "TOP8", "LER_REPAIR")]
        check("T1 every scored request referenced by exactly one row", ref == {x["request_id"] for x in scored} and len(ref) == len(scored))
        check("T1 at least one retry exercised", any(x["req_kind"] == "retry" for x in scored))
        log = (work / "smoke.log").read_text()
        answers = {s.get("answer") for r in rows for s in r["steps"].values() if s.get("answer") not in (None, "NOT_FOUND")}
        check("T1 progress lines carry no answers", not any(a_ and a_ in line for line in log.splitlines() if line.startswith("PROGRESS") for a_ in answers))
        check("T1 server metadata and cached-token field recorded on every request",
              all("response_meta" in x and "prompt_eval_cached_count" in x for x in reqs))
        man = json.loads((work / "smoke/run_manifest.json").read_text())
        check("T1 manifest: protocol hash, question-ids hash, limited flag", "protocol" in man["inputs"] and "question_ids" in man["inputs"] and man["limited"] is True)

        # ---------------- T2 limited execution + idle resume ---------------------------------------------
        lim = ["--execution", "1", "--limit-per-dataset", "2", "--allow-limited"]
        rc = run(lim, "e1", "e1.log"); n1 = len(jl(work / "e1/rows.jsonl"))
        check("T2 limited execution completes", rc == 0 and n1 == 6, (rc, n1))
        rc = run(lim, "e1", "e1_again.log"); n2 = len(jl(work / "e1/rows.jsonl"))
        check("T2 rerun resumes with nothing to do", rc == 0 and n2 == 6, (rc, n2))
        rc = run(["--execution", "1", "--limit-per-dataset", "2"], "e1_nolimitflag", "nolimit.log")
        check("T2 a limited scored execution without --allow-limited is refused", rc != 0)

        # ---------------- T3 interruption + resume -------------------------------------------------------
        lim3 = ["--execution", "2", "--limit-per-dataset", "3", "--allow-limited"]
        run(lim3, "e2", "e2_killed.log", kill_after=2)
        n_k = len(jl(work / "e2/rows.jsonl"))
        rc = run(lim3, "e2", "e2_resumed.log"); rows = jl(work / "e2/rows.jsonl"); reqs = jl(work / "e2/requests.jsonl")
        keys = [(r["dataset"], r["example_id"]) for r in rows]
        check("T3 killed run left a partial execution", 1 <= n_k < 9, n_k)
        check("T3 resume completes without duplicate rows", rc == 0 and len(keys) == 9 == len(set(keys)), (rc, len(keys)))
        ref = {rid for r in rows for s in r["steps"].values() if "cost" in s for rid in s["cost"]["request_ids"]}
        scored = [x for x in reqs if x["role"] in ("TOP4", "TOP6", "TOP8", "LER_REPAIR")]
        disc = [x for x in scored if x["request_id"] not in ref]
        check("T3 discarded requests are exactly the unreferenced ones", len(scored) == len(ref) + len(disc) and len(ref) == len({x["request_id"] for x in scored} & ref))
        check("T3 positions/orders of resumed rows follow the fixed schedule", all(r["order_index"] == (r["position"] + 2) % 6 for r in rows))

        # ---------------- T4 fingerprint refusal ---------------------------------------------------------
        rc = run(lim + ["--clip", "1500"], "e1", "e1_changed.log")
        check("T4 changed configuration refuses to resume (exit 4)", rc == 4, rc)

        # ---------------- T5 budget stop ------------------------------------------------------------------
        rc = run(["--execution", "3", "--limit-per-dataset", "3", "--allow-limited", "--max-reader-calls", "5"], "e3", "e3.log")
        st = (work / "e3/status.txt").read_text() if (work / "e3/status.txt").exists() else ""
        check("T5 budget stop exits 5 with STATUS=STOPPED_BUDGET", rc == 5 and "STATUS=STOPPED_BUDGET" in st, (rc, st[:40]))

        # ---------------- repair path over every test run (the mock abstains by prompt hash) -------------
        allrows = [r for o in ("smoke", "e1", "e2") for r in jl(work / f"{o}/rows.jsonl")]
        rep = [r for r in allrows if r["LER"]["triggered"]]
        check("R  at least one LER repair exercised across the test runs", len(rep) >= 1, len(rep))
        ok = True
        for r in rep:
            b = bb[(r["dataset"], r["example_id"])]; rp = r["steps"]["LER_REPAIR"]; ev = [e["pid"] for e in rp["evidence"]]
            ok &= (r["steps"]["TOP4"]["answer"] == "NOT_FOUND" and rp["trigger_reason"] in ("model_abstained", "rejected_ungrounded")
                   and ev[:4] == b["e0"][:4] and not set(rp["added"]) & set(b["e0"]) and len(rp["added"]) <= 2
                   and rp["ce_pairs"] == r["shared"]["pool_size"] - len(b["e0"]) and r["LER"]["answer"] == rp["answer"]
                   and r["LER"]["unit_wall_s"] >= r["unit_wall_s"]["TOP4"] + rp["selection_s"])
        check("R  repair rows: TOP4 final NOT_FOUND, E0 first, <=2 added, CE pairs = pool - E0, unit clock covers TOP4 + selection", ok)

        # ---------------- T6 schedule and the no-candidate path ---------------------------------------------
        sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent))
        sys.path.insert(0, str(root))
        import importlib; cr = importlib.import_module("cr_runner")
        from v2_common import closed_pool_passages, ler_select
        from cessa_phase1.evaluation.benchmark_loader import load_benchmark
        small_key = next(k for k in ids if bb[k]["pool"] and len(bb[k]["pool"]) <= 4)
        ex = next(e for e in load_benchmark(small_key[0], str(root / d / f"{small_key[0]}_test500_seed{c}.jsonl"), limit=None, seed=42, shuffle=False)
                  if str(e.example_id) == small_key[1])
        pool = closed_pool_passages(small_key[0], ex); pid2p = {p.pid: p for p in pool}
        sel = ler_select(None, ex.question, [pid2p[x] for x in bb[small_key]["e0"]], pool, 2)
        check("T6 pool <= 4: LER adds nothing and scores no pair (repair re-reads E0)", sel["added"] == [] and sel["ce_pairs"] == 0)
        check("T6 six orders = all permutations of the three units", len(cr.ORDERS) == 6 and len({tuple(o) for o in cr.ORDERS}) == 6)
        use = collections.Counter((pos + 2 * (e - 1)) % 6 for e in (1,) for pos in range(1500))
        check("T6 each order used 250 times per execution", set(use.values()) == {250})
        sc = subprocess.run([PY, str(HERE / "schedule_check.py"), "--out", str(work / "schedule_check.json")], cwd=root, env=env,
                            capture_output=True, text=True)
        scj = json.loads((work / "schedule_check.json").read_text()) if (work / "schedule_check.json").exists() else {}
        check("T6 nine actual schedules: per-execution balance holds (each order 250x, positions and adjacencies equal)",
              sc.returncode == 0 and scj.get("per_execution_balance_holds") is True, sc.stdout[-300:])
        check("T6 per-question distinct-order counts reported for every question (not guaranteed)",
              all(sum(scj[f"cohort_{c_}"]["per_question_across_executions"]["questions_by_number_of_distinct_orders"].values()) == 1500 for c_ in ("101", "102", "103")))
        check("T6 runner rows follow order_index(position, execution)", all(r["order_index"] == cr.order_index(r["position"], r["execution"])
              for o in ("smoke", "e1", "e2") for r in jl(work / f"{o}/rows.jsonl")))
        prev = collections.Counter((o[i], o[i + 1]) for o in cr.ORDERS for i in range(2))
        check("T6 each unit immediately precedes each other unit equally often", len(set(prev.values())) == 1 and len(prev) == 6)
        pos_bal = collections.Counter((o.index(u), u) for o in cr.ORDERS for u in cr.UNITS)
        check("T6 each unit appears in each position equally often", set(pos_bal.values()) == {2})
    finally:
        mock.terminate(); mock.wait()
    print(f"\n{'ALL PASS' if not FAILS else 'FAILURES: ' + ', '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
