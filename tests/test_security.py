"""RBAC/ABAC, institutional SSO adapter, sealed isolation, audit and egress."""

from __future__ import annotations

import json
import socket
import time
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import text

from mizan_os.api import create_app
from mizan_os.db import users
from mizan_os.security.sovereign import SovereignNetworkError, uninstall_egress_guard
from tests.conftest import H, make_settings


def test_deny_by_default_for_technical_admin_and_cross_jurisdiction(client: TestClient):
    assert client.get("/api/cases", headers=H("dev-admin")).status_code == 403
    assert client.post("/api/search", headers=H("dev-admin"), json={"query": "requête"}).status_code == 403
    assert client.get("/api/cases/SYN-CASE-001", headers=H("dev-juriste-other")).status_code == 403
    assert client.get("/api/cases/SYN-CASE-SEALED-003", headers=H("dev-magistrat")).status_code == 403
    assert client.get("/api/cases/SYN-CASE-SEALED-003", headers=H("dev-juriste-sealed")).status_code == 200
    assert client.get("/api/audit/verify", headers=H("dev-auditor")).status_code == 200
    assert client.get("/api/cases", headers=H("dev-auditor")).status_code == 403


def test_dev_identity_missing_unknown_and_roles(client: TestClient):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=H("does-not-exist")).status_code == 401
    me = client.get("/api/me", headers=H("dev-daj")).json()
    assert "daj_reviewer" in me["roles"]
    assert me["auth_mode"] == "dev"


def test_oidc_adapter_verifies_local_signed_token_and_refuses_dev_header(tmp_path: Path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    public_path = tmp_path / "oidc-public.pem"
    public_path.write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ))
    settings = make_settings(
        tmp_path, MIZAN_AUTH_MODE="oidc", MIZAN_OIDC_PUBLIC_KEY_PATH=str(public_path),
        MIZAN_OIDC_ISSUER="https://sso.example.invalid/realms/justice", MIZAN_OIDC_AUDIENCE="mizan-os",
    )
    app = create_app(settings)
    try:
        with app.state.session_factory() as session:
            session.execute(users.insert().values(
                id="sso-user", display_name="Institutional user",
                roles_json=json.dumps(["greffier"]),
                jurisdictions_json=json.dumps(["Casablanca-Synthetic"]),
                chambers_json=json.dumps(["civil"]), clearance="standard",
                sealed_grants_json="[]", active=1, issuer="sso-test",
            ))
            session.commit()
        claims = {
            "sub": "sso-user", "iss": "https://sso.example.invalid/realms/justice",
            "aud": "mizan-os", "exp": int(time.time()) + 600,
            "roles": ["greffier"], "jurisdictions": ["Casablanca-Synthetic"],
        }
        token = jwt.encode(claims, private, algorithm="RS256")
        with TestClient(app) as client:
            assert client.get("/api/me", headers=H()).status_code == 401  # no production bypass
            ok = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
            assert ok.status_code == 200, ok.text
            assert ok.json()["auth_mode"] == "oidc"
            bad = jwt.encode({**claims, "aud": "other-app"}, private, algorithm="RS256")
            assert client.get("/api/me", headers={"Authorization": f"Bearer {bad}"}).status_code == 401
    finally:
        uninstall_egress_guard()


def test_saml_adapter_fails_closed(tmp_path: Path):
    app = create_app(make_settings(tmp_path, MIZAN_AUTH_MODE="saml"))
    try:
        with TestClient(app) as client:
            response = client.get("/api/me", headers=H())
            assert response.status_code == 503
            assert "SAML adapter" in response.json()["detail"]
    finally:
        uninstall_egress_guard()


def test_audit_chain_detects_tampering_and_anchor_records_head(client: TestClient, session):
    assert client.get("/api/audit/verify", headers=H("dev-auditor")).json()["valid"] is True
    anchored = client.post("/api/audit/anchor", headers=H("dev-auditor")).json()
    assert anchored["anchored"] is True
    assert anchored["head_hash"]
    session.execute(text("DROP TRIGGER audit_no_update"))
    session.execute(
        text("UPDATE audit_events SET details_json = :tampered WHERE seq = 1"),
        {"tampered": '{"tampered":true}'},
    )
    session.commit()
    result = client.get("/api/audit/verify", headers=H("dev-auditor")).json()
    assert result["valid"] is False
    assert result["first_error"] in {"event_hash_mismatch", "details_hash_mismatch", "broken_prev_hash"}


def test_sovereign_mode_blocks_external_dns_and_connections(client: TestClient):
    try:
        socket.getaddrinfo("example.org", 443)
        raise AssertionError("sovereign guard did not block external DNS")
    except SovereignNetworkError:
        pass
    assert socket.getaddrinfo("127.0.0.1", 8000)
