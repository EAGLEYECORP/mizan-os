"""Offline, extractive, citation-grounded local assistant.

This is NOT a generative or autonomous legal agent. It never composes legal
conclusions, never predicts a ruling, never invents a reference and never makes
a runtime network call. It selects verbatim excerpts from already-approved
VERIFIED_OFFICIAL corpus versions, sends each candidate through the independent
citation verifier, and abstains whenever support or temporal applicability is
absent. Every answer requires human review before any operational use.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import legal_versions
from ..security.audit import record as audit_record
from ..security.authorization import AuthorizationError, authorize
from ..security.identity import Principal
from . import citation_verifier, retrieval, sources
from .normalization import detect_lang, normalize_with_map, tokenize

PROVIDER = "synthetic-extractive"
DISCLAIMER_FR = (
    "Assistant local hors ligne sur données synthétiques : extraits vérifiés uniquement, "
    "sans génération ni analyse juridique. Ne constitue ni un avis ni une décision ; "
    "toute utilisation opérationnelle exige une validation humaine."
)
DISCLAIMER_AR = (
    "مساعد محلي دون اتصال على بيانات تركيبية: مقاطع حرفية موثّقة فقط، دون توليد أو تحليل قانوني. "
    "لا يُعدّ رأياً ولا قراراً؛ وأي استخدام عملي يتطلب مراجعة بشرية."
)

STATUS_ANSWERED = "ANSWERED"
STATUS_ABSTAIN_MISSING_SOURCE = "ABSTAIN_MISSING_SOURCE"
STATUS_ABSTAIN_ORIENTATION = "ABSTAIN_ORIENTATION_NOT_AUTHORITY"
STATUS_ABSTAIN_FACT_DATE = "ABSTAIN_FACT_DATE_REQUIRED"
STATUS_REVIEW_REQUIRED = "REVIEW_REQUIRED"


class AssistantError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def capabilities() -> dict[str, Any]:
    return {
        "provider": PROVIDER,
        "offline": True,
        "generative": False,
        "external_calls": False,
        "autonomous": False,
        "allowed_source_class": sources.VERIFIED_OFFICIAL,
        "verifier": "domain/citation_verifier.py",
        "citation_policy": "Every excerpt must pass independent verification (VERIFIED); otherwise abstain or require review.",
        "data_label": "SYNTHETIC / SYNTHÉTIQUE / تركيبية",
        "disclaimer_fr": DISCLAIMER_FR,
        "disclaimer_ar": DISCLAIMER_AR,
        "limits": [
            "No real Moroccan law or case data in this package (B-01).",
            "No licensed local language model is bundled; output is deterministic and extractive.",
            "No legal conclusion, no version selection without a fact date, no export authority.",
        ],
    }


def _verbatim_excerpt(body: str, query: str, lang: str, width: int = 240) -> str:
    """Return an exact substring of `body` around the first query term (FR/AR aware)."""
    terms = tokenize(query, lang)
    lowered = body.lower()
    found = -1
    for term in terms:
        candidate = lowered.find(term)
        if candidate >= 0:
            found = candidate
            break
        norm, mapping = normalize_with_map(body)
        found_norm = norm.find(term)
        if 0 <= found_norm < len(mapping):
            found = mapping[found_norm]
            break
    if found < 0:
        return body[: min(width, len(body))]
    start = max(0, found - width // 4)
    end = min(len(body), start + width)
    return body[start:end].strip()


def answer(
    session: Session,
    principal: Principal,
    question: str,
    lang: str = "auto",
    fact_date: str = "",
    limit: int = 3,
) -> dict[str, Any]:
    """Grounded extractive answer. Unknown actions and unverifiable claims abstain."""
    authorize(principal, "assistant.query")
    question = question.strip()
    if not question:
        raise AssistantError("Empty question")
    lang = detect_lang(question) if lang == "auto" else lang
    disclaimer = DISCLAIMER_AR if lang == "ar" else DISCLAIMER_FR

    if not fact_date:
        result = {
            "status": STATUS_ABSTAIN_FACT_DATE,
            "answer": "",
            "lang": lang,
            "provider": PROVIDER,
            "generated": False,
            "offline": True,
            "citations": [],
            "reasons": ["FACT_DATE_REQUIRED_FOR_TEMPORAL_VALIDITY"],
            "disclaimer": disclaimer,
        }
        audit_record(session, principal.id, "assistant.query", "assistant", PROVIDER, {
            "status": result["status"], "citation_count": 0,
        })
        return result

    hits = retrieval.search(session, principal, question, lang, None, 30)
    verified_hits = [
        hit for hit in hits
        if hit["kind"] == "public_corpus"
        and hit["source_class"] == sources.VERIFIED_OFFICIAL
        and hit["citation_eligible"]
    ]
    # Source identity is already pinned on each hit; let the verifier apply the
    # temporal engine to that exact source without guessing a legal domain.
    domain = "any"
    candidates: list[dict[str, Any]] = []
    for hit in verified_hits[: max(limit * 3, 6)]:
        version = session.execute(
            select(legal_versions).where(
                legal_versions.c.id == hit["version_id"],
                legal_versions.c.source_id == hit["source_id"],
            )
        ).mappings().first()
        if not version or version["body_sha256"] != hit["sha256"]:
            continue
        quote = _verbatim_excerpt(version["body"], question, lang)
        if len(quote) < 12:
            continue
        claim = {
            "id": f"assistant-{hit['source_id']}-{hit['version_id']}",
            "source_id": hit["source_id"],
            "version_id": hit["version_id"],
            "span_id": "",
            "quote": quote,
            "sha256": hit["sha256"],
            "fact_date": fact_date,
            "domain": domain,
        }
        verdict = citation_verifier.verify_claim(session, "", claim)
        candidates.append({"quote": quote, "hit": hit, "citation": verdict})

    ok = [item for item in candidates if item["citation"]["status"] == citation_verifier.VERIFIED][:limit]
    if ok:
        lines = []
        citations = []
        for index, item in enumerate(ok, 1):
            ref = item["citation"]["reference"] or item["hit"]["reference"]
            lines.append(f"[{index}] {ref} — « {item['quote']} »")
            citations.append({**item["citation"], "quote": item["quote"]})
        status = STATUS_ANSWERED
        answer_text = "\n".join(lines)
        reasons = ["STRUCTURAL_SUPPORT_ONLY", "HUMAN_REVIEW_REQUIRED"]
    else:
        citations = [item["citation"] for item in candidates[:limit]]
        reasons = sorted({reason for item in candidates for reason in item["citation"]["reasons"]})
        orientation = [d.to_dict() for d in sources.OrientationProvider().search(session, question, lang, 3)]
        if orientation and not verified_hits:
            status = STATUS_ABSTAIN_ORIENTATION
            reasons.append(sources.REASON_ORIENTATION)
        elif any(item["citation"]["status"] == citation_verifier.REVIEW_REQUIRED for item in candidates):
            status = STATUS_REVIEW_REQUIRED
            if not reasons:
                reasons.append("REVIEW_REQUIRED")
        else:
            status = STATUS_ABSTAIN_MISSING_SOURCE
            if not reasons:
                reasons.append("SOURCE_NOT_APPROVED_OR_MISSING")
        answer_text = ""

    result = {
        "status": status,
        "answer": answer_text,
        "lang": lang,
        "provider": PROVIDER,
        "generated": False,
        "offline": True,
        "citations": citations,
        "reasons": reasons,
        "disclaimer": disclaimer,
    }
    audit_record(session, principal.id, "assistant.query", "assistant", PROVIDER, {
        "status": status, "citation_count": len(citations),
    })
    return result
