"""Retention evaluation and fail-closed purge.

No deletion happens without an approved legal schedule (B-14). Audit events are
append-only and are never deleted or rewritten by this module.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session

from ..config import Settings
from ..db import (
    audit_events,
    cases,
    doc_pages,
    documents,
    drafts,
    events,
    jobs,
    review_tickets,
    search_entries,
    spans,
    utcnow,
)
from ..security.audit import record as audit_record
from ..security.audit import verify_chain
from ..security.authorization import AuthorizationError, authorize
from ..security.identity import Principal

DISCLAIMER = (
    "Technical retention helper only. No deletion without an approved legal schedule (B-14). "
    "Audit events are append-only and are never deleted by this tool."
)
AUDIT_AGE_WARNING = "AUDIT_OLDER_THAN_POLICY_REQUIRES_LEGAL_DECISION"


class RetentionError(Exception):
    """Raised when a retention operation is refused or would be unsafe."""


def _parse_iso_utc(value: str) -> datetime | None:
    if not value:
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _cutoff_iso(days: int, now: datetime | None = None) -> str:
    base = now or datetime.now(timezone.utc)
    cutoff = base - timedelta(days=days)
    return cutoff.isoformat(timespec="seconds").replace("+00:00", "Z")


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _case_created_at(row: Any) -> str:
    if isinstance(row, dict):
        return str(row.get("created_at", ""))
    return str(row["created_at"])


def _eligible_case_ids(session: Session, cutoff_iso: str) -> list[str]:
    rows = session.execute(select(cases.c.id, cases.c.created_at)).mappings().all()
    eligible: list[str] = []
    for row in rows:
        created = _parse_iso_utc(str(row["created_at"]))
        if created is None:
            continue
        cutoff = _parse_iso_utc(cutoff_iso)
        if cutoff is None:
            continue
        if created < cutoff:
            eligible.append(str(row["id"]))
    return sorted(set(eligible))


def _count_old_audit_events(session: Session, audit_days: int) -> int:
    if audit_days <= 0:
        # Non-positive audit policy is not a deletion instruction; report nothing as "old".
        return 0
    cutoff = _parse_iso_utc(_cutoff_iso(audit_days))
    if cutoff is None:
        return 0
    count = 0
    for row in session.execute(select(audit_events.c.ts_utc)).mappings().all():
        ts = _parse_iso_utc(str(row["ts_utc"]))
        if ts is not None and ts < cutoff:
            count += 1
    return count


def retention_status(session: Session, settings: Settings) -> dict[str, Any]:
    """Report retention policy and eligible deletion candidates. No writes."""
    case_days = int(settings.retention_case_days)
    audit_days = int(settings.retention_audit_days)
    backup_days = int(settings.retention_backup_days)
    warnings: list[str] = []
    candidates: dict[str, int] = {
        "cases": 0,
        "documents": 0,
        "doc_pages": 0,
        "spans": 0,
        "events": 0,
        "drafts": 0,
        "review_tickets": 0,
        "search_entries": 0,
        "jobs": 0,
        "files": 0,
    }

    if case_days > 0:
        cutoff = _cutoff_iso(case_days)
        case_ids = _eligible_case_ids(session, cutoff)
        candidates["cases"] = len(case_ids)
        if case_ids:
            doc_rows = session.execute(
                select(documents.c.id, documents.c.storage_path).where(documents.c.case_id.in_(case_ids))
            ).mappings().all()
            doc_ids = [str(r["id"]) for r in doc_rows]
            candidates["documents"] = len(doc_ids)
            if doc_ids:
                candidates["doc_pages"] = len(session.execute(
                    select(doc_pages.c.id).where(doc_pages.c.document_id.in_(doc_ids))
                ).all())
                candidates["spans"] = len(session.execute(
                    select(spans.c.id).where(spans.c.document_id.in_(doc_ids))
                ).all())
                candidates["search_entries"] = len(session.execute(
                    select(search_entries.c.id).where(
                        (search_entries.c.case_id.in_(case_ids)) | (search_entries.c.span_id.in_(
                            select(spans.c.id).where(spans.c.document_id.in_(doc_ids))
                        ))
                    )
                ).all())
                # count files that would be eligible for removal (path safety checked at purge time too)
                upload_root = Path(settings.upload_dir)
                file_count = 0
                for r in doc_rows:
                    sp = Path(str(r["storage_path"]))
                    if sp.name and _is_under(sp, upload_root):
                        file_count += 1
                candidates["files"] = file_count
            candidates["events"] = len(session.execute(select(events.c.id).where(events.c.case_id.in_(case_ids))).all())
            candidates["drafts"] = len(session.execute(select(drafts.c.id).where(drafts.c.case_id.in_(case_ids))).all())
            candidates["review_tickets"] = len(session.execute(
                select(review_tickets.c.id).where(review_tickets.c.case_id.in_(case_ids))
            ).all())
            candidates["jobs"] = _count_case_linked_jobs(session, case_ids)
    else:
        warnings.append("Case purge disabled: retention_case_days <= 0 (no approved legal schedule).")

    old_audit = _count_old_audit_events(session, audit_days)
    if old_audit > 0:
        warnings.append(AUDIT_AGE_WARNING)
        candidates["audit_events_older_than_policy"] = old_audit

    return {
        "enabled": case_days > 0,
        "case_days": case_days,
        "audit_days": audit_days,
        "backup_days": backup_days,
        "candidates": candidates,
        "warnings": warnings,
        "note": (
            "Retention candidates are computed locally. Case purge requires an approved legal schedule "
            "(B-14) and an explicit positive case_days. Audit events are never deleted."
        ),
        "disclaimer": DISCLAIMER,
    }


def _count_case_linked_jobs(session: Session, case_ids: list[str]) -> int:
    if not case_ids:
        return 0
    count = 0
    case_set = set(case_ids)
    for row in session.execute(select(jobs.c.id, jobs.c.payload_json)).mappings().all():
        try:
            payload = __import__("json").loads(row["payload_json"] or "{}")
        except Exception:
            payload = {}
        if str(payload.get("case_id", "")) in case_set:
            count += 1
    return count


def _case_linked_job_ids(session: Session, case_ids: list[str]) -> list[str]:
    if not case_ids:
        return []
    case_set = set(case_ids)
    found: list[str] = []
    for row in session.execute(select(jobs.c.id, jobs.c.payload_json)).mappings().all():
        try:
            payload = __import__("json").loads(row["payload_json"] or "{}")
        except Exception:
            payload = {}
        if str(payload.get("case_id", "")) in case_set:
            found.append(str(row["id"]))
    return found


def _delete_fts_rows(session: Session, entry_ids: list[int]) -> None:
    """Remove matching FTS5 rows for SQLite. Postgres uses generated tsvector on the row."""
    if not entry_ids:
        return
    bind = session.get_bind()
    if bind is None or bind.dialect.name != "sqlite":
        return
    # FTS5 supports DELETE by rowid.
    for chunk_start in range(0, len(entry_ids), 500):
        chunk = entry_ids[chunk_start : chunk_start + 500]
        params = {f"id{i}": int(v) for i, v in enumerate(chunk)}
        placeholders = ", ".join(f":id{i}" for i in range(len(chunk)))
        session.execute(sql_text(f"DELETE FROM fts_entries WHERE rowid IN ({placeholders})"), params)


def _safe_upload_path(storage_path: str, upload_root: Path) -> Path | None:
    if not storage_path:
        return None
    path = Path(storage_path)
    # Refuse relative/suspicious paths; only allow absolute paths under upload_root.
    if not path.is_absolute():
        return None
    resolved = path.resolve()
    root = upload_root.resolve()
    if not _is_under(resolved, root):
        return None
    # Extra guard: never allow deleting the upload root itself.
    if resolved == root:
        return None
    return resolved


def _collect_purge_plan(session: Session, settings: Settings, case_days: int) -> dict[str, Any]:
    cutoff_iso = _cutoff_iso(case_days)
    case_ids = _eligible_case_ids(session, cutoff_iso)
    plan: dict[str, Any] = {
        "cutoff_iso": cutoff_iso,
        "case_ids": case_ids,
        "document_ids": [],
        "doc_page_ids": [],
        "span_ids": [],
        "event_ids": [],
        "draft_ids": [],
        "review_ticket_ids": [],
        "search_entry_ids": [],
        "job_ids": [],
        "file_paths": [],
    }
    if not case_ids:
        return plan

    doc_rows = session.execute(
        select(documents.c.id, documents.c.storage_path).where(documents.c.case_id.in_(case_ids))
    ).mappings().all()
    doc_ids = [str(r["id"]) for r in doc_rows]
    plan["document_ids"] = doc_ids

    upload_root = Path(settings.upload_dir)
    seen_paths: set[str] = set()
    for r in doc_rows:
        safe = _safe_upload_path(str(r["storage_path"]), upload_root)
        if safe is None:
            continue
        key = str(safe)
        if key in seen_paths:
            continue
        seen_paths.add(key)
        plan["file_paths"].append(key)

    if doc_ids:
        plan["doc_page_ids"] = [
            str(r["id"]) for r in session.execute(select(doc_pages.c.id).where(doc_pages.c.document_id.in_(doc_ids))).mappings().all()
        ]
        plan["span_ids"] = [
            str(r["id"]) for r in session.execute(select(spans.c.id).where(spans.c.document_id.in_(doc_ids))).mappings().all()
        ]
        # search entries linked by case_id (private_case) or by span_id
        search_ids: list[int] = []
        seen_search: set[int] = set()
        q1 = session.execute(select(search_entries.c.id).where(search_entries.c.case_id.in_(case_ids))).mappings().all()
        for r in q1:
            sid = int(r["id"])
            if sid not in seen_search:
                seen_search.add(sid)
                search_ids.append(sid)
        if plan["span_ids"]:
            q2 = session.execute(select(search_entries.c.id).where(search_entries.c.span_id.in_(plan["span_ids"]))).mappings().all()
            for r in q2:
                sid = int(r["id"])
                if sid not in seen_search:
                    seen_search.add(sid)
                    search_ids.append(sid)
        plan["search_entry_ids"] = search_ids

    plan["event_ids"] = [str(r["id"]) for r in session.execute(select(events.c.id).where(events.c.case_id.in_(case_ids))).mappings().all()]
    plan["draft_ids"] = [str(r["id"]) for r in session.execute(select(drafts.c.id).where(drafts.c.case_id.in_(case_ids))).mappings().all()]
    plan["review_ticket_ids"] = [
        str(r["id"]) for r in session.execute(select(review_tickets.c.id).where(review_tickets.c.case_id.in_(case_ids))).mappings().all()
    ]
    plan["job_ids"] = _case_linked_job_ids(session, case_ids)
    return plan


def purge_expired(
    session: Session,
    principal: Principal,
    settings: Settings,
    dry_run: bool = True,
    case_days: int | None = None,
    audit_days: int | None = None,
) -> dict[str, Any]:
    """Purge expired case data. Fail-closed. Audit events are never touched."""
    authorize(principal, "retention.purge")

    effective_case_days = settings.retention_case_days if case_days is None else int(case_days)
    effective_audit_days = settings.retention_audit_days if audit_days is None else int(audit_days)

    if case_days is not None and int(case_days) < 0:
        raise RetentionError("case_days must not be negative")
    if audit_days is not None and int(audit_days) < 0:
        raise RetentionError("audit_days must not be negative")
    if effective_case_days <= 0:
        raise RetentionError(
            "Refused: no approved legal schedule (case_days <= 0). Set an explicit positive schedule before purge."
        )

    before = verify_chain(session)
    if not before.get("valid"):
        raise RetentionError(f"Audit chain invalid before purge: {before.get('first_error')}")

    plan = _collect_purge_plan(session, settings, effective_case_days)
    warnings: list[str] = []

    old_audit = _count_old_audit_events(session, effective_audit_days)
    if old_audit > 0:
        warnings.append(AUDIT_AGE_WARNING)

    deleted_counts = {
        "events": len(plan["event_ids"]),
        "drafts": len(plan["draft_ids"]),
        "review_tickets": len(plan["review_ticket_ids"]),
        "doc_pages": len(plan["doc_page_ids"]),
        "spans": len(plan["span_ids"]),
        "search_entries": len(plan["search_entry_ids"]),
        "documents": len(plan["document_ids"]),
        "jobs": len(plan["job_ids"]),
        "cases": len(plan["case_ids"]),
        "audit_events": 0,
    }

    files_removed = 0
    if dry_run:
        # No writes at all.
        after = before
        return {
            "dry_run": True,
            "deleted": deleted_counts,
            "files_removed": 0,
            "files_eligible": len(plan["file_paths"]),
            "audit_chain_valid": bool(after.get("valid")),
            "audit_events_older_than_policy": old_audit,
            "warnings": warnings,
            "policy": {
                "case_days": effective_case_days,
                "audit_days": effective_audit_days,
                "backup_days": int(settings.retention_backup_days),
                "cutoff_iso": plan["cutoff_iso"],
            },
            "case_ids": plan["case_ids"],
            "disclaimer": DISCLAIMER,
        }

    # Actual deletion in FK-safe order. All within caller's transaction.
    case_ids = plan["case_ids"]
    doc_ids = plan["document_ids"]
    span_ids = plan["span_ids"]

    if plan["search_entry_ids"]:
        _delete_fts_rows(session, [int(x) for x in plan["search_entry_ids"]])
        session.execute(delete(search_entries).where(search_entries.c.id.in_(plan["search_entry_ids"])))

    if case_ids:
        session.execute(delete(events).where(events.c.case_id.in_(case_ids)))
        session.execute(delete(drafts).where(drafts.c.case_id.in_(case_ids)))
        session.execute(delete(review_tickets).where(review_tickets.c.case_id.in_(case_ids)))

    if doc_ids:
        session.execute(delete(doc_pages).where(doc_pages.c.document_id.in_(doc_ids)))
        session.execute(delete(spans).where(spans.c.document_id.in_(doc_ids)))
        session.execute(delete(documents).where(documents.c.id.in_(doc_ids)))

    if plan["job_ids"]:
        session.execute(delete(jobs).where(jobs.c.id.in_(plan["job_ids"])))

    # Defensive: remove any remaining search entries by case_id (e.g. rows without span_id)
    if case_ids:
        leftover_search = [
            int(r["id"]) for r in session.execute(select(search_entries.c.id).where(search_entries.c.case_id.in_(case_ids))).mappings().all()
        ]
        if leftover_search:
            _delete_fts_rows(session, leftover_search)
            session.execute(delete(search_entries).where(search_entries.c.id.in_(leftover_search)))
            deleted_counts["search_entries"] += len(leftover_search)

    if case_ids:
        session.execute(delete(cases).where(cases.c.id.in_(case_ids)))

    # Remove uploaded files only after DB deletions have been issued in this transaction.
    upload_root = Path(settings.upload_dir).resolve()
    for raw in plan["file_paths"]:
        safe = _safe_upload_path(raw, upload_root)
        if safe is None:
            warnings.append(f"SKIPPED_UNSAFE_PATH:{raw}")
            continue
        try:
            if safe.exists() and safe.is_file():
                safe.unlink()
                files_removed += 1
            elif safe.exists():
                warnings.append(f"SKIPPED_NON_FILE:{safe}")
        except OSError as exc:
            raise RetentionError(f"Failed to remove file {safe}: {exc}") from exc

    # Never delete or rewrite audit_events. Record a retention audit event (counts only).
    audit_record(
        session,
        principal.id,
        "retention.purge",
        "case",
        ",".join(case_ids) if case_ids else "none",
        {
            "case_days": effective_case_days,
            "audit_days": effective_audit_days,
            "cutoff_iso": plan["cutoff_iso"],
            "deleted": deleted_counts,
            "files_removed": files_removed,
            "dry_run": False,
            "audit_events_older_than_policy": old_audit,
        },
    )

    after = verify_chain(session)
    if not after.get("valid"):
        raise RetentionError(f"Audit chain invalid after purge: {after.get('first_error')}")

    return {
        "dry_run": False,
        "deleted": deleted_counts,
        "files_removed": files_removed,
        "files_eligible": len(plan["file_paths"]),
        "audit_chain_valid": bool(after.get("valid")),
        "audit_events_older_than_policy": old_audit,
        "warnings": warnings,
        "policy": {
            "case_days": effective_case_days,
            "audit_days": effective_audit_days,
            "backup_days": int(settings.retention_backup_days),
            "cutoff_iso": plan["cutoff_iso"],
        },
        "case_ids": case_ids,
        "disclaimer": DISCLAIMER,
    }
