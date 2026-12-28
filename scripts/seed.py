#!/usr/bin/env python3
"""Seed clearly labelled synthetic fixtures (idempotent). Usage: python scripts/seed.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mizan_os.config import load_settings  # noqa: E402
from mizan_os.db import make_engine, make_session_factory  # noqa: E402
from mizan_os.seed import seed  # noqa: E402


def main() -> int:
    settings = load_settings()
    engine = make_engine(settings)
    with make_session_factory(engine)() as session:
        result = seed(session, settings)
        session.commit()
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
