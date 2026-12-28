"""Offline JWKS/public-key loader tests (sovereign mode, no network)."""

from __future__ import annotations

import json
import socket
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from mizan_os.security.jwks import JWKSError, jwks_summary, load_verification_keys
from tests.conftest import make_settings


def _rsa_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _public_jwk(key: rsa.RSAPrivateKey, *, kid: str = "k1", alg: str = "RS256", use: str = "sig") -> dict:
    jwk_json = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())
    jwk = json.loads(jwk_json)
    jwk["kid"] = kid
    jwk["alg"] = alg
    jwk["use"] = use
    return jwk


def _write_jwks(path: Path, keys: list[dict]) -> Path:
    path.write_text(json.dumps({"keys": keys}), encoding="utf-8")
    return path


def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*args, **kwargs):
        raise AssertionError("network access is forbidden during JWKS loading")

    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def test_load_verification_keys_from_jwks_verifies_rs256_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    key = _rsa_key()
    jwks_path = _write_jwks(tmp_path / "jwks.json", [_public_jwk(key)])

    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH=str(jwks_path), MIZAN_OIDC_PUBLIC_KEY_PATH="")
    pems = load_verification_keys(settings)

    assert len(pems) == 1
    pem = pems[0]
    assert "BEGIN PUBLIC KEY" in pem
    assert "PRIVATE KEY" not in pem

    claims = {
        "sub": "sso-user",
        "iss": "https://sso.example.invalid/realms/justice",
        "aud": "mizan-os",
        "exp": int(time.time()) + 600,
    }
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})
    decoded = jwt.decode(
        token,
        pem,
        algorithms=["RS256"],
        audience="mizan-os",
        issuer="https://sso.example.invalid/realms/justice",
        options={"require": ["sub", "iss", "aud", "exp"]},
    )
    assert decoded["sub"] == "sso-user"

    summary = jwks_summary(settings)
    assert summary["jwks_configured"] is True
    assert summary["key_count"] == 1
    assert summary["errors"] == []
    assert len(summary["fingerprints"]) == 1
    assert len(summary["fingerprints"][0]) == 16
    # No secret material in diagnostics.
    summary_text = json.dumps(summary)
    assert "PRIVATE" not in summary_text
    assert pem not in summary_text
    # Fingerprint is derived but should not expose the PEM itself; also ensure no raw key parts.
    assert "BEGIN PUBLIC KEY" not in summary_text


def test_rejects_private_jwk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    key = _rsa_key()
    private_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key))  # includes private 'd'
    private_jwk.update({"kid": "bad", "alg": "RS256", "use": "sig"})
    jwks_path = _write_jwks(tmp_path / "jwks.json", [private_jwk])
    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH=str(jwks_path))

    with pytest.raises(JWKSError) as exc:
        load_verification_keys(settings)
    assert "private key material" in str(exc.value)


def test_rejects_ec_jwk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    ec_key = ec.generate_private_key(ec.SECP256R1())
    ec_public = ec_key.public_key()
    numbers = ec_public.public_numbers()
    # Build a minimal EC public JWK shape (not usable as RSA).
    import base64

    def b64u(n: int, length: int) -> str:
        return base64.urlsafe_b64encode(n.to_bytes(length, "big")).rstrip(b"=").decode("ascii")

    ec_jwk = {
        "kty": "EC",
        "crv": "P-256",
        "x": b64u(numbers.x, 32),
        "y": b64u(numbers.y, 32),
        "use": "sig",
        "alg": "ES256",
        "kid": "ec1",
    }
    jwks_path = _write_jwks(tmp_path / "jwks.json", [ec_jwk])
    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH=str(jwks_path))

    with pytest.raises(JWKSError) as exc:
        load_verification_keys(settings)
    assert "unsupported kty" in str(exc.value)
    assert "EC" in str(exc.value)


def test_rejects_missing_jwks_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH=str(tmp_path / "missing.json"))

    with pytest.raises(JWKSError) as exc:
        load_verification_keys(settings)
    assert "not found" in str(exc.value)


def test_rejects_malformed_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    bad = tmp_path / "bad.json"
    bad.write_text("{not-json", encoding="utf-8")
    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH=str(bad))

    with pytest.raises(JWKSError) as exc:
        load_verification_keys(settings)
    assert "not valid JSON" in str(exc.value)


def test_empty_config_returns_empty_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH="", MIZAN_OIDC_PUBLIC_KEY_PATH="")
    assert load_verification_keys(settings) == []
    summary = jwks_summary(settings)
    assert summary == {
        "jwks_configured": False,
        "key_count": 0,
        "fingerprints": [],
        "errors": [],
    }


def test_public_key_path_loaded_and_missing_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    key = _rsa_key()
    pub_path = tmp_path / "oidc-public.pem"
    pub_path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    settings = make_settings(tmp_path, MIZAN_OIDC_PUBLIC_KEY_PATH=str(pub_path), MIZAN_OIDC_JWKS_PATH="")
    pems = load_verification_keys(settings)
    assert len(pems) == 1
    # Verifies a token signed by the matching private key.
    token = jwt.encode({"sub": "u", "iss": "i", "aud": "a", "exp": int(time.time()) + 300}, key, algorithm="RS256")
    decoded = jwt.decode(token, pems[0], algorithms=["RS256"], audience="a", issuer="i")
    assert decoded["sub"] == "u"

    # Missing configured public key path fails closed.
    missing = make_settings(tmp_path, MIZAN_OIDC_PUBLIC_KEY_PATH=str(tmp_path / "nope.pem"))
    with pytest.raises(JWKSError) as exc:
        load_verification_keys(missing)
    assert "not found" in str(exc.value)


def test_deduplicates_identical_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    key = _rsa_key()
    jwk = _public_jwk(key, kid="k1")
    jwk2 = _public_jwk(key, kid="k2")  # same key material, different kid
    jwks_path = _write_jwks(tmp_path / "jwks.json", [jwk, jwk2])
    # Also configure same key as PEM path.
    pub_path = tmp_path / "oidc-public.pem"
    pub_path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    settings = make_settings(
        tmp_path,
        MIZAN_OIDC_JWKS_PATH=str(jwks_path),
        MIZAN_OIDC_PUBLIC_KEY_PATH=str(pub_path),
    )
    pems = load_verification_keys(settings)
    assert len(pems) == 1

    summary = jwks_summary(settings)
    assert summary["key_count"] == 1
    assert len(summary["fingerprints"]) == 1
    assert summary["errors"] == []


def test_jwks_summary_reports_errors_without_key_material(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _block_network(monkeypatch)
    settings = make_settings(tmp_path, MIZAN_OIDC_JWKS_PATH=str(tmp_path / "missing.json"))
    summary = jwks_summary(settings)
    assert summary["jwks_configured"] is True
    assert summary["key_count"] == 0
    assert len(summary["fingerprints"]) == 0
    assert len(summary["errors"]) == 1
    assert "not found" in summary["errors"][0]
    # No key material fields exist.
    assert "keys" not in summary
    assert "pem" not in json.dumps(summary).lower()
