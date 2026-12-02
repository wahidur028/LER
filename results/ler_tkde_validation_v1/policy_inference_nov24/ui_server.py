#!/usr/bin/env python3
"""Browser interface: choose a question and passage settings, see each answer, the correct answer and response time.

Standard library only (nothing is installed into the experiment environment). Listens on 127.0.0.1 only.
Every question run from the page is logged to runs/ui_<UTC time>/ (results.jsonl, requests.jsonl, run_manifest.json),
in the same format as ler_infer.py, so verify_against_saved.py works on it.

    cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/policy_inference_nov24
    /home/jovyan/anaconda3/envs/care/bin/python -I ui_server.py [--port 7860]
then open http://localhost:7860 (VS Code forwards the port automatically; see its PORTS tab). Stop with Ctrl+C.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))      # python -I does not add the script's folder
from policy_engine import DATASETS, HERE, POLICIES, Engine, load_cohort  # noqa: E402

COHORTS = ("101", "102", "103")
S = {"engine": None, "error": None, "log": None, "n_runs": 0, "current": None}
LOAD_LOCK, JOB_LOCK = threading.Lock(), threading.Lock()
JOBS: dict = {}          # job id -> {status: running|done|error, started, result | error}; the page polls /api/job


def run_job(jid, c, ds, qid, pols, force):
    """Runs one question in a background thread, so no browser connection is held open for the whole run."""
    try:
        it = cohort(c, ds)[qid]; eng = S["engine"]
        row, reqs = eng.run(ds, qid, it["question"], it["pool"], it["refs"], pols, force)
        row["cohort"] = c
        with open(S["log"] / "results.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        with open(S["log"] / "requests.jsonl", "a", encoding="utf-8") as fh:
            for x in reqs:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        S["n_runs"] += 1
        byid = {p.pid: p for p in it["pool"]}
        pool = [{"pid": r["pid"], "title": r["title"], "score": r["score"], "text": byid[r["pid"]].text,
                 "gold": r["pid"] in it["gold_pids"]} for r in row["ranking"]]
        JOBS[jid].update(status="done", result={"row": row, "pool": pool, "saved_abstained": it["saved_abstained"]})
    except Exception as exc:
        traceback.print_exc(); JOBS[jid].update(status="error", error=f"{type(exc).__name__}: {exc}")
    finally:
        JOBS[jid]["finished"] = time.time()
        print(f"{time.strftime('%H:%M:%S')} job {jid} {JOBS[jid]['status']} {c} {ds} {qid} {','.join(pols)} "
              f"{JOBS[jid]['finished'] - JOBS[jid]['started']:.1f}s", flush=True)


def cohort(c, ds):
    with LOAD_LOCK:
        return load_cohort(c, ds)


def start_engine():
    try:
        eng = Engine(); eng.__enter__()
        log = HERE / "runs" / time.strftime("ui_%Y%m%dT%H%M%SZ", time.gmtime()); log.mkdir(parents=True)
        (log / "run_manifest.json").write_text(json.dumps({"tool": "ui_server.py", "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                                          **eng.manifest()}, indent=2))
        S["log"], S["engine"] = log, eng
        print(f"model ready; logging to {log}", flush=True)
    except Exception as exc:                                   # shown on the page
        S["error"] = f"{type(exc).__name__}: {exc}"; traceback.print_exc()


class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):                         # quiet console
        pass

    def send(self, code, obj, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close"); self.close_connection = True      # never reuse a forwarded socket
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                return self.send(200, (HERE / "ui.html").read_bytes(), "text/html")
            if u.path == "/api/status":
                eng = S["engine"]; cur = JOBS.get(S["current"] or "", {})
                return self.send(200, {"ready": eng is not None, "busy": cur.get("status") == "running", "error": S["error"],
                                       "runs": S["n_runs"], "log": str(S["log"]) if S["log"] else None})
            if u.path == "/api/job":
                j = JOBS.get(q.get("id", ""))
                if j is None:
                    return self.send(200, {"status": "unknown"})
                return self.send(200, {"status": j["status"], "elapsed": (j.get("finished") or time.time()) - j["started"],
                                       **({"result": j["result"]} if j["status"] == "done" else {}),
                                       **({"error": j["error"]} if j["status"] == "error" else {})})
            if u.path == "/api/questions":
                c, ds = q.get("cohort"), q.get("dataset")
                if c not in COHORTS or ds not in DATASETS:
                    return self.send(400, {"error": "bad cohort or dataset"})
                return self.send(200, [{"id": k, "q": v["question"], "abst": v["saved_abstained"]} for k, v in cohort(c, ds).items()])
            return self.send(404, {"error": "not found"})
        except Exception as exc:
            traceback.print_exc(); return self.send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/run":
            return self.send(404, {"error": "not found"})
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            c, ds, qid = str(req.get("cohort")), str(req.get("dataset")), str(req.get("id"))
            pols = [p for p in POLICIES if p in (req.get("policies") or [])]   # fixed display order
            if c not in COHORTS or ds not in DATASETS or not pols:
                return self.send(400, {"error": "choose a cohort, a dataset, a question and at least one setting"})
            items = cohort(c, ds)
            if qid not in items:
                return self.send(400, {"error": f"question {qid} not in cohort {c} / {ds}"})
            if S["engine"] is None:
                return self.send(503, {"error": S["error"] or "the model is still loading; try again in a moment"})
            with JOB_LOCK:
                cur = JOBS.get(S["current"] or "")
                if cur and cur["status"] == "running":
                    return self.send(409, {"error": "another question is running; wait for it to finish", "job": S["current"]})
                for old in sorted(JOBS, key=lambda k: JOBS[k]["started"])[:-20]:   # keep the last 20 jobs
                    JOBS.pop(old, None)
                jid = uuid.uuid4().hex[:12]
                JOBS[jid] = {"status": "running", "started": time.time()}; S["current"] = jid
            print(f"{time.strftime('%H:%M:%S')} job {jid} started {c} {ds} {qid} {','.join(pols)}", flush=True)
            threading.Thread(target=run_job, args=(jid, c, ds, qid, pols, bool(req.get("force_repair"))), daemon=True).start()
            return self.send(202, {"job": jid})
        except Exception as exc:
            traceback.print_exc(); return self.send(500, {"error": f"{type(exc).__name__}: {exc}"})


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=7860); ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), H)
    threading.Thread(target=start_engine, daemon=True).start()
    print(f"open http://localhost:{a.port}  (the model loads in the background; the page shows when it is ready)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if S["engine"]:
            S["engine"].__exit__(None, None, None)


if __name__ == "__main__":
    main()
