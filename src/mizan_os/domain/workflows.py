"""Deterministic controlled workflows.

Document content is always untrusted data. These workflows never interpret it as
instructions and never generate judicial decisions. Every legal assertion must
be backed by an authorized source span whose hash, version and support are
independently verified. Citation existence is not legal correctness.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any, Mapping

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import documents, drafts, events, legal_sources, legal_versions, review_tickets, rules, spans, utcnow
from ..security.audit import record as audit_record
from ..security.authorization import AuthorizationError, authorize
from ..security.identity import Principal
from . import sources, temporal
from .citation_verifier import verify_claim


def _result(workflow: str, case_id: str, status: str, items: list[dict[str, Any]], citations: list[dict[str, Any]] | None = None, warnings: list[str] | None = None) -> dict[str, Any]:
    return {
        "workflow": workflow,
        "case_id": case_id,
        "status": status,
        "generated_by": "deterministic-rules-v1",
        "items": items,
        "citations": citations or [],
        "warnings": warnings or ["Generated candidates only; a human must verify before any act."],
    }


def inventory(session: Session, principal: Principal, case_id: str) -> dict[str, Any]:
    authorize(principal, "workflow.run", {"id": case_id, "jurisdiction": _case_field(session, case_id, "jurisdiction"), "chamber": _case_field(session, case_id, "chamber"), "sealed": _case_field(session, case_id, "sealed")})
    rows = session.execute(select(documents).where(documents.c.case_id == case_id)).mappings().all()
    items = [{
        "document_id": row["id"],
        "filename": row["original_name"],
        "sha256": row["sha256"],
        "status": row["status"],
        "language": row["language"],
        "ocr_confidence": row["ocr_confidence"],
        "provenance": json.loads(row["provenance_json"]),
    } for row in rows]
    warnings = [f"{row['id']}: {row['error']}" for row in rows if row["error"]]
    return _result("inventory", case_id, "DONE" if not warnings else "REVIEW_REQUIRED", items, warnings=warnings or None)


def chronology(session: Session, principal: Principal, case_id: str) -> dict[str, Any]:
    rows = session.execute(select(events).where(events.c.case_id == case_id).order_by(events.c.event_date)).mappings().all()
    items = [{
        "event_id": row["id"], "date": row["event_date"], "precision": row["precision"],
        "title": row["title"], "certainty": row["certainty"], "source_span_id": row["source_span_id"],
    } for row in rows]
    return _result("chronology", case_id, "DONE", items)


def contradictions(session: Session, principal: Principal, case_id: str) -> dict[str, Any]:
    rows = session.execute(select(events).where(events.c.case_id == case_id).order_by(events.c.event_date)).mappings().all()
    candidates = []
    for index, first in enumerate(rows):
        for second in list(rows)[index + 1:]:
            try:
                gap = abs((date.fromisoformat(first["event_date"]) - date.fromisoformat(second["event_date"])).days)
            except ValueError:
                continue
            if gap <= 30 and first["title"] != second["title"] and first["source_span_id"] != second["source_span_id"]:
                candidates.append({
                    "event_ids": [first["id"], second["id"]],
                    "dates": [first["event_date"], second["event_date"]],
                    "titles": [first["title"], second["title"]],
                    "candidate_only": True,
                })
    return _result("contradictions", case_id, "CANDIDATES_ONLY", candidates,
                   warnings=["Divergences are candidates, never established facts."])


def checklist(session: Session, principal: Principal, case_id: str) -> dict[str, Any]:
    rows = session.execute(select(rules).where(rules.c.status == "approved").order_by(rules.c.id, rules.c.version)).mappings().all()
    items = []
    for row in rows:
        definition = json.loads(row["rule_json"])
        requirement = definition.get("check", "")
        if requirement == "has_source_span":
            count = session.execute(
                select(spans.id).join(documents, documents.c.id == spans.c.document_id).where(documents.c.case_id == case_id).limit(1)
            ).scalar_one_or_none()
            ok = bool(count)
        elif requirement == "has_draft_review":
            draft = session.execute(select(drafts).where(drafts.c.case_id == case_id).order_by(drafts.c.created_at.desc()).limit(1)).mappings().first()
            ok = bool(draft and draft["status"] in {"review", "approved", "exported"})
        else:
            ok = False
        items.append({
            "rule_id": row["id"], "version": row["version"],
            "title_fr": row["title_fr"], "title_ar": row["title_ar"],
            "result": "pass" if ok else "needs_human_check",
            "explanation": definition.get("explanation", "Versioned rule; inspect manually."),
        })
    return _result("checklist", case_id, "DONE", items)


def _case_field(session: Session, case_id: str, field: str) -> Any:
    from ..db import cases
    row = session.execute(select(cases).where(cases.c.id == case_id)).mappings().first()
    return row[field] if row else ""


def draft(
    session: Session,
    principal: Principal,
    case_id: str,
    title: str,
    lang: str,
    claims: list[Mapping[str, Any]],
    draft_id: str,
) -> dict[str, Any]:
    case_row = {"id": case_id, "jurisdiction": _case_field(session, case_id, "jurisdiction"),
                "chamber": _case_field(session, case_id, "chamber"), "sealed": _case_field(session, case_id, "sealed")}
    authorize(principal, "draft.write", case_row)
    citations = [verify_claim(session, case_id, claim) for claim in claims]
    abstain = any(item["status"] == "ABSTAIN_MISSING_SOURCE" for item in citations)
    review = abstain or any(item["status"] == "REVIEW_REQUIRED" for item in citations) or not citations
    status = "ABSTAIN_MISSING_SOURCE" if abstain else "REVIEW_REQUIRED"
    lines = [
        "# MIZAN OS — Projet de note / مسودة مذكرة" if lang == "fr" else "# MIZAN OS — مسودة مذكرة",
        f"Dossier / الملف: {case_id}",
        "DONNÉES SYNTHÉTIQUES — aucune valeur juridique / بيانات تركيبية — لا قيمة قانونية",
        "",
        title,
        "",
    ]
    for claim, citation in zip(claims, citations):
        lines.append(f"- {claim['text']} [{citation['reference'] or 'SOURCE_MISSING'}] — {citation['status']}")
    content = "\n".join(lines) + "\n"
    now = utcnow()
    session.execute(
        drafts.insert().values(
            id=draft_id, case_id=case_id, lang=lang, title=title, content=content,
            claims_json=json.dumps([{"claim": dict(claim), "citation": citation} for claim, citation in zip(claims, citations)], sort_keys=True, ensure_ascii=False),
            status="draft", created_by=principal.id, created_at=now,
        )
    )
    audit_record(session, principal.id, "draft.create", "draft", draft_id, {"case_id": case_id, "citations": len(citations), "status": status})
    return _result("draft", case_id, status, [{"draft_id": draft_id, "content": content}], citations,
                   warnings=["Citations verify source support only, not legal interpretation.", "Human approval is mandatory before export."])


def submit_review(session: Session, principal: Principal, draft_id: str) -> dict[str, Any]:
    draft_row = session.execute(select(drafts).where(drafts.c.id == draft_id)).mappings().first()
    if not draft_row:
        raise AuthorizationError("Draft not found")
    case_row = {"id": draft_row["case_id"], "jurisdiction": _case_field(session, draft_row["case_id"], "jurisdiction"),
                "chamber": _case_field(session, draft_row["case_id"], "chamber"), "sealed": _case_field(session, draft_row["case_id"], "sealed")}
    authorize(principal, "review.request", case_row)
    citations = [item["citation"] for item in json.loads(draft_row["claims_json"])]
    abstain_code = next((item["status"] for item in citations if item["status"].startswith("ABSTAIN_")), "")
    status = abstain_code or "REVIEW_REQUIRED"
    ticket_id = f"REV-{uuid.uuid4().hex[:12].upper()}"
    reason = (
        "Orientation result is not legal authority; correction required before review"
        if status == sources.ABSTAIN_ORIENTATION else
        "Missing or unsupported source; correction required before review"
        if abstain_code else
        "Mandatory human validation before any export"
    )
    session.execute(
        review_tickets.insert().values(
            id=ticket_id, case_id=draft_row["case_id"], kind="draft_export", status="open",
            reason=reason, requested_by=principal.id, requested_at=utcnow(),
            payload_json=json.dumps({"draft_id": draft_id, "status": status}, sort_keys=True),
        )
    )
    session.execute(
        drafts.update().where(drafts.c.id == draft_id).values(status="review", submitted_at=utcnow())
    )
    audit_record(session, principal.id, "review.request", "review_ticket", ticket_id, {"draft_id": draft_id, "case_id": draft_row["case_id"], "status": status})
    return {"ticket_id": ticket_id, "case_id": draft_row["case_id"], "draft_id": draft_id, "status": status, "reason": reason}


def decide_review(session: Session, principal: Principal, ticket_id: str, decision: str, note: str) -> dict[str, Any]:
    ticket = session.execute(select(review_tickets).where(review_tickets.c.id == ticket_id)).mappings().first()
    if not ticket:
        raise AuthorizationError("Review ticket not found")
    case_row = {"id": ticket["case_id"], "jurisdiction": _case_field(session, ticket["case_id"], "jurisdiction"),
                "chamber": _case_field(session, ticket["case_id"], "chamber"), "sealed": _case_field(session, ticket["case_id"], "sealed")}
    authorize(principal, "review.decide", case_row)
    payload = json.loads(ticket["payload_json"])
    draft_row = session.execute(select(drafts).where(drafts.c.id == payload["draft_id"])).mappings().first()
    if ticket["requested_by"] == principal.id:
        raise AuthorizationError("Separation of duties: requester cannot approve their own draft")
    if payload.get("status") != "REVIEW_REQUIRED" or any(
        item["citation"]["status"] != "VERIFIED" for item in json.loads(draft_row["claims_json"])
    ):
        raise AuthorizationError("Draft with abstained or unresolved citations cannot be approved; fix citations first")
    new_status = "approved" if decision == "approve" else "rejected"
    session.execute(
        review_tickets.update().where(review_tickets.c.id == ticket_id).values(
            status=new_status, reviewer=principal.id, decision_note=note, decided_at=utcnow()
        )
    )
    session.execute(
        drafts.update().where(drafts.c.id == payload["draft_id"]).values(
            status="approved" if decision == "approve" else "draft",
            approved_by=principal.id if decision == "approve" else "",
            approved_at=utcnow() if decision == "approve" else "",
        )
    )
    audit_record(session, principal.id, "review.decide", "review_ticket", ticket_id, {"draft_id": payload["draft_id"], "decision": new_status})
    return {"ticket_id": ticket_id, "status": new_status, "draft_id": payload["draft_id"]}


WORKFLOWS = {
    "inventory": inventory,
    "chronology": chronology,
    "contradictions": contradictions,
    "checklist": checklist,
}
