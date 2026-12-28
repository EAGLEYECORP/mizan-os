#!/usr/bin/env python3
"""Reproducible synthetic 50,000-case retrieval benchmark.

Generates clearly labelled synthetic cases, indexes them exactly as the app does,
then measures real end-to-end retrieval latency (authorization filtering included).
No result is precomputed or invented: the JSON report is produced from measured
wall-clock timings on the machine where this script runs.

Usage: python scripts/benchmark.py --cases 50000 --queries 200 \
           --report docs/evidence/benchmark.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import sqlite3
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mizan_os.config import load_settings  # noqa: E402
from mizan_os.db import (  # noqa: E402
    cases, doc_pages, documents, make_engine, make_session_factory, run_migrations,
    search_entries, spans, utcnow,
)
from mizan_os.domain.normalization import normalize  # noqa: E402
from mizan_os.domain.retrieval import search  # noqa: E402
from mizan_os.security.identity import Principal  # noqa: E402
from mizan_os.security.sovereign import uninstall_egress_guard  # noqa: E402
from mizan_os.seed import seed  # noqa: E402

FIXED_QUERIES = [
    "requête synthétique", "déposée au greffe", "délai synthétique",
    "الطلب التركيبي", "إيداع", "MIZAN-SYN-PROC-001/v1", "procédure", "arbitrage",
]
TERMS = [
    "requête", "greffe", "synthétique", "délai", "dossier", "pièce", "矛盾",
    "الطلب", "إيداع", "مرجع", "procédure", "arbitrage", "civil", "chronologie",
]


def hardware() -> dict[str, object]:
    info: dict[str, object] = {
        "captured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count_logical": __import__("os").cpu_count(),
        "sqlite": sqlite3.sqlite_version,
    }
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemTotal:"):
                info["ram_total_kb"] = int(line.split()[1])
            if line.startswith("MemAvailable:"):
                info["ram_available_kb"] = int(line.split()[1])
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                info["cpu_model"] = line.split(":", 1)[1].strip()
                break
    return info


def generate(session, count: int, batch: int = 1000) -> dict[str, int]:
    now = utcnow()
    case_rows: list[dict] = []
    doc_rows: list[dict] = []
    page_rows: list[dict] = []
    span_rows: list[dict] = []
    search_rows: list[dict] = []
    fts_rows: list[tuple] = []
    generated = 0
    for number in range(count):
        cid = f"BENCH-CASE-{number:07d}"
        did = f"BENCH-DOC-{number:07d}"
        sid = f"BENCH-SPAN-{number:07d}"
        term = TERMS[number % len(TERMS)]
        text = (f"Dossier synthétique {number}. {term} de démonstration. "
                "Aucune donnée réelle, aucune valeur juridique. / بيانات تركيبية.")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        case_rows.append({
            "id": cid, "title_fr": f"Dossier synthétique {number}", "title_ar": f"ملف تركيبي {number}",
            "jurisdiction": "Casablanca-Synthetic", "chamber": "civil", "case_year": 2026,
            "sealed": 0, "status": "open", "sensitivity": "synthetic",
            "description": "BENCHMARK SYNTHETIC — not legal data", "created_by": "benchmark", "created_at": now,
        })
        doc_rows.append({
            "id": did, "case_id": cid, "original_name": f"{did}.txt", "mime_type": "text/plain",
            "size_bytes": len(text.encode()), "sha256": digest, "storage_path": "",
            "language": "fr", "source_type": "private_case",
            "provenance_json": json.dumps({"synthetic_dataset": True, "origin": "benchmark"}),
            "status": "approved", "ocr_confidence": 0.99, "page_count": 1,
            "uploaded_by": "benchmark", "uploaded_at": now, "job_id": None, "error": None,
        })
        page_rows.append({
            "id": f"BENCH-PAGE-{number:07d}", "document_id": did, "page_no": 1,
            "width": 800, "height": 1100, "image_path": "", "text": text,
        })
        span_rows.append({
            "id": sid, "document_id": did, "page_no": 1, "x0": 0, "y0": 20, "x1": 640, "y1": 38,
            "text": text, "text_sha256": digest, "lang": "fr", "ocr_confidence": 0.99,
        })
        search_rows.append({
            "kind": "private_case", "case_id": cid, "source_id": "", "version_id": "",
            "span_id": sid, "lang": "fr", "title": f"{did}.txt p.1", "body": text,
            "body_norm": normalize(text), "map_json": "[]", "ref": "", "sha256": digest,
            "created_at": now,
        })
        fts_rows.append((sid, f"{did}.txt", normalize(text), ""))
        if len(case_rows) >= batch:
            _flush(session, case_rows, doc_rows, page_rows, span_rows, search_rows, fts_rows)
            generated += batch
            case_rows, doc_rows, page_rows, span_rows, search_rows, fts_rows = [], [], [], [], [], []
    _flush(session, case_rows, doc_rows, page_rows, span_rows, search_rows, fts_rows)
    generated += len(case_rows)
    session.commit()
    return {"cases": generated, "documents": generated, "spans": generated, "search_entries": generated}


def _flush(session, case_rows, doc_rows, page_rows, span_rows, search_rows, fts_rows) -> None:
    if not case_rows:
        return
    session.execute(cases.insert(), case_rows)
    session.execute(documents.insert(), doc_rows)
    session.execute(doc_pages.insert(), page_rows)
    session.execute(spans.insert(), span_rows)
    ids = session.execute(search_entries.insert(), search_rows).inserted_primary_key_rows
    for (entry_id,), (_, title, body, ref) in zip(ids, fts_rows):
        session.execute(
            __import__("sqlalchemy").text(
                "INSERT INTO fts_entries(rowid, title, body, ref) VALUES (:id, :title, :body, :ref)"
            ),
            {"id": entry_id, "title": title, "body": body, "ref": ref},
        )


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = (len(ordered) - 1) * pct / 100
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    fraction = index - low
    return round(ordered[low] * (1 - fraction) + ordered[high] * fraction, 3)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=int, default=50000)
    parser.add_argument("--queries", type=int, default=200)
    parser.add_argument("--report", type=Path, default=Path("docs/evidence/benchmark.json"))
    parser.add_argument("--db", type=str, default="", help="optional target SQLite URL (default: temporary)")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    target = args.report if args.report.is_absolute() else root / args.report
    tmp = root / "var" / "benchmark"
    tmp.mkdir(parents=True, exist_ok=True)
    db_url = args.db or f"sqlite+pysqlite:///{tmp / 'benchmark.sqlite'}"
    db_file = Path(db_url.split("///")[-1])
    if db_file.exists():
        db_file.unlink()
    settings = load_settings({
        "MIZAN_DB_URL": db_url,
        "MIZAN_UPLOAD_DIR": str(tmp / "uploads"),
        "MIZAN_AUDIT_ANCHOR": str(tmp / "anchor.json"),
        "MIZAN_WEB_DIST": str(tmp / "no-web"),
        "MIZAN_AUTH_MODE": "dev", "MIZAN_SOVEREIGN": "1",
        "MIZAN_OCR_BACKEND": "synthetic", "MIZAN_ALLOW_SYNTHETIC_OCR": "1",
    })
    engine = make_engine(settings)
    run_migrations(settings, engine)
    factory = make_session_factory(engine)
    with factory() as session:
        seed(session, settings)
        session.commit()
    print(f"generating {args.cases} synthetic cases …", flush=True)
    started = time.perf_counter()
    with factory() as session:
        counts = generate(session, args.cases)
    generation_seconds = round(time.perf_counter() - started, 3)

    principal = Principal(
        id="bench-user", display_name="Benchmark synthetic user", roles=frozenset({"juriste"}),
        jurisdictions=frozenset({"Casablanca-Synthetic"}), chambers=frozenset({"civil"}),
        clearance="standard", sealed_grants=frozenset(), issuer="benchmark",
        auth_mode="dev", active=True,
    )
    rng = random.Random(20261219)
    query_plan = [rng.choice(FIXED_QUERIES) for _ in range(args.queries)]
    durations: list[float] = []
    failures: list[str] = []
    with factory() as session:
        for query in query_plan:
            t0 = time.perf_counter()
            try:
                search(session, principal, query, "auto", None, 20)
            except Exception as exc:  # noqa: BLE001 - failures must be counted, not hidden
                failures.append(f"{query}: {type(exc).__name__}")
            durations.append(round((time.perf_counter() - t0) * 1000, 3))
    uninstall_egress_guard()

    from mizan_os.db import database_size
    report = {
        "status": "synthetic-benchmark-not-production",
        "dataset_notice": "50,000 clearly labelled synthetic cases; no real judicial data.",
        "method": "End-to-end retrieval.search including ABAC visibility filter, FTS5 exact-reference and full-text, limit=20. Fixed RNG seed 20261219.",
        "inputs": {"cases": args.cases, "queries": args.queries, "query_pool": FIXED_QUERIES},
        "generated": counts,
        "generation_seconds": generation_seconds,
        "database_bytes": database_size(engine),
        "hardware": hardware(),
        "latency_ms": {
            "count": len(durations),
            "min": round(min(durations), 3) if durations else 0,
            "p50": percentile(durations, 50),
            "p95": percentile(durations, 95),
            "p99": percentile(durations, 99),
            "max": round(max(durations), 3) if durations else 0,
            "mean": round(statistics.fmean(durations), 3) if durations else 0,
        },
        "failures": failures,
        "failure_count": len(failures),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("generated", "generation_seconds", "latency_ms", "failure_count")}, indent=2))
    print(f"report: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
