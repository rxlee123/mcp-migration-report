import pytest

from mcp_migration_report import BREAKING, NON_BREAKING, WARNING, compare


def kinds(report, severity=None):
    return [c.kind for c in report.changes if severity is None or c.severity == severity]


def one(report, kind):
    found = [c for c in report.changes if c.kind == kind]
    assert len(found) == 1, report.changes
    return found[0]


def test_identical_is_clean(mk):
    r = compare([mk("a", {"x": {"type": "string"}})], [mk("a", {"x": {"type": "string"}})])
    assert r.changes == [] and r.verdict == "CLEAN"


def test_tool_removed(mk):
    r = compare([mk("a"), mk("b", {"q": {"type": "integer"}}, description="Entirely different")], [mk("a")])
    c = one(r, "tool-removed")
    assert c.severity == BREAKING and c.tool == "b"


def test_tool_added(mk):
    r = compare([mk("a")], [mk("a"), mk("zz", {"k": {"type": "number"}}, description="Unrelated")])
    assert one(r, "tool-added").severity == NON_BREAKING
    assert r.verdict == NON_BREAKING


def test_rename_detected(mk):
    props = {"id": {"type": "string"}, "full": {"type": "boolean"}}
    r = compare([mk("get_user", props, ["id"], "Fetch a user by id.")], [mk("fetch_user", props, ["id"], "Fetch a user by id.")])
    c = one(r, "tool-renamed")
    assert c.severity == BREAKING and c.before == "get_user" and c.after == "fetch_user"
    assert "tool-removed" not in kinds(r) and "tool-added" not in kinds(r)


def test_rename_disabled(mk):
    props = {"id": {"type": "string"}}
    r = compare([mk("get_user", props)], [mk("fetch_user", props)], rename_threshold=2)
    assert set(kinds(r)) == {"tool-removed", "tool-added"}


def test_rename_not_detected_for_unrelated(mk):
    r = compare([mk("alpha", {"a": {"type": "string"}}, description="Sends email")],
                [mk("omega", {"z": {"type": "integer"}}, description="Resize images on disk")])
    assert "tool-renamed" not in kinds(r)


def test_renamed_tool_still_diffed(mk):
    b = mk("get_user", {"id": {"type": "string"}, "v": {"type": "boolean"}}, ["id"], "Fetch a user by id.")
    a = mk("fetch_user", {"id": {"type": "string"}, "v": {"type": "boolean"}}, ["id", "v"], "Fetch a user by id.")
    r = compare([b], [a])
    assert "parameter-became-required" in kinds(r)


def test_new_required_parameter(mk):
    r = compare([mk("a", {})], [mk("a", {"w": {"type": "string"}}, ["w"])])
    assert one(r, "required-parameter-added").severity == BREAKING


def test_new_optional_parameter(mk):
    r = compare([mk("a", {})], [mk("a", {"w": {"type": "string"}})])
    assert one(r, "optional-parameter-added").severity == NON_BREAKING


def test_parameter_became_required(mk):
    p = {"x": {"type": "string"}}
    r = compare([mk("a", p)], [mk("a", p, ["x"])])
    assert one(r, "parameter-became-required").severity == BREAKING


def test_parameter_became_optional(mk):
    p = {"x": {"type": "string"}}
    r = compare([mk("a", p, ["x"])], [mk("a", p)])
    assert one(r, "parameter-became-optional").severity == NON_BREAKING


def test_required_parameter_removed(mk):
    r = compare([mk("a", {"x": {"type": "string"}}, ["x"])], [mk("a", {})])
    assert one(r, "parameter-removed").severity == BREAKING


def test_optional_parameter_removed_is_warning(mk):
    r = compare([mk("a", {"x": {"type": "string"}})], [mk("a", {})])
    assert one(r, "optional-parameter-removed").severity == WARNING


def test_optional_parameter_removed_with_closed_schema_is_breaking(mk):
    after = mk("a", {})
    after["inputSchema"]["additionalProperties"] = False
    r = compare([mk("a", {"x": {"type": "string"}})], [after])
    assert one(r, "parameter-removed").severity == BREAKING
    assert one(r, "additional-properties-closed").severity == BREAKING


@pytest.mark.parametrize("before,after,sev,kind", [
    ("string", "integer", BREAKING, "type-narrowed"),
    (["string", "null"], "string", BREAKING, "type-narrowed"),
    ("string", ["string", "null"], NON_BREAKING, "type-widened"),
    ("integer", "number", NON_BREAKING, "type-widened"),
    ("number", "integer", BREAKING, "type-narrowed"),
])
def test_type_changes(mk, before, after, sev, kind):
    r = compare([mk("a", {"x": {"type": before}})], [mk("a", {"x": {"type": after}})])
    assert one(r, kind).severity == sev


