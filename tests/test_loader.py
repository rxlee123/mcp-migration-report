import json

import pytest

from mcp_migration_report import InputError, extract_tools, load_tools


def test_bare_list():
    assert extract_tools([{"name": "a"}])[0]["name"] == "a"


def test_tools_result():
    assert [t["name"] for t in extract_tools({"tools": [{"name": "a"}, {"name": "b"}]})] == ["a", "b"]


def test_jsonrpc_response():
    assert extract_tools({"jsonrpc": "2.0", "id": 1, "result": {"tools": [{"name": "x"}]}})[0]["name"] == "x"


def test_agent_ci_manifest_snapshot():
    data = {"manifest": {"tools": [{"name": "lint"}]}, "baseline": {"tools": []}}
    assert extract_tools(data)[0]["name"] == "lint"


def test_empty_list_ok():
    assert extract_tools({"tools": []}) == []


@pytest.mark.parametrize("bad", [{"foo": 1}, "x", 3, {"tools": {"a": 1}}])
def test_bad_shapes(bad):
    with pytest.raises(InputError):
        extract_tools(bad)


def test_non_object_tool():
    with pytest.raises(InputError, match=r"tools\[0\]"):
        extract_tools([1])


def test_missing_name():
    with pytest.raises(InputError, match="name"):
        extract_tools([{"description": "x"}])


def test_duplicate_name():
    with pytest.raises(InputError, match="duplicate"):
        extract_tools([{"name": "a"}, {"name": "a"}])


def test_load_file(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"tools": [{"name": "a"}]}))
    assert load_tools(p)[0]["name"] == "a"


def test_load_invalid_json(tmp_path):
    p = tmp_path / "t.json"
    p.write_text("{nope")
    with pytest.raises(InputError, match="invalid JSON"):
        load_tools(p)


def test_load_missing_file(tmp_path):
    with pytest.raises(InputError, match="cannot read"):
        load_tools(tmp_path / "missing.json")


def test_examples_load(examples):
    assert len(load_tools(examples / "before-tools.json")) == 6
    assert len(load_tools(examples / "after-tools.json")) == 6
