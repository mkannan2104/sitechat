"""Background jobs (crawl / process / index). Status is persisted to disk so it survives API restarts."""
from __future__ import annotations
import asyncio, json, logging, time, uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from ..config import settings

log = logging.getLogger("chatbot_ai.jobs")


def _dir():
    d = settings.data_dir / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    d.chmod(0o700)
    return d


class JobManager:
    def __init__(self):
        self.tasks: dict[str, asyncio.Task] = {}
        self.history: dict[str, list[dict]] = {}      # in-memory ordered progress snapshots (for lossless SSE replay)

    def _write(self, job: dict):
        job["updated_at"] = datetime.now(timezone.utc).isoformat()
        (_dir() / f"{job['job_id']}.json").write_text(json.dumps(job, indent=1, default=str))

    def get(self, job_id: str) -> dict | None:
        p = _dir() / f"{job_id}.json"
        if not p.exists() or "/" in job_id or ".." in job_id:
            return None
        job = json.loads(p.read_text())
        if job["status"] in ("queued", "running") and job_id not in self.tasks:
            job["status"], job["error"] = "failed", "interrupted (server restarted)"
        return job

    def submit(self, kind: str, tenant_id: str, fn: Callable[[Callable[[dict], None]], Awaitable[Any]], params: dict | None = None) -> dict:
        job = {"job_id": uuid.uuid4().hex[:12], "kind": kind, "tenant_id": tenant_id, "status": "queued",
               "params": params or {}, "progress": {}, "result": None, "error": None,
               "created_at": datetime.now(timezone.utc).isoformat()}
        self._write(job)

        self.history[job["job_id"]] = []

        def progress(p: dict):
            job["progress"] = p
            hist = self.history[job["job_id"]]
            hist.append(p)
            del hist[:-5000]
            self._write(job)

        async def run():
            job["status"] = "running"; self._write(job)
            try:
                job["result"] = await fn(progress)
                job["status"] = "completed"
            except Exception as e:
                log.exception("job %s failed", job["job_id"])
                job["status"], job["error"] = "failed", f"{type(e).__name__}: {e}"
            finally:
                self._write(job)
                self.tasks.pop(job["job_id"], None)

        self.tasks[job["job_id"]] = asyncio.get_running_loop().create_task(run())
        return job
