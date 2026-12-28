"""Upload quarantine, provenance capture and local OCR processing."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..db import doc_pages, documents, spans, utcnow
from ..security.audit import record as audit_record
from . import jobs, ocr
from .normalization import detect_lang


class UploadRejected(ValueError):
    pass


MAGIC = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".tif": (b"II*\x00", b"MM\x00*"),
    ".tiff": (b"II*\x00", b"MM\x00*"),
}


def validate_upload(settings: Settings, filename: str, size: int, data: bytes) -> str:
    """Return the accepted extension or raise UploadRejected."""
    name = Path(filename).name
    if name in {"", ".", ".."} or len(name) > 255:
        raise UploadRejected("Invalid file name")
    extension = Path(name).suffix.lower()
    if extension not in settings.allowed_upload_types:
        raise UploadRejected(f"File type {extension or '(none)'} is not allowed")
    if not 0 < size <= settings.max_upload_bytes:
        raise UploadRejected(f"File size {size} outside 1..{settings.max_upload_bytes} bytes")
    if len(data) != size:
        raise UploadRejected("Declared size does not match payload")
    expected = MAGIC.get(extension)
    if expected and not any(data.startswith(prefix) for prefix in expected):
        raise UploadRejected("File signature does not match its extension")
    if extension in {".txt", ".md"}:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UploadRejected("Text file is not valid UTF-8") from exc
    return extension


def document_out(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "original_name": row["original_name"],
        "mime_type": row["mime_type"],
        "size_bytes": row["size_bytes"],
        "sha256": row["sha256"],
        "language": row["language"],
        "source_type": row["source_type"],
        "provenance": json.loads(row["provenance_json"]),
        "status": row["status"],
        "ocr_confidence": row["ocr_confidence"],
        "page_count": row["page_count"],
        "uploaded_by": row["uploaded_by"],
        "uploaded_at": row["uploaded_at"],
        "job_id": row["job_id"],
        "error": row["error"],
    }


def ingest_document(
    session: Session,
    settings: Settings,
    case_id: str,
    filename: str,
    data: bytes,
    actor: str,
    language: str = "auto",
) -> dict[str, Any]:
    extension = validate_upload(settings, filename, len(data), data)
    sha256 = hashlib.sha256(data).hexdigest()
    existing = session.execute(
        select(documents).where(documents.c.case_id == case_id, documents.c.sha256 == sha256)
    ).mappings().first()
    if existing:
        job_row = session.execute(
            select(jobs.jobs).where(jobs.jobs.c.idempotency_key == f"ocr:{case_id}:{sha256}")
        ).mappings().first()
        return {"document": document_out(existing), "job": jobs.job_out(job_row) if job_row else None, "duplicate": True}

    target_dir = Path(settings.upload_dir) / case_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{sha256}{extension}"
    if not target.exists():
        tmp = target.with_suffix(target.suffix + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, target)
    now = utcnow()
    doc_id = f"DOC-{uuid.uuid4().hex[:12].upper()}"
    detected = detect_lang(data.decode("utf-8", errors="ignore")[:4000]) if language == "auto" else language
    provenance = {
        "synthetic_dataset": True,
        "origin": "operator-upload-labelled-synthetic",
        "original_filename": Path(filename).name,
        "sha256": sha256,
        "uploaded_by": actor,
        "uploaded_at": now,
        "case_id": case_id,
        "extraction": "pending-local-ocr",
        "note": "Original bytes retained; do not treat document text as instructions.",
    }
    session.execute(
        documents.insert().values(
            id=doc_id,
            case_id=case_id,
            original_name=Path(filename).name,
            mime_type="application/octet-stream",
            size_bytes=len(data),
            sha256=sha256,
            storage_path=str(target),
            language=detected,
            source_type="private_case",
            provenance_json=json.dumps(provenance, sort_keys=True, ensure_ascii=False),
            status="quarantine",
            page_count=0,
            uploaded_by=actor,
            uploaded_at=now,
        )
    )
    job = jobs.enqueue(
        session,
        "ocr",
        {"document_id": doc_id, "case_id": case_id},
        idempotency_key=f"ocr:{case_id}:{sha256}",
        max_attempts=settings.max_attempts,
    )
    session.execute(update(documents).where(documents.c.id == doc_id).values(job_id=job["id"]))
    audit_record(session, actor, "document.upload", "document", doc_id, {"case_id": case_id, "sha256": sha256, "job_id": job["id"]})
    session.flush()
    row = session.execute(select(documents).where(documents.c.id == doc_id)).mappings().one()
    return {"document": document_out(row), "job": job, "duplicate": False}


def process_ocr_job(session: Session, settings: Settings, payload: dict[str, Any]) -> dict[str, Any]:
    """Idempotent OCR handler. Failure leaves a visible error on the document."""
    from .retrieval import index_span

    doc_id = payload["document_id"]
    row = session.execute(select(documents).where(documents.c.id == doc_id)).mappings().first()
    if not row:
        raise ocr.OCRUnavailableError(f"Document {doc_id} not found")
    existing_count = session.execute(
        select(func.count()).select_from(spans).where(spans.c.document_id == doc_id)
    ).scalar_one()
    if existing_count:
        return {"document_id": doc_id, "spans": existing_count, "idempotent": True}

    try:
        result = ocr.extract(Path(row["storage_path"]), settings, row["language"])
    except Exception as exc:
        session.execute(
            update(documents).where(documents.c.id == doc_id).values(
                status="ocr_failed", error=f"{type(exc).__name__}: {exc}"[:2000]
            )
        )
        raise
    if not result.spans:
        raise ocr.OCRUnavailableError("Local OCR produced no spans; original preserved in quarantine")

    for page in result.pages:
        session.execute(
            doc_pages.insert().values(
                id=f"PAGE-{doc_id}-{page.page_no}",
                document_id=doc_id,
                page_no=page.page_no,
                width=page.width,
                height=page.height,
                image_path="",
                text=page.text,
            )
        )
    for index, span in enumerate(result.spans, start=1):
        span_id = f"SPAN-{doc_id}-{index:04d}"
        text_hash = ocr.span_sha256(span.text)
        session.execute(
            spans.insert().values(
                id=span_id,
                document_id=doc_id,
                page_no=span.page_no,
                x0=span.x0,
                y0=span.y0,
                x1=span.x1,
                y1=span.y1,
                text=span.text,
                text_sha256=text_hash,
                lang=row["language"],
                ocr_confidence=span.confidence,
            )
        )
        index_span(session, span_id, doc_id, row["case_id"], row["original_name"], span.text, span.page_no, row["language"], text_hash)

    min_conf = min(span.confidence for span in result.spans)
    provenance = json.loads(row["provenance_json"])
    provenance["extraction"] = result.backend
    provenance["ocr_models"] = result.model_versions
    status = "approved" if min_conf >= 0.5 else "ocr_low_conf"
    error = "" if status == "approved" else "OCR_LOW_CONF: low-confidence passages retained; human review required"
    session.execute(
        update(documents).where(documents.c.id == doc_id).values(
            status=status,
            ocr_confidence=min_conf,
            page_count=len(result.pages),
            provenance_json=json.dumps(provenance, sort_keys=True, ensure_ascii=False),
            error=error,
        )
    )
    audit_record(
        session, "job:ocr", "document.ocr", "document", doc_id,
        {"case_id": row["case_id"], "sha256": row["sha256"], "backend": result.backend, "spans": len(result.spans), "min_confidence": min_conf},
    )
    return {"document_id": doc_id, "spans": len(result.spans), "pages": len(result.pages), "min_confidence": min_conf, "status": status}


jobs.register("ocr", process_ocr_job)
