from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

from .models import RecaptchaTaskInput, SolveSpec, SolveVersion


class SolverError(Exception):
    def __init__(self, code: str, description: str):
        super().__init__(description)
        self.code = code
        self.description = description


_SUPPORTED_PREFIXES = {
    "recaptchav2enterprise": ("v2", True),
    "recaptchav3enterprise": ("v3", True),
    "recaptchaenterprise": ("v3", True),
    "recaptchav2": ("v2", False),
    "recaptchav3": ("v3", False),
}


def normalize_task_type(value: str) -> Tuple[str, bool]:
    compact = "".join(ch for ch in (value or "") if ch.isalnum()).lower()
    for prefix, (version, enterprise) in _SUPPORTED_PREFIXES.items():
        if compact.startswith(prefix):
            return version, enterprise
    raise SolverError("ERROR_TASK_NOT_SUPPORTED", f"unsupported task type: {value}")


def build_proxy(task: RecaptchaTaskInput) -> Optional[str]:
    scheme = (task.proxyType or "http").lower()
    if scheme not in {"http", "https", "socks4", "socks5"}:
        scheme = "http"
    if task.proxy:
        raw = task.proxy.strip()
        if not raw:
            return None
        if "://" in raw:
            return raw
        parts = raw.split(":")
        if len(parts) == 4:
            host, port, login, password = parts
            return f"{scheme}://{quote(login)}:{quote(password)}@{host}:{port}"
        return f"{scheme}://{raw}"
    if not (task.proxyAddress and task.proxyPort):
        return None
    auth = ""
    if task.proxyLogin:
        auth = quote(task.proxyLogin)
        if task.proxyPassword:
            auth += ":" + quote(task.proxyPassword)
        auth += "@"
    return f"{scheme}://{auth}{task.proxyAddress}:{task.proxyPort}"


def spec_from_2captcha(task: RecaptchaTaskInput) -> SolveSpec:
    version, mapped_enterprise = normalize_task_type(task.type)
    enterprise = task.enterprise if task.enterprise is not None else mapped_enterprise
    enterprise_payload = task.enterprisePayload or {}
    action = task.pageAction or task.action or enterprise_payload.get("action")
    if not task.websiteURL and not task.anchorUrl:
        raise SolverError("ERROR_ZERO_CAPTCHA_FILEDSIZE", "websiteURL or anchorUrl is required")
    if not task.websiteKey and not task.anchorUrl:
        raise SolverError("ERROR_ZERO_CAPTCHA_FILEDSIZE", "websiteKey or anchorUrl is required")
    return SolveSpec(
        page_url=task.websiteURL or "",
        sitekey=task.websiteKey or "",
        version=SolveVersion.V3 if version == "v3" else SolveVersion.V2,
        enterprise=bool(enterprise),
        action=action,
        min_score=task.minScore,
        invisible=bool(task.isInvisible),
        proxy=build_proxy(task),
        user_agent=task.userAgent,
        rounds=task.rounds,
        timeout_seconds=task.timeoutSeconds,
        solve_image=task.solveImage,
        window=task.window or "off",
        fingerprint=task.fingerprint,
        anchor_url=task.anchorUrl,
        task_type=task.type,
        raw=task.model_dump(exclude_none=True),
    )


def spec_from_native(payload: Dict[str, Any]) -> SolveSpec:
    url = payload.get("url") or payload.get("websiteURL") or ""
    sitekey = payload.get("sitekey") or payload.get("websiteKey") or ""
    anchor = payload.get("anchorUrl")
    if not url and not anchor:
        raise SolverError("missing_url", "url or anchorUrl is required")
    if not sitekey and not anchor:
        raise SolverError("missing_sitekey", "sitekey or anchorUrl is required")
    version = str(payload.get("version") or "v3").lower()
    if version not in {"v2", "v3"}:
        raise SolverError("invalid_version", "version must be v2 or v3")
    return SolveSpec(
        page_url=url,
        sitekey=sitekey,
        version=SolveVersion.V3 if version == "v3" else SolveVersion.V2,
        enterprise=bool(payload.get("enterprise")),
        action=payload.get("action") or payload.get("pageAction"),
        min_score=payload.get("minScore"),
        invisible=bool(payload.get("invisible")),
        proxy=payload.get("proxy"),
        user_agent=payload.get("userAgent"),
        rounds=int(payload.get("rounds") or 4),
        timeout_seconds=int(payload.get("timeoutSeconds") or 240),
        solve_image=bool(payload.get("solveImage")),
        window=payload.get("window") or "off",
        fingerprint=payload.get("fingerprint"),
        anchor_url=anchor,
        task_type=str(payload.get("type") or "NativeReCaptchaTask"),
        raw=dict(payload),
    )


class SolverAdapter:
    """Executes the request-based solver through its stable CLI contract."""

    def __init__(self, root: Optional[Path] = None, command: Optional[str] = None):
        self.root = root or Path(__file__).resolve().parents[1]
        self.command = command or os.environ.get("RC_SOLVER_COMMAND")
        self.solver_path = Path(os.environ.get("RC_SOLVER_PATH", self.root / "solve_service.py"))

    def build_command(self, spec: SolveSpec) -> list[str]:
        if self.command:
            return [part.format(
                url=spec.page_url,
                sitekey=spec.sitekey,
                version=spec.version.value,
                action=spec.action or "",
                proxy=spec.proxy or "",
            ) for part in self.command.split()]
        cmd = [sys.executable, str(self.solver_path), "--version", spec.version.value]
        if spec.page_url:
            cmd += ["--url", spec.page_url]
        if spec.sitekey:
            cmd += ["--sitekey", spec.sitekey]
        if spec.enterprise:
            cmd.append("--enterprise")
        if spec.action:
            cmd += ["--action", spec.action]
        if spec.anchor_url:
            cmd += ["--anchor", spec.anchor_url]
        if spec.fingerprint:
            cmd += ["--fingerprint", spec.fingerprint]
        if spec.proxy:
            cmd += ["--proxy", spec.proxy]
        if spec.invisible:
            cmd.append("--invisible")
        if spec.solve_image:
            cmd.append("--solve-image")
        if spec.window:
            cmd += ["--window", spec.window]
        cmd += ["--rounds", str(spec.rounds)]
        return cmd

    async def solve(self, spec: SolveSpec) -> Dict[str, Any]:
        cmd = self.build_command(spec)
        env = dict(os.environ)
        if spec.user_agent:
            env["RC_UA"] = spec.user_agent
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(self.root),
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            raise SolverError("ERROR_SOLVER_NOT_FOUND", str(exc)) from exc
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=spec.timeout_seconds)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            raise SolverError("ERROR_SOLVER_TIMEOUT",
                              f"solver timed out after {spec.timeout_seconds}s")
        out = stdout.decode("utf-8", "replace").strip().splitlines()
        err = stderr.decode("utf-8", "replace")
        token = out[-1].strip() if out else ""
        if proc.returncode != 0 or not token:
            tail = "\n".join(err.splitlines()[-4:])[-1000:]
            raise SolverError("ERROR_CAPTCHA_UNSOLVABLE",
                              tail or f"solver exited {proc.returncode} without a token")
        return {
            "gRecaptchaResponse": token,
            "token": token,
            "version": spec.version.value,
            "enterprise": spec.enterprise,
            "action": spec.action,
            "requestedMinScore": spec.min_score,
            "score": None,
        }
