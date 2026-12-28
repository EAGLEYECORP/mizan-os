"""Temporal law engine: candidate applicable versions, never a legal ruling."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import legal_sources, legal_versions
from .sources import source_class_of, VERIFIED_OFFICIAL


def _date(value: str | None) -> str:
    return (value or "").strip()


def candidate_versions(
    session: Session,
    on_date: str,
    source_id: str = "",
    reference: str = "",
    domain: str = "any",
) -> list[dict[str, Any]]:
    """Return candidate versions effective on on_date with explicit uncertainty."""
    query = select(legal_sources, legal_versions).join(
        legal_versions, legal_sources.c.id == legal_versions.c.source_id
    ).where(legal_sources.c.status == "approved", legal_versions.c.status == "approved")
    if source_id:
        query = query.where(legal_sources.c.id == source_id)
    if reference:
        query = query.where(func.lower(legal_sources.c.reference) == reference.lower())
    if domain != "any":
        query = query.where(legal_sources.c.domain == domain)
    rows = session.execute(query).mappings().all()

    evaluated: list[dict[str, Any]] = []
    for row in rows:
        source = {key.name: row[key] for key in legal_sources.c}
        if source_class_of(source) != VERIFIED_OFFICIAL:
            continue
        version = {key.name: row[key] for key in legal_versions.c}
        uncertainty: list[str] = []
        published = _date(version["published_on"])
        effective_from = _date(version["effective_from"])
        effective_to = _date(version["effective_to"])
        repealed = _date(version["repealed_on"])
        transitional = json.loads(version["transitional_json"] or "[]")

        excluded = False
        if published and published > on_date:
            uncertainty.append("PUBLISHED_AFTER_FACT_DATE")
            excluded = True
        if effective_from and effective_from > on_date:
            uncertainty.append("NOT_YET_IN_FORCE")
            excluded = True
        if effective_to and effective_to < on_date:
            uncertainty.append("EFFECTIVE_INTERVAL_ENDED")
            excluded = True
        if repealed and repealed <= on_date:
            uncertainty.append("REPEALED_BEFORE_FACT_DATE")
            excluded = True

        if not excluded:
            if not effective_from:
                uncertainty.append("EFFECTIVE_DATE_UNSPECIFIED")
            if not effective_to:
                uncertainty.append("OPEN_ENDED_INTERVAL")
            if transitional:
                uncertainty.append("TRANSITIONAL_PROVISION_REVIEW")
        status = "excluded" if excluded else ("possible_candidate" if uncertainty else "applicable_candidate")
        evaluated.append({
            "version_id": version["id"],
            "version_label": version["version_label"],
            "source_id": source["id"],
            "reference": source["reference"],
            "lang": version["lang"],
            "status": status,
            "uncertainty": uncertainty,
            "effective_from": effective_from,
            "effective_to": effective_to,
            "body_preview": version["body"][:200],
            "_effective_from": effective_from,
            "_excluded": excluded,
        })

    active = [item for item in evaluated if not item["_excluded"]]
    if len(active) > 1:
        for item in active:
            item["uncertainty"].append("OVERLAPPING_CANDIDATE_VERSIONS")
            item["status"] = "possible_candidate"
    for item in evaluated:
        item.pop("_effective_from", None)
        item.pop("_excluded", None)
        item["uncertainty"] = sorted(set(item["uncertainty"]))
    evaluated.sort(key=lambda item: (item["status"] != "applicable_candidate", item["effective_from"], item["version_id"]))
    return evaluated


def version_by_id(session: Session, version_id: str) -> dict[str, Any] | None:
    row = session.execute(
        select(legal_sources, legal_versions).join(
            legal_versions, legal_sources.c.id == legal_versions.c.source_id
        ).where(legal_versions.c.id == version_id)
    ).mappings().first()
    if not row:
        return None
    return {
        "source": {key.name: row[key] for key in legal_sources.c},
        "version": {key.name: row[key] for key in legal_versions.c},
    }
