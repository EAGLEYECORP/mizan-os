"""Independent citation verifier.

This module has no dependency on workflow orchestration or draft approval. It
takes a claim and returns a structured citation verdict by checking, in order:
  1. source existence, approval and provider class (ORIENTATION never eligible);
  2. version existence, approval and membership in the source;
  3. span membership in the case, SHA-256 hash and normalized quote support;
  4. temporal candidate applicability for the fact date and explicit uncertainty.

A VERIFIED verdict means *structural support only* — never legal correctness,
never a legal ruling, and never authority to export without human approval.
"""

from __future__ import annotations

from typing import Any, Mapping

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import documents, legal_sources, legal_versions, spans
from . import sources, temporal
from .normalization import normalize

ABSTAIN_MISSING_SOURCE = "ABSTAIN_MISSING_SOURCE"
ABSTAIN_ORIENTATION = sources.ABSTAIN_ORIENTATION
REVIEW_REQUIRED = "REVIEW_REQUIRED"
VERIFIED = "VERIFIED"


def _get(item: Mapping[str, Any] | Any, key: str, default: Any = "") -> Any:
    if isinstance(item, Mapping):
        return item.get(key, default)
    return getattr(item, key, default)


def _citation(
    claim_id: str,
    status: str,
    reasons: list[str],
    source_id: str,
    version_id: str,
    span_id: str = "",
    reference: str = "",
    page_no: int | None = None,
    sha256: str = "",
    quote_in_span: bool = False,
    temporal_status: str = "",
    descriptor: sources.SourceDescriptor | None = None,
) -> dict[str, Any]:
    desc = descriptor or sources.SourceDescriptor(
        source_system="", source_class=sources.VERIFIED_OFFICIAL,
        source_id=source_id, version_id=version_id, version_label="",
        reference=reference, version_date="", retrieval_method="",
        verification_status="", citation_eligible=False,
    )
    return {
        "claim_id": claim_id,
        "status": status,
        "reasons": reasons,
        "source_id": source_id,
        "version_id": version_id,
        "span_id": span_id,
        "reference": reference,
        "page_no": page_no,
        "sha256_prefix": sha256[:16],
        "quote_in_span": quote_in_span,
        "temporal_status": temporal_status,
        "source_system": desc.source_system,
        "source_class": desc.source_class,
        "version_date": desc.version_date,
        "retrieval_method": desc.retrieval_method,
        "verification_status": desc.verification_status,
        "citation_eligible": desc.citation_eligible and status == VERIFIED,
    }


class CitationVerifier:
    """Stateless independent verifier; safe to call from any workflow or test."""

    def verify(self, session: Session, case_id: str, claim: Mapping[str, Any] | Any) -> dict[str, Any]:
        claim_id = str(_get(claim, "id", "claim"))
        source_id = str(_get(claim, "source_id", ""))
        version_id = str(_get(claim, "version_id", ""))
        span_id = str(_get(claim, "span_id", "") or "")
        quote = str(_get(claim, "quote", "") or "")
        supplied_hash = str(_get(claim, "sha256", "") or "")
        fact_date = str(_get(claim, "fact_date", "") or "")
        domain = str(_get(claim, "domain", "procedure") or "procedure")

        source = session.execute(
            select(legal_sources).where(legal_sources.c.id == source_id)
        ).mappings().first()
        if not source or source["status"] != "approved":
            return _citation(claim_id, ABSTAIN_MISSING_SOURCE, ["SOURCE_NOT_APPROVED_OR_MISSING"], source_id, version_id)
        version = session.execute(
            select(legal_versions).where(
                legal_versions.c.id == version_id, legal_versions.c.source_id == source_id
            )
        ).mappings().first()
        if not version or version["status"] != "approved":
            return _citation(claim_id, ABSTAIN_MISSING_SOURCE, ["VERSION_NOT_APPROVED_OR_MISSING"], source_id, version_id)

        descriptor = sources.descriptor_from_row(source, version)
        if descriptor.source_class == sources.ORIENTATION:
            return _citation(
                claim_id, ABSTAIN_ORIENTATION, [sources.REASON_ORIENTATION],
                source_id, version_id, descriptor=descriptor,
            )

        reference = f"{source['reference']}/{version['version_label']}"
        quote_ok = False
        page_no: int | None = None
        reasons: list[str] = []

        if span_id:
            span = session.execute(select(spans).where(spans.c.id == span_id)).mappings().first()
            document = None
            if span:
                document = session.execute(
                    select(documents).where(documents.c.id == span["document_id"])
                ).mappings().first()
            if not span or not document or document["case_id"] != case_id:
                return _citation(claim_id, ABSTAIN_MISSING_SOURCE, ["SPAN_NOT_FOUND_IN_CASE"], source_id, version_id, span_id, reference, descriptor=descriptor)
            if supplied_hash and supplied_hash != span["text_sha256"]:
                return _citation(claim_id, ABSTAIN_MISSING_SOURCE, ["SPAN_HASH_MISMATCH"], source_id, version_id, span_id, reference, descriptor=descriptor)
            quote_ok = bool(quote) and normalize(quote) in normalize(span["text"])
            if not quote_ok:
                reasons.append("QUOTE_NOT_SUPPORTED_BY_SPAN")
            if document["status"] == "ocr_low_conf":
                reasons.append("OCR_LOW_CONF_HUMAN_REVIEW")
            page_no = span["page_no"]
            expected_hash = span["text_sha256"]
        else:
            if supplied_hash and supplied_hash != version["body_sha256"]:
                return _citation(claim_id, ABSTAIN_MISSING_SOURCE, ["VERSION_HASH_MISMATCH"], source_id, version_id, "", reference, descriptor=descriptor)
            quote_ok = bool(quote) and normalize(quote) in normalize(version["body"])
            if not quote_ok:
                reasons.append("QUOTE_NOT_SUPPORTED_BY_VERSION")
            expected_hash = version["body_sha256"]

        temporal_status = "NOT_CHECKED"
        if not fact_date:
            reasons.append("FACT_DATE_REQUIRED")
        else:
            candidates = temporal.candidate_versions(
                session, fact_date, source_id=source_id, domain=domain
            )
            match = next((item for item in candidates if item["version_id"] == version_id), None)
            if not match or match["status"] == "excluded":
                return _citation(claim_id, ABSTAIN_MISSING_SOURCE, ["NO_CANDIDATE_FOR_FACT_DATE"], source_id, version_id, span_id, reference, page_no, expected_hash, quote_ok, "NO_CANDIDATE", descriptor)
            temporal_status = match["status"]
            if match["uncertainty"]:
                reasons.extend(f"TEMPORAL_{code}" for code in match["uncertainty"])

        if reasons:
            return _citation(claim_id, REVIEW_REQUIRED, sorted(set(reasons)), source_id, version_id, span_id, reference, page_no, expected_hash, quote_ok, temporal_status, descriptor)
        return _citation(claim_id, VERIFIED, ["STRUCTURAL_SUPPORT_ONLY"], source_id, version_id, span_id, reference, page_no, expected_hash, quote_ok, temporal_status, descriptor)


verifier = CitationVerifier()


def verify_claim(session: Session, case_id: str, claim: Mapping[str, Any] | Any) -> dict[str, Any]:
    """Convenience wrapper used by controlled workflows."""
    return verifier.verify(session, case_id, claim)
