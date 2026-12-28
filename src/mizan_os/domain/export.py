"""Human-approved, deterministic export. No export without a review decision."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..db import drafts, legal_sources, review_tickets, utcnow
from ..security.audit import record as audit_record
from ..security.authorization import AuthorizationError, authorize
from ..security.identity import Principal
from . import sources
from .workflows import _case_field


def export_draft(session: Session, principal: Principal, draft_id: str) -> dict[str, Any]:
    draft = session.execute(select(drafts).where(drafts.c.id == draft_id)).mappings().first()
    if not draft:
        raise AuthorizationError("Draft not found")
    case_id = draft["case_id"]
    authorize(principal, "export", {
        "id": case_id,
        "jurisdiction": _case_field(session, case_id, "jurisdiction"),
        "chamber": _case_field(session, case_id, "chamber"),
        "sealed": _case_field(session, case_id, "sealed"),
    })
    if draft["status"] != "approved" or not draft["approved_by"]:
        raise AuthorizationError("Export denied: no recorded human approval")
    citations = [item["citation"] for item in json.loads(draft["claims_json"])]
    if any(item["status"] != "VERIFIED" for item in citations):
        raise AuthorizationError("Export denied: unresolved citations")

    ticket = session.execute(
        select(review_tickets).where(
            review_tickets.c.case_id == case_id,
            review_tickets.c.status == "approved",
        ).order_by(review_tickets.c.decided_at.desc()).limit(1)
    ).mappings().first()

    header = [
        "MIZAN OS — EXPORT CONTROLÉ / EXPORT UNDER HUMAN APPROVAL",
        f"Draft: {draft_id} | Case: {case_id} | Language: {draft['lang']}",
        f"Created by: {draft['created_by']} at {draft['created_at']}",
        f"Approved by: {draft['approved_by']} at {draft['approved_at']}",
        f"Export performed by: {principal.id} at {utcnow()}",
        f"Review ticket: {ticket['id'] if ticket else 'RECORD_MISSING'} | "
        f"decision note: {ticket['decision_note'] if ticket else '—'}",
        "SYNTHETIC DATA: no legal value. Verify every source with the competent authority.",
        "DONNÉES SYNTHÉTIQUES — sans valeur juridique. / بيانات تركيبية — لا قيمة قانونية.",
        "",
        draft["content"].strip(),
        "",
        "Citations (structural verification only, not legal correctness):",
    ]
    for citation in citations:
        header.append(
            f"- claim={citation['claim_id']} ref={citation['reference']} version={citation['version_id']} "
            f"span={citation['span_id'] or '-'} page={citation['page_no'] or '-'} "
            f"sha256={citation['sha256_prefix']}… status={citation['status']} temporal={citation['temporal_status']} "
            f"source_system={citation.get('source_system', '')} source_class={citation.get('source_class', '')} "
            f"version_date={citation.get('version_date', '')} retrieval_method={citation.get('retrieval_method', '')} "
            f"verification_status={citation.get('verification_status', '')}"
        )
        source = session.execute(
            select(legal_sources).where(legal_sources.c.id == citation["source_id"])
        ).mappings().first()
        if source:
            provenance = json.loads(source["provenance_json"])
            header.append(
                f"  provenance: origin={provenance.get('origin', '')} "
                f"pack={provenance.get('pack_id', '-')} "
                f"manifest_sha256={provenance.get('pack_manifest_sha256', '-')} "
                f"reviewer={source['reviewer'] or '-'} reviewed_at={source['reviewed_at'] or '-'}"
            )
    header += [
        "",
        "This export is generated from a labelled synthetic dataset in a technical scaffold.",
        "It is not an act of a court and is not approved for judicial use.",
    ]
    content = "\n".join(header) + "\n"
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    session.execute(
        update(drafts).where(drafts.c.id == draft_id).values(
            status="exported", exported_at=utcnow(), export_sha256=digest
        )
    )
    audit_record(session, principal.id, "draft.export", "draft", draft_id, {
        "case_id": case_id, "sha256": digest, "approved_by": draft["approved_by"],
    })
    return {
        "draft_id": draft_id,
        "case_id": case_id,
        "format": "text/markdown",
        "sha256": digest,
        "bytes": len(content.encode("utf-8")),
        "content": content,
        "approved_by": draft["approved_by"],
        "disclaimer": "Synthetic technical scaffold — no legal value; not an approved judicial act.",
    }
