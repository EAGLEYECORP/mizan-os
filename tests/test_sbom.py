"""SBOM generation tests.

These tests validate deterministic, declarative SBOM output. They do not assert
that all licences are approved; licence metadata is declarative only and
requires legal review before production.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import sbom  # noqa: E402


def _load_sbom(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _requirements() -> list[dict[str, str]]:
    return sbom.parse_requirements(ROOT / "requirements.txt")


def test_sbom_covers_pinned_requirements_with_exact_versions():
    data = _load_sbom(ROOT / "docs" / "evidence" / "SBOM.json")
    components = data["components"]
    by_name = {component["name"]: component for component in components}

    for req in _requirements():
        normalized = sbom.normalize_name(req["name"])
        assert normalized in by_name, f"Missing requirement in SBOM: {req['name']}"
        component = by_name[normalized]
        assert component["version"] == req["version"]
        assert component["purl"] == f"pkg:pypi/{normalized}@{req['version']}"


def test_sbom_structure_and_sorted_unique_components():
    data = _load_sbom(ROOT / "docs" / "evidence" / "SBOM.json")

    assert data["bomFormat"] == "MIZAN-SBOM"
    assert data["specVersion"] == "1.0"
    assert data["metadata"]["component"]["name"] == "mizan-os"
    assert data["metadata"]["component"]["version"] == "0.2.0-scaffold"
    assert data["metadata"]["dataset"] == "synthetic-only"
    assert "legal review" in data["metadata"]["note"].lower()

    components = data["components"]
    names = [component["name"] for component in components]
    assert names == sorted(names)
    assert len(names) == len(set(names))

    required_keys = {"name", "version", "purl", "license", "license_source"}
    for component in components:
        assert set(component.keys()) == required_keys
        assert component["license_source"] in {"metadata", "classifier", "unknown"}
        assert component["name"]
        assert component["version"]
        assert component["purl"].startswith("pkg:pypi/")

    summary = data["summary"]
    assert summary["total"] == len(components)
    unknown = [component["name"] for component in components if component["license"] == "UNKNOWN"]
    assert summary["unknown_licenses"] == sorted(unknown)
    # Unknown licences are explicitly listed (possibly empty); do not assert none exist.


def test_sbom_regeneration_is_deterministic(tmp_path: Path):
    output = tmp_path / "SBOM.json"
    sbom.generate_sbom(requirements_path=ROOT / "requirements.txt", output_path=output)
    first = output.read_bytes()
    sbom.generate_sbom(requirements_path=ROOT / "requirements.txt", output_path=output)
    second = output.read_bytes()

    assert first == second
    # Also identical to the committed evidence artifact.
    committed = (ROOT / "docs" / "evidence" / "SBOM.json").read_bytes()
    assert first == committed
