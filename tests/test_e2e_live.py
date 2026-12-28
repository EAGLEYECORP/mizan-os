"""True end-to-end test: a real uvicorn server on a TCP socket, driven by HTTP.

Unit/integration tests use in-process TestClient. This module exercises the same
binary path a browser uses: real socket, real HTTP parsing, real static mount, real
multipart upload, and the full draft -> review -> approval -> export chain.
"""
from __future__ import annotations

import hashlib
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from mizan_os.api import create_app
from mizan_os.security.sovereign import uninstall_egress_guard
from tests.conftest import H, make_settings

TEXT = b"Piece synthetique E2E.\nLa requete synthetique doit etre deposee au greffe.\n"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("live_e2e")
    web_dist = Path(__file__).resolve().parents[1] / "web" / "dist"
    settings = make_settings(tmp, MIZAN_WEB_DIST=str(web_dist))
    app = create_app(settings)
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", lifespan="on")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            if httpx.get(base + "/api/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        server.should_exit = True
        pytest.fail("live uvicorn server never became healthy")
    try:
        yield base
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        assert not thread.is_alive(), "uvicorn thread did not stop"
        uninstall_egress_guard()


def test_live_full_synthetic_workflow(live: str) -> None:
    client = httpx.Client(base_url=live, timeout=15)
    headers = H("dev-greffier")

    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["dataset"] == "synthetic-only"
    assert health["sovereign_mode"] is True
    assert health["migration_from_v0_2_0"] == "pending"
    assert client.get("/api/me", headers=headers).json()["auth_mode"] == "dev"
    assert any(c["id"] == "SYN-CASE-001" for c in client.get("/api/cases", headers=headers).json())

    created = client.post("/api/cases", headers=headers, json={
        "id": "SYN-E2E-CASE", "title_fr": "Dossier synthétique E2E", "title_ar": "ملف تركيبي",
        "jurisdiction": "Casablanca-Synthetic", "chamber": "civil", "case_year": 2026,
        "description": "E2E synthetic — not legal data",
    })
    assert created.status_code == 201, created.text
    assert created.json()["sensitivity"] == "synthetic"
    assert client.post("/api/cases", headers=headers, json={
        "id": "SYN-E2E-CASE", "title_fr": "dup", "title_ar": "dup",
        "jurisdiction": "Casablanca-Synthetic", "chamber": "civil", "case_year": 2026,
    }).status_code == 409

    uploaded = client.post(
        "/api/cases/SYN-E2E-CASE/documents", headers=headers,
        files={"file": ("piece-e2e.txt", TEXT, "text/plain")}, data={"language": "fr"},
    )
    assert uploaded.status_code == 200, uploaded.text
    doc = uploaded.json()["document"]
    assert doc["status"] == "quarantine"
    assert doc["sha256"] == hashlib.sha256(TEXT).hexdigest()
    assert doc["provenance"]["synthetic_dataset"] is True

    run = client.post("/api/jobs/run", headers=headers).json()
    assert run["processed"] >= 1 and run["results"][0]["status"] == "done"
    doc_after = client.get(f"/api/documents/{doc['id']}", headers=headers).json()
    assert doc_after["status"] == "approved" and doc_after["page_count"] == 1
    spans = client.get(f"/api/documents/{doc['id']}/spans", headers=headers).json()
    assert spans and all(s["text_sha256"] == hashlib.sha256(s["text"].encode()).hexdigest() for s in spans)

    search = client.post("/api/search", headers=headers, json={"query": "requête", "lang": "fr"}).json()
    assert any(h.get("case_id") == "SYN-E2E-CASE" for h in search)
    candidates = client.post("/api/temporal/candidates", headers=headers, json={
        "on_date": "2025-06-01", "reference": "MIZAN-SYN-PROC-001",
    })
    assert candidates.status_code == 200 and candidates.json()

    span = spans[0]
    claim = {
        "id": "SYN-E2E-CLAIM", "text": "Requête synthétique E2E", "source_id": "SYN-SRC-PROC-001",
        "version_id": "SYN-VER-PROC-V1", "span_id": span["id"], "quote": span["text"],
        "sha256": span["text_sha256"], "fact_date": "2025-06-01", "domain": "procedure",
    }
    draft = client.post("/api/cases/SYN-E2E-CASE/drafts", headers=headers, json={
        "id": "SYN-E2E-DRAFT", "lang": "fr", "title": "Note synthétique E2E", "claims": [claim],
    })
    assert draft.status_code == 201, draft.text
    assert draft.json()["citations"][0]["status"] == "VERIFIED"
    assert draft.json()["status"] == "REVIEW_REQUIRED"

    assert client.post("/api/drafts/SYN-E2E-DRAFT/export", headers=headers).status_code == 403
    ticket = client.post("/api/drafts/SYN-E2E-DRAFT/submit-review", headers=headers).json()
    assert client.post(f"/api/review-tickets/{ticket['ticket_id']}/decision", headers=headers,
                       json={"decision": "approve", "note": "self"}).status_code == 403
    approved = client.post(f"/api/review-tickets/{ticket['ticket_id']}/decision",
                           headers=H("dev-daj"), json={"decision": "approve", "note": "human review of synthetic note"})
    assert approved.status_code == 200, approved.text
    assert client.post("/api/drafts/SYN-E2E-DRAFT/export", headers=headers).status_code == 403
    exported = client.post("/api/drafts/SYN-E2E-DRAFT/export", headers=H("dev-magistrat"))
    assert exported.status_code == 200, exported.text
    assert "SYNTHETIC" in exported.json()["content"]
    assert exported.json()["approved_by"] == "dev-daj"

    audit = client.get("/api/audit/verify", headers=H("dev-auditor")).json()
    assert audit["valid"] is True
    audit_events = client.get("/api/audit/events?limit=200", headers=H("dev-auditor")).json()
    actions = {e["action"] for e in audit_events}
    assert {"case.create", "document.upload", "draft.create", "review.decide"} <= actions
    client.close()


def test_live_isolation_and_static_workbench(live: str) -> None:
    client = httpx.Client(base_url=live, timeout=15)
    assert client.get("/api/cases/SYN-CASE-SEALED-003", headers=H("dev-magistrat")).status_code == 403
    assert client.get("/api/cases/SYN-CASE-SEALED-003", headers=H("dev-juriste-sealed")).status_code == 200
    assert client.get("/api/cases", headers=H("dev-admin")).status_code == 403
    assert client.get("/api/me").status_code == 401
    page = client.get("/")
    assert page.status_code == 200
    assert '<div id="root"' in page.text
    import re
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', page.text)
    assert assets, "built workbench HTML must reference compiled assets"
    for asset in assets:
        response = client.get(asset)
        assert response.status_code == 200, f"{asset} -> {response.status_code}"
        assert len(response.content) > 100
    client.close()
