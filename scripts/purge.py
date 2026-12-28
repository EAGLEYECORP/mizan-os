#!/usr/bin/env python3
"""Fail-closed retention purge CLI.

Usage:
  python scripts/purge.py --dry-run
  python scripts/purge.py --apply --case-days 365

Default is --dry-run. --apply requires an explicit positive schedule.
This script never deletes audit events.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mizan_os.config import load_settings  # noqa: E402
from mizan_os.db import make_engine, make_session_factory  # noqa: E402
from mizan_os.domain.retention import RetentionError, purge_expired  # noqa: E402
from mizan_os.security.authorization import AuthorizationError  # noqa: E402
from mizan_os.security.identity import Principal  # noqa: E402


def _admin_tech_principal() -> Principal:
    # Minimal local admin-tech principal for authorized maintenance operations.
    return Principal(
        id="system-admin-tech",
        display_name="System admin-tech (CLI)",
        roles=frozenset({"admin_tech"}),
        jurisdictions=frozenset({"*"}),
        chambers=frozenset({"*"}),
        clearance="standard",
        sealed_grants=frozenset(),
        issuer="local-dev",
        auth_mode="dev",
        active=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="MIZAN OS retention purge (fail-closed)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Compute purge report without deleting anything (default)")
    mode.add_argument("--apply", action="store_true", help="Apply deletion (requires positive schedule)")
    parser.add_argument("--case-days", type=int, default=None, help="Retention window in days for case data (must be > 0 to purge)")
    parser.add_argument("--audit-days", type=int, default=None, help="Audit age policy in days (audit rows are never deleted)")
    parser.add_argument("--settings-json", default=None, help="Optional path to JSON object with env-style settings overrides")
    args = parser.parse_args()

    dry_run = not args.apply
    if args.apply and (args.case_days is None or args.case_days <= 0):
        print(json.dumps({
            "ok": False,
            "error": "Refused: --apply requires --case-days with a positive approved schedule.",
        }, ensure_ascii=False), file=sys.stderr)
        return 2

    env_overrides = None
    if args.settings_json:
        env_overrides = json.loads(Path(args.settings_json).read_text(encoding="utf-8"))
        if not isinstance(env_overrides, dict):
            raise SystemExit("--settings-json must contain a JSON object")

    settings = load_settings(env_overrides)
    engine = make_engine(settings)
    session_factory = make_session_factory(engine)

    principal = _admin_tech_principal()
    with session_factory() as session:
        try:
            report = purge_expired(
                session,
                principal=principal,
                settings=settings,
                dry_run=dry_run,
                case_days=args.case_days,
                audit_days=args.audit_days,
            )
            if not dry_run:
                session.commit()
            else:
                session.rollback()
        except (RetentionError, AuthorizationError) as exc:
            session.rollback()
            print(json.dumps({"ok": False, "error": str(exc), "dry_run": dry_run}, ensure_ascii=False), file=sys.stderr)
            return 1
        except Exception as exc:
            session.rollback()
            print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}", "dry_run": dry_run}, ensure_ascii=False), file=sys.stderr)
            return 1

    print(json.dumps({"ok": True, **report}, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
