from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from .models import CreateTaskRequest, GetTaskResultRequest, NativeSolveRequest, TaskStatus
from .solver import SolverAdapter, SolverError, spec_from_2captcha, spec_from_native
from .tasks import TaskManager


def _api_key() -> Optional[str]:
    value = os.environ.get("RC_API_KEY") or os.environ.get("CAPTCHA_API_KEY")
    return value.strip() if value else None


def _authorized(provided: Optional[str]) -> bool:
    expected = _api_key()
    return not expected or provided == expected


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=401, detail={
        "errorId": 1,
        "errorCode": "ERROR_KEY_DOES_NOT_EXIST",
        "errorDescription": "invalid or missing API key",
    })


def create_app(root: Optional[Path] = None) -> FastAPI:
    root = root or Path(__file__).resolve().parents[1]
    solver = SolverAdapter(root=root)
    manager = TaskManager(
        solver=solver,
        workers=int(os.environ.get("RC_WORKERS", "2")),
        ttl_seconds=int(os.environ.get("RC_TASK_TTL", "3600")),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await manager.start()
        app.state.manager = manager
        app.state.solver = solver
        yield
        await manager.stop()

    app = FastAPI(
        title="Request-based reCAPTCHA Solver API",
        version="1.0.0",
        description=(
            "2Captcha v2-compatible asynchronous API plus a native REST API. "
            "The backend runs the local request-based reCAPTCHA solver; no 2Captcha "
            "service account is used."
        ),
        lifespan=lifespan,
    )

    async def task_manager() -> TaskManager:
        return app.state.manager

    @app.get("/", tags=["meta"])
    async def index():
        return {
            "name": "request-recaptcha-solver",
            "version": "1.0.0",
            "apis": ["/createTask", "/getTaskResult", "/v1/solve", "/v1/tasks/{id}", "/in.php", "/res.php"],
            "docs": "/docs",
            "openapi": "/openapi.json",
        }

    @app.get("/health", tags=["meta"])
    async def health():
        return {
            "ok": True,
            "solver": str(solver.solver_path),
            "solverExists": solver.solver_path.exists(),
            "workers": manager.workers,
            "uptimeSeconds": int(manager.stats()["uptimeSeconds"]),
        }

    @app.get("/stats", tags=["meta"])
    async def stats(request: Request):
        key = request.headers.get("x-api-key") or request.query_params.get("key")
        if not _authorized(key):
            raise _unauthorized()
        return manager.stats()

    @app.post("/createTask", tags=["2captcha-v2"])
    async def create_task(payload: CreateTaskRequest):
        if not _authorized(payload.clientKey):
            raise _unauthorized()
        try:
            spec = spec_from_2captcha(payload.task)
        except SolverError as exc:
            return JSONResponse({
                "errorId": 1,
                "errorCode": exc.code,
                "errorDescription": exc.description,
            }, status_code=400)
        record = await manager.create(
            spec, client_key=payload.clientKey, soft_id=payload.softId,
            callback_url=payload.callbackUrl)
        return {"errorId": 0, "taskId": record.task_id}

    @app.post("/getTaskResult", tags=["2captcha-v2"])
    async def get_task_result(payload: GetTaskResultRequest):
        if not _authorized(payload.clientKey):
            raise _unauthorized()
        record = await manager.get(payload.taskId)
        if record is None:
            return {
                "errorId": 1,
                "errorCode": "ERROR_TASK_ABSENT",
                "errorDescription": "task not found or expired",
            }
        return record.result_payload()

    @app.post("/v1/solve", tags=["native"])
    async def native_solve(payload: NativeSolveRequest, request: Request):
        key = request.headers.get("x-api-key") or payload.clientKey
        if not _authorized(key):
            raise _unauthorized()
        try:
            spec = spec_from_native(payload.model_dump(exclude_none=True))
        except SolverError as exc:
            raise HTTPException(status_code=400, detail={
                "error": {"code": exc.code, "description": exc.description}})
        record = await manager.create(spec, client_key=key)
        if payload.wait:
            record = await manager.wait_ready(record.task_id, spec.timeout_seconds + 5)
            if record is None:
                raise HTTPException(status_code=404, detail={"error": "task expired"})
        return record.native_payload()

    @app.get("/v1/tasks/{task_id}", tags=["native"])
    async def native_task(task_id: str, request: Request):
        key = request.headers.get("x-api-key") or request.query_params.get("key")
        if not _authorized(key):
            raise _unauthorized()
        record = await manager.get(task_id)
        if record is None:
            raise HTTPException(status_code=404, detail={"error": "task not found"})
        return record.native_payload()

    async def _legacy_spec(request: Request):
        params = dict(request.query_params)
        if request.method == "POST":
            try:
                params.update(dict(await request.form()))
            except Exception:
                pass
        key = params.get("key") or params.get("clientKey")
        if not _authorized(key):
            raise PlainTextResponse("ERROR_KEY_DOES_NOT_EXIST", status_code=401)
        method = str(params.get("method") or "userrecaptcha").lower()
        if method not in {"userrecaptcha", "recaptcha"}:
            return PlainTextResponse("ERROR_WRONG_CAPTCHA_ID", status_code=400)
        version = str(params.get("version") or "v2").lower()
        enterprise = str(params.get("enterprise") or "0") in {"1", "true", "yes"}
        invisible = str(params.get("invisible") or "0") in {"1", "true", "yes"}
        proxy = params.get("proxy") or None
        proxy_type = params.get("proxytype") or params.get("proxyType")
        if proxy and proxy_type and "://" not in proxy:
            proxy = f"{str(proxy_type).lower()}://{proxy}"
        payload = {
            "url": params.get("pageurl") or params.get("url"),
            "sitekey": params.get("googlekey") or params.get("sitekey"),
            "version": "v3" if version == "v3" else "v2",
            "enterprise": enterprise,
            "action": params.get("action"),
            "minScore": params.get("min_score") or params.get("minScore"),
            "invisible": invisible,
            "proxy": proxy,
            "anchorUrl": params.get("anchor"),
            "type": f"Recaptcha{version.upper()}EnterpriseTask" if enterprise else f"Recaptcha{version.upper()}Task",
        }
        try:
            spec = spec_from_native(payload)
        except SolverError as exc:
            return PlainTextResponse(exc.code, status_code=400)
        record = await manager.create(spec, client_key=key)
        return PlainTextResponse(f"OK|{record.task_id}")

    @app.api_route("/in.php", methods=["GET", "POST"], include_in_schema=False)
    async def legacy_in(request: Request):
        return await _legacy_spec(request)

    @app.api_route("/res.php", methods=["GET", "POST"], include_in_schema=False)
    async def legacy_res(request: Request):
        params = dict(request.query_params)
        if request.method == "POST":
            try:
                params.update(dict(await request.form()))
            except Exception:
                pass
        key = params.get("key") or params.get("clientKey")
        if not _authorized(key):
            return PlainTextResponse("ERROR_KEY_DOES_NOT_EXIST", status_code=401)
        if str(params.get("action") or "get").lower() != "get":
            return PlainTextResponse("ERROR_WRONG_ACTION", status_code=400)
        task_id = params.get("id") or params.get("taskid")
        record = await manager.get(str(task_id)) if task_id else None
        if record is None:
            return PlainTextResponse("ERROR_CAPTCHA_UNSOLVABLE", status_code=404)
        if record.status in (TaskStatus.QUEUED, TaskStatus.PROCESSING):
            return PlainTextResponse("CAPCHA_NOT_READY")
        if record.status == TaskStatus.ERROR:
            return PlainTextResponse(record.error_code or "ERROR_CAPTCHA_UNSOLVABLE")
        token = (record.solution or {}).get("gRecaptchaResponse") or ""
        return PlainTextResponse(f"OK|{token}")

    return app


app = create_app()
