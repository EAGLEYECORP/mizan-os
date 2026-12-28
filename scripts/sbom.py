#!/usr/bin/env python3
"""Generate a deterministic CycloneDX-inspired SBOM from requirements and installed metadata.

No network calls. No timestamps or random values. Repeated runs are byte-identical.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REQUIREMENTS = ROOT / "requirements.txt"
DEFAULT_OUTPUT = ROOT / "docs" / "evidence" / "SBOM.json"

CLASSIFIER_SPDX = {
    "License :: OSI Approved :: MIT License": "MIT",
    "License :: OSI Approved :: BSD License": "BSD-3-Clause",
    "License :: OSI Approved :: Apache Software License": "Apache-2.0",
    "License :: OSI Approved :: GNU Lesser General Public License v3 (LGPLv3)": "LGPL-3.0-only",
    "License :: OSI Approved :: GNU Lesser General Public License v2 or later (LGPLv2+)": "LGPL-2.1-or-later",
    "License :: OSI Approved :: GNU General Public License v3 (GPLv3)": "GPL-3.0-only",
    "License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "License :: OSI Approved :: ISC License (ISCL)": "ISC",
    "License :: OSI Approved :: Python Software Foundation License": "PSF-2.0",
    "License :: OSI Approved :: The Unlicense (Unlicense)": "Unlicense",
}


def normalize_name(name: str) -> str:
    """Normalize package name for PURL/component identity (PEP 503-style)."""
    return re.sub(r"[-_.]+", "-", name).lower().strip("-")


def parse_requirements(path: Path) -> list[dict[str, str]]:
    """Parse pinned name==version requirements, ignoring blanks/comments/options."""
    requirements: list[dict[str, str]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        # Strip inline comments and environment markers.
        line = line.split("#", 1)[0].strip()
        line = line.split(";", 1)[0].strip()
        if not line:
            continue
        match = re.match(r"^([A-Za-z0-9_.\-]+)(\[[^\]]+\])?==([^=\\\s]+)$", line)
        if not match:
            raise ValueError(f"Unsupported requirement format (expected name==version): {raw_line!r}")
        name = match.group(1)
        version = match.group(3)
        requirements.append({"name": name, "version": version})
    return requirements


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    # Some metadata fields contain full license texts; keep this declarative and compact.
    text = re.sub(r"\s+", " ", text)
    return text


def _license_from_classifiers(classifiers: list[str]) -> str | None:
    for classifier in classifiers:
        if classifier in CLASSIFIER_SPDX:
            return CLASSIFIER_SPDX[classifier]
    for classifier in classifiers:
        if classifier.startswith("License :: ") and not classifier.endswith(":: OSI Approved"):
            # Fall back to the terminal classifier segment as declarative metadata.
            tail = classifier.rsplit("::", 1)[-1].strip()
            if tail and tail.lower() != "osi approved":
                mapped = CLASSIFIER_SPDX.get(classifier)
                if mapped:
                    return mapped
                # No SPDX mapping known; return tail only when it looks like an SPDX token.
                if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.\-+() ]{0,60}", tail) and " " not in tail:
                    return tail
    return None


def _looks_like_spdx(value: str) -> bool:
    # Heuristic: SPDX expressions/tokens are compact; long prose is not.
    if len(value) > 80:
        return False
    lowered = value.lower()
    if "http://" in lowered or "https://" in lowered:
        return False
    # Reject obvious prose.
    prose_markers = ["permission is hereby", "redistribution and use", "warranty"]
    if any(marker in lowered for marker in prose_markers):
        return False
    return True


def resolve_license(md: metadata.PackageMetadata) -> tuple[str, str]:
    classifiers = [c for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
    license_expression = _clean_text(md.get("License-Expression"))
    license_field = _clean_text(md.get("License"))

    if license_expression and license_expression.upper() != "UNKNOWN" and _looks_like_spdx(license_expression):
        return license_expression, "metadata"
    if license_field and license_field.upper() != "UNKNOWN" and _looks_like_spdx(license_field):
        return license_field, "metadata"

    classifier_license = _license_from_classifiers(classifiers)
    if classifier_license:
        return classifier_license, "classifier"

    if license_field and license_field.upper() != "UNKNOWN":
        # Declarative metadata present but not confidently SPDX-normalized.
        return license_field, "metadata"
    if license_expression and license_expression.upper() != "UNKNOWN":
        return license_expression, "metadata"
    return "UNKNOWN", "unknown"


def component_for_requirement(req: dict[str, str]) -> dict[str, str]:
    name = req["name"]
    version = req["version"]
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError as exc:
        raise RuntimeError(
            f"Installed distribution not found for requirement {name}=={version}. "
            "Install dependencies in the active environment before generating SBOM."
        ) from exc

    installed_version = dist.version
    if installed_version != version:
        raise RuntimeError(
            f"Version mismatch for {name}: requirements.txt pins {version} but installed distribution is {installed_version}."
        )

    md = dist.metadata
    license_value, license_source = resolve_license(md)
    summary = _clean_text(md.get("Summary")) or ""
    # Summary is retained in generation logic context but not emitted in the component schema
    # beyond metadata needs; component schema is fixed by spec. Keep truncation logic available.
    _ = summary[:120]

    normalized = normalize_name(name)
    return {
        "name": normalized,
        "version": installed_version,
        "purl": f"pkg:pypi/{normalized}@{installed_version}",
        "license": license_value,
        "license_source": license_source,
    }


def build_sbom(requirements: list[dict[str, str]]) -> dict[str, Any]:
    components = [component_for_requirement(req) for req in requirements]
    components.sort(key=lambda c: c["name"])

    names_seen: set[str] = set()
    for component in components:
        name = component["name"]
        if name in names_seen:
            raise RuntimeError(f"Duplicate component name after normalization: {name}")
        names_seen.add(name)

    unknown_licenses = sorted([c["name"] for c in components if c["license"] == "UNKNOWN"])
    return {
        "bomFormat": "MIZAN-SBOM",
        "specVersion": "1.0",
        "metadata": {
            "component": {
                "name": "mizan-os",
                "version": "0.2.0-scaffold",
            },
            "dataset": "synthetic-only",
            "note": "Declarative licence metadata from installed packages; requires legal review before production.",
        },
        "components": components,
        "summary": {
            "total": len(components),
            "unknown_licenses": unknown_licenses,
        },
    }


def render_sbom(sbom: dict[str, Any]) -> str:
    return json.dumps(sbom, indent=2, sort_keys=False, ensure_ascii=False) + "\n"


def generate_sbom(requirements_path: Path = DEFAULT_REQUIREMENTS, output_path: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    requirements = parse_requirements(requirements_path)
    sbom = build_sbom(requirements)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_sbom(sbom), encoding="utf-8")
    return sbom


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic MIZAN SBOM JSON.")
    parser.add_argument(
        "output",
        nargs="?",
        default=str(DEFAULT_OUTPUT),
        help="Output path (default: docs/evidence/SBOM.json)",
    )
    parser.add_argument(
        "--requirements",
        default=str(DEFAULT_REQUIREMENTS),
        help="Path to pinned requirements.txt",
    )
    args = parser.parse_args(argv)

    requirements_path = Path(args.requirements)
    output_path = Path(args.output)
    if not requirements_path.is_absolute():
        requirements_path = (ROOT / requirements_path).resolve() if not requirements_path.exists() else requirements_path.resolve()
    if not output_path.is_absolute():
        output_path = (ROOT / output_path).resolve()

    sbom = generate_sbom(requirements_path=requirements_path, output_path=output_path)
    print(f"Wrote SBOM with {sbom['summary']['total']} components to {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
