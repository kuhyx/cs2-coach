# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Command line: ``lock`` (the gate) and ``status`` (the verdict, read-only)."""

from __future__ import annotations

import argparse
from datetime import datetime
import logging
import sys
from typing import TYPE_CHECKING

from kuhy_credit import credit_line

from cs2_guard._gate import run_gate
from cs2_guard._verdict import decide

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
        f"{f', {verdict.banked} banked' if verdict.banked else ''})\n"
    )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cs2-guard", epilog=credit_line())
    subs = parser.add_subparsers(dest="command", required=True)
    lock = subs.add_parser("lock", help="run the gate (locks only when owed)")
    lock.add_argument("--production", action="store_true")
    lock.set_defaults(func=_cmd_lock)
    status = subs.add_parser("status", help="print the verdict, never lock")
    status.add_argument("--at", type=datetime.fromisoformat, default=None,
                        help="judge this moment instead of now (YYYY-MM-DDTHH:MM)")
    status.set_defaults(func=_cmd_status)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point; returns the exit status."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _parser().parse_args(argv)
    result: int = args.func(args)
    return result
