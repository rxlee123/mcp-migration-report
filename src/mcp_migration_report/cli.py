"""Command-line interface: ``mcp-migration-report BEFORE AFTER``."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .diff import BREAKING, WARNING, compare, dumps
from .loader import InputError, load_tools
from .render import to_html, to_markdown

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_BREAKING = 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mcp-migration-report",
        description="Compare two MCP tools/list JSON exports and report breaking changes. "
        "Exit codes: 0 no breaking changes, 2 breaking changes (or warnings with --fail-on-warning), 1 input error.",
    )
    p.add_argument("before", help="baseline tools/list export (JSON)")
    p.add_argument("after", help="new tools/list export (JSON)")
    p.add_argument("--html", metavar="PATH", help="write a self-contained HTML report")
    p.add_argument("--markdown", "--md", metavar="PATH", help="write a Markdown PR comment ('-' for stdout)")
    p.add_argument("--json", metavar="PATH", help="write the structured report as JSON ('-' for stdout)")
    p.add_argument("--format", choices=("text", "markdown", "json", "none"), default="text", help="stdout format (default: text)")
    p.add_argument("--title", default="MCP migration report", help="report title")
    p.add_argument("--fail-on-warning", action="store_true", help="exit 2 on warnings too")
    p.add_argument("--rename-threshold", type=float, default=0.75, metavar="0-1",
                   help="similarity needed to report a removed+added pair as a rename (default 0.75; >1 disables)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _text(report) -> str:
    s = report.summary()
    lines = [f"{s['verdict']}: {s['breaking']} breaking, {s['warning']} warning, {s['non_breaking']} non-breaking "
             f"({s['tools_before']} -> {s['tools_after']} tools)"]
    for c in report.changes:
        lines.append(f"  [{c.severity}] {c.tool}: {c.message}")
    return "\n".join(lines) + "\n"


def _write(path: str, text: str) -> None:
    if path == "-":
        sys.stdout.write(text)
    else:
        Path(path).write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        before = load_tools(args.before)
        after = load_tools(args.after)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    report = compare(before, after, rename_threshold=args.rename_threshold)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    try:
        if args.html:
            _write(args.html, to_html(report, args.title, Path(args.before).name, Path(args.after).name, stamp))
        if args.markdown:
            _write(args.markdown, to_markdown(report, args.title))
        if args.json:
            _write(args.json, dumps(report) + "\n")
    except OSError as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return EXIT_ERROR
    out = {"text": _text, "markdown": lambda r: to_markdown(r, args.title), "json": lambda r: dumps(r) + "\n"}.get(args.format)
    if out:
        sys.stdout.write(out(report))
    if report.count(BREAKING) or (args.fail_on_warning and report.count(WARNING)):
        return EXIT_BREAKING
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