def test_type_list_reordered_is_not_a_change(mk):
    r = compare([mk("a", {"x": {"type": ["string", "null"]}})], [mk("a", {"x": {"type": ["null", "string"]}})])
    assert r.changes == []


def test_enum_values_removed(mk):
    r = compare([mk("a", {"x": {"enum": ["a", "b"]}})], [mk("a", {"x": {"enum": ["a"]}})])
    c = one(r, "enum-values-removed")
    assert c.severity == BREAKING and "'b'" in c.message


def test_enum_values_added(mk):
    r = compare([mk("a", {"x": {"enum": ["a"]}})], [mk("a", {"x": {"enum": ["a", "b"]}})])
    assert one(r, "enum-values-added").severity == NON_BREAKING


def test_enum_introduced(mk):
    r = compare([mk("a", {"x": {"type": "string"}})], [mk("a", {"x": {"type": "string", "enum": ["a"]}})])
    assert one(r, "enum-added").severity == BREAKING


def test_enum_dropped(mk):
    r = compare([mk("a", {"x": {"type": "string", "enum": ["a"]}})], [mk("a", {"x": {"type": "string"}})])
    assert one(r, "enum-removed").severity == NON_BREAKING


def test_format_added(mk):
    r = compare([mk("a", {"d": {"type": "string"}})], [mk("a", {"d": {"type": "string", "format": "date"}})])
    assert one(r, "format-narrowed").severity == BREAKING


def test_format_changed(mk):
    r = compare([mk("a", {"d": {"type": "string", "format": "date-time"}})], [mk("a", {"d": {"type": "string", "format": "date"}})])
    assert one(r, "format-narrowed").severity == BREAKING


def test_format_relaxed(mk):
    r = compare([mk("a", {"d": {"type": "string", "format": "date"}})], [mk("a", {"d": {"type": "string"}})])
    assert one(r, "format-relaxed").severity == NON_BREAKING


@pytest.mark.parametrize("key,before,after,sev", [
    ("maximum", 100, 50, BREAKING),
    ("maximum", 50, 100, NON_BREAKING),
    ("minimum", 1, 5, BREAKING),
    ("minimum", 5, 1, NON_BREAKING),
    ("maxLength", None, 10, BREAKING),
    ("maxLength", 10, None, NON_BREAKING),
    ("minItems", 0, 1, BREAKING),
])
def test_bounds(mk, key, before, after, sev):
    bs, as_ = {"type": "integer"}, {"type": "integer"}
    if before is not None:
        bs[key] = before
    if after is not None:
        as_[key] = after
    r = compare([mk("a", {"x": bs})], [mk("a", {"x": as_})])
    assert len(r.changes) == 1 and r.changes[0].severity == sev


def test_pattern_added(mk):
    r = compare([mk("a", {"x": {"type": "string"}})], [mk("a", {"x": {"type": "string", "pattern": "^[a-z]+$"}})])
    assert one(r, "pattern-narrowed").severity == BREAKING


def test_pattern_removed(mk):
    r = compare([mk("a", {"x": {"type": "string", "pattern": "^a"}})], [mk("a", {"x": {"type": "string"}})])
    assert one(r, "pattern-relaxed").severity == NON_BREAKING


def test_default_changed(mk):
    r = compare([mk("a", {"x": {"type": "integer", "default": 1}})], [mk("a", {"x": {"type": "integer", "default": 2}})])
    assert one(r, "default-changed").severity == WARNING


def test_default_same_no_change(mk):
    p = {"x": {"type": "integer", "default": 1}}
    assert compare([mk("a", p)], [mk("a", p)]).changes == []


def test_description_change_is_warning(mk):
    r = compare([mk("a", description="Reads a file.")], [mk("a", description="Reads and deletes a file.")])
    assert one(r, "description-changed").severity == WARNING


def test_description_whitespace_ignored(mk):
    r = compare([mk("a", description="Reads  a\nfile.")], [mk("a", description="Reads a file. ")])
    assert r.changes == []


def test_parameter_description_change(mk):
    r = compare([mk("a", {"x": {"type": "string", "description": "old"}})], [mk("a", {"x": {"type": "string", "description": "new"}})])
    assert one(r, "parameter-description-changed").severity == NON_BREAKING


def test_title_change(mk):
    r = compare([mk("a", title="A")], [mk("a", title="B")])
    assert one(r, "title-changed").severity == NON_BREAKING


def test_destructive_hint_enabled_warns(mk):
    r = compare([mk("a", annotations={"destructiveHint": False})], [mk("a", annotations={"destructiveHint": True})])
    assert one(r, "annotation-changed").severity == WARNING


def test_read_only_hint_lost_warns(mk):
    r = compare([mk("a", annotations={"readOnlyHint": True})], [mk("a", annotations={"readOnlyHint": False})])
    assert one(r, "annotation-changed").severity == WARNING


