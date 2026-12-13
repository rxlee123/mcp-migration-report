"""Load MCP ``tools/list`` exports in the shapes people actually save them."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class InputError(ValueError):
    """Raised when an input file is not a recognisable MCP tools export."""


def extract_tools(data: Any, source: str = "input") -> list[dict]:
    """Return the list of tool definitions from a parsed export.

    Accepted shapes:

    * ``[{...tool...}, ...]`` - a bare list of tools
    * ``{"tools": [...]}`` - a ``tools/list`` result
    * ``{"result": {"tools": [...]}}`` - a full JSON-RPC response
    * ``{"manifest": ...}`` - an ``agent-ci-mcp-server`` ``lint_mcp_manifest`` snapshot
    """
    if isinstance(data, dict):
        if "result" in data and isinstance(data["result"], dict):
            return extract_tools(data["result"], source)
        if "manifest" in data:
            return extract_tools(data["manifest"], source)
        if "tools" in data:
            data = data["tools"]
        else:
            raise InputError(f"{source}: expected a 'tools' array, a JSON-RPC 'result' or a 'manifest'")
    if not isinstance(data, list):
        raise InputError(f"{source}: tools must be a JSON array")
    tools: list[dict] = []
    seen: set[str] = set()
    for i, tool in enumerate(data):
        if not isinstance(tool, dict):
            raise InputError(f"{source}: tools[{i}] must be an object")
        name = tool.get("name")
        if not isinstance(name, str) or not name:
            raise InputError(f"{source}: tools[{i}] is missing a string 'name'")
        if name in seen:
            raise InputError(f"{source}: duplicate tool name '{name}'")
        seen.add(name)
        tools.append(tool)
    return tools


def load_tools(path: str | Path) -> list[dict]:
    """Read and parse a tools export from ``path``."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"{p}: cannot read file ({exc.strerror or exc})") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"{p}: invalid JSON at line {exc.lineno} column {exc.colno}: {exc.msg}") from exc
    return extract_tools(data, str(p))
