import json
import subprocess
import sys


def test_stdio_tools_list_and_diff():
    old = [{"name": "fetch", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}}]
    new = [{"name": "fetch", "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "space": {"type": "string"}}, "required": ["space"]}}]
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "diff_mcp_manifests", "arguments": {"before": old, "after": new}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "generate_migration_checklist", "arguments": {"before": old, "after": new}}},
    ]
    proc = subprocess.run([sys.executable, "-m", "mcp_migration_report.mcp"], input="\n".join(map(json.dumps, requests)) + "\n", text=True, capture_output=True)
    assert proc.returncode == 0
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert len(replies) == 4
    init = replies[0]['result']
    assert init['protocolVersion'] == '2025-06-18'
    assert init['capabilities']['tools']['listChanged'] is False
    assert init['serverInfo']['version'] == '1.0.4'
    for reply in replies[2:]:
        result = reply['result']
        assert result['isError'] is False
        assert isinstance(result['structuredContent'], dict)
        assert result['structuredContent'] == json.loads(result['content'][0]['text'])
    assert {tool["name"] for tool in replies[1]["result"]["tools"]} == {"diff_mcp_manifests", "generate_migration_checklist"}
    assert replies[2]["result"]["structuredContent"]["summary"]["breaking"] == 1
    assert replies[3]["result"]["structuredContent"]["checklist"][0]["kind"] == "required-parameter-added"
