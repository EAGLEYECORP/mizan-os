"""Bounded, idempotent background jobs with retry and failure isolation."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..db import jobs, utcnow

Handler = Callable[[Session, Settings, dict[str, Any]], dict[str, Any]]
HANDLERS: dict[str, Handler] = {}


def register(kind: str, handler: Handler) -> None:
    HANDLERS[kind] = handler


def enqueue(
    session: Session,
    kind: str,
    payload: dict[str, Any],
    idempotency_key: str,
    max_attempts: int = 2,
) -> dict[str, Any]:
    existing = session.execute(select(jobs).where(jobs.c.idempotency_key == idempotency_key)).mappings().first()
    if existing:
        return dict(existing)
    now = utcnow()
    job_id = f"JOB-{uuid.uuid4().hex[:12].upper()}"
    session.execute(
        jobs.insert().values(
            id=job_id,
            idempotency_key=idempotency_key,
            kind=kind,
            payload_json=json.dumps(payload, sort_keys=True, ensure_ascii=False),
            status="pending",
            attempts=0,
            max_attempts=max_attempts,
            progress=0,
            error="",
            result_json="{}",
            created_at=now,
            updated_at=now,
            available_at=now,
        )
    )
    session.flush()
    return dict(session.execute(select(jobs).where(jobs.c.id == job_id)).mappings().one())


def _stale_running(session: Session) -> None:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat(timespec="seconds").replace("+00:00", "Z")
    session.execute(
        update(jobs)
        .where(jobs.c.status == "running", jobs.c.updated_at < cutoff)
        .values(status="pending", error="recovered after lease expiry", updated_at=utcnow())
    )
    session.commit()


def run_pending(
    session: Session,
    settings: Settings,
    worker_id: str = "local-worker",
    max_jobs: int | None = None,
) -> list[dict[str, Any]]:
    """Process a bounded number of jobs. Each job runs in its own transaction."""
    _stale_running(session)
    limit = max_jobs if max_jobs is not None else settings.max_jobs_per_run
    limit = max(0, min(limit, settings.max_jobs_per_run))
    summaries: list[dict[str, Any]] = []
    for _ in range(limit):
        now = utcnow()
        candidate = session.execute(
            select(jobs)
            .where(jobs.c.status == "pending", jobs.c.available_at <= now)
            .order_by(jobs.c.created_at, jobs.c.id)
            .limit(1)
        ).mappings().first()
        if not candidate:
            break
        job = dict(candidate)
        handler = HANDLERS.get(job["kind"])
        session.execute(
            update(jobs)
            .where(jobs.c.id == job["id"], jobs.c.status == "pending")
            .values(status="running", attempts=job["attempts"] + 1, worker_id=worker_id, updated_at=now, progress=0.1)
        )
        session.commit()
        if handler is None:
            error = f"No registered handler for job kind {job['kind']!r}"
            _finish(session, job["id"], "failed", 0, {}, error, job["attempts"] + 1, job["max_attempts"])
            summaries.append({"job_id": job["id"], "status": "failed", "error": error})
            continue
        try:
            result = handler(session, settings, json.loads(job["payload_json"]))
            _finish(session, job["id"], "done", 1.0, result, "", job["attempts"] + 1, job["max_attempts"])
            summaries.append({"job_id": job["id"], "status": "done", "result": result})
        except Exception as exc:  # failure isolation: one job cannot stop the worker
            error = f"{type(exc).__name__}: {exc}"
            attempts = job["attempts"] + 1
            status = "pending" if attempts < job["max_attempts"] else "failed"
            _finish(session, job["id"], status, 0.0, {}, error, attempts, job["max_attempts"])
            summaries.append({"job_id": job["id"], "status": status, "error": error})
    return summaries


def _finish(
    session: Session,
    job_id: str,
    status: str,
    progress: float,
    result: dict[str, Any],
    error: str,
    attempts: int,
    max_attempts: int,
) -> None:
    session.execute(
        update(jobs).where(jobs.c.id == job_id).values(
            status=status,
            progress=progress,
            result_json=json.dumps(result, sort_keys=True, ensure_ascii=False),
            error=error[:2000],
            attempts=attempts,
            max_attempts=max_attempts,
            updated_at=utcnow(),
        )
    )
    session.commit()


def job_out(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "idempotency_key": row["idempotency_key"],
        "kind": row["kind"],
        "status": row["status"],
        "attempts": row["attempts"],
        "max_attempts": row["max_attempts"],
        "progress": row["progress"],
        "error": row["error"],
        "result": json.loads(row["result_json"] or "{}"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
