"""Minimal stdio JSON-RPC MCP server; deliberately uses only the stdlib."""
from __future__ import annotations

import json
import sys
from typing import Any

from .diff import compare
from .loader import extract_tools

PROTOCOL_VERSION = "2025-06-18"

TOOLS = [
    {"name": "diff_mcp_manifests", "description": "Compare two MCP tools/list manifests and classify compatibility changes.",
     "inputSchema": {"type": "object", "properties": {"before": {"type": "object", "description": "Old manifest, tools/list result, or array."}, "after": {"type": "object", "description": "New manifest, tools/list result, or array."}, "rename_threshold": {"type": "number", "description": "Rename similarity threshold (default 0.75)."}}, "required": ["before", "after"]}},
    {"name": "generate_migration_checklist", "description": "Generate an actionable checklist from two MCP tools/list manifests.",
     "inputSchema": {"type": "object", "properties": {"before": {"type": "object"}, "after": {"type": "object"}, "rename_threshold": {"type": "number"}}, "required": ["before", "after"]}},
]


def _result(name: str, args: dict[str, Any]) -> dict[str, Any]:
    before = extract_tools(args["before"])
    after = extract_tools(args["after"])
    report = compare(before, after, float(args.get("rename_threshold", 0.75)))
    if name == "generate_migration_checklist":
        data = {"summary": report.summary(), "checklist": [c.to_dict() for c in report.checklist]}
    else:
        data = report.to_dict()
    return {"content": [{"type": "text", "text": json.dumps(data, indent=2)}], "structuredContent": data, "isError": False}


def _reply(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    if method is None:
        return None
    ident = message.get("id")
    params = message.get("params") or {}
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": ident, "result": {"protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION), "capabilities": {"tools": {}}, "serverInfo": {"name": "mcp-migration-report", "version": "1.0.1"}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": ident, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            name = params["name"]
            if name not in {t["name"] for t in TOOLS}:
                raise ValueError(f"Unknown tool: {name}")
            return {"jsonrpc": "2.0", "id": ident, "result": _result(name, params.get("arguments") or {})}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True}}
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        try:
            request = json.loads(line)
            response = _reply(request)
        except Exception as exc:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        if response is not None:
            sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
