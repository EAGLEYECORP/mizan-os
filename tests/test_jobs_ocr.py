"""Upload validation, bounded jobs and visible local-OCR failures."""

from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from mizan_os.api import create_app
from mizan_os.config import Settings
from mizan_os.domain import ocr
from mizan_os.security.sovereign import uninstall_egress_guard
from tests.conftest import H, make_settings

TEXT = b"Piece synthetique A.\nLa requete synthetique doit etre deposee au greffe.\n"


def test_upload_ocr_search_and_idempotent_jobs(client: TestClient):
    upload = client.post(
        "/api/cases/SYN-CASE-001/documents", headers=H(),
        files={"file": ("synthetic-upload.txt", TEXT, "text/plain")}, data={"language": "fr"},
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["document"]["status"] == "quarantine"
    assert body["document"]["sha256"] == hashlib.sha256(TEXT).hexdigest()
    assert body["document"]["provenance"]["synthetic_dataset"] is True

    run = client.post("/api/jobs/run", headers=H()).json()
    assert run["processed"] >= 1
    assert run["results"][0]["status"] == "done"

    doc = client.get(f"/api/documents/{body['document']['id']}", headers=H()).json()
    assert doc["status"] == "approved"
    assert doc["page_count"] == 1
    spans = client.get(f"/api/documents/{body['document']['id']}/spans", headers=H()).json()
    assert len(spans) >= 2
    assert all(span["text_sha256"] == hashlib.sha256(span["text"].encode()).hexdigest() for span in spans)

    duplicate = client.post(
        "/api/cases/SYN-CASE-001/documents", headers=H(),
        files={"file": ("renamed.txt", TEXT, "text/plain")}, data={"language": "fr"},
    ).json()
    assert duplicate["duplicate"] is True
    assert duplicate["document"]["id"] == body["document"]["id"]
    after = client.post("/api/jobs/run", headers=H()).json()
    assert after["processed"] == 0


def test_upload_validation_rejects_bad_files(client: TestClient):
    bad_ext = client.post(
        "/api/cases/SYN-CASE-001/documents", headers=H(),
        files={"file": ("malware.exe", b"MZ\x90", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    bad_magic = client.post(
        "/api/cases/SYN-CASE-001/documents", headers=H(),
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
    )
    assert bad_magic.status_code == 400
    injection_name = client.post(
        "/api/cases/SYN-CASE-001/documents", headers=H(),
        files={"file": ("../../../etc/passwd.txt", TEXT, "text/plain")},
    )
    assert injection_name.status_code == 200
    assert "/" not in injection_name.json()["document"]["original_name"]


def test_missing_local_ocr_model_fails_visibly(tmp_path: Path):
    settings = make_settings(
        tmp_path, MIZAN_OCR_BACKEND="tesseract", MIZAN_OCR_COMMAND="/nonexistent/tesseract"
    )
    app = create_app(settings)
    try:
        with TestClient(app) as client:
            uploaded = client.post(
                "/api/cases/SYN-CASE-001/documents", headers=H(),
                files={"file": ("ocr-test.txt", TEXT, "text/plain")},
            ).json()
            client.post("/api/jobs/run", headers=H())
            job = client.get(f"/api/jobs/{uploaded['job']['id']}", headers=H()).json()
            assert job["status"] == "failed"
            assert "Local OCR binary" in job["error"]
            doc = client.get(f"/api/documents/{uploaded['document']['id']}", headers=H()).json()
            assert doc["status"] == "ocr_failed"
            assert "OCRUnavailableError" in doc["error"]
    finally:
        uninstall_egress_guard()


def test_low_confidence_is_flagged_not_inferred(client: TestClient, monkeypatch):
    low = ocr.OCRResult(
        backend="synthetic-labelled-fixture", model_versions={"fixture": "low-confidence"},
        pages=[ocr.OCRPage(1, 100, 100, TEXT.decode())],
        spans=[ocr.OCRSpan(1, 0, 0, 80, 20, "mot illisible", 0.12)],
    )
    monkeypatch.setattr(ocr, "extract", lambda *args, **kwargs: low)
    uploaded = client.post(
        "/api/cases/SYN-CASE-001/documents", headers=H(),
        files={"file": ("low-confidence.txt", TEXT, "text/plain")},
    ).json()
    client.post("/api/jobs/run", headers=H())
    doc = client.get(f"/api/documents/{uploaded['document']['id']}", headers=H()).json()
    assert doc["status"] == "ocr_low_conf"
    assert "OCR_LOW_CONF" in doc["error"]
