# Install mcp-migration-report

Offline MCP tools/list compatibility diff and migration checklist server. The local stdio server requires no API keys.

## Run with Docker

With Docker running and access to GHCR, start the server with the following command.

```bash
docker run -i --rm ghcr.io/rxlee123/mcp-migration-report:1.0.5
```

For an MCP client, skip the manual start. Merge the entry into your existing settings and restart the client. The client launches Docker and sends JSON-RPC over stdio.

## Claude Desktop, Cursor and Cline

Use `claude_desktop_config.json` for Claude Desktop, `.cursor/mcp.json` for Cursor or `cline_mcp_settings.json` for Cline.

```json
{
  "mcpServers": {
    "mcp-migration-report": {
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "ghcr.io/rxlee123/mcp-migration-report:1.0.5"
      ]
    }
  }
}
```

## VS Code

Save the server in `.vscode/mcp.json` and start it from the MCP server list.

```json
{
  "servers": {
    "mcp-migration-report": {
      "type": "stdio",
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "ghcr.io/rxlee123/mcp-migration-report:1.0.5"
      ]
    }
  }
}
```

## Run from source

From the repository root with Python 3.10+ in a virtual environment, run the following commands.

```bash
python -m pip install .
mcp-migration-mcp
```

## Verify discovery

The client's tool list should include `diff_mcp_manifests`, `generate_migration_checklist`.
