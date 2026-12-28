#!/usr/bin/env python3
"""Apply versioned migrations. Usage: python scripts/migrate.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mizan_os.config import load_settings  # noqa: E402
from mizan_os.db import make_engine, run_migrations, schema_migrations, select  # noqa: E402


def main() -> int:
    settings = load_settings()
    engine = make_engine(settings)
    applied = run_migrations(settings, engine)
    with engine.connect() as conn:
        versions = [row[0] for row in conn.execute(select(schema_migrations.c.version))]
    print(f"database={settings.database_label()} applied={applied} recorded={versions}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
