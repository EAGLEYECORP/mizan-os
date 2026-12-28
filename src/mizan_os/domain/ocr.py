"""Local OCR adapter.

Default backend: locally installed Tesseract with provisioned fra/ara language
data. If the binary or requested language models are absent, extraction fails
visibly and the document remains quarantined. A separate synthetic backend is
available only with MIZAN_ALLOW_SYNTHETIC_OCR=1 for labelled demo fixtures.
No document bytes are ever sent to a network service.
"""

from __future__ import annotations

import csv
import hashlib
import io
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import Settings


class OCRUnavailableError(RuntimeError):
    """Visible, deterministic failure when local OCR is not provisioned."""


@dataclass(frozen=True)
class OCRPage:
    page_no: int
    width: int
    height: int
    text: str


@dataclass(frozen=True)
class OCRSpan:
    page_no: int
    x0: int
    y0: int
    x1: int
    y1: int
    text: str
    confidence: float


@dataclass(frozen=True)
class OCRResult:
    backend: str
    model_versions: dict[str, Any]
    pages: list[OCRPage]
    spans: list[OCRSpan] = field(default_factory=list)


def _run_local(command: list[str], timeout: int = 60) -> str:
    try:
        completed = subprocess.run(command, capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise OCRUnavailableError(f"Local OCR command failed to start: {exc}") from exc
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()[:400]
        raise OCRUnavailableError(f"Local OCR command exited {completed.returncode}: {detail}")
    return completed.stdout.decode("utf-8", errors="replace")


def check_tesseract(settings: Settings) -> dict[str, Any]:
    if shutil.which(settings.ocr_command) is None and not Path(settings.ocr_command).is_file():
        raise OCRUnavailableError(
            f"Local OCR binary {settings.ocr_command!r} not found. Install tesseract-ocr and "
            "tesseract-ocr-fra / tesseract-ocr-ara before processing documents."
        )
    version_lines = _run_local([settings.ocr_command, "--version"]).splitlines()
    version = version_lines[0] if version_lines else ""
    langs_line = _run_local([settings.ocr_command, "--list-langs"])
    installed = {line.strip() for line in langs_line.splitlines()[1:] if line.strip()}
    missing = [lang for lang in settings.ocr_langs if lang not in installed]
    if missing:
        raise OCRUnavailableError(
            f"Local OCR language model(s) unavailable: {', '.join(missing)}. "
            f"Installed: {', '.join(sorted(installed)) or '(none)'}. No text was inferred."
        )
    return {"binary": settings.ocr_command, "version": version, "languages": sorted(installed)}


def _parse_tsv(raw: str) -> OCRResult:
    rows = list(csv.DictReader(io.StringIO(raw), delimiter="\t"))
    groups: dict[tuple[int, int, int, int], list[dict[str, str]]] = {}
    max_right = 0
    max_bottom = 0
    pages: dict[int, list[str]] = {}
    for row in rows:
        if row.get("level") != "5" or not (row.get("text") or "").strip():
            continue
        try:
            page = int(row["page_num"])
            left, top, width, height = (int(row[k]) for k in ("left", "top", "width", "height"))
            conf = float(row["conf"])
            key = (page, int(row["block_num"]), int(row["par_num"]), int(row["line_num"]))
        except (KeyError, TypeError, ValueError):
            continue
        groups.setdefault(key, []).append(row)
        max_right = max(max_right, left + width)
        max_bottom = max(max_bottom, top + height)
        pages.setdefault(page, []).append(row["text"])

    spans: list[OCRSpan] = []
    for (page, *_), words in sorted(groups.items(), key=lambda item: (item[0][0], item[0][1], item[0][2], item[0][3])):
        x0 = min(int(w["left"]) for w in words)
        y0 = min(int(w["top"]) for w in words)
        x1 = max(int(w["left"]) + int(w["width"]) for w in words)
        y1 = max(int(w["top"]) + int(w["height"]) for w in words)
        conf = sum(float(w["conf"]) for w in words) / len(words)
        spans.append(OCRSpan(page, x0, y0, x1, y1, " ".join(w["text"] for w in words), round(conf, 2)))

    page_results = [
        OCRPage(page_no=page, width=max_right, height=max_bottom, text="\n".join(texts))
        for page, texts in sorted(pages.items())
    ]
    return OCRResult(backend="tesseract-local", model_versions={}, pages=page_results, spans=spans)


def _synthetic(path: Path) -> OCRResult:
    """Labelled synthetic text extraction; no model and no inference."""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    spans = [
        OCRSpan(1, 0, index * 20, max(40, len(line) * 6), index * 20 + 18, line, 0.99)
        for index, line in enumerate(lines)
    ]
    return OCRResult(
        backend="synthetic-labelled-fixture",
        model_versions={"fixture": "synthetic-text-only-v1"},
        pages=[OCRPage(1, max((s.x1 for s in spans), default=0), max((s.y1 for s in spans), default=0), "\n".join(lines))],
        spans=spans,
    )


def extract(path: Path, settings: Settings, language: str = "fra") -> OCRResult:
    if settings.ocr_backend == "none":
        raise OCRUnavailableError("OCR backend disabled by configuration (MIZAN_OCR_BACKEND=none); no text inferred")
    if settings.ocr_backend == "synthetic":
        if not settings.allow_synthetic_ocr:
            raise OCRUnavailableError("Synthetic OCR is disabled; no text inferred")
        return _synthetic(path)
    if not path.is_file():
        raise OCRUnavailableError(f"Stored original not found: {path.name}")
    models = check_tesseract(settings)
    lang = language if language in settings.ocr_langs else ",".join(settings.ocr_langs)
    raw = _run_local([settings.ocr_command, str(path), "stdout", "-l", lang, "tsv"])
    result = _parse_tsv(raw)
    result.model_versions = models
    return result


def span_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
