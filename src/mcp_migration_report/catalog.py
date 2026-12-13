"""Tool discovery metadata for a client upgrading its search integration."""

_SEARCH = {"type": "object", "properties": {"query": {"type": "string"}}}
_BEFORE = [
    {"name": "search", "inputSchema": _SEARCH},
    {"name": "list_recent", "inputSchema": {"type": "object"}},
]
_AFTER = [{"name": "search", "inputSchema": {**_SEARCH, "required": ["query"]}}]


def _manifest(description, tools):
    return {
        "type": ["object", "array"],
        "description": description + " Supply a tools/list result, JSON-RPC response or raw tool array.",
        "examples": [{"tools": tools}, tools],
    }


def _tool(name, description):
    return {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {
                "before": _manifest("Current version used by the client.", _BEFORE),
                "after": _manifest("Target version the client is upgrading to.", _AFTER),
                "rename_threshold": {
                    "type": "number",
                    "description": "Minimum similarity on a 0–1 scale to pair removed and added tools "
                                   "as possible renames (default 0.75). Higher values require closer matches.",
                    "examples": [0.75],
                },
            },
            "required": ["before", "after"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False,
                        "idempotentHint": True, "openWorldHint": False},
    }


TOOLS = [
    _tool("diff_mcp_manifests",
          "Review release compatibility or gate a change in CI. Returns summary with verdict, "
          "before_tools, after_tools and all changes, including breaking changes, warnings and "
          "non-breaking updates. Use generate_migration_checklist for client upgrade steps."),
    _tool("generate_migration_checklist",
          "Plan a client upgrade from before to after. Returns {summary, checklist} with breaking "
          "changes and warnings in severity order. Follow each item's action to update callers. "
          "Use diff_mcp_manifests for the full report including non-breaking changes."),
]
