"""Database engine, typed table definitions and idempotent SQL migrations."""

from __future__ import annotations

import hashlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from sqlalchemy import (
    BigInteger,
    Column,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    event,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import ROOT, Settings

MIGRATIONS_DIR = ROOT / "migrations"
metadata = MetaData()

users = Table(
    "users", metadata,
    Column("id", String, primary_key=True),
    Column("display_name", String, nullable=False),
    Column("roles_json", Text, nullable=False),
    Column("jurisdictions_json", Text, nullable=False, default="[]"),
    Column("chambers_json", Text, nullable=False, default="[]"),
    Column("clearance", String, nullable=False, default="standard"),
    Column("sealed_grants_json", Text, nullable=False, default="[]"),
    Column("active", Integer, nullable=False, default=1),
    Column("issuer", String, nullable=False, default="local-dev"),
)

cases = Table(
    "cases", metadata,
    Column("id", String, primary_key=True),
    Column("title_fr", String, nullable=False),
    Column("title_ar", String, nullable=False),
    Column("jurisdiction", String, nullable=False),
    Column("chamber", String, nullable=False),
    Column("case_year", Integer, nullable=False),
    Column("sealed", Integer, nullable=False, default=0),
    Column("status", String, nullable=False, default="open"),
    Column("sensitivity", String, nullable=False, default="synthetic"),
    Column("description", Text, nullable=False, default=""),
    Column("external_system", String, nullable=False, default=""),  # e.g. mahakim (link only)
    Column("external_case_id", String, nullable=False, default=""), # source-of-truth case id
    Column("case_type", String, nullable=False, default="general"),
    Column("priority", String, nullable=False, default="normal"),
    Column("assigned_to", String, nullable=False, default=""),
    Column("created_by", String, nullable=False),
    Column("created_at", String, nullable=False),
)

documents = Table(
    "documents", metadata,
    Column("id", String, primary_key=True),
    Column("case_id", String, ForeignKey("cases.id"), nullable=False),
    Column("original_name", String, nullable=False),
    Column("mime_type", String, nullable=False),
    Column("size_bytes", Integer, nullable=False),
    Column("sha256", String, nullable=False),
    Column("storage_path", String, nullable=False),
    Column("language", String, nullable=False),
    Column("source_type", String, nullable=False),
    Column("provenance_json", Text, nullable=False),
    Column("status", String, nullable=False),
    Column("ocr_confidence", Float),
    Column("page_count", Integer, nullable=False, default=0),
    Column("uploaded_by", String, nullable=False),
    Column("uploaded_at", String, nullable=False),
    Column("job_id", String),
    Column("error", Text),
)

doc_pages = Table(
    "doc_pages", metadata,
    Column("id", String, primary_key=True),
    Column("document_id", String, ForeignKey("documents.id"), nullable=False),
    Column("page_no", Integer, nullable=False),
    Column("width", Integer, nullable=False, default=0),
    Column("height", Integer, nullable=False, default=0),
    Column("image_path", String, nullable=False, default=""),
    Column("text", Text, nullable=False, default=""),
)

spans = Table(
    "spans", metadata,
    Column("id", String, primary_key=True),
    Column("document_id", String, ForeignKey("documents.id"), nullable=False),
    Column("page_no", Integer, nullable=False),
    Column("x0", Integer, nullable=False),
    Column("y0", Integer, nullable=False),
    Column("x1", Integer, nullable=False),
    Column("y1", Integer, nullable=False),
    Column("text", Text, nullable=False),
    Column("text_sha256", String, nullable=False),
    Column("lang", String, nullable=False),
    Column("ocr_confidence", Float, nullable=False),
)

legal_sources = Table(
    "legal_sources", metadata,
    Column("id", String, primary_key=True),
    Column("kind", String, nullable=False),
    Column("title_fr", String, nullable=False),
    Column("title_ar", String, nullable=False),
    Column("reference", String, nullable=False, unique=True),
    Column("domain", String, nullable=False),
    Column("jurisdiction", String, nullable=False, default="national-synthetic"),
    Column("provenance_json", Text, nullable=False),
    Column("sha256", String, nullable=False),
    Column("reviewer", String, nullable=False, default=""),
    Column("reviewed_at", String, nullable=False, default=""),
    Column("status", String, nullable=False, default="draft"),
    Column("synthetic", Integer, nullable=False, default=1),
)

legal_versions = Table(
    "legal_versions", metadata,
    Column("id", String, primary_key=True),
    Column("source_id", String, ForeignKey("legal_sources.id"), nullable=False),
    Column("version_label", String, nullable=False),
    Column("lang", String, nullable=False),
    Column("body", Text, nullable=False),
    Column("body_sha256", String, nullable=False),
    Column("published_on", String, nullable=False, default=""),
    Column("effective_from", String, nullable=False, default=""),
    Column("effective_to", String, nullable=False, default=""),
    Column("repealed_on", String, nullable=False, default=""),
    Column("transitional_json", Text, nullable=False, default="[]"),
    Column("status", String, nullable=False, default="draft"),
    Column("reviewer", String, nullable=False, default=""),
    Column("reviewed_at", String, nullable=False, default=""),
)

events = Table(
    "events", metadata,
    Column("id", String, primary_key=True),
    Column("case_id", String, ForeignKey("cases.id"), nullable=False),
    Column("event_date", String, nullable=False),
    Column("precision", String, nullable=False, default="day"),
    Column("title", String, nullable=False),
    Column("description", Text, nullable=False, default=""),
    Column("certainty", String, nullable=False, default="candidate"),
    Column("source_span_id", String),
    Column("created_by", String, nullable=False),
    Column("created_at", String, nullable=False),
    Column("updated_at", String, nullable=False),
)

rules = Table(
    "rules", metadata,
    Column("id", String, primary_key=True),
    Column("version", String, primary_key=True),
    Column("title_fr", String, nullable=False),
    Column("title_ar", String, nullable=False),
    Column("description", Text, nullable=False),
    Column("rule_json", Text, nullable=False),
    Column("status", String, nullable=False, default="draft"),
    Column("reviewer", String, nullable=False, default=""),
    Column("reviewed_at", String, nullable=False, default=""),
)

review_tickets = Table(
    "review_tickets", metadata,
    Column("id", String, primary_key=True),
    Column("case_id", String, ForeignKey("cases.id"), nullable=False),
    Column("kind", String, nullable=False),
    Column("status", String, nullable=False, default="open"),
    Column("reason", Text, nullable=False),
    Column("requested_by", String, nullable=False),
    Column("requested_at", String, nullable=False),
    Column("reviewer", String, nullable=False, default=""),
    Column("decision_note", Text, nullable=False, default=""),
    Column("decided_at", String, nullable=False, default=""),
    Column("payload_json", Text, nullable=False, default="{}"),
)

drafts = Table(
    "drafts", metadata,
    Column("id", String, primary_key=True),
    Column("case_id", String, ForeignKey("cases.id"), nullable=False),
    Column("lang", String, nullable=False),
    Column("title", String, nullable=False),
    Column("content", Text, nullable=False),
    Column("claims_json", Text, nullable=False, default="[]"),
    Column("status", String, nullable=False, default="draft"),
    Column("created_by", String, nullable=False),
    Column("created_at", String, nullable=False),
    Column("submitted_at", String, nullable=False, default=""),
    Column("approved_by", String, nullable=False, default=""),
    Column("approved_at", String, nullable=False, default=""),
    Column("exported_at", String, nullable=False, default=""),
    Column("export_sha256", String, nullable=False, default=""),
)

jobs = Table(
    "jobs", metadata,
    Column("id", String, primary_key=True),
    Column("idempotency_key", String, nullable=False, unique=True),
    Column("kind", String, nullable=False),
    Column("payload_json", Text, nullable=False),
    Column("status", String, nullable=False, default="pending"),
    Column("attempts", Integer, nullable=False, default=0),
    Column("max_attempts", Integer, nullable=False, default=2),
    Column("progress", Float, nullable=False, default=0),
    Column("error", Text, nullable=False, default=""),
    Column("result_json", Text, nullable=False, default="{}"),
    Column("created_at", String, nullable=False),
    Column("updated_at", String, nullable=False),
    Column("available_at", String, nullable=False),
    Column("worker_id", String, nullable=False, default=""),
)

audit_events = Table(
    "audit_events", metadata,
    Column("seq", BigInteger, primary_key=True, autoincrement=True),
    Column("ts_utc", String, nullable=False),
    Column("actor", String, nullable=False),
    Column("action", String, nullable=False),
    Column("resource_type", String, nullable=False),
    Column("resource_id", String, nullable=False),
    Column("details_json", Text, nullable=False),
    Column("details_sha256", String, nullable=False),
    Column("prev_hash", String, nullable=False),
    Column("event_hash", String, nullable=False, unique=True),
)

search_entries = Table(
    "search_entries", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kind", String, nullable=False),
    Column("case_id", String, nullable=False, default=""),
    Column("source_id", String, nullable=False, default=""),
    Column("version_id", String, nullable=False, default=""),
    Column("span_id", String, nullable=False, default=""),
    Column("lang", String, nullable=False),
    Column("title", String, nullable=False),
    Column("body", Text, nullable=False),
    Column("body_norm", Text, nullable=False),
    Column("map_json", Text, nullable=False, default="[]"),
    Column("ref", String, nullable=False, default=""),
    Column("sha256", String, nullable=False),
    Column("created_at", String, nullable=False),
)

schema_migrations = Table(
    "schema_migrations", metadata,
    Column("version", String, primary_key=True),
    Column("applied_at", String, nullable=False),
    Column("checksum", String, nullable=False),
)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def make_engine(settings: Settings) -> Engine:
    kwargs: dict = {"future": True}
    if settings.db_url.startswith("sqlite"):
        db_path = settings.db_url.split("///", 1)[-1]
        if db_path and not db_path.startswith(":memory:"):
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    engine = create_engine(settings.db_url, **kwargs)
    if settings.db_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


@contextmanager
def session_scope(engine: Engine) -> Iterator[Session]:
    factory = make_session_factory(engine)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _split_sql(sql: str) -> list[str]:
    """Split on top-level semicolons, preserving BEGIN ... END trigger bodies."""
    statements: list[str] = []
    buffer: list[str] = []
    in_line_comment = False
    in_dollar = False
    in_string = False
    block_depth = 0
    word = ""
    for line in sql.splitlines(keepends=True):
        for ch in line:
            if in_line_comment:
                if ch == "\n":
                    in_line_comment = False
                    buffer.append(ch)
                continue
            if in_dollar:
                buffer.append(ch)
                if ch == "$":
                    in_dollar = False
                continue
            if in_string:
                buffer.append(ch)
                if ch == "'":
                    in_string = False
                continue
            if ch == "-" and buffer and buffer[-1] == "-":
                buffer.pop()
                in_line_comment = True
                word = ""
                continue
            if ch == "'":
                word = ""
                in_string = True
                buffer.append(ch)
                continue
            if ch == "$":
                word = ""
                in_dollar = True
                buffer.append(ch)
                continue
            if ch.isalnum() or ch == "_":
                buffer.append(ch)
                word += ch
                continue
            upper = word.upper()
            if upper == "BEGIN":
                block_depth += 1
            elif upper == "END" and block_depth:
                block_depth -= 1
            word = ""
            if ch == ";" and block_depth == 0:
                statement = "".join(buffer).strip()
                if statement:
                    statements.append(statement)
                buffer = []
                continue
            buffer.append(ch)
    tail = "".join(buffer).strip()
    if tail:
        statements.append(tail)
    return statements


def run_migrations(settings: Settings, engine: Engine | None = None) -> list[str]:
    """Apply versioned migrations in order. Safe to call repeatedly."""
    engine = engine or make_engine(settings)
    label = settings.database_label()
    paths = sorted(MIGRATIONS_DIR.glob(f"*.{label}.sql"))
    if not paths:
        raise RuntimeError(f"No migrations found for {label}")
    applied: list[str] = []
    with engine.begin() as conn:
        try:
            rows = conn.execute(select(schema_migrations.c.version)).all()
            done = {row[0] for row in rows}
        except Exception:
            done = set()
        for path in paths:
            version = path.name.split(".")[0]
            if version in done:
                continue
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            for statement in _split_sql(path.read_text(encoding="utf-8")):
                conn.exec_driver_sql(statement)
            conn.execute(
                schema_migrations.insert().values(
                    version=version, applied_at=utcnow(), checksum=checksum
                )
            )
            applied.append(version)
    return applied


def database_size(engine: Engine) -> int:
    label = "postgresql" if engine.dialect.name == "postgresql" else "sqlite"
    with engine.connect() as conn:
        if label == "sqlite":
            return int(conn.exec_driver_sql("PRAGMA page_count").scalar_one() * conn.exec_driver_sql("PRAGMA page_size").scalar_one())
        return int(conn.exec_driver_sql("SELECT pg_database_size(current_database())").scalar_one())
