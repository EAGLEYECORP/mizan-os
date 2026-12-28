"""Deny-by-default RBAC + case/jurisdiction/chamber ABAC."""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import cases
from .identity import Principal

CONTENT_READ = frozenset({"greffier", "magistrat", "juriste", "daj_reviewer"})
CONTENT_WRITE = frozenset({"greffier", "magistrat", "juriste"})

ACTION_ROLES: dict[str, frozenset[str]] = {
    "case.create": CONTENT_WRITE,
    "case.read": CONTENT_READ,
    "case.write": CONTENT_WRITE,
    "document.upload": CONTENT_WRITE,
    "document.read": CONTENT_READ,
    "search": CONTENT_READ,
    "event.write": CONTENT_WRITE,
    "workflow.run": CONTENT_WRITE,
    "draft.write": CONTENT_WRITE,
    "review.request": CONTENT_WRITE,
    "review.decide": frozenset({"daj_reviewer", "magistrat"}),
    "export": CONTENT_WRITE,
    "corpus.write": frozenset({"daj_reviewer"}),
    "corpus.read": CONTENT_READ,
    "assistant.query": CONTENT_READ,
    "retention.status": frozenset({"admin_tech", "auditor", "daj_reviewer"}),
    "retention.purge": frozenset({"admin_tech"}),
    "jobs.run": CONTENT_WRITE | frozenset({"operator"}),
    "audit.read": frozenset({"auditor"}),
    "stats.read": frozenset({"greffier", "magistrat", "juriste", "daj_reviewer", "auditor", "operator", "admin_tech"}),
}


class AuthorizationError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def authorize(principal: Principal, action: str, resource: Mapping[str, Any] | None = None) -> None:
    """Raise unless the principal is explicitly allowed. Unknown actions are denied."""
    if not principal.active:
        raise AuthorizationError("Inactive identity")
    required = ACTION_ROLES.get(action)
    if not required:
        raise AuthorizationError(f"Unknown action {action!r} (deny by default)")
    if not (principal.roles & required):
        raise AuthorizationError(f"Role not permitted for {action}")
    if resource is None:
        return
    jurisdiction = str(resource.get("jurisdiction", ""))
    chamber = str(resource.get("chamber", ""))
    if jurisdiction not in principal.jurisdictions and "*" not in principal.jurisdictions:
        raise AuthorizationError("Jurisdiction attribute mismatch")
    if chamber not in principal.chambers and "*" not in principal.chambers:
        raise AuthorizationError("Chamber attribute mismatch")
    case_id = str(resource.get("id", resource.get("case_id", "")))
    if _sealed(resource) and case_id not in principal.sealed_grants:
        raise AuthorizationError("Sealed case requires an explicit grant")
    if action in {"export", "review.decide"} and principal.clearance not in {"elevated", "synthetic"}:
        raise AuthorizationError("Clearance insufficient for this action")


def _sealed(resource: Mapping[str, Any]) -> bool:
    value = resource.get("sealed", False)
    if isinstance(value, str):
        return value.lower() in {"1", "true", "yes"}
    return bool(value)


def visible_case_ids(session: Session, principal: Principal) -> set[str]:
    """Case ids the principal may read; sealed cases only with explicit grants."""
    if not (principal.roles & CONTENT_READ):
        return set()
    result: set[str] = set()
    for row in session.execute(select(cases.c.id, cases.c.jurisdiction, cases.c.chamber, cases.c.sealed)):
        case_id, jurisdiction, chamber, sealed = row
        if jurisdiction in principal.jurisdictions or "*" in principal.jurisdictions:
            if chamber in principal.chambers or "*" in principal.chambers:
                if not sealed or case_id in principal.sealed_grants:
                    result.add(case_id)
    return result


def filter_cases(principal: Principal, items: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items:
        try:
            authorize(principal, "case.read", item)
            out.append(dict(item))
        except AuthorizationError:
            continue
    return out