def test_read_only_hint_gained_is_safe(mk):
    r = compare([mk("a")], [mk("a", annotations={"readOnlyHint": True})])
    assert one(r, "annotation-changed").severity == NON_BREAKING


def test_nested_object_property(mk):
    b = {"opts": {"type": "object", "properties": {"mode": {"enum": ["a", "b"]}}}}
    a = {"opts": {"type": "object", "properties": {"mode": {"enum": ["a"]}, "req": {"type": "string"}}, "required": ["req"]}}
    r = compare([mk("a", b)], [mk("a", a)])
    assert one(r, "enum-values-removed").path == "opts.mode"
    assert one(r, "required-parameter-added").path == "opts.req"


def test_array_items(mk):
    b = {"tags": {"type": "array", "items": {"type": ["string", "integer"]}}}
    a = {"tags": {"type": "array", "items": {"type": "string"}}}
    r = compare([mk("a", b)], [mk("a", a)])
    assert one(r, "type-narrowed").path == "tags[]"


def test_output_field_removed(mk):
    b = mk("a", outputSchema={"type": "object", "properties": {"id": {"type": "string"}, "n": {"type": "integer"}}})
    a = mk("a", outputSchema={"type": "object", "properties": {"id": {"type": "string"}}})
    assert one(compare([b], [a]), "output-field-removed").severity == BREAKING


def test_output_field_added_non_breaking(mk):
    b = mk("a", outputSchema={"type": "object", "properties": {}})
    a = mk("a", outputSchema={"type": "object", "properties": {"n": {"type": "integer"}}})
    assert one(compare([b], [a]), "output-field-added").severity == NON_BREAKING


def test_output_enum_values_added_warns(mk):
    b = mk("a", outputSchema={"type": "object", "properties": {"s": {"enum": ["ok"]}}})
    a = mk("a", outputSchema={"type": "object", "properties": {"s": {"enum": ["ok", "partial"]}}})
    assert one(compare([b], [a]), "enum-values-added").severity == WARNING


def test_output_type_widened_is_breaking(mk):
    b = mk("a", outputSchema={"type": "object", "properties": {"n": {"type": "integer"}}})
    a = mk("a", outputSchema={"type": "object", "properties": {"n": {"type": ["integer", "null"]}}})
    assert one(compare([b], [a]), "output-type-widened").severity == BREAKING


def test_output_schema_removed_warns(mk):
    b = mk("a", outputSchema={"type": "object", "properties": {}})
    assert one(compare([b], [mk("a")]), "output-schema-removed").severity == WARNING


def test_output_schema_added(mk):
    a = mk("a", outputSchema={"type": "object", "properties": {}})
    assert one(compare([mk("a")], [a]), "output-schema-added").severity == NON_BREAKING


def test_missing_input_schema_tolerated():
    r = compare([{"name": "a"}], [{"name": "a", "inputSchema": {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}}])
    assert one(r, "required-parameter-added").severity == BREAKING


def test_sorted_by_severity(mk):
    r = compare([mk("a", {"x": {"type": "string"}}), mk("b", description="one")],
                [mk("a", {"y": {"type": "string"}}, ["y"]), mk("b", description="two"), mk("c", {"q": {"type": "boolean"}}, description="zzz")])
    sevs = [c.severity for c in r.changes]
    order = {BREAKING: 0, WARNING: 1, NON_BREAKING: 2}
    assert sevs == sorted(sevs, key=order.get)


def test_every_actionable_change_has_action(examples):
    from mcp_migration_report import load_tools
    r = compare(load_tools(examples / "before-tools.json"), load_tools(examples / "after-tools.json"))
    assert r.checklist and all(c.action for c in r.checklist)


def test_example_expected_findings(examples):
    from mcp_migration_report import load_tools
    r = compare(load_tools(examples / "before-tools.json"), load_tools(examples / "after-tools.json"))
    found = {(c.tool, c.kind) for c in r.changes}
    for expected in [
        ("export_csv", "tool-removed"),
        ("get_issue", "tool-renamed"),
        ("search_issues", "required-parameter-added"),
        ("search_issues", "enum-values-removed"),
        ("create_issue", "parameter-became-required"),
        ("create_issue", "output-field-removed"),
        ("close_issue", "annotation-changed"),
        ("add_comment", "tool-added"),
    ]:
        assert expected in found
    assert r.verdict == BREAKING and r.count(BREAKING) >= 10


def test_summary_and_to_dict(mk):
    r = compare([mk("a")], [mk("a"), mk("b", {"z": {"type": "null"}}, description="other")])
    d = r.to_dict()
    assert d["summary"] == {"verdict": NON_BREAKING, "tools_before": 1, "tools_after": 2, "breaking": 0, "warning": 0, "non_breaking": 1, "total": 1}
    assert d["changes"][0]["kind"] == "tool-added"
