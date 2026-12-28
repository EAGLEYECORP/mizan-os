from tests.conftest import H


def test_impact_endpoint_aggregated(client):
    r = client.get("/api/impact", headers=H("dev-greffier"))
    assert r.status_code == 200
    body = r.json()
    assert body["synthetic_only"] is True
    assert body["no_personal_ranking"] is True
    assert body["controls"]["human_review_required"] is True
    assert body["controls"]["sovereign_mode"] is True
    b = body["backlog"]
    # seeded: 4 cases total, all open
    assert b["cases_total"] == 4
    assert b["cases_open"] == 4
    assert b["documents_indexed"] >= 0
    assert b["events_total"] >= 2
    assert isinstance(body["by_case_type"], list)
    assert isinstance(body["by_priority"], list)


def test_case_ecosystem_linkage_fields(client):
    r = client.get("/api/cases/SYN-CASE-001", headers=H("dev-greffier"))
    assert r.status_code == 200
    case = r.json()
    assert case["external_system"] == "mahakim"
    assert case["external_case_id"] == "MAH-SYN-2026-0001"
    assert case["case_type"] == "civil"
    assert case["priority"] == "high"

    # create a linked case (linkage/metadata only)
    payload = {
        "id": "SYN-CASE-LINK-01",
        "title_fr": "Dossier lié Mahakim (synthétique)",
        "title_ar": "ملف مرتبط بمحاكم (تركيبي)",
        "jurisdiction": "Casablanca-Synthetic",
        "chamber": "civil",
        "case_year": 2026,
        "external_system": "mahakim",
        "external_case_id": "MAH-SYN-2026-9999",
        "case_type": "commercial",
        "priority": "urgent",
    }
    r2 = client.post("/api/cases", headers=H("dev-greffier"), json=payload)
    assert r2.status_code == 201
    created = r2.json()
    assert created["external_system"] == "mahakim"
    assert created["external_case_id"] == "MAH-SYN-2026-9999"
    assert created["case_type"] == "commercial"
    assert created["priority"] == "urgent"
