"""Offline extractive assistant: grounded citations, abstention and RBAC."""

from __future__ import annotations

import socket

import pytest
from fastapi.testclient import TestClient

from mizan_os.domain import assistant

from .conftest import H


def test_capabilities_are_explicitly_non_generative(client: TestClient):
    response = client.get("/api/assistant/capabilities", headers=H("dev-greffier"))
    assert response.status_code == 200
    data = response.json()
    assert data["offline"] is True
    assert data["generative"] is False
    assert data["autonomous"] is False
    assert data["external_calls"] is False
    assert data["allowed_source_class"] == "VERIFIED_OFFICIAL"
    assert "SYNTHETIC" in data["data_label"]


def test_assistant_abstains_without_fact_date(client: TestClient):
    response = client.post(
        "/api/assistant/ask",
        headers=H("dev-greffier"),
        json={"question": "La requête synthétique doit être déposée au greffe ?", "fact_date": ""},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ABSTAIN_FACT_DATE_REQUIRED"
    assert data["answer"] == ""
    assert data["citations"] == []
    assert "FACT_DATE_REQUIRED_FOR_TEMPORAL_VALIDITY" in data["reasons"]
    assert data["generated"] is False


def test_assistant_returns_only_verified_verbatim_excerpts(client: TestClient):
    response = client.post(
        "/api/assistant/ask",
        headers=H("dev-magistrat"),
        json={
            "question": "La requête synthétique doit être déposée au greffe",
            "fact_date": "2025-06-01",
            "limit": 3,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ANSWERED"
    assert "la requête synthétique doit être déposée au greffe" in data["answer"].lower()
    assert data["citations"], "at least one verified citation expected"
    citation = data["citations"][0]
    assert citation["status"] == "VERIFIED"
    assert citation["citation_eligible"] is True
    assert citation["source_class"] == "VERIFIED_OFFICIAL"
    assert citation["source_id"] == "SYN-SRC-PROC-001"
    assert citation["version_id"] == "SYN-VER-PROC-V1"
    assert citation["quote"] in data["answer"]
    assert "STRUCTURAL_SUPPORT_ONLY" in citation["reasons"]
    assert "validation humaine" in data["disclaimer"]


def test_assistant_reviews_uncertain_temporal_version(client: TestClient):
    response = client.post(
        "/api/assistant/ask",
        headers=H("dev-greffier"),
        json={"question": "délai synthétique quinze jours", "fact_date": "2026-03-10"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in {"REVIEW_REQUIRED", "ABSTAIN_MISSING_SOURCE"}
    assert data["answer"] == ""
    if data["status"] == "REVIEW_REQUIRED":
        assert any("TEMPORAL_" in r or "QUOTE_" in r for r in data["reasons"])


def test_assistant_never_cites_orientation(client: TestClient):
    response = client.post(
        "/api/assistant/ask",
        headers=H("dev-greffier"),
        json={"question": "aucune disposition applicable à cette question inexistante", "fact_date": "2026-03-10"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == ""
    assert data["status"] in {"ABSTAIN_MISSING_SOURCE", "ABSTAIN_ORIENTATION_NOT_AUTHORITY", "REVIEW_REQUIRED"}
    for citation in data["citations"]:
        assert citation["source_class"] != "ORIENTATION"
        assert citation["citation_eligible"] is False


def test_assistant_rbac_denies_non_content_roles(client: TestClient):
    for role in ("dev-auditor", "dev-admin", "dev-operator"):
        assert client.get("/api/assistant/capabilities", headers=H(role)).status_code == 403
        assert client.post(
            "/api/assistant/ask", headers=H(role),
            json={"question": "dépôt au greffe", "fact_date": "2025-06-01"},
        ).status_code == 403


def test_assistant_makes_no_runtime_network_calls(client: TestClient, monkeypatch):
    def _forbidden(*args, **kwargs):
        raise AssertionError("assistant must never open a socket")

    monkeypatch.setattr(socket, "socket", _forbidden)
    monkeypatch.setattr(socket, "create_connection", _forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", _forbidden)
    response = client.post(
        "/api/assistant/ask",
        headers=H("dev-magistrat"),
        json={"question": "La requête synthétique doit être déposée au greffe", "fact_date": "2025-06-01"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ANSWERED"


def test_assistant_arabic_extractive_answer(client: TestClient):
    response = client.post(
        "/api/assistant/ask",
        headers=H("dev-magistrat"),
        json={"question": "يجب إيداع الطلب التركيبي لدى كتابة الضبط", "fact_date": "2026-06-01", "lang": "ar"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["lang"] == "ar"
    assert data["status"] in {"ANSWERED", "REVIEW_REQUIRED"}
    if data["status"] == "ANSWERED":
        assert "إيداع الطلب التركيبي" in data["answer"]
        assert "مراجعة بشرية" in data["disclaimer"]


def test_assistant_capabilities_contract():
    caps = assistant.capabilities()
    assert caps["provider"] == "synthetic-extractive"
    assert caps["verifier"] == "domain/citation_verifier.py"
