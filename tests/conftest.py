"""Shared fixtures. Every test uses an isolated temporary SQLite database."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from mizan_os.api import create_app
from mizan_os.config import Settings, load_settings
from mizan_os.security.sovereign import uninstall_egress_guard


def make_settings(tmp_path: Path, **overrides: str) -> Settings:
    env = {
        "MIZAN_DB_URL": f"sqlite+pysqlite:///{tmp_path / 'mizan.db'}",
        "MIZAN_UPLOAD_DIR": str(tmp_path / "uploads"),
        "MIZAN_AUDIT_ANCHOR": str(tmp_path / "anchor.json"),
        "MIZAN_WEB_DIST": str(tmp_path / "no-web"),
        "MIZAN_AUTH_MODE": "dev",
        "MIZAN_SOVEREIGN": "1",
        "MIZAN_OCR_BACKEND": "synthetic",
        "MIZAN_ALLOW_SYNTHETIC_OCR": "1",
    }
    env.update(overrides)
    return load_settings(env)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def app(settings: Settings):
    application = create_app(settings)
    yield application
    uninstall_egress_guard()


@pytest.fixture
def client(app: Any) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def H(user: str = "dev-greffier") -> dict[str, str]:
    return {"X-Mizan-Dev-User": user}


@pytest.fixture
def session(app: Any):
    with app.state.session_factory() as db:
        yield db
