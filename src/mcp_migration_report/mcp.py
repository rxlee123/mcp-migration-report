"""Minimal stdio JSON-RPC MCP server; deliberately uses only the stdlib."""
from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .diff import compare
from .loader import extract_tools

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")

TOOLS = [
    {"name": "diff_mcp_manifests", "description": "Compare two MCP tools/list manifests and classify compatibility changes.",
     "inputSchema": {"type": "object", "properties": {"before": {"type": ["object", "array"], "description": "Old manifest, tools/list result, or array of tool definitions."}, "after": {"type": ["object", "array"], "description": "New manifest, tools/list result, or array of tool definitions."}, "rename_threshold": {"type": "number", "description": "Rename similarity threshold (default 0.75)."}}, "required": ["before", "after"], "additionalProperties": False}, "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}},
    {"name": "generate_migration_checklist", "description": "Generate an actionable checklist from two MCP tools/list manifests.",
     "inputSchema": {"type": "object", "properties": {"before": {"type": ["object", "array"], "description": "Old manifest, tools/list result, or array of tool definitions."}, "after": {"type": ["object", "array"], "description": "New manifest, tools/list result, or array of tool definitions."}, "rename_threshold": {"type": "number", "description": "Rename similarity threshold from 0 to 1 (default 0.75)."}}, "required": ["before", "after"], "additionalProperties": False}, "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}},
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
        requested = params.get("protocolVersion")
        return {"jsonrpc": "2.0", "id": ident, "result": {
            "protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[0],
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "mcp-migration-report", "version": __version__},
        }}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": ident, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        if name not in [t["name"] for t in TOOLS]:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": "Unknown tool"}}
        try:
            return {"jsonrpc": "2.0", "id": ident, "result": _result(name, params.get("arguments") or {})}
        except Exception as exc:
            data = {"error": str(exc)}
            return {"jsonrpc": "2.0", "id": ident, "result": {
                "content": [{"type": "text", "text": json.dumps(data)}],
                "structuredContent": data, "isError": True,
            }}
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
