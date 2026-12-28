"""Environment-driven configuration. No secrets are stored in the repository."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


def _csv(name: str, default: str = "") -> tuple[str, ...]:
    raw = os.getenv(name, default)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    db_url: str
    auth_mode: str = "dev"
    sovereign: bool = True
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_public_key_path: str = ""
    oidc_jwks_path: str = ""
    saml_metadata_path: str = ""
    ocr_backend: str = "tesseract"
    ocr_command: str = "tesseract"
    ocr_langs: tuple[str, ...] = ("fra", "ara")
    allow_synthetic_ocr: bool = False
    upload_dir: str = ""
    audit_anchor_path: str = ""
    max_upload_bytes: int = 20_000_000
    allowed_upload_types: tuple[str, ...] = (".txt", ".md", ".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff")
    allowed_egress_hosts: tuple[str, ...] = field(default_factory=tuple)
    max_jobs_per_run: int = 20
    max_attempts: int = 2
    web_dist: str = ""
    retention_case_days: int = 0
    retention_audit_days: int = 1825
    retention_backup_days: int = 35
    backup_encryption: str = "optional"
    backup_key_file: str = ""
    assistant_provider: str = "synthetic-extractive"

    def database_label(self) -> str:
        return "postgresql" if self.db_url.startswith("postgresql") else "sqlite"

    def db_host(self) -> str:
        parsed = urlparse(self.db_url.replace("+psycopg", "+postgresql"))
        return parsed.hostname or ""


def load_settings(env: dict[str, str] | None = None) -> Settings:
    source = os.environ if env is None else env
    get = source.get

    def value(name: str, default: str = "") -> str:
        return (get(name) or default).strip()

    db_url = value("MIZAN_DB_URL", f"sqlite+pysqlite:///{ROOT / 'var' / 'mizan.db'}")
    upload_dir = value("MIZAN_UPLOAD_DIR", str(ROOT / "var" / "uploads"))
    anchor = value("MIZAN_AUDIT_ANCHOR", str(ROOT / "var" / "audit-anchor.json"))
    web_dist = value("MIZAN_WEB_DIST", str(ROOT / "web" / "dist"))

    hosts = {"127.0.0.1", "localhost", "::1", "::ffff:127.0.0.1"}
    hosts.update(_csv("MIZAN_ALLOWED_EGRESS_HOSTS") if env is None else tuple(
        item.strip() for item in (get("MIZAN_ALLOWED_EGRESS_HOSTS") or "").split(",") if item.strip()
    ))
    parsed = urlparse(db_url.replace("+psycopg", "+postgresql"))
    if parsed.hostname and parsed.hostname not in {"localhost"}:
        hosts.add(parsed.hostname)

    mode = value("MIZAN_AUTH_MODE", "dev")
    if mode not in {"dev", "oidc", "saml"}:
        raise ValueError(f"MIZAN_AUTH_MODE must be dev, oidc or saml; got {mode!r}")
    backend = value("MIZAN_OCR_BACKEND", "tesseract")
    if backend not in {"tesseract", "none", "synthetic"}:
        raise ValueError(f"MIZAN_OCR_BACKEND must be tesseract, none or synthetic; got {backend!r}")
    synthetic_allowed = _bool("MIZAN_ALLOW_SYNTHETIC_OCR", False) if env is None else (
        (get("MIZAN_ALLOW_SYNTHETIC_OCR") or "").lower() in {"1", "true", "yes", "on"}
    )
    if backend == "synthetic" and not synthetic_allowed:
        raise ValueError("Synthetic OCR requires MIZAN_ALLOW_SYNTHETIC_OCR=1 (synthetic fixtures only)")

    backup_encryption = value("MIZAN_BACKUP_ENCRYPTION", "optional")
    if backup_encryption not in {"off", "optional", "required"}:
        raise ValueError("MIZAN_BACKUP_ENCRYPTION must be off, optional or required")
    assistant_provider = value("MIZAN_ASSISTANT_PROVIDER", "synthetic-extractive")
    if assistant_provider != "synthetic-extractive":
        raise ValueError("Only the offline synthetic-extractive assistant is available in this package")

    return Settings(
        db_url=db_url,
        auth_mode=mode,
        sovereign=_bool("MIZAN_SOVEREIGN", True) if env is None else (
            (get("MIZAN_SOVEREIGN") or "1").lower() not in {"0", "false", "no", "off"}
        ),
        oidc_issuer=value("MIZAN_OIDC_ISSUER"),
        oidc_audience=value("MIZAN_OIDC_AUDIENCE"),
        oidc_public_key_path=value("MIZAN_OIDC_PUBLIC_KEY_PATH"),
        saml_metadata_path=value("MIZAN_SAML_METADATA_PATH"),
        ocr_backend=backend,
        ocr_command=value("MIZAN_OCR_COMMAND", "tesseract"),
        ocr_langs=tuple(item.strip() for item in value("MIZAN_OCR_LANGS", "fra,ara").split(",") if item.strip()),
        allow_synthetic_ocr=synthetic_allowed,
        upload_dir=upload_dir,
        audit_anchor_path=anchor,
        max_upload_bytes=_int("MIZAN_MAX_UPLOAD_BYTES", 20_000_000) if env is None else int(get("MIZAN_MAX_UPLOAD_BYTES") or 20_000_000),
        allowed_upload_types=_csv("MIZAN_ALLOWED_UPLOAD_TYPES", ".txt,.md,.pdf,.png,.jpg,.jpeg,.tif,.tiff") if env is None else tuple(
            item.strip() for item in (get("MIZAN_ALLOWED_UPLOAD_TYPES") or ".txt,.md,.pdf,.png,.jpg,.jpeg,.tif,.tiff").split(",") if item.strip()
        ),
        allowed_egress_hosts=tuple(sorted(hosts)),
        max_jobs_per_run=_int("MIZAN_MAX_JOBS_PER_RUN", 20) if env is None else int(get("MIZAN_MAX_JOBS_PER_RUN") or 20),
        max_attempts=_int("MIZAN_MAX_JOB_ATTEMPTS", 2) if env is None else int(get("MIZAN_MAX_JOB_ATTEMPTS") or 2),
        web_dist=web_dist,
        oidc_jwks_path=value("MIZAN_OIDC_JWKS_PATH"),
        retention_case_days=_int("MIZAN_RETENTION_CASE_DAYS", 0) if env is None else int(get("MIZAN_RETENTION_CASE_DAYS") or 0),
        retention_audit_days=_int("MIZAN_RETENTION_AUDIT_DAYS", 1825) if env is None else int(get("MIZAN_RETENTION_AUDIT_DAYS") or 1825),
        retention_backup_days=_int("MIZAN_RETENTION_BACKUP_DAYS", 35) if env is None else int(get("MIZAN_RETENTION_BACKUP_DAYS") or 35),
        backup_encryption=backup_encryption,
        backup_key_file=value("MIZAN_BACKUP_KEY_FILE"),
        assistant_provider=assistant_provider,
    )
