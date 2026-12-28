"""FastAPI application: every data endpoint is identity-checked and authorized."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import __version__, STATUS
from .config import Settings, load_settings
from .db import (
    audit_events, cases, doc_pages, documents, drafts, events, legal_sources,
    legal_versions, make_engine, make_session_factory, review_tickets, run_migrations,
    spans, utcnow,
)
from .domain import assistant, ingestion, jobs, retention, retrieval, sources, temporal, workflows
from .domain.export import export_draft
from .domain.normalization import detect_lang
from .schemas import (
    AnchorOut, AssistantOut, AssistantRequest, AuditEventOut, AuditVerification,
    CaseCreate, CaseOut, CitationOut, DocumentOut, DraftCreate, DraftOut, ErrorOut,
    EventCreate, EventOut, EventUpdate, ExportOut, JobOut, OrientationSearchRequest,
    PackRequest, PackVerificationOut, PageOut, PrincipalOut, ProviderOut,
    RetentionPurgeRequest, ReviewDecision, ReviewTicketOut, SearchHit, SearchRequest,
    SourceCreate, SourceDescriptorOut, SpanOut, StatsOut, TemporalCandidateOut,
    VersionCreate, WorkflowResult,
)
from .security.audit import FileAnchor, record as audit_record, verify_chain
from .security.authorization import AuthorizationError, authorize, visible_case_ids
from .security.identity import IdentityError, principal_from_request
from .security.sovereign import install_egress_guard
from .seed import seed as seed_synthetic

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,79}$")
WORKFLOW_NAMES = ("inventory", "chronology", "contradictions", "checklist")


def create_app(settings: Settings | None = None, initialize: bool = True) -> FastAPI:
    settings = settings or load_settings()
    engine = make_engine(settings)
    session_factory = make_session_factory(engine)
    if initialize:
        run_migrations(settings, engine)
        with session_factory() as session:
            seed_synthetic(session, settings)
            session.commit()
    if settings.sovereign:
        install_egress_guard(settings)

    app = FastAPI(
        title="MIZAN OS API",
        version=__version__,
        description=f"Technical scaffold ({STATUS}). Synthetic dataset only. Not an approved national system.",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory

    def get_session() -> Any:
        with session_factory() as session:
            yield session

    def current_principal(request: Request, session: Session = Depends(get_session)) -> Any:
        try:
            return principal_from_request(session, settings, request)
        except IdentityError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.detail) from exc

    def guard(principal: Any, action: str, resource: dict[str, Any] | None = None) -> None:
        try:
            authorize(principal, action, resource)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc

    def case_resource(session: Session, case_id: str) -> dict[str, Any]:
        row = session.execute(select(cases).where(cases.c.id == case_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Case not found")
        return {
            "id": row["id"], "jurisdiction": row["jurisdiction"], "chamber": row["chamber"],
            "sealed": bool(row["sealed"]), "status": row["status"],
        }

    # ---------------------------------------------------------------- health
    @app.get("/api/health", tags=["system"])
    def health() -> dict[str, Any]:
        return {
            "status": "ok", "version": __version__, "status_label": STATUS,
            "sovereign_mode": settings.sovereign, "database": settings.database_label(),
            "identity_mode": settings.auth_mode, "dataset": "synthetic-only",
            "migration_from_v0_2_0": "pending",
        }

    @app.get("/api/me", response_model=PrincipalOut, tags=["security"])
    def me(principal: Any = Depends(current_principal)) -> dict[str, Any]:
        return principal.out()

    # ---------------------------------------------------------------- cases
    @app.post("/api/cases", response_model=CaseOut, status_code=201, tags=["cases"])
    def create_case(
        payload: CaseCreate,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        if not ID_RE.match(payload.id):
            raise HTTPException(status_code=400, detail="Invalid case id")
        resource = {"id": payload.id, "jurisdiction": payload.jurisdiction, "chamber": payload.chamber, "sealed": payload.sealed}
        guard(principal, "case.create", resource)
        if payload.sealed and payload.id not in principal.sealed_grants:
            raise HTTPException(status_code=403, detail="Sealed case requires an explicit grant")
        exists = session.execute(select(cases.c.id).where(cases.c.id == payload.id)).scalar_one_or_none()
        if exists:
            raise HTTPException(status_code=409, detail="Case id already exists")
        session.execute(cases.insert().values(
            id=payload.id, title_fr=payload.title_fr, title_ar=payload.title_ar,
            jurisdiction=payload.jurisdiction, chamber=payload.chamber, case_year=payload.case_year,
            sealed=int(payload.sealed), status="open", sensitivity="synthetic",
            description=payload.description,
            external_system=payload.external_system.strip(), external_case_id=payload.external_case_id.strip(),
            case_type=payload.case_type.strip() or "general", priority=payload.priority,
            assigned_to=payload.assigned_to.strip(),
            created_by=principal.id, created_at=utcnow(),
        ))
        audit_record(session, principal.id, "case.create", "case", payload.id, {
            "jurisdiction": payload.jurisdiction, "chamber": payload.chamber, "sealed": payload.sealed,
            "external_system": payload.external_system, "external_case_id": payload.external_case_id,
        })
        session.commit()
        return dict(session.execute(select(cases).where(cases.c.id == payload.id)).mappings().one())

    @app.get("/api/cases", response_model=list[CaseOut], tags=["cases"])
    def list_cases(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "case.read")
        visible = visible_case_ids(session, principal)
        rows = session.execute(select(cases).order_by(cases.c.id)).mappings().all()
        return [dict(row) for row in rows if row["id"] in visible]

    @app.get("/api/cases/{case_id}", response_model=CaseOut, tags=["cases"])
    def get_case(
        case_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        resource = case_resource(session, case_id)
        guard(principal, "case.read", resource)
        return dict(session.execute(select(cases).where(cases.c.id == case_id)).mappings().one())

    # ------------------------------------------------------------ documents
    @app.post("/api/cases/{case_id}/documents", tags=["documents"])
    async def upload_document(
        case_id: str,
        file: UploadFile = File(...),
        language: str = Form("auto"),
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        resource = case_resource(session, case_id)
        guard(principal, "document.upload", resource)
        data = await file.read()
        try:
            result = ingestion.ingest_document(
                session, settings, case_id, file.filename or "upload", data, principal.id, language
            )
        except ingestion.UploadRejected as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        session.commit()
        return result

    @app.get("/api/cases/{case_id}/documents", response_model=list[DocumentOut], tags=["documents"])
    def list_documents(
        case_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "document.read", case_resource(session, case_id))
        rows = session.execute(select(documents).where(documents.c.case_id == case_id)).mappings().all()
        return [ingestion.document_out(row) for row in rows]

    @app.get("/api/documents/{document_id}", response_model=DocumentOut, tags=["documents"])
    def get_document(
        document_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        row = session.execute(select(documents).where(documents.c.id == document_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        guard(principal, "document.read", case_resource(session, row["case_id"]))
        return ingestion.document_out(row)

    @app.get("/api/documents/{document_id}/pages", response_model=list[PageOut], tags=["documents"])
    def document_pages(
        document_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        row = session.execute(select(documents).where(documents.c.id == document_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        guard(principal, "document.read", case_resource(session, row["case_id"]))
        rows = session.execute(select(doc_pages).where(doc_pages.c.document_id == document_id)).mappings().all()
        return [dict(row) for row in rows]

    @app.get("/api/documents/{document_id}/spans", response_model=list[SpanOut], tags=["documents"])
    def document_spans(
        document_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        row = session.execute(select(documents).where(documents.c.id == document_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        guard(principal, "document.read", case_resource(session, row["case_id"]))
        rows = session.execute(select(spans).where(spans.c.document_id == document_id).order_by(spans.c.page_no, spans.c.y0)).mappings().all()
        return [dict(row) for row in rows]

    # ---------------------------------------------------------------- jobs
    @app.get("/api/jobs/{job_id}", response_model=JobOut, tags=["jobs"])
    def get_job(
        job_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "jobs.run")
        row = session.execute(select(jobs.jobs).where(jobs.jobs.c.id == job_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        return jobs.job_out(row)

    @app.post("/api/jobs/run", tags=["jobs"])
    def run_jobs(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "jobs.run")
        summaries = jobs.run_pending(session, settings, worker_id=principal.id)
        audit_record(session, principal.id, "jobs.run", "jobs", "batch", {"processed": len(summaries)})
        session.commit()
        return {"processed": len(summaries), "results": summaries}

    # -------------------------------------------------------------- search
    @app.post("/api/search", response_model=list[SearchHit], tags=["retrieval"])
    def search(
        payload: SearchRequest,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "search")
        try:
            return retrieval.search(session, principal, payload.query, payload.lang, payload.case_id, payload.limit)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc

    # -------------------------------------------------------- legal corpus
    @app.get("/api/sources", tags=["retrieval"])
    def list_sources(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "corpus.read")
        rows = session.execute(select(legal_sources).where(legal_sources.c.status == "approved")).mappings().all()
        out = []
        for row in rows:
            if sources.source_class_of(row) != sources.VERIFIED_OFFICIAL:
                continue
            item = dict(row)
            item["source_system"] = "SYNTHETIC_CURATED_CORPUS"
            item["source_class"] = sources.VERIFIED_OFFICIAL
            item["verification_status"] = "REVIEWED_APPROVED"
            item["citation_eligible"] = True
            out.append(item)
        return out

    @app.get("/api/sources/providers", response_model=list[ProviderOut], tags=["retrieval"])
    def list_providers(
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "corpus.read")
        return sources.provider_summary()

    @app.post("/api/orientation/search", response_model=list[SourceDescriptorOut], tags=["retrieval"])
    def orientation_search(
        payload: OrientationSearchRequest,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "search")
        return [item.to_dict() for item in sources.OrientationProvider().search(session, payload.query, payload.lang, payload.limit)]

    @app.post("/api/packs/verify", response_model=PackVerificationOut, tags=["corpus"])
    def verify_pack(
        payload: PackRequest,
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "corpus.read")
        try:
            pack = sources.verify_pack(sources.pack_in_dir(Path(payload.pack)))
        except sources.PackVerificationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "pack_id": pack["pack_id"], "source_system": pack["source_system"],
            "source_class": pack["source_class"], "synthetic": pack["synthetic"],
            "manifest_sha256": pack["manifest_sha256"], "files_verified": len(pack["entries"]),
            "citation_eligible": pack["source_class"] == sources.VERIFIED_OFFICIAL,
            "disclaimer": "Discovery only — never legal authority" if pack["source_class"] == sources.ORIENTATION else "Curated synthetic fixture — not an authorised national corpus",
        }

    @app.post("/api/packs/import", tags=["corpus"])
    def import_pack(
        payload: PackRequest,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "corpus.write")
        try:
            return sources.import_verified_pack(session, principal, sources.pack_in_dir(Path(payload.pack)))
        except sources.PackVerificationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc

    @app.get("/api/sources/{source_id}/versions", tags=["retrieval"])
    def list_versions(
        source_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "corpus.read")
        rows = session.execute(select(legal_versions).where(legal_versions.c.source_id == source_id)).mappings().all()
        return [dict(row) for row in rows]

    @app.post("/api/temporal/candidates", response_model=list[TemporalCandidateOut], tags=["retrieval"])
    def temporal_candidates(
        payload: dict[str, Any],
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "corpus.read")
        on_date = str(payload.get("on_date", ""))
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", on_date):
            raise HTTPException(status_code=400, detail="on_date must be YYYY-MM-DD")
        return temporal.candidate_versions(
            session, on_date, source_id=str(payload.get("source_id", "")),
            reference=str(payload.get("reference", "")), domain=str(payload.get("domain", "any")),
        )

    @app.post("/api/corpus/sources", status_code=201, tags=["corpus"])
    def create_source(
        payload: SourceCreate,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "corpus.write")
        if not payload.provenance.get("origin") or not payload.synthetic:
            raise HTTPException(status_code=400, detail="Corpus ingestion requires provenance and synthetic=true")
        if payload.provenance.get("source_class") == sources.ORIENTATION:
            raise HTTPException(status_code=400, detail="Orientation results cannot enter the authority corpus")
        if session.execute(select(legal_sources.c.id).where(legal_sources.c.id == payload.id)).scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Source id exists")
        session.execute(legal_sources.insert().values(
            id=payload.id, kind=payload.kind, title_fr=payload.title_fr, title_ar=payload.title_ar,
            reference=payload.reference, domain=payload.domain, jurisdiction="national-synthetic",
            provenance_json=json.dumps(payload.provenance, sort_keys=True, ensure_ascii=False),
            sha256="", status="draft", synthetic=1,
        ))
        audit_record(session, principal.id, "corpus.source.create", "legal_source", payload.id, {"reference": payload.reference})
        session.commit()
        return dict(session.execute(select(legal_sources).where(legal_sources.c.id == payload.id)).mappings().one())

    @app.post("/api/corpus/versions", status_code=201, tags=["corpus"])
    def create_version(
        payload: VersionCreate,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "corpus.write")
        source = session.execute(select(legal_sources).where(legal_sources.c.id == payload.source_id)).mappings().first()
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")
        import hashlib
        body_hash = hashlib.sha256(payload.body.encode("utf-8")).hexdigest()
        session.execute(legal_versions.insert().values(
            id=payload.id, source_id=payload.source_id, version_label=payload.version_label,
            lang=payload.lang, body=payload.body, body_sha256=body_hash,
            published_on=payload.published_on, effective_from=payload.effective_from,
            effective_to=payload.effective_to, repealed_on=payload.repealed_on,
            transitional_json=json.dumps(payload.transitional, ensure_ascii=False), status="draft",
        ))
        audit_record(session, principal.id, "corpus.version.create", "legal_version", payload.id, {"source_id": payload.source_id, "sha256": body_hash})
        session.commit()
        return dict(session.execute(select(legal_versions).where(legal_versions.c.id == payload.id)).mappings().one())

    @app.post("/api/corpus/versions/{version_id}/approve", tags=["corpus"])
    def approve_version(
        version_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "corpus.write")
        version = session.execute(select(legal_versions).where(legal_versions.c.id == version_id)).mappings().first()
        if not version:
            raise HTTPException(status_code=404, detail="Version not found")
        source = session.execute(select(legal_sources).where(legal_sources.c.id == version["source_id"])).mappings().first()
        provenance = json.loads(source["provenance_json"])
        if not provenance.get("origin") or not source["synthetic"]:
            raise HTTPException(status_code=400, detail="Corpus approval requires provenance and synthetic source")
        if provenance.get("source_class") == sources.ORIENTATION:
            raise HTTPException(status_code=403, detail="Orientation source can never be approved as legal authority")
        session.execute(legal_sources.update().where(legal_sources.c.id == source["id"]).values(
            status="approved", reviewer=principal.id, reviewed_at=utcnow(),
            sha256=source["sha256"] or version["body_sha256"],
        ))
        session.execute(legal_versions.update().where(legal_versions.c.id == version_id).values(
            status="approved", reviewer=principal.id, reviewed_at=utcnow(),
        ))
        stored_source = session.execute(select(legal_sources).where(legal_sources.c.id == source["id"])).mappings().one()
        stored_version = session.execute(select(legal_versions).where(legal_versions.c.id == version_id)).mappings().one()
        retrieval.index_legal_version(session, stored_source, stored_version)
        audit_record(session, principal.id, "corpus.version.approve", "legal_version", version_id, {"source_id": source["id"], "sha256": version["body_sha256"]})
        session.commit()
        return {"approved": True, "version_id": version_id, "reviewer": principal.id}

    # ------------------------------------------------------------- events
    @app.get("/api/cases/{case_id}/events", response_model=list[EventOut], tags=["chronology"])
    def list_events(
        case_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "case.read", case_resource(session, case_id))
        rows = session.execute(select(events).where(events.c.case_id == case_id).order_by(events.c.event_date)).mappings().all()
        return [dict(row) for row in rows]

    @app.post("/api/cases/{case_id}/events", response_model=EventOut, status_code=201, tags=["chronology"])
    def create_event(
        case_id: str,
        payload: EventCreate,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        resource = case_resource(session, case_id)
        guard(principal, "event.write", resource)
        if session.execute(select(events.c.id).where(events.c.id == payload.id)).scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Event id exists")
        now = utcnow()
        session.execute(events.insert().values(
            id=payload.id, case_id=case_id, event_date=payload.event_date, precision=payload.precision,
            title=payload.title, description=payload.description, certainty=payload.certainty,
            source_span_id=payload.source_span_id, created_by=principal.id, created_at=now, updated_at=now,
        ))
        audit_record(session, principal.id, "event.create", "event", payload.id, {"case_id": case_id})
        session.commit()
        return dict(session.execute(select(events).where(events.c.id == payload.id)).mappings().one())

    @app.patch("/api/events/{event_id}", response_model=EventOut, tags=["chronology"])
    def update_event(
        event_id: str,
        payload: EventUpdate,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        row = session.execute(select(events).where(events.c.id == event_id)).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="Event not found")
        guard(principal, "event.write", case_resource(session, row["case_id"]))
        values = {key: value for key, value in payload.model_dump(exclude_none=True).items()}
        values["updated_at"] = utcnow()
        session.execute(events.update().where(events.c.id == event_id).values(**values))
        audit_record(session, principal.id, "event.update", "event", event_id, {"case_id": row["case_id"]})
        session.commit()
        return dict(session.execute(select(events).where(events.c.id == event_id)).mappings().one())

    # ---------------------------------------------------------- workflows
    @app.post("/api/cases/{case_id}/workflows/{name}", response_model=WorkflowResult, tags=["workflows"])
    def run_workflow(
        case_id: str,
        name: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        if name not in WORKFLOW_NAMES:
            raise HTTPException(status_code=404, detail="Unknown workflow")
        guard(principal, "workflow.run", case_resource(session, case_id))
        return workflows.WORKFLOWS[name](session, principal, case_id)

    @app.post("/api/cases/{case_id}/drafts", response_model=WorkflowResult, status_code=201, tags=["workflows"])
    def create_draft(
        case_id: str,
        payload: DraftCreate,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "draft.write", case_resource(session, case_id))
        if session.execute(select(drafts.c.id).where(drafts.c.id == payload.id)).scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Draft id exists")
        try:
            result = workflows.draft(
                session, principal, case_id, payload.title, payload.lang,
                [claim.model_dump() for claim in payload.claims], payload.id,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc
        session.commit()
        return result

    @app.get("/api/cases/{case_id}/drafts", response_model=list[DraftOut], tags=["workflows"])
    def list_drafts(
        case_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "case.read", case_resource(session, case_id))
        rows = session.execute(select(drafts).where(drafts.c.case_id == case_id)).mappings().all()
        return [_draft_out(row) for row in rows]

    @app.post("/api/drafts/{draft_id}/submit-review", tags=["workflows"])
    def submit_review(
        draft_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        try:
            result = workflows.submit_review(session, principal, draft_id)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc
        session.commit()
        return result

    @app.get("/api/cases/{case_id}/review-tickets", response_model=list[ReviewTicketOut], tags=["workflows"])
    def list_tickets(
        case_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "case.read", case_resource(session, case_id))
        rows = session.execute(select(review_tickets).where(review_tickets.c.case_id == case_id)).mappings().all()
        return [dict(row) for row in rows]

    @app.post("/api/review-tickets/{ticket_id}/decision", tags=["workflows"])
    def decide_review(
        ticket_id: str,
        payload: ReviewDecision,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        try:
            result = workflows.decide_review(session, principal, ticket_id, payload.decision, payload.note)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc
        session.commit()
        return result

    @app.post("/api/drafts/{draft_id}/export", response_model=ExportOut, tags=["workflows"])
    def export(
        draft_id: str,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        try:
            result = export_draft(session, principal, draft_id)
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc
        session.commit()
        return result

    # -------------------------------------------------------------- audit
    @app.get("/api/audit/verify", response_model=AuditVerification, tags=["security"])
    def audit_verify(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "audit.read")
        return verify_chain(session)

    @app.get("/api/audit/events", response_model=list[AuditEventOut], tags=["security"])
    def audit_events_list(
        limit: int = 100,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> list[dict[str, Any]]:
        guard(principal, "audit.read")
        rows = session.execute(select(audit_events).order_by(audit_events.c.seq.desc()).limit(min(limit, 500))).mappings().all()
        return [{key: row[key] for key in AuditEventOut.model_fields} for row in rows]

    @app.post("/api/audit/anchor", response_model=AnchorOut, tags=["security"])
    def audit_anchor(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "audit.read")
        return FileAnchor().anchor(session, settings.audit_anchor_path)

    @app.get("/api/stats", response_model=StatsOut, tags=["system"])
    def stats(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "stats.read")
        counts = {}
        for key, table in {
            "cases": cases, "documents": documents, "legal_sources": legal_sources,
            "legal_versions": legal_versions, "events": events, "drafts": drafts, "audit_events": audit_events,
        }.items():
            counts[key] = int(session.execute(select(func.count()).select_from(table)).scalar_one())
        counts["synthetic_only"] = True
        counts["note"] = "Aggregated technical counters only; no ranking of magistrates or staff."
        # Demand/backlog indicators (aggregated, no personal ranking).
        counts["cases_open"] = int(session.execute(select(func.count()).select_from(cases).where(cases.c.status == 'open')).scalar_one())
        counts["cases_sealed"] = int(session.execute(select(func.count()).select_from(cases).where(cases.c.sealed == 1)).scalar_one())
        counts["documents_pending_ocr"] = int(session.execute(select(func.count()).select_from(documents).where(documents.c.status == 'queued')).scalar_one())
        counts["documents_ocr_failed"] = int(session.execute(select(func.count()).select_from(documents).where(documents.c.status == 'ocr_failed')).scalar_one())
        counts["drafts_review_pending"] = int(session.execute(select(func.count()).select_from(drafts).where(drafts.c.status == 'review')).scalar_one())
        counts["drafts_approved"] = int(session.execute(select(func.count()).select_from(drafts).where(drafts.c.status.in_(['approved','exported']))).scalar_one())
        counts["reviews_open"] = int(session.execute(select(func.count()).select_from(review_tickets).where(review_tickets.c.status == 'open')).scalar_one())
        return counts

    @app.get("/api/impact", tags=["system"])
    def impact(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        """Aggregated workload/throughput indicators for pilot steering (no personal ranking)."""
        guard(principal, "stats.read")
        total_cases = int(session.execute(select(func.count()).select_from(cases)).scalar_one())
        open_cases = int(session.execute(select(func.count()).select_from(cases).where(cases.c.status == 'open')).scalar_one())
        total_docs = int(session.execute(select(func.count()).select_from(documents)).scalar_one())
        docs_indexed = int(session.execute(select(func.count()).select_from(documents).where(documents.c.status == 'indexed')).scalar_one())
        docs_pending = int(session.execute(select(func.count()).select_from(documents).where(documents.c.status == 'queued')).scalar_one())
        docs_failed = int(session.execute(select(func.count()).select_from(documents).where(documents.c.status == 'ocr_failed')).scalar_one())
        drafts_total = int(session.execute(select(func.count()).select_from(drafts)).scalar_one())
        drafts_review = int(session.execute(select(func.count()).select_from(drafts).where(drafts.c.status == 'review')).scalar_one())
        drafts_approved = int(session.execute(select(func.count()).select_from(drafts).where(drafts.c.status.in_(['approved','exported']))).scalar_one())
        reviews_open = int(session.execute(select(func.count()).select_from(review_tickets).where(review_tickets.c.status == 'open')).scalar_one())
        events_count = int(session.execute(select(func.count()).select_from(events)).scalar_one())
        audit_ok = verify_chain(session).get('valid')
        # By case type / priority (aggregated)
        by_type = [dict(r) for r in session.execute(select(cases.c.case_type, func.count().label('n')).group_by(cases.c.case_type)).mappings().all()]
        by_priority = [dict(r) for r in session.execute(select(cases.c.priority, func.count().label('n')).group_by(cases.c.priority)).mappings().all()]
        return {
            "synthetic_only": True,
            "no_personal_ranking": True,
            "note": "Indicateurs agrégés pour piloter la capacité; ne mesure pas une décision ni la performance individuelle.",
            "backlog": {"cases_total": total_cases, "cases_open": open_cases, "documents_total": total_docs,
                         "documents_indexed": docs_indexed, "documents_pending_ocr": docs_pending, "documents_ocr_failed": docs_failed,
                         "drafts_total": drafts_total, "drafts_pending_review": drafts_review, "drafts_approved_or_exported": drafts_approved,
                         "reviews_open": reviews_open, "events_total": events_count},
            "by_case_type": by_type, "by_priority": by_priority,
            "controls": {"audit_chain_valid": audit_ok, "human_review_required": True, "sovereign_mode": settings.sovereign},
        }

    # ----------------------------------------------------- local assistant
    @app.get("/api/assistant/capabilities", tags=["assistant"])
    def assistant_capabilities(
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "assistant.query")
        return assistant.capabilities()

    @app.post("/api/assistant/ask", response_model=AssistantOut, tags=["assistant"])
    def assistant_ask(
        payload: AssistantRequest,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        try:
            result = assistant.answer(
                session, principal, payload.question, payload.lang, payload.fact_date, payload.limit
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc
        except assistant.AssistantError as exc:
            raise HTTPException(status_code=400, detail=exc.detail) from exc
        session.commit()
        return result

    # ----------------------------------------------------------- retention
    @app.get("/api/retention/status", tags=["retention"])
    def retention_status(
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        guard(principal, "retention.status")
        return retention.retention_status(session, settings)

    @app.post("/api/retention/purge", tags=["retention"])
    def retention_purge(
        payload: RetentionPurgeRequest,
        session: Session = Depends(get_session),
        principal: Any = Depends(current_principal),
    ) -> dict[str, Any]:
        try:
            result = retention.purge_expired(
                session, principal, settings,
                dry_run=payload.dry_run, case_days=payload.case_days, audit_days=payload.audit_days,
            )
        except AuthorizationError as exc:
            raise HTTPException(status_code=403, detail=exc.detail) from exc
        except retention.RetentionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        session.commit()
        return result

    # ------------------------------------------------------------ frontend
    dist = Path(settings.web_dist)
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index() -> Any:
        if (dist / "index.html").is_file():
            return FileResponse(dist / "index.html")
        return JSONResponse({"service": "MIZAN OS API", "note": "Frontend not built; run npm run build in web/"})

    @app.get("/app/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> Any:
        if (dist / "index.html").is_file():
            return FileResponse(dist / "index.html")
        raise HTTPException(status_code=404, detail="Frontend not built")

    return app


def _draft_out(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"], "case_id": row["case_id"], "lang": row["lang"], "title": row["title"],
        "content": row["content"], "claims": json.loads(row["claims_json"]), "status": row["status"],
        "created_by": row["created_by"], "created_at": row["created_at"],
        "submitted_at": row["submitted_at"], "approved_by": row["approved_by"],
        "approved_at": row["approved_at"], "exported_at": row["exported_at"],
        "export_sha256": row["export_sha256"],
    }
