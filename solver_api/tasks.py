from __future__ import annotations

import asyncio
import hashlib
import json
import time
import urllib.request
from collections import deque
from typing import Dict, Optional

from .models import SolveSpec, TaskRecord, TaskStatus
from .solver import SolverAdapter, SolverError


def _hash_key(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


class TaskManager:
    def __init__(self, solver: SolverAdapter, workers: int = 2, ttl_seconds: int = 3600):
        self.solver = solver
        self.workers = max(1, int(workers))
        self.ttl_seconds = ttl_seconds
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self.tasks: Dict[str, TaskRecord] = {}
        self._worker_tasks: list[asyncio.Task] = []
        self._lock = asyncio.Lock()
        self.started_at = time.time()
        self.completed_count = 0
        self.failed_count = 0
        self.total_duration_ms = 0
        self.recent: deque[str] = deque(maxlen=100)

    async def start(self):
        if self._worker_tasks:
            return
        for idx in range(self.workers):
            self._worker_tasks.append(asyncio.create_task(self._worker(idx)))

    async def stop(self):
        for task in self._worker_tasks:
            task.cancel()
        if self._worker_tasks:
            await asyncio.gather(*self._worker_tasks, return_exceptions=True)
        self._worker_tasks.clear()

    async def create(self, spec: SolveSpec, client_key: Optional[str] = None,
                     soft_id: Optional[int] = None,
                     callback_url: Optional[str] = None) -> TaskRecord:
        record = TaskRecord(
            spec=spec,
            client_key_hash=_hash_key(client_key),
            soft_id=soft_id,
            callback_url=callback_url,
        )
        async with self._lock:
            self._prune_locked()
            self.tasks[record.task_id] = record
        await self.queue.put(record.task_id)
        self.recent.append(record.task_id)
        return record

    async def get(self, task_id: str) -> Optional[TaskRecord]:
        self._prune_locked()
        return self.tasks.get(task_id)

    async def wait_ready(self, task_id: str, timeout: float) -> Optional[TaskRecord]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            record = await self.get(task_id)
            if record is None:
                return None
            if record.status in (TaskStatus.READY, TaskStatus.ERROR):
                return record
            await asyncio.sleep(0.1)
        return await self.get(task_id)

    async def _worker(self, index: int):
        while True:
            task_id = await self.queue.get()
            record = self.tasks.get(task_id)
            if record is None:
                self.queue.task_done()
                continue
            record.status = TaskStatus.PROCESSING
            record.started_at = time.time()
            try:
                record.solution = await self.solver.solve(record.spec)
                record.status = TaskStatus.READY
                record.error_code = None
                record.error_description = None
                self.completed_count += 1
            except SolverError as exc:
                record.status = TaskStatus.ERROR
                record.error_code = exc.code
                record.error_description = exc.description
                self.failed_count += 1
            except Exception as exc:
                record.status = TaskStatus.ERROR
                record.error_code = "ERROR_INTERNAL"
                record.error_description = str(exc)[:1000]
                self.failed_count += 1
            finally:
                record.ended_at = time.time()
                if record.started_at:
                    record.duration_ms = int((record.ended_at - record.started_at) * 1000)
                    self.total_duration_ms += record.duration_ms
                self.queue.task_done()
                if record.callback_url:
                    asyncio.create_task(self._deliver_callback(record))

    async def _deliver_callback(self, record: TaskRecord):
        payload = json.dumps(record.result_payload()).encode("utf-8")
        request = urllib.request.Request(
            record.callback_url, data=payload,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            await asyncio.to_thread(urllib.request.urlopen, request, timeout=15)
        except Exception:
            pass

    def _prune_locked(self):
        if not self.ttl_seconds:
            return
        cutoff = time.time() - self.ttl_seconds
        for task_id, record in list(self.tasks.items()):
            if record.created_at < cutoff and record.status in (TaskStatus.READY, TaskStatus.ERROR):
                del self.tasks[task_id]

    def stats(self) -> dict:
        total = self.completed_count + self.failed_count
        return {
            "uptimeSeconds": int(time.time() - self.started_at),
            "workers": self.workers,
            "queued": self.queue.qsize(),
            "processing": sum(1 for t in self.tasks.values() if t.status == TaskStatus.PROCESSING),
            "storedTasks": len(self.tasks),
            "completed": self.completed_count,
            "failed": self.failed_count,
            "successRate": round(self.completed_count / total, 4) if total else None,
            "averageDurationMs": int(self.total_duration_ms / total) if total else None,
            "recentTaskIds": list(self.recent)[-10:],
        }
