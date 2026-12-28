#!/usr/bin/env python3
"""Local ASGI server. Usage: python scripts/serve.py [--port 8000]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import uvicorn  # noqa: E402
from mizan_os.api import create_app  # noqa: E402
from mizan_os.config import load_settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run MIZAN OS locally")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true", help="development only")
    args = parser.parse_args()
    settings = load_settings()
    print(f"MIZAN OS scaffold | auth={settings.auth_mode} | db={settings.database_label()} | "
          f"sovereign={settings.sovereign} | dataset=synthetic-only", flush=True)
    uvicorn.run(create_app(settings), host=args.host, port=args.port, reload=args.reload,
                log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
