from mcp_migration_report.mcp import TOOLS, _result


def test_wrapped_and_raw_manifest_examples():
    reports = {}
    for tool in TOOLS:
        props = tool["inputSchema"]["properties"]
        wrapped, raw = [
            _result(tool["name"], {
                key: value["examples"][index] for key, value in props.items()
            })["structuredContent"]
            for index in (0, -1)
        ]
        assert wrapped == raw
        assert wrapped["summary"]["breaking"] == 2
        reports[tool["name"]] = wrapped

    checklist = reports["generate_migration_checklist"]["checklist"]
    assert checklist == reports["diff_mcp_manifests"]["changes"]
    assert all(item["action"] for item in checklist)
