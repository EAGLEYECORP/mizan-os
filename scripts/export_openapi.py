#!/usr/bin/env python3
"""Write the OpenAPI schema without starting the app's network server.
Usage: python scripts/export_openapi.py docs/openapi.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mizan_os.api import create_app  # noqa: E402
from mizan_os.config import load_settings  # noqa: E402
from mizan_os.security.sovereign import uninstall_egress_guard  # noqa: E402


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/openapi.json")
    settings = load_settings()
    try:
        app = create_app(settings)
    finally:
        uninstall_egress_guard()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    paths = app.openapi()["paths"]
    print(f"wrote {target} | paths={len(paths)} | operations={sum(len(v) for v in paths.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
