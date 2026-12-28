"""Offline JWKS / public-key loader for sovereign OIDC verification.

This module performs NO network access. Keys are loaded only from local files
configured by the operator. Misconfiguration fails closed with JWKSError.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization

from ..config import Settings


class JWKSError(Exception):
    """Raised when configured verification key material is missing or invalid."""


_RSA_PRIVATE_FIELDS = {"d", "p", "q", "dp", "dq", "qi", "oth"}


def _fingerprint(pem: str) -> str:
    return hashlib.sha256(pem.encode("utf-8")).hexdigest()[:16]


def _load_jwks_file(path_str: str) -> list[dict[str, Any]]:
    path = Path(path_str)
    if not path.is_file():
        raise JWKSError(f"JWKS file not found: {path_str}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise JWKSError(f"JWKS file could not be read: {type(exc).__name__}") from exc
    except json.JSONDecodeError as exc:
        raise JWKSError(f"JWKS file is not valid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise JWKSError("JWKS document must be a JSON object")
    keys = data.get("keys")
    if not isinstance(keys, list):
        raise JWKSError("JWKS document must contain a 'keys' list")
    out: list[dict[str, Any]] = []
    for index, item in enumerate(keys):
        if not isinstance(item, dict):
            raise JWKSError(f"JWKS entry {index} must be a JSON object")
        out.append(item)
    return out


def _jwk_to_pem(jwk: dict[str, Any], index: int) -> str:
    kty = jwk.get("kty")
    if kty != "RSA":
        raise JWKSError(f"JWKS entry {index}: unsupported kty {kty!r}; only RSA is allowed")

    use = jwk.get("use")
    if use not in (None, "sig"):
        raise JWKSError(f"JWKS entry {index}: unsupported use {use!r}; only 'sig' is allowed")

    alg = jwk.get("alg")
    if alg not in (None, "RS256"):
        raise JWKSError(f"JWKS entry {index}: unsupported alg {alg!r}; only RS256 is allowed")

    private_fields = sorted(field for field in _RSA_PRIVATE_FIELDS if field in jwk)
    if private_fields:
        raise JWKSError(
            f"JWKS entry {index}: private key material is not allowed ({', '.join(private_fields)})"
        )

    try:
        public_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk))
    except Exception as exc:
        raise JWKSError(f"JWKS entry {index}: invalid RSA JWK ({type(exc).__name__})") from exc

    try:
        pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")
    except Exception as exc:
        raise JWKSError(f"JWKS entry {index}: could not serialize public key ({type(exc).__name__})") from exc
    return pem


def _load_public_key_file(path_str: str) -> str:
    path = Path(path_str)
    if not path.is_file():
        raise JWKSError(f"OIDC public key file not found: {path_str}")
    try:
        pem = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise JWKSError(f"OIDC public key file could not be read: {type(exc).__name__}") from exc
    if not pem.strip():
        raise JWKSError("OIDC public key file is empty")
    # Validate it is a parseable public key; do not leak material in errors.
    try:
        jwt.algorithms.RSAAlgorithm.from_jwk  # noqa: B018 - ensure import surface exists
        serialization.load_pem_public_key(pem.encode("utf-8"))
    except Exception as exc:
        raise JWKSError(f"OIDC public key file is not a valid PEM public key ({type(exc).__name__})") from exc
    return pem


def load_verification_keys(settings: Settings) -> list[str]:
    """Return PEM-encoded RSA public keys for OIDC verification.

    Offline only: reads local files, never performs network access.
    Returns [] when no key source is configured (caller fails closed).
    Raises JWKSError on any misconfiguration or invalid key material.
    """
    keys: list[str] = []
    seen: set[str] = set()

    jwks_path = (settings.oidc_jwks_path or "").strip()
    public_key_path = (settings.oidc_public_key_path or "").strip()

    if jwks_path:
        for index, jwk in enumerate(_load_jwks_file(jwks_path)):
            pem = _jwk_to_pem(jwk, index)
            if pem not in seen:
                seen.add(pem)
                keys.append(pem)

    if public_key_path:
        pem = _load_public_key_file(public_key_path)
        if pem not in seen:
            seen.add(pem)
            keys.append(pem)

    return keys


def jwks_summary(settings: Settings) -> dict[str, Any]:
    """Diagnostic summary. Never includes key material."""
    jwks_path = (settings.oidc_jwks_path or "").strip()
    public_key_path = (settings.oidc_public_key_path or "").strip()
    configured = bool(jwks_path or public_key_path)
    errors: list[str] = []
    fingerprints: list[str] = []
    key_count = 0
    if configured:
        try:
            pems = load_verification_keys(settings)
            key_count = len(pems)
            fingerprints = [_fingerprint(pem) for pem in pems]
        except JWKSError as exc:
            errors.append(str(exc))
    return {
        "jwks_configured": configured,
        "key_count": key_count,
        "fingerprints": fingerprints,
        "errors": errors,
    }
