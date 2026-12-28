"""Named edge-case suite required for technical completion.

Covers: missing source, version mismatch, low OCR confidence, unauthorized
access, export without approval, and zero invented references.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import update

from mizan_os.db import documents
from tests.conftest import H
from tests.test_workflows import QUOTE, SPAN_HASH, create_draft, good_claim


def approve(client, draft_id: str) -> str:
    ticket = client.post(f"/api/drafts/{draft_id}/submit-review", headers=H())
    assert ticket.status_code == 200, ticket.text
    ticket_id = ticket.json()["ticket_id"]
    decision = client.post(
        f"/api/review-tickets/{ticket_id}/decision", headers=H("dev-daj"),
        json={"decision": "approve", "note": "Human review of synthetic fixture"},
    )
    assert decision.status_code == 200, decision.text
    return ticket_id


def test_edge_missing_source_blocks_approval_and_export(client):
    result = create_draft(client, good_claim(source_id="SYN-SRC-ABSENT-999"), "SYN-EDGE-MISSING")
    citation = result["citations"][0]
    assert citation["status"] == "ABSTAIN_MISSING_SOURCE"
    assert citation["citation_eligible"] is False
    assert citation["reasons"] == ["SOURCE_NOT_APPROVED_OR_MISSING"]
    ticket = client.post("/api/drafts/SYN-EDGE-MISSING/submit-review", headers=H()).json()
    assert ticket["status"] == "ABSTAIN_MISSING_SOURCE"
    assert client.post(
        f"/api/review-tickets/{ticket['ticket_id']}/decision", headers=H("dev-daj"),
        json={"decision": "approve", "note": "attempted override"},
    ).status_code == 403
    assert client.post("/api/drafts/SYN-EDGE-MISSING/export", headers=H("dev-magistrat")).status_code == 403


def test_edge_version_mismatch_abstains(client):
    # Version id belongs to another source / wrong version for the fact date.
    result = create_draft(client, good_claim(source_id="SYN-SRC-SUBST-002"), "SYN-EDGE-VER")
    citation = result["citations"][0]
    assert citation["status"] == "ABSTAIN_MISSING_SOURCE"
    assert citation["reasons"] == ["VERSION_NOT_APPROVED_OR_MISSING"]
    # Hash of a different version.
    mismatch = create_draft(client, good_claim(sha256="f" * 64), "SYN-EDGE-HASH")
    assert mismatch["citations"][0]["status"] == "ABSTAIN_MISSING_SOURCE"
    assert "SPAN_HASH_MISMATCH" in mismatch["citations"][0]["reasons"]
    # Version excluded for the fact date (published after the facts).
    temporal = create_draft(client, good_claim(fact_date="2020-01-01"), "SYN-EDGE-DATE")
    assert temporal["citations"][0]["status"] == "ABSTAIN_MISSING_SOURCE"
    assert "NO_CANDIDATE_FOR_FACT_DATE" in temporal["citations"][0]["reasons"]


def test_edge_low_ocr_confidence_requires_review(client, session):
    session.execute(
        update(documents).where(documents.c.id == "SYN-DOC-001").values(
            status="ocr_low_conf",
            ocr_confidence=0.31,
            error="OCR_LOW_CONF: low-confidence passages retained; human review required",
        )
    )
    session.commit()
    docs = client.get("/api/cases/SYN-CASE-001/documents", headers=H()).json()
    low = next(item for item in docs if item["id"] == "SYN-DOC-001")
    assert low["status"] == "ocr_low_conf"
    result = create_draft(client, good_claim(), "SYN-EDGE-OCR")
    citation = result["citations"][0]
    assert citation["status"] == "REVIEW_REQUIRED"
    assert "OCR_LOW_CONF_HUMAN_REVIEW" in citation["reasons"]
    ticket = client.post("/api/drafts/SYN-EDGE-OCR/submit-review", headers=H()).json()
    assert client.post(
        f"/api/review-tickets/{ticket['ticket_id']}/decision", headers=H("dev-daj"),
        json={"decision": "approve", "note": "attempt to bypass low OCR"},
    ).status_code == 403


def test_edge_unauthorized_access_is_denied(client):
    assert client.get("/api/cases/SYN-CASE-001", headers=H("dev-admin")).status_code == 403
    assert client.get("/api/cases/SYN-CASE-001", headers=H("dev-juriste-other")).status_code == 403
    assert client.get("/api/cases/SYN-CASE-SEALED-003", headers=H("dev-magistrat")).status_code == 403
    assert client.get("/api/cases/SYN-CASE-SEALED-003", headers=H("dev-juriste-sealed")).status_code == 200
    assert client.get("/api/audit/verify", headers=H("dev-greffier")).status_code == 403
    assert client.get("/api/audit/verify", headers=H("dev-auditor")).status_code == 200
    assert client.post("/api/packs/import", headers=H("dev-greffier"), json={"pack": "curated_synthetic"}).status_code == 403


def test_edge_export_without_approval_is_denied(client):
    create_draft(client, good_claim(), "SYN-EDGE-NOAPPROVAL")
    assert client.post("/api/drafts/SYN-EDGE-NOAPPROVAL/export", headers=H("dev-magistrat")).status_code == 403
    ticket = client.post("/api/drafts/SYN-EDGE-NOAPPROVAL/submit-review", headers=H()).json()
    assert client.post("/api/drafts/SYN-EDGE-NOAPPROVAL/export", headers=H("dev-magistrat")).status_code == 403
    rejected = client.post(
        f"/api/review-tickets/{ticket['ticket_id']}/decision", headers=H("dev-daj"),
        json={"decision": "reject", "note": "synthetic review rejected"},
    )
    assert rejected.status_code == 200
    assert client.post("/api/drafts/SYN-EDGE-NOAPPROVAL/export", headers=H("dev-magistrat")).status_code == 403

    # After valid approval, separation of duties still blocks the requester role.
    create_draft(client, good_claim(), "SYN-EDGE-SEPARATION")
    approve(client, "SYN-EDGE-SEPARATION")
    assert client.post("/api/drafts/SYN-EDGE-SEPARATION/export", headers=H()).status_code == 403
    exported = client.post("/api/drafts/SYN-EDGE-SEPARATION/export", headers=H("dev-magistrat"))
    assert exported.status_code == 200
    content = exported.json()["content"]
    assert "Approved by: dev-daj" in content
    assert "Review ticket: REV-" in content
    assert "source_system=SYNTHETIC_CURATED_CORPUS" in content
    assert "verification_status=REVIEWED_APPROVED" in content
    assert "provenance: origin=" in content


def test_edge_zero_invented_references(client):
    fabricated: list[dict[str, Any]] = [
        good_claim(source_id="SYN-SRC-INVENTED-404", quote="Article inventé 999."),
        good_claim(span_id="SPAN-INVENTED-404", quote=QUOTE),
        good_claim(quote="Aucun texte ne contient cette phrase inventée."),
        good_claim(fact_date="", quote=""),
    ]
    result = create_draft(client, fabricated[0], "SYN-EDGE-FAB-1")
    assert result["citations"][0]["status"] == "ABSTAIN_MISSING_SOURCE"
    for index, claim in enumerate(fabricated[1:], start=2):
        outcome = create_draft(client, claim, f"SYN-EDGE-FAB-{index}")
        assert outcome["citations"][0]["status"] != "VERIFIED", claim
        assert outcome["citations"][0]["citation_eligible"] is False
        ticket = client.post(f"/api/drafts/SYN-EDGE-FAB-{index}/submit-review", headers=H()).json()
        assert client.post(
            f"/api/review-tickets/{ticket['ticket_id']}/decision", headers=H("dev-daj"),
            json={"decision": "approve", "note": "attempted invented reference"},
        ).status_code == 403
