"""Official source integration model: orientation vs verified authority.

Orientation results (LegiMaroc-style search hits) are discovery aids only: they may
have OCR errors, no in-force status and no bulk licence. They are NEVER citable as
legal authority. Only curated, versioned, hash-verified and human-reviewed
``VERIFIED_OFFICIAL`` sources can support a citation.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import ROOT
from ..db import legal_sources, legal_versions, utcnow
from ..security.audit import record as audit_record
from ..security.authorization import AuthorizationError, authorize
from ..security.identity import Principal

ORIENTATION = "ORIENTATION"
VERIFIED_OFFICIAL = "VERIFIED_OFFICIAL"
SOURCE_CLASSES = (ORIENTATION, VERIFIED_OFFICIAL)

ABSTAIN_ORIENTATION = "ABSTAIN_ORIENTATION_NOT_AUTHORITY"
REASON_ORIENTATION = "ORIENTATION_RESULT_NOT_LEGAL_AUTHORITY"

PACKS_DIR = ROOT / "data" / "packs"
ORIENTATION_PACK = PACKS_DIR / "orientation_synthetic"
CURATED_PACK = PACKS_DIR / "curated_synthetic"


class PackVerificationError(ValueError):
    """Raised when a pack manifest or any packed file fails verification."""


@dataclass(frozen=True)
class SourceDescriptor:
    """Metadata carried by every search hit and citation object."""

    source_system: str
    source_class: str
    source_id: str
    version_id: str
    version_label: str
    reference: str
    version_date: str
    retrieval_method: str
    verification_status: str
    citation_eligible: bool
    sha256: str = ""
    title: str = ""
    snippet: str = ""
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_system": self.source_system,
            "source_class": self.source_class,
            "source_id": self.source_id,
            "version_id": self.version_id,
            "version_label": self.version_label,
            "reference": self.reference,
            "version_date": self.version_date,
            "retrieval_method": self.retrieval_method,
            "verification_status": self.verification_status,
            "citation_eligible": self.citation_eligible,
            "sha256": self.sha256,
            "title": self.title,
            "snippet": self.snippet,
        }


class SourceProvider(Protocol):
    """Uniform provider contract; ``authoritative`` decides citation eligibility."""

    source_system: str
    source_class: str

    @property
    def authoritative(self) -> bool:
        ...

    def search(self, session: Session, query: str, lang: str = "auto", limit: int = 20) -> list[SourceDescriptor]:
        ...

    def descriptor(self, session: Session, source_id: str, version_id: str) -> SourceDescriptor | None:
        ...


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_file(pack_dir: Path, relative: str) -> Path:
    if not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise PackVerificationError(f"Unsafe pack path: {relative!r}")
    target = (pack_dir / relative).resolve()
    if pack_dir.resolve() not in target.parents:
        raise PackVerificationError(f"Pack file escapes directory: {relative!r}")
    return target


def verify_pack(pack_dir: Path) -> dict[str, Any]:
    """Verify a self-contained offline pack: manifest hash, file hashes, provenance."""
    pack_dir = Path(pack_dir).resolve()
    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.is_file():
        raise PackVerificationError(f"Missing manifest.json in {pack_dir}")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    manifest_sha256 = sha256_bytes(raw)

    if manifest.get("synthetic") is not True:
        raise PackVerificationError("Only labelled synthetic packs are accepted in this scaffold")
    source_class = manifest.get("source_class")
    if source_class not in SOURCE_CLASSES:
        raise PackVerificationError(f"Invalid source_class: {source_class!r}")
    if not manifest.get("source_system") or not manifest.get("pack_id"):
        raise PackVerificationError("Pack requires source_system and pack_id")
    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        raise PackVerificationError("Pack requires a non-empty entries list")
    if source_class == VERIFIED_OFFICIAL and (not manifest.get("reviewer") or not manifest.get("reviewed_at")):
        raise PackVerificationError("VERIFIED_OFFICIAL pack requires reviewer and reviewed_at")

    verified = []
    for entry in entries:
        for key in ("source_id", "version_id", "reference", "version_label", "file", "sha256", "provenance"):
            if not entry.get(key):
                raise PackVerificationError(f"Entry missing {key}")
        provenance = entry["provenance"]
        if not provenance.get("origin"):
            raise PackVerificationError(f"Entry {entry['source_id']} missing provenance.origin")
        if source_class == VERIFIED_OFFICIAL and not provenance.get("licence"):
            raise PackVerificationError(f"Entry {entry['source_id']} missing provenance.licence")
        path = _safe_file(pack_dir, entry["file"])
        if not path.is_file():
            raise PackVerificationError(f"Missing packed file: {entry['file']}")
        actual = sha256_bytes(path.read_bytes())
        if actual != entry["sha256"]:
            raise PackVerificationError(f"Hash mismatch for {entry['file']}")
        verified.append({**entry, "body": path.read_text(encoding="utf-8"), "verified_sha256": actual})
    return {
        "pack_id": manifest["pack_id"],
        "source_system": manifest["source_system"],
        "source_class": source_class,
        "synthetic": True,
        "label_fr": manifest.get("label_fr", ""),
        "label_ar": manifest.get("label_ar", ""),
        "reviewer": manifest.get("reviewer", ""),
        "reviewed_at": manifest.get("reviewed_at", ""),
        "manifest_sha256": manifest_sha256,
        "entries": verified,
    }


def pack_in_dir(pack_name: Path | str) -> Path:
    """Accept only a pack name that resolves to a direct child of data/packs/."""
    raw = str(pack_name)
    name = Path(raw).name
    if not name or name in {".", ".."} or "/" in raw or "\\" in raw:
        raise PackVerificationError("Pack must be a direct child of data/packs/")
    target = (PACKS_DIR / name).resolve()
    if PACKS_DIR.resolve() not in target.parents or not target.is_dir():
        raise PackVerificationError(f"Pack not found: {name}")
    return target


def source_class_of(source: Any) -> str:
    try:
        provenance = json.loads(source["provenance_json"])
    except (TypeError, ValueError):
        provenance = {}
    return str(provenance.get("source_class") or VERIFIED_OFFICIAL)


_source_class = source_class_of


def descriptor_from_row(source: Any, version: Any, retrieval_method: str = "exact_reference") -> SourceDescriptor:
    try:
        provenance = json.loads(source["provenance_json"])
    except (TypeError, ValueError):
        provenance = {}
    source_class = _source_class(source)
    lang = version["lang"] if version["lang"] in {"fr", "ar"} else "fr"
    return SourceDescriptor(
        source_system=str(provenance.get("source_system") or "SYNTHETIC_CURATED_CORPUS"),
        source_class=source_class,
        source_id=source["id"],
        version_id=version["id"],
        version_label=version["version_label"],
        reference=f"{source['reference']}/{version['version_label']}",
        version_date=str(version["effective_from"] or version["published_on"] or ""),
        retrieval_method=retrieval_method,
        verification_status="REVIEWED_APPROVED" if source_class == VERIFIED_OFFICIAL else "UNVERIFIED_ORIENTATION",
        citation_eligible=source_class == VERIFIED_OFFICIAL and source["status"] == "approved" and version["status"] == "approved",
        sha256=version["body_sha256"],
        title=source[f"title_{lang}"],
        snippet=version["body"][:220],
        provenance=provenance,
    )


class OrientationProvider:
    """LegiMaroc-style discovery index. Explicitly non-authoritative."""

    source_class = ORIENTATION

    def __init__(self, pack_dir: Path = ORIENTATION_PACK) -> None:
        self.pack = verify_pack(pack_dir)
        self.source_system = self.pack["source_system"]

    @property
    def authoritative(self) -> bool:
        return False

    def descriptors(self) -> list[SourceDescriptor]:
        return [SourceDescriptor(
            source_system=self.source_system,
            source_class=ORIENTATION,
            source_id=entry["source_id"],
            version_id=entry["version_id"],
            version_label=entry["version_label"],
            reference=f"{entry['reference']}/{entry['version_label']}",
            version_date=str(entry.get("version_date") or ""),
            retrieval_method="orientation_search",
            verification_status="UNVERIFIED_ORIENTATION",
            citation_eligible=False,
            sha256=entry["sha256"],
            title=entry.get("title_fr", ""),
            snippet=entry["body"][:220],
            provenance=entry["provenance"],
        ) for entry in self.pack["entries"]]

    def search(self, session: Session, query: str, lang: str = "auto", limit: int = 20) -> list[SourceDescriptor]:
        needle = query.strip().lower()
        if not needle:
            return []
        hits = []
        for item in self.descriptors():
            haystack = " ".join([
                item.title, item.reference, item.snippet,
                str(item.provenance.get("title_ar", "")),
            ]).lower()
            if needle in haystack:
                hits.append(item)
        return hits[:limit]

    def descriptor(self, session: Session, source_id: str, version_id: str) -> SourceDescriptor | None:
        return next((item for item in self.descriptors()
                     if item.source_id == source_id and item.version_id == version_id), None)


class VerifiedOfficialProvider:
    """Curated, approved, versioned corpus. The only citation-eligible provider."""

    source_class = VERIFIED_OFFICIAL
    source_system = "SYNTHETIC_CURATED_CORPUS"

    @property
    def authoritative(self) -> bool:
        return True

    def _rows(self, session: Session) -> list[dict[str, Any]]:
        rows = session.execute(
            select(legal_sources, legal_versions).join(
                legal_versions, legal_sources.c.id == legal_versions.c.source_id
            ).where(
                legal_sources.c.status == "approved",
                legal_versions.c.status == "approved",
            )
        ).mappings().all()
        return [
            {"source": {c.name: row[c] for c in legal_sources.c},
             "version": {c.name: row[c] for c in legal_versions.c}}
            for row in rows if _source_class({c.name: row[c] for c in legal_sources.c}) == VERIFIED_OFFICIAL
        ]

    def descriptors(self, session: Session) -> list[SourceDescriptor]:
        return [descriptor_from_row(row["source"], row["version"]) for row in self._rows(session)]

    def search(self, session: Session, query: str, lang: str = "auto", limit: int = 20) -> list[SourceDescriptor]:
        needle = query.strip().lower()
        if not needle:
            return []
        hits = []
        for item in self.descriptors(session):
            if needle in f"{item.reference} {item.title} {item.snippet}".lower():
                hits.append(item)
        return hits[:limit]

    def descriptor(self, session: Session, source_id: str, version_id: str) -> SourceDescriptor | None:
        row = session.execute(
            select(legal_sources, legal_versions).join(
                legal_versions, legal_sources.c.id == legal_versions.c.source_id
            ).where(
                legal_sources.c.id == source_id,
                legal_versions.c.id == version_id,
                legal_sources.c.status == "approved",
                legal_versions.c.status == "approved",
            )
        ).mappings().first()
        if not row:
            return None
        source = {c.name: row[c] for c in legal_sources.c}
        version = {c.name: row[c] for c in legal_versions.c}
        if _source_class(source) != VERIFIED_OFFICIAL:
            return None
        return descriptor_from_row(source, version)


def providers() -> list[Any]:
    """Ordered provider chain: verified authority first, orientation strictly last."""
    return [VerifiedOfficialProvider(), OrientationProvider()]


def provider_summary() -> list[dict[str, Any]]:
    return [{
        "source_system": provider.source_system,
        "source_class": provider.source_class,
        "authoritative": provider.authoritative,
        "citation_eligible": provider.authoritative,
        "note": ("Human-reviewed, versioned, hash-verified authority"
                 if provider.authoritative else
                 "Discovery only — never final legal authority; citation always abstains"),
    } for provider in providers()]


def import_verified_pack(session: Session, principal: Principal, pack_path: Path) -> dict[str, Any]:
    """Import a hash-verified VERIFIED_OFFICIAL synthetic pack into the approved corpus."""
    authorize(principal, "corpus.write")
    pack = verify_pack(pack_path)
    if pack["source_class"] != VERIFIED_OFFICIAL:
        raise AuthorizationError(REASON_ORIENTATION)

    imported = {"sources": 0, "versions": 0, "pack_id": pack["pack_id"], "manifest_sha256": pack["manifest_sha256"]}
    from . import retrieval

    for entry in pack["entries"]:
        provenance = {
            **entry["provenance"],
            "source_class": VERIFIED_OFFICIAL,
            "source_system": pack["source_system"],
            "pack_id": pack["pack_id"],
            "pack_manifest_sha256": pack["manifest_sha256"],
            "retrieval_method": "curated_pack",
            "synthetic": True,
        }
        source_id, version_id = entry["source_id"], entry["version_id"]
        existing = session.execute(
            select(legal_sources.c.id).where(legal_sources.c.id == source_id)
        ).scalar_one_or_none()
        if not existing:
            session.execute(legal_sources.insert().values(
                id=source_id, kind="text",
                title_fr=entry.get("title_fr", entry["reference"]),
                title_ar=entry.get("title_ar", entry.get("title_fr", entry["reference"])),
                reference=entry["reference"], domain=entry.get("domain", "procedure"),
                jurisdiction="national-synthetic",
                provenance_json=json.dumps(provenance, sort_keys=True, ensure_ascii=False),
                sha256=entry["sha256"], status="approved", synthetic=1,
                reviewer=pack["reviewer"], reviewed_at=pack["reviewed_at"],
            ))
            imported["sources"] += 1
        version = session.execute(
            select(legal_versions).where(legal_versions.c.id == version_id)
        ).mappings().first()
        if not version:
            session.execute(legal_versions.insert().values(
                id=version_id, source_id=source_id, version_label=entry["version_label"],
                lang=entry.get("lang", "fr"), body=entry["body"],
                body_sha256=entry["sha256"], published_on=entry.get("version_date", ""),
                effective_from=entry.get("effective_from", ""), effective_to=entry.get("effective_to", ""),
                repealed_on=entry.get("repealed_on", ""),
                transitional_json=json.dumps(entry.get("transitional", []), ensure_ascii=False),
                status="approved", reviewer=pack["reviewer"], reviewed_at=pack["reviewed_at"],
            ))
            imported["versions"] += 1
        session.flush()
        stored_source = session.execute(select(legal_sources).where(legal_sources.c.id == source_id)).mappings().one()
        stored_version = session.execute(select(legal_versions).where(legal_versions.c.id == version_id)).mappings().one()
        retrieval.index_legal_version(session, stored_source, stored_version)
    audit_record(session, principal.id, "corpus.pack.import", "legal_source", pack["pack_id"], imported)
    session.commit()
    return imported
