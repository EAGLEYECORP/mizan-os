"""Temporal versioning returns candidates with explicit uncertainty."""

from mizan_os.domain.temporal import candidate_versions
from tests.conftest import H


def test_effective_interval_excludes_repealed_version(session):
    old = candidate_versions(session, "2025-06-01", source_id="SYN-SRC-SUBST-002")
    new = candidate_versions(session, "2026-06-01", source_id="SYN-SRC-SUBST-002")
    assert [item["version_id"] for item in old if item["status"] != "excluded"] == ["SYN-VER-SUBST-V1"]
    assert [item["version_id"] for item in new if item["status"] != "excluded"] == ["SYN-VER-SUBST-V2"]
    assert any(item["status"] == "excluded" and "REPEALED_BEFORE_FACT_DATE" in item["uncertainty"] for item in new)


def test_overlapping_versions_are_possible_candidates(session):
    candidates = candidate_versions(session, "2026-06-01", source_id="SYN-SRC-AMB-003")
    active = [item for item in candidates if item["status"] != "excluded"]
    assert len(active) == 2
    assert all(item["status"] == "possible_candidate" for item in active)
    assert all("OVERLAPPING_CANDIDATE_VERSIONS" in item["uncertainty"] for item in active)


def test_transitional_and_open_interval_uncertainty(session):
    candidates = candidate_versions(session, "2026-03-10", source_id="SYN-SRC-PROC-001")
    v2 = next(item for item in candidates if item["version_id"] == "SYN-VER-PROC-V2")
    assert "TRANSITIONAL_PROVISION_REVIEW" in v2["uncertainty"]
    assert "OPEN_ENDED_INTERVAL" in v2["uncertainty"]


def test_no_candidate_is_not_a_legal_ruling(client):
    response = client.post("/api/temporal/candidates", headers=H(), json={"on_date": "1999-01-01", "reference": "MIZAN-SYN-PROC-001"})
    assert response.status_code == 200
    candidates = response.json()
    assert candidates
    assert all(item["status"] == "excluded" for item in candidates)
    assert all("PUBLISHED_AFTER_FACT_DATE" in item["uncertainty"] for item in candidates)


def test_invalid_date_rejected(client):
    response = client.post("/api/temporal/candidates", headers=H(), json={"on_date": "10/03/2026"})
    assert response.status_code == 400
