"""WP-v1 resource sampler (PROTOCOL_P.md section 7). Every --interval seconds, until the runner process exits, append one
CSV row: UTC time; GPU use %, GPU memory used (MiB) and GPU power (W) from nvidia-smi (whole device); CPU % and RSS (MiB)
of the runner process (with children) and of the Ollama processes (ollama, llama-server); whole-system CPU %.
Device values include any other GPU client (for example the policy-inference web page); the analysis states this.

    python resource_sampler.py --pid <runner pid> --out <csv> [--interval 2]
"""
from __future__ import annotations
import argparse, csv, subprocess, time
from datetime import datetime, timezone
import psutil

FIELDS = ("utc", "gpu_util_pct", "gpu_mem_used_mib", "gpu_power_w", "runner_cpu_pct", "runner_rss_mib",
          "ollama_cpu_pct", "ollama_rss_mib", "system_cpu_pct")


def gpu():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,power.draw", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10).stdout.strip().splitlines()[0]
        u, m, p = (x.strip() for x in o.split(","))
        return float(u), float(m), float(p)
    except Exception:
        return None, None, None


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--pid", type=int, required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--interval", type=float, default=2.0); a = ap.parse_args()
    try: runner = psutil.Process(a.pid)
    except psutil.NoSuchProcess: return 0
    ollama = [p for p in psutil.process_iter(["name", "cmdline"]) if "ollama" in (p.info["name"] or "") or
              any("llama-server" in c or c.endswith("/ollama") for c in (p.info["cmdline"] or []))]
    procs = lambda: [runner] + runner.children(recursive=True)
    for p in procs() + ollama:
        try: p.cpu_percent(None)
        except psutil.Error: pass
    psutil.cpu_percent(None)
    with open(a.out, "a", newline="") as h:
        w = csv.writer(h)
        if h.tell() == 0: w.writerow(FIELDS)
        while runner.is_running() and runner.status() != psutil.STATUS_ZOMBIE:
            time.sleep(a.interval)
            def agg(ps):
                c = r = 0.0
                for p in ps:
                    try: c += p.cpu_percent(None); r += p.memory_info().rss / 2 ** 20
                    except psutil.Error: pass
                return c, r
            try: rc, rr = agg(procs())
            except psutil.Error: break
            oc, orr = agg(ollama); u, m, pw = gpu()
            w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"), u, m, pw, round(rc, 1), round(rr, 1),
                        round(oc, 1), round(orr, 1), psutil.cpu_percent(None)]); h.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
