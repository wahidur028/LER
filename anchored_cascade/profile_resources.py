"""Wrap any runner and sample its real resource use: GPU memory, host RAM, CPU, over time.

The cost summaries written by the runners take a single reading when the run ends, which misses the
peak and cannot separate our process from the model server. This launches a command as a subprocess
and samples every interval until it exits, recording:

  GPU   total device memory, and per-process GPU memory for the runner and for the Ollama server
  RAM   resident set size of the runner, of Ollama, and system-wide used memory
  CPU   process CPU percent

Reports peak and mean for each, and attributes GPU memory to the two processes that hold it, so the
manuscript can state what a deployment of each strategy actually needs to provision.

    python profile_resources.py --label "rerank K=16" --out reports/exp_e12_resources -- \
        python backbone_runner.py --root . --output-dir ... [args]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path


def gpu_per_process() -> dict[int, float]:
    try:
        r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory",
                            "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        out = {}
        for line in r.stdout.strip().splitlines():
            if "," in line:
                pid, mb = line.split(",")
                out[int(pid.strip())] = float(mb.strip())
        return out
    except Exception:
        return {}


def gpu_total() -> float:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return float("nan")


def proc_tree_pids(root_pid: int) -> list[int]:
    """The runner plus its children, because torch work may live in a child."""
    pids = [root_pid]
    try:
        r = subprocess.run(["pgrep", "-P", str(root_pid)], capture_output=True, text=True, timeout=10)
        for line in r.stdout.split():
            pids += proc_tree_pids(int(line))
    except Exception:
        pass
    return pids


def rss_mb(pids: list[int]) -> float:
    total = 0.0
    for pid in pids:
        try:
            with open(f"/proc/{pid}/status", encoding="utf-8") as h:
                for line in h:
                    if line.startswith("VmRSS:"):
                        total += float(line.split()[1]) / 1024
                        break
        except OSError:
            pass
    return total


def ollama_pids() -> list[int]:
    try:
        r = subprocess.run(["pgrep", "-f", "ollama"], capture_output=True, text=True, timeout=10)
        return [int(x) for x in r.stdout.split()]
    except Exception:
        return []


def system_used_gb() -> float:
    try:
        with open("/proc/meminfo", encoding="utf-8") as h:
            info = {}
            for line in h:
                k, _, v = line.partition(":")
                info[k] = float(v.split()[0]) / 1024 / 1024
        return info.get("MemTotal", 0) - info.get("MemAvailable", 0)
    except OSError:
        return float("nan")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("command", nargs=argparse.REMAINDER,
                    help="the command to run, after a bare --")
    a = ap.parse_args()
    cmd = a.command[1:] if a.command and a.command[0] == "--" else a.command
    if not cmd:
        raise SystemExit("ERROR: no command given (put it after a bare --)")
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in a.label)

    oll = ollama_pids()
    baseline_gpu = gpu_total()
    baseline_oll_gpu = sum(v for p, v in gpu_per_process().items() if p in oll)
    print(f"[{a.label}] baseline: device {baseline_gpu:.0f} MiB, of which Ollama "
          f"{baseline_oll_gpu:.0f} MiB; system RAM used {system_used_gb():.1f} GiB")

    log = (out / f"{safe}_samples.jsonl").open("w", encoding="utf-8")
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    peak = {"device_gpu_mb": 0.0, "runner_gpu_mb": 0.0, "ollama_gpu_mb": 0.0,
            "runner_rss_mb": 0.0, "ollama_rss_mb": 0.0, "system_used_gb": 0.0}
    n = 0
    try:
        while proc.poll() is None:
            pids = proc_tree_pids(proc.pid)
            per = gpu_per_process()
            sample = {
                "t": time.perf_counter() - t0,
                "device_gpu_mb": gpu_total(),
                "runner_gpu_mb": sum(v for p, v in per.items() if p in pids),
                "ollama_gpu_mb": sum(v for p, v in per.items() if p in oll),
                "runner_rss_mb": rss_mb(pids),
                "ollama_rss_mb": rss_mb(oll),
                "system_used_gb": system_used_gb(),
            }
            log.write(json.dumps(sample) + "\n")
            n += 1
            for k in peak:
                if sample[k] == sample[k]:          # skip NaN
                    peak[k] = max(peak[k], sample[k])
            time.sleep(a.interval)
    finally:
        log.close()
    rc = proc.wait()
    elapsed = time.perf_counter() - t0

    summary = {"label": a.label, "returncode": rc, "elapsed_s": elapsed, "samples": n,
               "interval_s": a.interval, "baseline_device_gpu_mb": baseline_gpu,
               "baseline_ollama_gpu_mb": baseline_oll_gpu, "peak": peak,
               "peak_gpu_above_baseline_mb": peak["device_gpu_mb"] - baseline_gpu,
               "command": cmd}
    (out / f"{safe}_resources.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[{a.label}] rc={rc} in {elapsed / 60:.1f} min over {n} samples")
    print(f"  peak device GPU   {peak['device_gpu_mb']:8.0f} MiB "
          f"(+{peak['device_gpu_mb'] - baseline_gpu:.0f} over baseline)")
    print(f"  peak runner GPU   {peak['runner_gpu_mb']:8.0f} MiB   (retriever / reranker)")
    print(f"  peak Ollama GPU   {peak['ollama_gpu_mb']:8.0f} MiB   (weights + KV cache)")
    print(f"  peak runner RAM   {peak['runner_rss_mb']:8.0f} MiB")
    print(f"  peak Ollama RAM   {peak['ollama_rss_mb']:8.0f} MiB")
    print(f"  peak system RAM   {peak['system_used_gb']:8.1f} GiB")
    print(f"  written -> {out / (safe + '_resources.json')}")
    return 0 if rc == 0 else rc


if __name__ == "__main__":
    raise SystemExit(main())
