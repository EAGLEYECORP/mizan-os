#!/usr/bin/env python3
"""Verify the append-only hash chain and optionally anchor its head.
Usage: python scripts/verify_audit.py [--anchor]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mizan_os.config import load_settings  # noqa: E402
from mizan_os.db import make_engine, make_session_factory  # noqa: E402
from mizan_os.security.audit import FileAnchor, verify_chain  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify MIZAN OS audit chain")
    parser.add_argument("--anchor", action="store_true", help="write an independent file anchor")
    args = parser.parse_args()
    settings = load_settings()
    engine = make_engine(settings)
    with make_session_factory(engine)() as session:
        result = verify_chain(session)
        print(result)
        if args.anchor:
            print(FileAnchor().anchor(session, settings.audit_anchor_path))
    return 0 if result.get("valid") else 1


if __name__ == "__main__":
    raise SystemExit(main())
