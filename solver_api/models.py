from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class TaskStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class SolveVersion(str, Enum):
    V2 = "v2"
    V3 = "v3"


@dataclass
class SolveSpec:
    page_url: str
    sitekey: str
    version: SolveVersion
    enterprise: bool = False
    action: Optional[str] = None
    min_score: Optional[float] = None
    invisible: bool = False
    proxy: Optional[str] = None
    user_agent: Optional[str] = None
    rounds: int = 4
    timeout_seconds: int = 240
    solve_image: bool = False
    window: str = "off"
    fingerprint: Optional[str] = None
    anchor_url: Optional[str] = None
    task_type: str = "RecaptchaTask"
    raw: Dict[str, Any] = field(default_factory=dict)


class RecaptchaTaskInput(BaseModel):
    type: str = Field(..., description="2Captcha-style task type")
    websiteURL: Optional[str] = None
    websiteKey: Optional[str] = None
    pageAction: Optional[str] = None
    action: Optional[str] = None
    minScore: Optional[float] = None
    isInvisible: Optional[bool] = None
    enterprise: Optional[bool] = None
    anchorUrl: Optional[str] = None
    fingerprint: Optional[str] = None
    enterprisePayload: Optional[Dict[str, Any]] = None
    userAgent: Optional[str] = None
    proxyType: Optional[str] = None
    proxyAddress: Optional[str] = None
    proxyPort: Optional[int] = None
    proxyLogin: Optional[str] = None
    proxyPassword: Optional[str] = None
    proxy: Optional[str] = None
    timeoutSeconds: int = Field(default=240, ge=15, le=900)
    rounds: int = Field(default=4, ge=1, le=12)
    solveImage: bool = False
    window: str = "off"

    @field_validator("websiteURL")
    @classmethod
    def validate_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        if not value.startswith(("http://", "https://")):
            raise ValueError("websiteURL must be an http(s) URL")
        return value


class CreateTaskRequest(BaseModel):
    clientKey: Optional[str] = None
    task: RecaptchaTaskInput
    softId: Optional[int] = None
    callbackUrl: Optional[str] = None


class GetTaskResultRequest(BaseModel):
    clientKey: Optional[str] = None
    taskId: str


class NativeSolveRequest(BaseModel):
    url: Optional[str] = None
    sitekey: Optional[str] = None
    version: Literal["v2", "v3"] = "v3"
    enterprise: bool = False
    action: Optional[str] = None
    minScore: Optional[float] = None
    invisible: bool = False
    proxy: Optional[str] = None
    anchorUrl: Optional[str] = None
    fingerprint: Optional[str] = None
    userAgent: Optional[str] = None
    timeoutSeconds: int = Field(default=240, ge=15, le=900)
    rounds: int = Field(default=4, ge=1, le=12)
    solveImage: bool = False
    window: str = "off"
    wait: bool = True
    clientKey: Optional[str] = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        if not value.startswith(("http://", "https://")):
            raise ValueError("url must be an http(s) URL")
        return value


@dataclass
class TaskRecord:
    spec: SolveSpec
    client_key_hash: Optional[str] = None
    soft_id: Optional[int] = None
    callback_url: Optional[str] = None
    task_id: str = field(default_factory=lambda: uuid4().hex)
    status: TaskStatus = TaskStatus.QUEUED
    solution: Optional[Dict[str, Any]] = None
    error_code: Optional[str] = None
    error_description: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    ended_at: Optional[float] = None
    duration_ms: Optional[int] = None

    def result_payload(self) -> Dict[str, Any]:
        if self.status in (TaskStatus.QUEUED, TaskStatus.PROCESSING):
            return {
                "errorId": 0,
                "status": "processing",
                "taskId": self.task_id,
                "createTime": int(self.created_at),
            }
        if self.status == TaskStatus.ERROR:
            return {
                "errorId": 1,
                "status": "error",
                "taskId": self.task_id,
                "errorCode": self.error_code or "ERROR_CAPTCHA_UNSOLVABLE",
                "errorDescription": self.error_description or "captcha could not be solved",
                "createTime": int(self.created_at),
                "endTime": int(self.ended_at or time.time()),
            }
        return {
            "errorId": 0,
            "status": "ready",
            "taskId": self.task_id,
            "solution": self.solution or {},
            "cost": "0.000",
            "ip": self.proxy_ip_label(),
            "createTime": int(self.created_at),
            "endTime": int(self.ended_at or time.time()),
            "solveCount": 1,
            "elapsedMilliseconds": self.duration_ms,
        }

    def native_payload(self) -> Dict[str, Any]:
        return {
            "id": self.task_id,
            "status": self.status.value,
            "type": self.spec.task_type,
            "version": self.spec.version.value,
            "enterprise": self.spec.enterprise,
            "websiteURL": self.spec.page_url,
            "websiteKey": self.spec.sitekey,
            "action": self.spec.action,
            "requestedMinScore": self.spec.min_score,
            "solution": self.solution,
            "error": (
                {"code": self.error_code, "description": self.error_description}
                if self.status == TaskStatus.ERROR else None
            ),
            "createdAt": int(self.created_at),
            "startedAt": int(self.started_at) if self.started_at else None,
            "endedAt": int(self.ended_at) if self.ended_at else None,
            "durationMs": self.duration_ms,
        }

    def proxy_ip_label(self) -> Optional[str]:
        if not self.spec.proxy:
            return None
        try:
            from urllib.parse import urlparse
            return urlparse(self.spec.proxy).hostname
        except Exception:
            return "proxy"
