"""API integration: migrations, corpus governance, stats and log minimization."""

from __future__ import annotations

import json

from mizan_os.db import audit_events, run_migrations, schema_migrations
from mizan_os.seed import seed
from tests.conftest import H


def test_health_and_stats(client, settings, app):
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["migration_from_v0_2_0"] == "pending"
    assert health["sovereign_mode"] is True
    stats = client.get("/api/stats", headers=H("dev-auditor")).json()
    assert stats["cases"] == 4
    assert stats["synthetic_only"] is True
    assert "ranking" in stats["note"]


def test_migrations_and_seed_are_idempotent(session, app, settings):
    assert run_migrations(settings, app.state.engine) == []
    assert session.execute(schema_migrations.select()).all()
    assert seed(session, settings)["seeded"] is False
    session.commit()


def test_corpus_ingestion_requires_provenance_and_reviewer_approval(client):
    unauthorized = client.post("/api/corpus/sources", headers=H("dev-greffier"), json={
        "id": "SYN-SRC-NEW", "title_fr": "Règle fictive", "title_ar": "قاعدة خيالية",
        "reference": "MIZAN-SYN-NEW-001", "domain": "procedure",
        "provenance": {"origin": "synthetic-fixture"}, "synthetic": True,
    })
    assert unauthorized.status_code == 403
    missing_provenance = client.post("/api/corpus/sources", headers=H("dev-daj"), json={
        "id": "SYN-SRC-NEW", "title_fr": "Règle fictive", "title_ar": "قاعدة خيالية",
        "reference": "MIZAN-SYN-NEW-001", "domain": "procedure",
        "provenance": {}, "synthetic": True,
    })
    assert missing_provenance.status_code == 400
    created = client.post("/api/corpus/sources", headers=H("dev-daj"), json={
        "id": "SYN-SRC-NEW", "title_fr": "Règle fictive", "title_ar": "قاعدة خيالية",
        "reference": "MIZAN-SYN-NEW-001", "domain": "procedure",
        "provenance": {"origin": "synthetic-fixture"}, "synthetic": True,
    })
    assert created.status_code == 201
    version = client.post("/api/corpus/versions", headers=H("dev-daj"), json={
        "id": "SYN-VER-NEW-V1", "source_id": "SYN-SRC-NEW", "version_label": "v1", "lang": "fr",
        "body": "Instruction fictive de démonstration, sans valeur juridique.",
        "published_on": "2026-01-01", "effective_from": "2026-01-01",
    })
    assert version.status_code == 201
    before = client.post("/api/search", headers=H(), json={"query": "MIZAN-SYN-NEW-001/v1", "lang": "fr"}).json()
    assert before == []
    approved = client.post("/api/corpus/versions/SYN-VER-NEW-V1/approve", headers=H("dev-daj"))
    assert approved.status_code == 200
    after = client.post("/api/search", headers=H(), json={"query": "MIZAN-SYN-NEW-001/v1", "lang": "fr"}).json()
    assert after[0]["match_type"] == "exact_reference"


def test_audit_details_minimize_personal_data(session):
    rows = session.execute(audit_events.select()).mappings().all()
    assert rows
    for row in rows:
        details = json.loads(row["details_json"])
        serialized = json.dumps(details, ensure_ascii=False)
        assert "requête synthétique doit être déposée" not in serialized
        assert "password" not in serialized.lower()
