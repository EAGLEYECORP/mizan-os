"""Append-only, hash-chained audit trail with an independent anchoring interface.

Limits: a local hash chain and file anchor detect accidental or retrospective
tampering in this database, but they are not a notarised, independently trusted
timestamp authority. Production requires an external anchor controlled by the
institution. This module never makes network calls.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import audit_events, utcnow

GENESIS = "0" * 64


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def event_digest(
    prev_hash: str,
    ts_utc: str,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str,
    details_sha256: str,
) -> str:
    payload = "|".join([prev_hash, ts_utc, actor, action, resource_type, resource_id, details_sha256])
    return sha256_text(payload)


def record(
    session: Session,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append one event. Caller must commit. Details must contain identifiers/hashes only."""
    details = details or {}
    ts_utc = utcnow()
    details_json = canonical_json(details)
    details_hash = sha256_text(details_json)
    last = session.execute(select(audit_events.c.event_hash).order_by(audit_events.c.seq.desc()).limit(1)).scalar_one_or_none()
    prev_hash = last or GENESIS
    digest = event_digest(prev_hash, ts_utc, actor, action, resource_type, resource_id, details_hash)
    session.execute(
        audit_events.insert().values(
            ts_utc=ts_utc,
            actor=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details_json,
            details_sha256=details_hash,
            prev_hash=prev_hash,
            event_hash=digest,
        )
    )
    return {"event_hash": digest, "prev_hash": prev_hash, "ts_utc": ts_utc}


def verify_chain(session: Session) -> dict[str, Any]:
    """Recompute every hash and linkage. Returns valid, checked and first error."""
    head = GENESIS
    checked = 0
    rows = session.execute(
        select(audit_events).order_by(audit_events.c.seq)
    ).mappings().all()
    for row in rows:
        checked += 1
        details_hash = sha256_text(row["details_json"])
        expected = event_digest(
            head,
            row["ts_utc"],
            row["actor"],
            row["action"],
            row["resource_type"],
            row["resource_id"],
            details_hash,
        )
        if row["prev_hash"] != head:
            return {"valid": False, "checked": checked, "first_error": "broken_prev_hash", "head_hash": head}
        if row["details_sha256"] != details_hash:
            return {"valid": False, "checked": checked, "first_error": "details_hash_mismatch", "head_hash": head}
        if row["event_hash"] != expected:
            return {"valid": False, "checked": checked, "first_error": "event_hash_mismatch", "head_hash": head}
        head = row["event_hash"]
    return {"valid": True, "checked": checked, "first_error": "", "head_hash": head}


class AnchorSink(Protocol):
    def anchor(self, session: Session, path: str) -> dict[str, Any]: ...


class FileAnchor:
    """Local independent anchor file. Production should replace with an
    institution-controlled WORM or external anchor service (not implemented)."""

    def anchor(self, session: Session, path: str) -> dict[str, Any]:
        verification = verify_chain(session)
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        previous = ""
        if target.is_file():
            try:
                previous = json.loads(target.read_text(encoding="utf-8")).get("anchor_hash", "")
            except (ValueError, OSError):
                previous = ""
        ts_utc = utcnow()
        payload = {
            "ts_utc": ts_utc,
            "head_hash": verification["head_hash"],
            "count": verification["checked"],
            "previous_anchor_hash": previous,
        }
        digest = sha256_text(canonical_json(payload))
        payload["anchor_hash"] = digest
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_text(canonical_json(payload) + "\n", encoding="utf-8")
        os.replace(tmp, target)
        return {"anchored": True, "path": str(target), "head_hash": verification["head_hash"], "count": verification["checked"], "ts_utc": ts_utc}
