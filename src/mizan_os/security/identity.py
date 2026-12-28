"""Identity adapters.

Institutional SSO is the only production identity source. Local identity is
explicitly development-only and is hard-refused unless MIZAN_AUTH_MODE=dev.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jwt
from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..db import users
from .jwks import JWKSError, load_verification_keys

DEV_HEADER = "x-mizan-dev-user"


class IdentityError(Exception):
    def __init__(self, detail: str, status: int = 401):
        super().__init__(detail)
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class Principal:
    id: str
    display_name: str
    roles: frozenset[str]
    jurisdictions: frozenset[str]
    chambers: frozenset[str]
    clearance: str
    sealed_grants: frozenset[str]
    issuer: str
    auth_mode: str
    active: bool = True

    def out(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "roles": sorted(self.roles),
            "jurisdictions": sorted(self.jurisdictions),
            "chambers": sorted(self.chambers),
            "clearance": self.clearance,
            "sealed_grants": sorted(self.sealed_grants),
            "issuer": self.issuer,
            "auth_mode": self.auth_mode,
        }


def _claims_list(value: Any) -> frozenset[str]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = [value]
    if isinstance(value, (list, tuple, set)):
        return frozenset(str(item) for item in value)
    return frozenset()


def principal_from_row(row: Any, auth_mode: str) -> Principal:
    return Principal(
        id=row.id,
        display_name=row.display_name,
        roles=_claims_list(row.roles_json),
        jurisdictions=_claims_list(row.jurisdictions_json),
        chambers=_claims_list(row.chambers_json),
        clearance=row.clearance,
        sealed_grants=_claims_list(row.sealed_grants_json),
        issuer=row.issuer,
        auth_mode=auth_mode,
        active=bool(row.active),
    )


def local_dev_principal(session: Session, settings: Settings, request: Request) -> Principal:
    """Development-only identity. Never reachable in oidc/saml mode."""
    if settings.auth_mode != "dev":
        raise IdentityError("Local identity is disabled; institutional SSO required", 403)
    user_id = request.headers.get(DEV_HEADER, "").strip()
    if not user_id:
        raise IdentityError(f"Missing {DEV_HEADER} header (development mode only)", 401)
    row = session.execute(select(users).where(users.c.id == user_id)).mappings().first()
    if not row or not row["active"]:
        raise IdentityError("Unknown or inactive development identity", 401)
    principal = principal_from_row(row, "dev")
    if principal.issuer != "local-dev":
        raise IdentityError("Development header cannot assume an institutional identity", 403)
    return principal


def oidc_principal(session: Session, settings: Settings, request: Request) -> Principal:
    """Offline OIDC adapter: verifies a locally provisioned public key; no network."""
    if settings.auth_mode != "oidc":
        raise IdentityError("OIDC adapter is not active", 403)
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise IdentityError("Missing institutional bearer token", 401)
    try:
        keys = load_verification_keys(settings)
    except JWKSError as exc:
        raise IdentityError(f"SSO verifier configuration rejected: {exc}", 503) from exc
    if not keys:
        raise IdentityError("SSO verifier keys not provisioned; adapter fails closed", 503)
    token = header.split(" ", 1)[1].strip()
    claims = None
    last_exc: Exception | None = None
    for key in keys:
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=settings.oidc_audience or None,
                issuer=settings.oidc_issuer or None,
                options={"require": ["sub", "iss", "aud", "exp"]},
            )
            break
        except Exception as exc:  # signature, expiry, issuer or audience failure
            last_exc = exc
    if claims is None:
        raise IdentityError(f"Institutional token rejected: {type(last_exc).__name__}", 401)

    row = session.execute(select(users).where(users.c.id == str(claims["sub"]))).mappings().first()
    if not row or not row["active"] or row["issuer"] == "local-dev":
        raise IdentityError("Token subject is not provisioned as an institutional user", 403)
    principal = principal_from_row(row, "oidc")
    if principal.jurisdictions != _claims_list(claims.get("jurisdictions", [])) or principal.roles != _claims_list(claims.get("roles", [])):
        raise IdentityError("Token attributes do not match the provisioned authorization record", 403)
    return principal


def saml_principal(session: Session, settings: Settings, request: Request) -> Principal:
    """SAML adapter contract. Deliberately fails closed until a signed assertion
    verifier and trusted metadata are provisioned by the institution."""
    if settings.auth_mode != "saml":
        raise IdentityError("SAML adapter is not active", 403)
    raise IdentityError(
        "SAML adapter requires provisioned trusted metadata and a signed-assertion verifier; "
        "not available in this package",
        503,
    )


def principal_from_request(session: Session, settings: Settings, request: Request) -> Principal:
    if settings.auth_mode == "dev":
        return local_dev_principal(session, settings, request)
    if settings.auth_mode == "oidc":
        return oidc_principal(session, settings, request)
    if settings.auth_mode == "saml":
        return saml_principal(session, settings, request)
    raise IdentityError("Unsupported identity mode", 403)
