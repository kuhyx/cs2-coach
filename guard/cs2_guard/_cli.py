# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Command line: ``lock`` (the gate), ``status`` (the verdict) and ``owed`` (the days ahead)."""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import logging
import sys
from typing import TYPE_CHECKING

from kuhy_credit import credit_line

from cs2_guard._gate import run_gate
from cs2_guard._verdict import ahead, decide

if TYPE_CHECKING:
    from collections.abc import Sequence


def _cmd_lock(args: argparse.Namespace) -> int:
    return run_gate(production=args.production)


def _cmd_status(args: argparse.Namespace) -> int:
    now = args.at.astimezone() if args.at else None
    verdict = decide(now)
    sys.stdout.write(
        f"{'locked' if verdict.locked else 'open'}: {verdict.reason}"
        f" ({verdict.day}: {verdict.minutes}/{verdict.quota} verified CS2 min"
        f"{f', {verdict.banked} banked' if verdict.banked else ''}"
        f"{f', games {verdict.games}/{verdict.games_ask} min' if verdict.games_ask else ''})\n"
    )
    return 0


def _cmd_owed(args: argparse.Namespace) -> int:
    """JSON: what today and the days after still owe, for the coach's "done" (one line)."""
    try:
        days = ahead(args.day or date.today(), args.days)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.stderr.write(f"cannot read the CS2 ledger: {exc}\n")
        return 1
    sys.stdout.write(json.dumps(days) + "\n")
    return 0


def _cmd_sync(_args: argparse.Namespace) -> int:
    """One ledger sync now; exit 1 only when it failed."""
    from cs2_guard import _sync  # noqa: PLC0415  (the lock itself never needs crdt_sync)

    result = _sync.sync()
    sys.stdout.write(f"{result.reason}\n")
    return 0 if result.ok else 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cs2-guard", epilog=credit_line())
    subs = parser.add_subparsers(dest="command", required=True)
    lock = subs.add_parser("lock", help="run the gate (locks only when owed)")
    lock.add_argument("--production", action="store_true")
    lock.set_defaults(func=_cmd_lock)
    sync = subs.add_parser("sync", help="push this PC's CS2 ledger and take the other PCs' rows")
    sync.set_defaults(func=_cmd_sync)
    status = subs.add_parser("status", help="print the verdict, never lock")
    status.add_argument("--at", type=datetime.fromisoformat, default=None,
                        help="judge this moment instead of now (YYYY-MM-DDTHH:MM)")
    status.set_defaults(func=_cmd_status)
    owed = subs.add_parser("owed", help="JSON: each day's quota, minutes, bank and what it still owes")
    owed.add_argument("--day", type=date.fromisoformat, default=None, help="the first day (today)")
    owed.add_argument("--days", type=int, default=7)
    owed.set_defaults(func=_cmd_owed)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point; returns the exit status."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _parser().parse_args(argv)
    result: int = args.func(args)
    return result
