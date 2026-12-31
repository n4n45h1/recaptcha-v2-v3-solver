#!/usr/bin/env python3
"""Reproducible benchmark harness for the request-based reCAPTCHA solver.

The script never fabricates results. Every row is produced by running the CLI,
the API, or a caller-supplied solver command in the current environment.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import queue
import resource
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]


def _rss_kb(pid: int) -> int:
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return 0


def _monitor_rss(pid: int, out: dict, stop: threading.Event):
    peak = 0
    while not stop.is_set():
        peak = max(peak, _rss_kb(pid))
        out["peak_rss_kb"] = peak
        time.sleep(0.05)
    out["peak_rss_kb"] = peak


def run_process(cmd: list[str], timeout: float, env: dict | None = None,
                cwd: Path = ROOT) -> dict:
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    proc = subprocess.Popen(
        cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True)
    stop = threading.Event()
    rss = {}
    monitor = threading.Thread(target=_monitor_rss, args=(proc.pid, rss, stop), daemon=True)
    monitor.start()
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        stdout, stderr = proc.communicate()
    finally:
        stop.set()
        monitor.join(timeout=1)
    elapsed = time.perf_counter() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (after.ru_utime - before.ru_utime) + (after.ru_stime - before.ru_stime)
    return {
        "cmd": cmd,
        "exit": proc.returncode,
        "elapsed_s": elapsed,
        "cpu_s": cpu,
        "peak_rss_mb": round((rss.get("peak_rss_kb") or 0) / 1024, 1),
        "timed_out": timed_out,
        "stdout": stdout,
        "stderr": stderr,
    }


def http_json(url: str, payload: dict | None = None, timeout: float = 30) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def wait_health(port: int, timeout: float = 30) -> float:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/health", timeout=1) as resp:
                if resp.status == 200:
                    return time.monotonic()
        except Exception:
            time.sleep(0.05)
    raise TimeoutError("API did not become healthy")


def start_api(args, solver_command: str | None = None):
    env = dict(os.environ)
    env["RC_WORKERS"] = str(args.workers)
    if solver_command:
        env["RC_SOLVER_COMMAND"] = solver_command
    started = time.perf_counter()
    proc = subprocess.Popen(
        [sys.executable, "api_server.py", "--host", "127.0.0.1",
         "--port", str(args.api_port), "--workers", str(args.workers)],
        cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True)
    stop = threading.Event()
    rss = {}
    monitor = threading.Thread(target=_monitor_rss, args=(proc.pid, rss, stop), daemon=True)
    monitor.start()
    try:
        wait_health(args.api_port)
    except Exception:
        proc.terminate()
        proc.communicate(timeout=10)
        stop.set()
        raise
    startup_s = time.perf_counter() - started
    return proc, stop, rss, startup_s


def stop_api(proc: subprocess.Popen, stop: threading.Event, rss: dict):
    rss["peak_rss_kb"] = max(rss.get("peak_rss_kb") or 0, _rss_kb(proc.pid))
    proc.terminate()
    try:
        proc.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
    rss["peak_rss_kb"] = max(rss.get("peak_rss_kb") or 0, _rss_kb(proc.pid))
    stop.set()


def task_type(args) -> str:
    version = "V3" if args.version == "v3" else "V2"
    enterprise = "Enterprise" if args.enterprise else ""
    proxyless = "Proxyless" if not args.proxy else ""
    return f"Recaptcha{version}{enterprise}Task{proxyless}"


def cli_command(args) -> list[str]:
    cmd = [sys.executable, "solve_service.py", "--version", args.version,
           "--url", args.url, "--sitekey", args.sitekey,
           "--rounds", str(args.rounds), "--window", "off"]
    if args.enterprise:
        cmd.append("--enterprise")
    if args.action:
        cmd += ["--action", args.action]
    if args.proxy:
        cmd += ["--proxy", args.proxy]
    if args.invisible:
        cmd.append("--invisible")
    return cmd


def bench_startup(args) -> dict:
    help_result = run_process([sys.executable, "solve_service.py", "--help"], 30)
    proc, stop, rss, startup_s = start_api(args, solver_command=args.solver_command)
    stop_api(proc, stop, rss)
    return {
        "cli_help_seconds": round(help_result["elapsed_s"], 3),
        "api_ready_seconds": round(startup_s, 3),
        "api_peak_rss_mb": round((rss.get("peak_rss_kb") or 0) / 1024, 1),
    }


def bench_cli(args) -> dict:
    rows = []
    for idx in range(args.runs):
        result = run_process(cli_command(args), args.timeout)
        stdout_lines = [line.strip() for line in result["stdout"].splitlines() if line.strip()]
        token = stdout_lines[-1] if stdout_lines else ""
        rows.append({
            "run": idx + 1,
            "ok": result["exit"] == 0 and len(token) > 100,
            "elapsed_s": round(result["elapsed_s"], 3),
            "cpu_s": round(result["cpu_s"], 3),
            "peak_rss_mb": result["peak_rss_mb"],
            "exit": result["exit"],
            "token_len": len(token),
            "error": _tail(result["stderr"], 300) if result["exit"] else None,
        })
    return {"mode": "cli", "runs": rows, "summary": summarize(rows)}


def _api_one_task(args, port: int) -> dict:
    task_payload = {
        "clientKey": "benchmark",
        "task": {
            "type": task_type(args),
            "websiteURL": args.url,
            "websiteKey": args.sitekey,
            "pageAction": args.action,
            "action": args.action,
            "isInvisible": args.invisible,
            "enterprise": args.enterprise,
            "proxy": args.proxy,
            "timeoutSeconds": int(args.timeout),
        },
    }
    created = http_json(f"http://127.0.0.1:{port}/createTask", task_payload)
    if created.get("errorId"):
        return {"ok": False, "error": created}
    task_id = created["taskId"]
    started = time.perf_counter()
    deadline = started + args.timeout + 30
    while time.monotonic() < deadline:
        result = http_json(f"http://127.0.0.1:{port}/getTaskResult", {
            "clientKey": "benchmark", "taskId": task_id})
        if result.get("status") != "processing":
            solution = result.get("solution") or {}
            token = solution.get("gRecaptchaResponse") or ""
            return {
                "ok": result.get("status") == "ready" and len(token) > 100,
                "elapsed_s": round(time.perf_counter() - started, 3),
                "token_len": len(token),
                "error": result.get("errorDescription"),
            }
        time.sleep(0.2)
    return {"ok": False, "elapsed_s": round(time.perf_counter() - started, 3),
            "error": "benchmark timeout"}


def bench_api(args) -> dict:
    proc, stop, rss, startup_s = start_api(args, solver_command=args.solver_command)
    try:
        started = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            rows = list(pool.map(lambda _: _api_one_task(args, args.api_port),
                                 range(args.runs)))
        total_s = time.perf_counter() - started
        for idx, row in enumerate(rows):
            row["run"] = idx + 1
            row.setdefault("elapsed_s", 0)
            row.setdefault("token_len", 0)
            row.setdefault("cpu_s", None)
            row.setdefault("peak_rss_mb", None)
        return {
            "mode": "api",
            "startup_s": round(startup_s, 3),
            "total_s": round(total_s, 3),
            "workers": args.workers,
            "concurrency": args.concurrency,
            "server_peak_rss_mb": round((rss.get("peak_rss_kb") or 0) / 1024, 1),
            "runs": rows,
            "summary": summarize(rows),
        }
    finally:
        stop_api(proc, stop, rss)


def summarize(rows: list[dict]) -> dict:
    successful = [r for r in rows if r.get("ok")]
    times = [r["elapsed_s"] for r in successful]
    cpu = [r.get("cpu_s") for r in successful if r.get("cpu_s") is not None]
    rss = [r.get("peak_rss_mb") for r in successful if r.get("peak_rss_mb") is not None]
    return {
        "runs": len(rows),
        "success": len(successful),
        "failure": len(rows) - len(successful),
        "success_rate": round(len(successful) / len(rows), 4) if rows else None,
        "median_s": round(median(times), 3) if times else None,
        "mean_s": round(mean(times), 3) if times else None,
        "min_s": round(min(times), 3) if times else None,
        "max_s": round(max(times), 3) if times else None,
        "mean_cpu_s": round(mean(cpu), 3) if cpu else None,
        "peak_rss_mb": round(max(rss), 1) if rss else None,
        "errors": _error_counts(rows),
    }


def _error_counts(rows):
    counts = {}
    for row in rows:
        if row.get("ok"):
            continue
        text = str(row.get("error") or f"exit_{row.get('exit')}")
        label = "timeout" if "timeout" in text.lower() else text.splitlines()[0][:80]
        counts[label] = counts.get(label, 0) + 1
    return counts


def _tail(text: str, size: int) -> str:
    return text[-size:].strip()


def markdown(result: dict) -> str:
    lines = ["# Benchmark results", "", "```json", json.dumps(result, indent=2), "```", ""]
    if "summary" in result:
        summary = result["summary"]
        lines += [
            "| Metric | Value |",
            "|---|---:|",
            f"| Runs | {summary['runs']} |",
            f"| Success | {summary['success']} |",
            f"| Failure | {summary['failure']} |",
            f"| Median seconds | {summary['median_s']} |",
            f"| Mean seconds | {summary['mean_s']} |",
            f"| Peak RSS MB | {summary['peak_rss_mb']} |",
        ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="benchmark the local reCAPTCHA solver")
    parser.add_argument("--mode", choices=("startup", "cli", "api"), required=True)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--version", choices=("v2", "v3"), default="v3")
    parser.add_argument("--enterprise", action="store_true")
    parser.add_argument("--url", default="https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php")
    parser.add_argument("--sitekey", default="6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9")
    parser.add_argument("--action", default="examples/v3scores")
    parser.add_argument("--proxy", default=os.environ.get("RC_PROXY"))
    parser.add_argument("--invisible", action="store_true")
    parser.add_argument("--api-port", type=int, default=18090)
    parser.add_argument("--solver-command", help="replacement solver command for API tests")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "benchmark.json")
    args = parser.parse_args()
    if args.mode == "startup":
        result = bench_startup(args)
    elif args.mode == "cli":
        result = bench_cli(args)
    else:
        result = bench_api(args)
    result["environment"] = {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "cpu_count": os.cpu_count(),
        "generated_at": int(time.time()),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    md = args.out.with_suffix(".md")
    md.write_text(markdown(result), encoding="utf-8")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
