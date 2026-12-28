"""Clearly labelled synthetic seed data. No real judicial data, law or credentials."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .db import (
    cases, documents, drafts, events, legal_sources, legal_versions, rules,
    spans, users, utcnow,
)
from .domain.retrieval import index_legal_version, index_span
from .security.audit import record as audit_record

SYNTHETIC_NOTICE = "SYNTHETIC / SYNTHÉTIQUE / تركيبية — not legal data"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


USERS = [
    ("dev-greffier", "Greffier synthétique", ["greffier"], ["Casablanca-Synthetic"], ["civil"], "standard", []),
    ("dev-magistrat", "Magistrat synthétique", ["magistrat"], ["Casablanca-Synthetic"], ["civil"], "elevated", []),
    ("dev-juriste", "Juriste synthétique", ["juriste"], ["Casablanca-Synthetic"], ["civil"], "standard", []),
    ("dev-juriste-sealed", "Juriste habilité (scellé)", ["juriste"], ["Casablanca-Synthetic"], ["civil"], "elevated", ["SYN-CASE-SEALED-003"]),
    ("dev-juriste-other", "Juriste autre juridiction", ["juriste"], ["Rabat-Synthetic"], ["civil"], "standard", []),
    ("dev-daj", "Relecteur DAJ synthétique", ["daj_reviewer"], ["*"], ["*"], "elevated", []),
    ("dev-auditor", "Auditeur synthétique", ["auditor"], [], [], "standard", []),
    ("dev-admin", "Administrateur technique", ["admin_tech"], ["*"], ["*"], "standard", []),
    ("dev-operator", "Opérateur jobs", ["operator"], [], [], "standard", []),
]

CASES = [
    # id, fr, ar, jurisdiction, chamber, year, sealed, external_system, external_case_id, case_type, priority
    ("SYN-CASE-001", "Dossier synthétique — requête civile", "ملف تركيبي — طلب مدني", "Casablanca-Synthetic", "civil", 2026, 0, "mahakim", "MAH-SYN-2026-0001", "civil", "high"),
    ("SYN-CASE-002", "Dossier synthétique — arbitrage", "ملف تركيبي — تحكيم", "Casablanca-Synthetic", "civil", 2026, 0, "mahakim", "MAH-SYN-2026-0002", "commercial", "normal"),
    ("SYN-CASE-SEALED-003", "Dossier synthétique scellé", "ملف تركيبي مختوم", "Casablanca-Synthetic", "civil", 2026, 1, "mahakim", "MAH-SYN-2026-0003", "civil", "urgent"),
    ("SYN-CASE-RABAT-004", "Dossier synthétique — autre juridiction", "ملف تركيبي — جهة أخرى", "Rabat-Synthetic", "civil", 2026, 0, "", "", "administrative", "normal"),
]

LEGAL_SOURCES = [
    {
        "id": "SYN-SRC-PROC-001", "kind": "synthetic_rule", "reference": "MIZAN-SYN-PROC-001",
        "domain": "procedure", "title_fr": "Règle synthétique de procédure — dépôt (FICTIF)",
        "title_ar": "قاعدة تركيبية للإجراءات — الإيداع (خيالي)",
    },
    {
        "id": "SYN-SRC-SUBST-002", "kind": "synthetic_rule", "reference": "MIZAN-SYN-SUBST-002",
        "domain": "substantive", "title_fr": "Règle synthétique de fond — délai (FICTIF)",
        "title_ar": "قاعدة تركيبية في الموضوع — أجل (خيالي)",
    },
    {
        "id": "SYN-SRC-AMB-003", "kind": "synthetic_rule", "reference": "MIZAN-SYN-AMBIG-003",
        "domain": "procedure", "title_fr": "Règle synthétique ambiguë — versions chevauchantes (FICTIF)",
        "title_ar": "قاعدة تركيبية غامضة — نسخ متداخلة (خيالي)",
    },
]

VERSIONS = [
    {
        "id": "SYN-VER-PROC-V1", "source_id": "SYN-SRC-PROC-001", "version_label": "v1", "lang": "fr",
        "body": "Dans ce scénario entièrement fictif, la requête synthétique doit être déposée au greffe. "
                "La présente phrase n'est pas une disposition de droit marocain.",
        "published_on": "2023-12-01", "effective_from": "2024-01-01", "effective_to": "2025-12-31", "repealed_on": "", "transitional": [],
    },
    {
        "id": "SYN-VER-PROC-V2", "source_id": "SYN-SRC-PROC-001", "version_label": "v2", "lang": "ar",
        "body": "في هذا السيناريو الخيالي تمامًا، يجب إيداع الطلب التركيبي لدى كتابة الضبط. هذا النص ليس حكمًا قانونيًا مغربيًا.",
        "published_on": "2025-12-01", "effective_from": "2026-01-01", "effective_to": "", "repealed_on": "", "transitional": ["Ancienne version à vérifier pour les faits antérieurs"],
    },
    {
        "id": "SYN-VER-SUBST-V1", "source_id": "SYN-SRC-SUBST-002", "version_label": "v1", "lang": "fr",
        "body": "Règle fictive v1: le délai synthétique est fixé à dix jours. Aucune valeur juridique.",
        "published_on": "2019-12-01", "effective_from": "2020-01-01", "effective_to": "2025-12-31", "repealed_on": "2026-01-01", "transitional": [],
    },
    {
        "id": "SYN-VER-SUBST-V2", "source_id": "SYN-SRC-SUBST-002", "version_label": "v2", "lang": "fr",
        "body": "Règle fictive v2: le délai synthétique est fixé à quinze jours. Aucune valeur juridique.",
        "published_on": "2025-12-01", "effective_from": "2026-01-01", "effective_to": "", "repealed_on": "", "transitional": [],
    },
    {
        "id": "SYN-VER-AMB-V1", "source_id": "SYN-SRC-AMB-003", "version_label": "v1", "lang": "fr",
        "body": "Règle fictive ambiguë v1: indication de procédure à vérifier. Version de démonstration.",
        "published_on": "2025-01-01", "effective_from": "2025-01-01", "effective_to": "", "repealed_on": "", "transitional": [],
    },
    {
        "id": "SYN-VER-AMB-V2", "source_id": "SYN-SRC-AMB-003", "version_label": "v2", "lang": "ar",
        "body": "قاعدة تركيبية غامضة نسخة ٢: نص تجريبي يجب التحقق منه. لا قيمة قانونية.",
        "published_on": "2026-01-01", "effective_from": "2026-01-01", "effective_to": "", "repealed_on": "", "transitional": [],
    },
]

DOC_TEXTS = {
    "SYN-DOC-001": (
        "Pièce synthétique A — requête fictive.\n"
        "La requête synthétique doit être déposée au greffe.\n"
        "Le demandeur fictif indique une date de dépôt au 10 mars 2026.\n"
        "Ce document est entièrement synthétique et n'est pas une pièce judiciaire."
    ),
    "SYN-DOC-002": (
        "Pièce synthétique B — réponse fictive.\n"
        "La réponse synthétique contestée mentionne une date du 12 mars 2026.\n"
        "Aucune donnée personnelle réelle n'est contenue dans ce fichier."
    ),
    "SYN-DOC-SEALED": (
        "Pièce synthétique scellée —.action fictive.\n"
        "Contenu réservé aux utilisateurs habilités."
    ),
}

EVENTS = [
    ("SYN-EVT-001", "SYN-CASE-001", "2026-03-10", "Dépôt synthétique de la requête", "SPAN-SYN-DOC-001-0002"),
    ("SYN-EVT-002", "SYN-CASE-001", "2026-03-12", "Réponse synthétique contestée", "SPAN-SYN-DOC-002-0002"),
    ("SYN-EVT-SEALED", "SYN-CASE-SEALED-003", "2026-02-01", "Événement scellé synthétique", "SPAN-SYN-DOC-SEALED-0002"),
]


def seed(session: Session, settings: Settings) -> dict[str, Any]:
    """Idempotent synthetic seed. Never touches real data or external systems."""
    if session.execute(select(cases).where(cases.c.id == "SYN-CASE-001")).scalar_one_or_none():
        return {"seeded": False, "reason": "already seeded", "notice": SYNTHETIC_NOTICE}
    now = utcnow()
    for user_id, name, roles, jurisdictions, chambers, clearance, grants in USERS:
        session.execute(users.insert().values(
            id=user_id, display_name=name, roles_json=json.dumps(roles),
            jurisdictions_json=json.dumps(jurisdictions), chambers_json=json.dumps(chambers),
            clearance=clearance, sealed_grants_json=json.dumps(grants), active=1, issuer="local-dev",
        ))
    for case_id, title_fr, title_ar, jurisdiction, chamber, year, sealed, ext_sys, ext_id, case_type, priority in CASES:
        session.execute(cases.insert().values(
            id=case_id, title_fr=title_fr, title_ar=title_ar, jurisdiction=jurisdiction,
            chamber=chamber, case_year=year, sealed=sealed, status="open",
            sensitivity="synthetic", description=SYNTHETIC_NOTICE,
            external_system=ext_sys, external_case_id=ext_id, case_type=case_type, priority=priority, assigned_to="",
            created_by="system-seed", created_at=now,
        ))

    upload_root = Path(settings.upload_dir) / "synthetic"
    upload_root.mkdir(parents=True, exist_ok=True)
    doc_case = {
        "SYN-DOC-001": "SYN-CASE-001", "SYN-DOC-002": "SYN-CASE-001", "SYN-DOC-SEALED": "SYN-CASE-SEALED-003",
    }
    for doc_id, text in DOC_TEXTS.items():
        case_id = doc_case[doc_id]
        path = upload_root / f"{doc_id}.txt"
        path.write_text(text + "\n", encoding="utf-8")
        digest = _hash(text)
        provenance = {
            "synthetic_dataset": True, "origin": "mizan-os-synthetic-seed",
            "original_filename": f"{doc_id}.txt", "sha256": digest,
            "uploaded_by": "system-seed", "uploaded_at": now, "case_id": case_id,
            "extraction": "synthetic-labelled-fixture", "note": SYNTHETIC_NOTICE,
        }
        session.execute(documents.insert().values(
            id=doc_id, case_id=case_id, original_name=f"{doc_id}.txt", mime_type="text/plain",
            size_bytes=len(text.encode("utf-8")), sha256=digest, storage_path=str(path),
            language="fr", source_type="private_case", provenance_json=json.dumps(provenance, sort_keys=True, ensure_ascii=False),
            status="approved", ocr_confidence=0.99, page_count=1, uploaded_by="system-seed", uploaded_at=now,
            job_id=None, error=None,
        ))
        session.execute(db_pages_insert(doc_id, text))
        for index, line in enumerate([part for part in text.splitlines() if part.strip()], start=1):
            span_id = f"SPAN-{doc_id}-{index:04d}"
            span_hash = _hash(line)
            session.execute(spans.insert().values(
                id=span_id, document_id=doc_id, page_no=1, x0=0, y0=index * 20,
                x1=max(40, len(line) * 6), y1=index * 20 + 18, text=line,
                text_sha256=span_hash, lang="fr", ocr_confidence=0.99,
            ))
            index_span(session, span_id, doc_id, case_id, f"{doc_id}.txt", line, 1, "fr", span_hash)

    for source in LEGAL_SOURCES:
        body_preview = next(v["body"] for v in VERSIONS if v["source_id"] == source["id"])
        session.execute(legal_sources.insert().values(
            id=source["id"], kind=source["kind"], title_fr=source["title_fr"], title_ar=source["title_ar"],
            reference=source["reference"], domain=source["domain"], jurisdiction="national-synthetic",
            provenance_json=json.dumps({"synthetic_dataset": True, "origin": "mizan-os-synthetic-seed", "reviewer": "synthetic-fixture", "note": SYNTHETIC_NOTICE}, sort_keys=True, ensure_ascii=False),
            sha256=_hash(body_preview), reviewer="synthetic-fixture", reviewed_at=now, status="approved", synthetic=1,
        ))
    for version in VERSIONS:
        session.execute(legal_versions.insert().values(
            id=version["id"], source_id=version["source_id"], version_label=version["version_label"],
            lang=version["lang"], body=version["body"], body_sha256=_hash(version["body"]),
            published_on=version["published_on"], effective_from=version["effective_from"],
            effective_to=version["effective_to"], repealed_on=version["repealed_on"],
            transitional_json=json.dumps(version["transitional"], ensure_ascii=False),
            status="approved", reviewer="synthetic-fixture", reviewed_at=now,
        ))
        source = session.execute(select(legal_sources).where(legal_sources.c.id == version["source_id"])).mappings().one()
        stored = session.execute(select(legal_versions).where(legal_versions.c.id == version["id"])).mappings().one()
        index_legal_version(session, source, stored)

    for event_id, case_id, event_date, title, span_id in EVENTS:
        session.execute(events.insert().values(
            id=event_id, case_id=case_id, event_date=event_date, precision="day", title=title,
            description="Synthetic event only.", certainty="candidate", source_span_id=span_id,
            created_by="system-seed", created_at=now, updated_at=now,
        ))
    for rule_id, check, explanation in [
        ("RULE-SYN-001", "has_source_span", "Chaque événement doit pointer vers une pièce indexée (règle synthétique)."),
        ("RULE-SYN-002", "has_draft_review", "Aucun projet ne peut être exporté sans validation humaine (règle synthétique)."),
    ]:
        session.execute(rules.insert().values(
            id=rule_id, version="v1", title_fr=f"Règle synthétique {rule_id}", title_ar=f"قاعدة تركيبية {rule_id}",
            description=SYNTHETIC_NOTICE,
            rule_json=json.dumps({"check": check, "explanation": explanation}, ensure_ascii=False),
            status="approved", reviewer="synthetic-fixture", reviewed_at=now,
        ))
    audit_record(session, "system-seed", "dataset.seed", "dataset", "synthetic-v1", {
        "cases": len(CASES), "documents": len(DOC_TEXTS), "sources": len(LEGAL_SOURCES), "notice": SYNTHETIC_NOTICE,
    })
    return {
        "seeded": True, "cases": len(CASES), "documents": len(DOC_TEXTS), "legal_sources": len(LEGAL_SOURCES),
        "legal_versions": len(VERSIONS), "notice": SYNTHETIC_NOTICE,
    }


def db_pages_insert(doc_id: str, text: str):
    from .db import doc_pages
    return doc_pages.insert().values(
        id=f"PAGE-{doc_id}-1", document_id=doc_id, page_no=1, width=800, height=1100,
        image_path="", text=text,
    )
