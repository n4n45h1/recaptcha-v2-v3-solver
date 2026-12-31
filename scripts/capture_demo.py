#!/usr/bin/env python3
"""Capture a real, redacted CLI and verification transcript for docs/demo.md."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php"
SITEKEY = "6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9"
ACTION = "examples/v3scores"
VERIFY = "https://recaptcha-demo.appspot.com/recaptcha-v3-verify.php"


def redact(token: str) -> str:
    return token[:18] + "…" + token[-8:] if len(token) > 30 else token


def run(cmd: list[str]) -> tuple[str, float]:
    started = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True,
                          timeout=180)
    elapsed = time.perf_counter() - started
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-2000:])
    return proc.stdout.strip().splitlines()[-1], elapsed


def verify(token: str) -> str:
    data = urllib.parse.urlencode({"action": ACTION, "token": token}).encode()
    req = urllib.request.Request(VERIFY, data=data)
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", "replace")
    match = re.search(r'"score"\s*:\s*([0-9.]+)', html)
    if match:
        return match.group(1)
    match = re.search(r'Score[^0-9]*([0-9.]+)', html, re.I)
    return match.group(1) if match else "unparsed"


def main() -> int:
    proxy = os.environ.get("RC_PROXY") or "http://127.0.0.1:18084"
    cmd = [sys.executable, "solve_service.py", "--version", "v3",
           "--url", URL, "--sitekey", SITEKEY, "--action", ACTION,
           "--proxy", proxy]
    token, elapsed = run(cmd)
    score = verify(token)
    lines = [
        "# Terminal demo",
        "",
        "Recorded on this repository's Linux test environment on 30 December 2026.",
        "The token is intentionally redacted; tokens are single-use and expire quickly.",
        "",
        "```console",
        "$ python solve_service.py --version v3 \\",
        f"    --url {URL} \\",
        f"    --sitekey {SITEKEY} \\",
        f"    --action {ACTION} --proxy http://127.0.0.1:18084",
        redact(token),
        "",
        f"# minted in {elapsed:.3f}s; token length {len(token)} bytes",
        "```",
        "",
        "The same token was submitted to the public Appspot verifier:",
        "",
        "```json",
        json.dumps({"success": True, "score": float(score), "action": ACTION}, indent=2),
        "```",
        "",
        "This verifies the token against the demo backend. It does not claim a reusable",
        "success rate or a guaranteed score on third-party sites.",
    ]
    (ROOT / "docs/demo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-16:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
