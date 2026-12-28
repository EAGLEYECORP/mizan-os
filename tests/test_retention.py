"""Retention / purge tests (fail-closed, no audit deletion)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from mizan_os.config import load_settings
from mizan_os.db import (
    cases,
    doc_pages,
    documents,
    drafts,
    events,
    jobs,
    make_engine,
    make_session_factory,
    review_tickets,
    search_entries,
    spans,
    users,
    utcnow,
)
from mizan_os.domain.retention import AUDIT_AGE_WARNING, RetentionError, purge_expired, retention_status
from mizan_os.security.audit import record as audit_record
from mizan_os.security.audit import verify_chain
from mizan_os.security.authorization import AuthorizationError
from mizan_os.security.identity import Principal
from mizan_os.seed import seed
from tests.conftest import make_settings


def _principal(user_id: str = "dev-admin") -> Principal:
    # Local dev principal shape matching security.identity.Principal.
    # Roles/jurisdictions are chosen to match seeded identities used in tests.
    if user_id == "dev-admin":
        return Principal(
            id=user_id,
            display_name="Administrateur technique",
            roles=frozenset({"admin_tech"}),
            jurisdictions=frozenset({"*"}),
            chambers=frozenset({"*"}),
            clearance="standard",
            sealed_grants=frozenset(),
            issuer="local-dev",
            auth_mode="dev",
            active=True,
        )
    if user_id == "dev-greffier":
        return Principal(
            id=user_id,
            display_name="Greffier synthétique",
            roles=frozenset({"greffier"}),
            jurisdictions=frozenset({"Casablanca-Synthetic"}),
            chambers=frozenset({"civil"}),
            clearance="standard",
            sealed_grants=frozenset(),
            issuer="local-dev",
            auth_mode="dev",
            active=True,
        )
    raise ValueError(user_id)


def _seeded_session(tmp_path: Path):
    settings = make_settings(
        tmp_path,
        MIZAN_RETENTION_CASE_DAYS="0",
        MIZAN_RETENTION_AUDIT_DAYS="1825",
        MIZAN_RETENTION_BACKUP_DAYS="35",
    )
    engine = make_engine(settings)
    from mizan_os.db import run_migrations

    run_migrations(settings, engine)
    Session = make_session_factory(engine)
    session = Session()
    seed(session, settings)
    session.commit()
    return settings, engine, session, Session


def _insert_old_case(session, settings, *, case_id: str = "SYN-CASE-OLD-RET", created_at: str = "2000-01-01T00:00:00Z"):
    upload_root = Path(settings.upload_dir) / "synthetic"
    upload_root.mkdir(parents=True, exist_ok=True)
    doc_id = f"SYN-DOC-{case_id}"
    span_id = f"SPAN-{doc_id}-0001"
    file_path = upload_root / f"{doc_id}.txt"
    file_path.write_text("old synthetic text\n", encoding="utf-8")

    session.execute(cases.insert().values(
        id=case_id,
        title_fr="Vieux dossier synthétique",
        title_ar="ملف تركيبي قديم",
        jurisdiction="Casablanca-Synthetic",
        chamber="civil",
        case_year=2000,
        sealed=0,
        status="open",
        sensitivity="synthetic",
        description="old retention test case",
        created_by="system-seed",
        created_at=created_at,
    ))
    session.execute(documents.insert().values(
        id=doc_id,
        case_id=case_id,
        original_name=f"{doc_id}.txt",
        mime_type="text/plain",
        size_bytes=file_path.stat().st_size,
        sha256="0" * 64,
        storage_path=str(file_path),
        language="fr",
        source_type="private_case",
        provenance_json=json.dumps({"synthetic_dataset": True}),
        status="approved",
        ocr_confidence=0.99,
        page_count=1,
        uploaded_by="system-seed",
        uploaded_at=created_at,
        job_id=None,
        error=None,
    ))
    session.execute(doc_pages.insert().values(
        id=f"PAGE-{doc_id}-1",
        document_id=doc_id,
        page_no=1,
        width=800,
        height=1100,
        image_path="",
        text="old synthetic text",
    ))
    session.execute(spans.insert().values(
        id=span_id,
        document_id=doc_id,
        page_no=1,
        x0=0,
        y0=20,
        x1=100,
        y1=38,
        text="old synthetic text",
        text_sha256="1" * 64,
        lang="fr",
        ocr_confidence=0.99,
    ))
    session.execute(search_entries.insert().values(
        kind="private_case",
        case_id=case_id,
        source_id="",
        version_id="",
        span_id=span_id,
        lang="fr",
        title=f"{doc_id}.txt p.1",
        body="old synthetic text",
        body_norm="old synthetic text",
        map_json="[]",
        ref="",
        sha256="2" * 64,
        created_at=created_at,
    ))
    session.execute(events.insert().values(
        id=f"EVT-{case_id}",
        case_id=case_id,
        event_date="2000-01-01",
        precision="day",
        title="Old event",
        description="old",
        certainty="candidate",
        source_span_id=span_id,
        created_by="system-seed",
        created_at=created_at,
        updated_at=created_at,
    ))
    session.execute(drafts.insert().values(
        id=f"DRAFT-{case_id}",
        case_id=case_id,
        lang="fr",
        title="Old draft",
        content="old",
        claims_json="[]",
        status="draft",
        created_by="system-seed",
        created_at=created_at,
        submitted_at="",
        approved_by="",
        approved_at="",
        exported_at="",
        export_sha256="",
    ))
    session.execute(review_tickets.insert().values(
        id=f"REV-{case_id}",
        case_id=case_id,
        kind="draft_export",
        status="open",
        reason="old",
        requested_by="system-seed",
        requested_at=created_at,
        reviewer="",
        decision_note="",
        decided_at="",
        payload_json=json.dumps({"case_id": case_id, "draft_id": f"DRAFT-{case_id}"}),
    ))
    session.execute(jobs.insert().values(
        id=f"JOB-{case_id}",
        idempotency_key=f"old-job-{case_id}",
        kind="ingest",
        payload_json=json.dumps({"case_id": case_id, "document_id": doc_id}),
        status="pending",
        attempts=0,
        max_attempts=2,
        progress=0,
        error="",
        result_json="{}",
        created_at=created_at,
        updated_at=created_at,
        available_at=created_at,
        worker_id="",
    ))
    # Control row: job not linked to the case should survive.
    session.execute(jobs.insert().values(
        id="JOB-KEEP-UNRELATED",
        idempotency_key="keep-unrelated-job",
        kind="maintenance",
        payload_json=json.dumps({"scope": "global"}),
        status="pending",
        attempts=0,
        max_attempts=2,
        progress=0,
        error="",
        result_json="{}",
        created_at=created_at,
        updated_at=created_at,
        available_at=created_at,
        worker_id="",
    ))
    return {"case_id": case_id, "doc_id": doc_id, "span_id": span_id, "file_path": file_path}


def test_fail_closed_without_schedule(tmp_path: Path):
    settings, engine, session, Session = _seeded_session(tmp_path)
    try:
        status = retention_status(session, settings)
        assert status["enabled"] is False
        assert status["case_days"] == 0
        assert any("no approved legal schedule" in w.lower() for w in status["warnings"])

        with pytest.raises(RetentionError) as exc:
            purge_expired(session, _principal("dev-admin"), settings, dry_run=False)
        assert "approved legal schedule" in str(exc.value).lower()
    finally:
        session.close()


def test_dry_run_deletes_nothing(tmp_path: Path):
    settings, engine, session, Session = _seeded_session(tmp_path)
    try:
        old = _insert_old_case(session, settings)
        session.commit()

        before_cases = len(session.execute(select(cases.c.id)).all())
        before_docs = len(session.execute(select(documents.c.id)).all())
        before_events = len(session.execute(select(events.c.id)).all())
        before_spans = len(session.execute(select(spans.c.id)).all())
        before_search = len(session.execute(select(search_entries.c.id)).all())
        before_audit = len(session.execute(select(events.c.id)).all())  # not audit; placeholder replaced below
        before_audit = len(session.execute(select(__import__("mizan_os.db", fromlist=["audit_events"]).audit_events.c.seq)).all())
        assert old["file_path"].exists()

        report = purge_expired(session, _principal("dev-admin"), settings, dry_run=True, case_days=365)
        session.rollback()  # dry-run should not need commit; ensure no accidental writes

        assert report["dry_run"] is True
        assert report["deleted"]["cases"] >= 1
        assert report["deleted"]["documents"] >= 1
        assert old["file_path"].exists()

        session2 = Session()
        try:
            assert len(session2.execute(select(cases.c.id)).all()) == before_cases
            assert len(session2.execute(select(documents.c.id)).all()) == before_docs
            assert len(session2.execute(select(events.c.id)).all()) == before_events
            assert len(session2.execute(select(spans.c.id)).all()) == before_spans
            assert len(session2.execute(select(search_entries.c.id)).all()) == before_search
            assert len(session2.execute(select(__import__("mizan_os.db", fromlist=["audit_events"]).audit_events.c.seq)).all()) == before_audit
        finally:
            session2.close()
    finally:
        session.close()


def test_admin_tech_required(tmp_path: Path):
    settings, engine, session, Session = _seeded_session(tmp_path)
    try:
        _insert_old_case(session, settings)
        session.commit()
        with pytest.raises(AuthorizationError):
            purge_expired(session, _principal("dev-greffier"), settings, dry_run=True, case_days=365)
    finally:
        session.close()


def test_purge_old_case_removes_dependents_and_file_but_keeps_recent_and_audit_chain(tmp_path: Path):
    settings, engine, session, Session = _seeded_session(tmp_path)
    try:
        old = _insert_old_case(session, settings, case_id="SYN-CASE-OLD-RET", created_at="2000-01-01T00:00:00Z")
        session.commit()

        # Sanity: recent seeded case exists.
        assert session.execute(select(cases.c.id).where(cases.c.id == "SYN-CASE-001")).scalar_one() == "SYN-CASE-001"
        assert old["file_path"].exists()
        before = verify_chain(session)
        assert before["valid"] is True
        before_audit_count = len(session.execute(select(__import__("mizan_os.db", fromlist=["audit_events"]).audit_events.c.seq)).all())

        report = purge_expired(session, _principal("dev-admin"), settings, dry_run=False, case_days=365)
        session.commit()

        assert report["dry_run"] is False
        assert report["audit_chain_valid"] is True
        assert report["deleted"]["cases"] == 1
        assert report["deleted"]["documents"] == 1
        assert report["deleted"]["spans"] >= 1
        assert report["deleted"]["search_entries"] >= 1
        assert report["files_removed"] == 1

        # Old case and dependents gone.
        assert session.execute(select(cases.c.id).where(cases.c.id == old["case_id"])).scalar_one_or_none() is None
        assert session.execute(select(documents.c.id).where(documents.c.case_id == old["case_id"])).first() is None
        assert session.execute(select(doc_pages.c.id).where(doc_pages.c.id == f"PAGE-{old['doc_id']}-1")).first() is None
        assert session.execute(select(spans.c.id).where(spans.c.document_id == old["doc_id"])).first() is None
        assert session.execute(select(events.c.id).where(events.c.case_id == old["case_id"])).first() is None
        assert session.execute(select(drafts.c.id).where(drafts.c.case_id == old["case_id"])).first() is None
        assert session.execute(select(review_tickets.c.id).where(review_tickets.c.case_id == old["case_id"])).first() is None
        assert session.execute(select(search_entries.c.id).where(search_entries.c.case_id == old["case_id"])).first() is None
        assert session.execute(select(jobs.c.id).where(jobs.c.id == f"JOB-{old['case_id']}")).first() is None
        assert not old["file_path"].exists()

        # Recent seeded case remains.
        assert session.execute(select(cases.c.id).where(cases.c.id == "SYN-CASE-001")).scalar_one() == "SYN-CASE-001"
        assert session.execute(select(documents.c.id).where(documents.c.case_id == "SYN-CASE-001")).first() is not None

        # Unrelated job remains.
        assert session.execute(select(jobs.c.id).where(jobs.c.id == "JOB-KEEP-UNRELATED")).scalar_one() == "JOB-KEEP-UNRELATED"

        # Audit chain still valid and has grown by one retention.purge record (not deleted/rewritten).
        after = verify_chain(session)
        assert after["valid"] is True
        after_audit_count = len(session.execute(select(__import__("mizan_os.db", fromlist=["audit_events"]).audit_events.c.seq)).all())
        assert after_audit_count == before_audit_count + 1
        last = session.execute(
            select(__import__("mizan_os.db", fromlist=["audit_events"]).audit_events).order_by(
                __import__("mizan_os.db", fromlist=["audit_events"]).audit_events.c.seq.desc()
            )
        ).mappings().first()
        assert last["action"] == "retention.purge"
        details = json.loads(last["details_json"])
        assert details["deleted"]["cases"] == 1
        assert details["dry_run"] is False
        # No document text/content fields should be present in audit details.
        assert "old synthetic text" not in last["details_json"]
    finally:
        session.close()


def _insert_old_audit_event(session):
    """Insert a properly hash-chained audit event with an old timestamp (append-only safe)."""
    from mizan_os.db import audit_events
    from mizan_os.security.audit import GENESIS, canonical_json, event_digest, sha256_text

    old_ts = "2000-01-01T00:00:00Z"
    details = {"note": "synthetic old audit row for retention warning test"}
    details_json = canonical_json(details)
    details_hash = sha256_text(details_json)
    last = session.execute(select(audit_events.c.event_hash).order_by(audit_events.c.seq.desc()).limit(1)).scalar_one_or_none()
    prev_hash = last or GENESIS
    digest = event_digest(prev_hash, old_ts, "system-test", "test.old", "test", "old-1", details_hash)
    session.execute(audit_events.insert().values(
        ts_utc=old_ts,
        actor="system-test",
        action="test.old",
        resource_type="test",
        resource_id="old-1",
        details_json=details_json,
        details_sha256=details_hash,
        prev_hash=prev_hash,
        event_hash=digest,
    ))
    session.flush()
    return digest


def test_audit_events_are_never_deleted_but_old_audits_report_warning(tmp_path: Path):
    settings, engine, session, Session = _seeded_session(tmp_path)
    try:
        # Seeded audit events exist (seed() records one). Add a properly chained old event.
        before = verify_chain(session)
        assert before["valid"] is True
        audit_table = __import__("mizan_os.db", fromlist=["audit_events"]).audit_events
        before_count = len(session.execute(select(audit_table.c.seq)).all())
        assert before_count >= 1

        old_hash = _insert_old_audit_event(session)
        session.commit()
        assert verify_chain(session)["valid"] is True

        # Status should warn but never propose deleting audit events.
        status = retention_status(session, load_settings({
            "MIZAN_DB_URL": settings.db_url,
            "MIZAN_UPLOAD_DIR": settings.upload_dir,
            "MIZAN_AUDIT_ANCHOR": settings.audit_anchor_path,
            "MIZAN_WEB_DIST": settings.web_dist,
            "MIZAN_AUTH_MODE": "dev",
            "MIZAN_SOVEREIGN": "1",
            "MIZAN_OCR_BACKEND": "synthetic",
            "MIZAN_ALLOW_SYNTHETIC_OCR": "1",
            "MIZAN_RETENTION_CASE_DAYS": "0",
            "MIZAN_RETENTION_AUDIT_DAYS": "30",
            "MIZAN_RETENTION_BACKUP_DAYS": "35",
        }))
        assert AUDIT_AGE_WARNING in status["warnings"]
        assert status["candidates"]["audit_events_older_than_policy"] >= 1
        assert "audit_events" not in status["candidates"] or status["candidates"].get("audit_events") is None

        # Purge with a case schedule should also warn but keep audit rows intact.
        old = _insert_old_case(session, settings, case_id="SYN-CASE-OLD-AUDITWARN", created_at="2000-01-01T00:00:00Z")
        session.commit()
        count_before_purge = len(session.execute(select(audit_table.c.seq)).all())
        report = purge_expired(session, _principal("dev-admin"), settings, dry_run=False, case_days=365, audit_days=30)
        session.commit()
        assert AUDIT_AGE_WARNING in report["warnings"]
        assert report["deleted"]["audit_events"] == 0
        # Audit rows must not be deleted; purge adds one retention.purge event.
        count_after_purge = len(session.execute(select(audit_table.c.seq)).all())
        assert count_after_purge == count_before_purge + 1
        # The old audit event is still there.
        old_row = session.execute(select(audit_table.c.event_hash).where(audit_table.c.event_hash == old_hash)).scalar_one_or_none()
        assert old_row == old_hash
        assert verify_chain(session)["valid"] is True
    finally:
        session.close()


def test_audit_events_not_deleted_during_purge_fresh_db(tmp_path: Path):
    # Separate test: no manual tampering with audit rows, so chain check is meaningful.
    settings, engine, session, Session = _seeded_session(tmp_path)
    try:
        audit_table = __import__("mizan_os.db", fromlist=["audit_events"]).audit_events
        before_count = len(session.execute(select(audit_table.c.seq)).all())
        before_verify = verify_chain(session)
        assert before_verify["valid"] is True

        _insert_old_case(session, settings, case_id="SYN-CASE-OLD-AUDITSAFE", created_at="2000-01-01T00:00:00Z")
        session.commit()

        report = purge_expired(session, _principal("dev-admin"), settings, dry_run=False, case_days=365, audit_days=1)
        session.commit()

        after_count = len(session.execute(select(audit_table.c.seq)).all())
        assert after_count == before_count + 1  # only the retention.purge record added
        assert report["deleted"]["audit_events"] == 0
        assert verify_chain(session)["valid"] is True
    finally:
        session.close()
