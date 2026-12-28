"""Authorized exact-reference and bilingual full-text retrieval."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session

from ..db import legal_sources, legal_versions, search_entries
from ..security.authorization import AuthorizationError, visible_case_ids
from ..security.identity import Principal
from . import sources
from .normalization import detect_lang, fts_query, normalize, snippet

REFERENCE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{2,80}$")


def index_span(
    session: Session,
    span_id: str,
    document_id: str,
    case_id: str,
    title: str,
    text: str,
    page_no: int,
    lang: str,
    sha256: str,
    ref: str = "",
) -> int | None:
    """Index a private-case span after OCR. Caller must have access at query time."""
    existing = session.execute(
        select(search_entries.c.id).where(
            search_entries.c.kind == "private_case",
            search_entries.c.span_id == span_id,
            search_entries.c.sha256 == sha256,
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    norm = normalize(text)
    from ..db import utcnow
    result = session.execute(
        search_entries.insert().values(
            kind="private_case", case_id=case_id, span_id=span_id, lang=lang,
            title=f"{title} p.{page_no}", body=text, body_norm=norm,
            map_json="[]", ref=ref, sha256=sha256, created_at=utcnow(),
        )
    )
    entry_id = int(result.inserted_primary_key[0])
    if session.bind.dialect.name == "sqlite":
        session.execute(
            sql_text("INSERT INTO fts_entries(rowid, title, body, ref) VALUES (:id, :title, :body, :ref)"),
            {"id": entry_id, "title": title, "body": norm, "ref": ref},
        )
    return entry_id


def index_legal_version(session: Session, source: Any, version: Any) -> int | None:
    """Index a public-corpus version. Only already-approved rows may be indexed."""
    if source["status"] != "approved" or version["status"] != "approved":
        return None
    ref = f"{source['reference']}/{version['version_label']}"
    existing = session.execute(
        select(search_entries.c.id).where(
            search_entries.c.kind == "public_corpus",
            search_entries.c.source_id == source["id"],
            search_entries.c.version_id == version["id"],
            search_entries.c.sha256 == version["body_sha256"],
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    norm = normalize(version["body"])
    from ..db import utcnow
    result = session.execute(
        search_entries.insert().values(
            kind="public_corpus", case_id="", source_id=source["id"], version_id=version["id"],
            lang=version["lang"], title=source[f"title_{version['lang']}"], body=version["body"],
            body_norm=norm, map_json="[]", ref=ref, sha256=version["body_sha256"], created_at=utcnow(),
        )
    )
    entry_id = int(result.inserted_primary_key[0])
    if session.bind.dialect.name == "sqlite":
        session.execute(
            sql_text("INSERT INTO fts_entries(rowid, title, body, ref) VALUES (:id, :title, :body, :ref)"),
            {"id": entry_id, "title": source[f"title_{version['lang']}"], "body": norm, "ref": ref},
        )
    return entry_id


def _hit(row: Any, query: str, lang: str, score: float, match_type: str, session: Session | None = None) -> dict[str, Any]:
    descriptor = None
    if session is not None and row["kind"] == "public_corpus" and row["source_id"] and row["version_id"]:
        descriptor = sources.VerifiedOfficialProvider().descriptor(session, row["source_id"], row["version_id"])
    return {
        "id": str(row["id"]),
        "kind": row["kind"],
        "case_id": row["case_id"],
        "source_id": row["source_id"],
        "version_id": row["version_id"],
        "span_id": row["span_id"],
        "lang": row["lang"],
        "title": row["title"],
        "snippet": snippet(row["body"], query, lang or row["lang"]),
        "reference": row["ref"],
        "sha256": row["sha256"],
        "score": round(float(score), 4),
        "match_type": match_type,
        "source_system": descriptor.source_system if descriptor else (
            "PRIVATE_CASE_STORE" if row["kind"] == "private_case" else "UNVERIFIED_ORIENTATION_INDEX"
        ),
        "source_class": descriptor.source_class if descriptor else (
            "PRIVATE_CASE" if row["kind"] == "private_case" else sources.ORIENTATION
        ),
        "version_date": descriptor.version_date if descriptor else "",
        "retrieval_method": match_type,
        "verification_status": descriptor.verification_status if descriptor else (
            "CASE_DOCUMENT" if row["kind"] == "private_case" else "UNVERIFIED_ORIENTATION"
        ),
        "citation_eligible": bool(descriptor and descriptor.citation_eligible),
    }


def _exact_reference(session: Session, query: str, visible: set[str]) -> list[dict[str, Any]]:
    if not REFERENCE_RE.match(query):
        return []
    ref, _, label = query.partition("/")
    rows = session.execute(
        select(legal_sources, legal_versions).join(
            legal_versions, legal_sources.c.id == legal_versions.c.source_id
        ).where(
            func.lower(legal_sources.c.reference) == query.lower(),
            legal_sources.c.status == "approved",
            legal_versions.c.status == "approved",
        )
    ).mappings().all()
    if not rows:
        rows = session.execute(
            select(legal_sources, legal_versions).join(
                legal_versions, legal_sources.c.id == legal_versions.c.source_id
            ).where(
                func.lower(legal_sources.c.reference) == ref.lower(),
                legal_versions.c.version_label == label,
                legal_sources.c.status == "approved",
                legal_versions.c.status == "approved",
            )
        ).mappings().all()
    hits = []
    for row in rows:
        source = {key.name: row[key] for key in legal_sources.c}
        version = {key.name: row[key] for key in legal_versions.c}
        descriptor = sources.descriptor_from_row(source, version, "exact_reference")
        hits.append({
            "id": f"{source['id']}:{version['id']}",
            "kind": "public_corpus",
            "case_id": "",
            "source_id": source["id"],
            "version_id": version["id"],
            "span_id": "",
            "lang": version["lang"],
            "title": source[f"title_{version['lang']}"],
            "snippet": version["body"][:220],
            "reference": f"{source['reference']}/{version['version_label']}",
            "sha256": version["body_sha256"],
            "score": 100.0,
            "match_type": "exact_reference",
            "source_system": descriptor.source_system,
            "source_class": descriptor.source_class,
            "version_date": descriptor.version_date,
            "retrieval_method": descriptor.retrieval_method,
            "verification_status": descriptor.verification_status,
            "citation_eligible": descriptor.citation_eligible,
        })
    return hits


def search(
    session: Session,
    principal: Principal,
    query: str,
    lang: str = "auto",
    case_id: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    query = query.strip()
    if not query or case_id == "":
        raise AuthorizationError("Empty query or invalid case scope")
    visible = visible_case_ids(session, principal)
    if case_id and (case_id not in visible or not (principal.roles & {"greffier", "magistrat", "juriste", "daj_reviewer"})):
        raise AuthorizationError("Case scope is not accessible")
    lang = detect_lang(query) if lang == "auto" else lang
    hits = _exact_reference(session, query, visible)

    dialect = session.bind.dialect.name
    candidates: list[tuple[Any, float]] = []
    if dialect == "sqlite":
        match = fts_query(query, lang)
        if match:
            rows = session.execute(
                sql_text("SELECT rowid, bm25(fts_entries) AS score FROM fts_entries WHERE fts_entries MATCH :q LIMIT 200"),
                {"q": match},
            ).all()
            ids = [int(row[0]) for row in rows]
            scores = {int(row[0]): float(row[1]) for row in rows}
            if ids:
                entries = session.execute(select(search_entries).where(search_entries.c.id.in_(ids))).mappings().all()
                candidates = [(entry, -scores.get(entry["id"], 0.0)) for entry in entries]
    else:
        terms = normalize(query)
        rows = session.execute(
            sql_text("SELECT id, ts_rank(body_tsv, q) AS score FROM search_entries, plainto_tsquery('simple', :q) q "
                 "WHERE body_tsv @@ q ORDER BY score DESC LIMIT 200"),
            {"q": terms},
        ).all()
        ids = [int(row[0]) for row in rows]
        scores = {int(row[0]): float(row[1]) for row in rows}
        if ids:
            entries = session.execute(select(search_entries).where(search_entries.c.id.in_(ids))).mappings().all()
            candidates = [(entry, scores.get(entry["id"], 0.0)) for entry in entries]

    for entry, score in candidates:
        if entry["kind"] == "private_case":
            if entry["case_id"] not in visible:
                continue
            if case_id and entry["case_id"] != case_id:
                continue
        if case_id and entry["kind"] == "public_corpus":
            continue
        hits.append(_hit(entry, query, lang, score, "full_text", session))

    hits.sort(key=lambda hit: -hit["score"])
    return hits[:limit]
