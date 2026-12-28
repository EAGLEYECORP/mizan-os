"""Official source model: orientation vs verified authority, packs, no authority path."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from mizan_os.domain import sources
from tests.conftest import H
from tests.test_workflows import QUOTE, SPAN_HASH, create_draft, good_claim


def test_provider_summary_separates_orientation_and_verified_authority(client):
    providers = client.get("/api/sources/providers", headers=H()).json()
    by_class = {item["source_class"]: item for item in providers}
    assert set(by_class) == {sources.ORIENTATION, sources.VERIFIED_OFFICIAL}
    assert by_class[sources.ORIENTATION]["authoritative"] is False
    assert by_class[sources.ORIENTATION]["citation_eligible"] is False
    assert by_class[sources.VERIFIED_OFFICIAL]["authoritative"] is True
    assert by_class[sources.VERIFIED_OFFICIAL]["citation_eligible"] is True


def test_orientation_search_never_creates_citation_authority(client):
    hits = client.post("/api/orientation/search", headers=H(), json={"query": "1912"}).json()
    assert hits, "synthetic orientation fixture should return discovery hits"
    for hit in hits:
        assert hit["source_class"] == sources.ORIENTATION
        assert hit["retrieval_method"] == "orientation_search"
        assert hit["verification_status"] == "UNVERIFIED_ORIENTATION"
        assert hit["citation_eligible"] is False
    authority = client.get("/api/sources", headers=H()).json()
    assert authority
    assert all(item["source_class"] == sources.VERIFIED_OFFICIAL and item["citation_eligible"] for item in authority)


def test_packs_verify_manifest_and_every_file_hash(client, tmp_path: Path):
    orientation = client.post("/api/packs/verify", headers=H(), json={"pack": "orientation_synthetic"}).json()
    assert orientation["source_class"] == sources.ORIENTATION
    assert orientation["citation_eligible"] is False
    assert orientation["files_verified"] == 2
    assert len(orientation["manifest_sha256"]) == 64

    curated = client.post("/api/packs/verify", headers=H(), json={"pack": "curated_synthetic"}).json()
    assert curated["source_class"] == sources.VERIFIED_OFFICIAL
    assert curated["citation_eligible"] is True
    assert curated["files_verified"] == 2

    # Tamper one packed file: verification fails even if manifest is untouched.
    tampered = tmp_path / "tampered_pack"
    tampered.mkdir()
    (tampered / "manifest.json").write_text(json.dumps({
        "pack_id": "SYN-PACK-BAD", "synthetic": True, "source_system": "T",
        "source_class": sources.VERIFIED_OFFICIAL, "reviewer": "dev-daj",
        "reviewed_at": "2026-12-24T00:00:00Z",
        "entries": [{"source_id": "S", "version_id": "V", "reference": "R", "version_label": "v1",
                     "file": "text.txt", "sha256": "0" * 64,
                     "provenance": {"origin": "TEST", "licence": "SYNTHETIC"}}],
    }), encoding="utf-8")
    (tampered / "text.txt").write_text("SYNTHETIC", encoding="utf-8")
    with pytest.raises(sources.PackVerificationError, match="Hash mismatch"):
        sources.verify_pack(tampered)
    with pytest.raises(sources.PackVerificationError, match="Pack must be a direct child"):
        sources.pack_in_dir(tampered)
    assert client.post("/api/packs/verify", headers=H(), json={"pack": "../etc"}).status_code == 422


def test_import_curated_pack_creates_citable_verified_sources(client):
    imported = client.post("/api/packs/import", headers=H("dev-daj"), json={"pack": "curated_synthetic"})
    assert imported.status_code == 200, imported.text
    assert imported.json()["sources"] == 2
    assert imported.json()["versions"] == 2
    ids = {item["id"] for item in client.get("/api/sources", headers=H()).json()}
    assert {"SYN-SRC-PACK-001", "SYN-SRC-PACK-002"} <= ids

    quote = "toute requête déposée au greffe reçoit un accusé daté."
    claim = good_claim(
        source_id="SYN-SRC-PACK-001", version_id="SYN-VER-PACK-001-V1",
        span_id="", quote=quote, sha256="", fact_date="2025-06-01",
    )
    result = create_draft(client, claim, "SYN-DRAFT-PACK")
    citation = result["citations"][0]
    assert citation["status"] == "VERIFIED"
    assert citation["source_system"] == "SYNTHETIC_NATIONAL_LIBRARY_PACK"
    assert citation["source_class"] == sources.VERIFIED_OFFICIAL
    assert citation["version_date"] == "2024-01-01"
    assert citation["retrieval_method"] == "exact_reference"
    assert citation["verification_status"] == "REVIEWED_APPROVED"
    assert citation["citation_eligible"] is True
    assert citation["sha256_prefix"] == hashlib.sha256(
        (Path("data/packs/curated_synthetic/texts/SYN-SRC-PACK-001.fr.txt")).read_bytes()
    ).hexdigest()[:16]
    hits = client.post("/api/search", headers=H(), json={"query": "MIZAN-SYN-CODE-001/v1", "lang": "fr"}).json()
    authority = next(item for item in hits if item["source_id"] == "SYN-SRC-PACK-001")
    assert authority["source_class"] == sources.VERIFIED_OFFICIAL
    assert authority["citation_eligible"] is True
    assert authority["verification_status"] == "REVIEWED_APPROVED"


def test_orientation_source_can_never_be_approved_or_cited(client, session):
    # Attempt to inject an orientation source into the authority corpus via API.
    created = client.post("/api/corpus/sources", headers=H("dev-daj"), json={
        "id": "SYN-ORIENT-INJECT", "kind": "text", "title_fr": "Orientation", "title_ar": "توجيه",
        "reference": "MIZAN-SYN-BO-1912-014", "domain": "procedure",
        "provenance": {"origin": "SYNTHETIC_LEGIMAROC_STYLE_ORIENTATION",
                       "source_class": sources.ORIENTATION}, "synthetic": True,
    })
    assert created.status_code == 400
    assert client.post("/api/packs/import", headers=H("dev-daj"), json={"pack": "orientation_synthetic"}).status_code == 403

    # Even if present in the database, an approved orientation row must abstain.
    from mizan_os.db import legal_sources, legal_versions
    session.execute(legal_sources.insert().values(
        id="SYN-SRC-ORIENT-DB", kind="text", title_fr="Orientation", title_ar="توجيه",
        reference="MIZAN-SYN-BO-1912-014", domain="procedure", jurisdiction="national-synthetic",
        provenance_json=json.dumps({"origin": "SYNTHETIC_LEGIMAROC_STYLE_ORIENTATION",
                                    "source_class": sources.ORIENTATION}),
        sha256="", status="approved", synthetic=1,
    ))
    session.execute(legal_versions.insert().values(
        id="SYN-VER-ORIENT-DB", source_id="SYN-SRC-ORIENT-DB", version_label="v1", lang="fr",
        body=QUOTE, body_sha256=SPAN_HASH, published_on="2025-01-01",
        effective_from="2025-01-01", effective_to="", repealed_on="",
        transitional_json="[]", status="approved",
    ))
    session.commit()
    result = create_draft(client, good_claim(
        source_id="SYN-SRC-ORIENT-DB", version_id="SYN-VER-ORIENT-DB",
        span_id="", quote=QUOTE, sha256=SPAN_HASH,
    ), "SYN-DRAFT-ORIENT")
    citation = result["citations"][0]
    assert citation["status"] == sources.ABSTAIN_ORIENTATION
    assert citation["reasons"] == [sources.REASON_ORIENTATION]
    assert citation["source_class"] == sources.ORIENTATION
    assert citation["citation_eligible"] is False
    ticket = client.post("/api/drafts/SYN-DRAFT-ORIENT/submit-review", headers=H()).json()
    assert ticket["status"] == sources.ABSTAIN_ORIENTATION
    assert client.post(
        f"/api/review-tickets/{ticket['ticket_id']}/decision", headers=H("dev-daj"),
        json={"decision": "approve", "note": "attempted"},
    ).status_code == 403
