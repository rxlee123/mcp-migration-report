"""Compare two MCP tool lists and classify every change by client impact."""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

BREAKING = "BREAKING"
WARNING = "WARNING"
NON_BREAKING = "NON-BREAKING"
SEVERITIES = (BREAKING, WARNING, NON_BREAKING)
_RANK = {BREAKING: 0, WARNING: 1, NON_BREAKING: 2}

# Lower bounds: a larger value narrows. Upper bounds: a smaller value narrows.
_LOWER_BOUNDS = ("minimum", "exclusiveMinimum", "minLength", "minItems", "minProperties")
_UPPER_BOUNDS = ("maximum", "exclusiveMaximum", "maxLength", "maxItems", "maxProperties")


@dataclass(frozen=True)
class Change:
    severity: str
    kind: str
    tool: str
    message: str
    path: str = ""
    before: Any = None
    after: Any = None
    action: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Report:
    before_tools: list[str]
    after_tools: list[str]
    changes: list[Change] = field(default_factory=list)

    def count(self, severity: str) -> int:
        return sum(1 for c in self.changes if c.severity == severity)

    @property
    def breaking(self) -> list[Change]:
        return [c for c in self.changes if c.severity == BREAKING]

    @property
    def warnings(self) -> list[Change]:
        return [c for c in self.changes if c.severity == WARNING]

    @property
    def verdict(self) -> str:
        if self.count(BREAKING):
            return BREAKING
        if self.count(WARNING):
            return WARNING
        return "CLEAN" if not self.changes else NON_BREAKING

    @property
    def checklist(self) -> list[Change]:
        """Changes a client maintainer must act on, most severe first."""
        return [c for c in self.changes if c.severity in (BREAKING, WARNING)]

    def summary(self) -> dict:
        return {
            "verdict": self.verdict,
            "tools_before": len(self.before_tools),
            "tools_after": len(self.after_tools),
            "breaking": self.count(BREAKING),
            "warning": self.count(WARNING),
            "non_breaking": self.count(NON_BREAKING),
            "total": len(self.changes),
        }

    def to_dict(self) -> dict:
        return {
            "summary": self.summary(),
            "before_tools": self.before_tools,
            "after_tools": self.after_tools,
            "changes": [c.to_dict() for c in self.changes],
        }


def _norm_text(value: Any) -> str:
    return re.sub(r"\s+", " ", value).strip() if isinstance(value, str) else ""


def _types(schema: dict) -> set[str] | None:
    t = schema.get("type")
    if t is None:
        return None
    types = set(t) if isinstance(t, list) else {t}
    if "number" in types:
        types.add("integer")  # every integer is a number
    return types


def _type_label(schema: dict) -> Any:
    return schema.get("type")


def _props(schema: Any) -> dict:
    if not isinstance(schema, dict):
        return {}
    props = schema.get("properties")
    return props if isinstance(props, dict) else {}


def _required(schema: Any) -> set[str]:
    if not isinstance(schema, dict):
        return set()
    req = schema.get("required")
    return {r for r in req if isinstance(r, str)} if isinstance(req, list) else set()


def _schema(tool: dict, key: str = "inputSchema") -> dict:
    s = tool.get(key)
    return s if isinstance(s, dict) else {}


def _signature(tool: dict) -> tuple:
    s = _schema(tool)
    return (tuple(sorted(_props(s))), tuple(sorted(_required(s))))


def _similarity(a: dict, b: dict) -> float:
    """Score 0..1 for how likely ``b`` is a renamed ``a``."""
    sa, sb = _signature(a), _signature(b)
    pa, pb = set(sa[0]), set(sb[0])
    if pa or pb:
        schema_score = len(pa & pb) / len(pa | pb)
    else:
        schema_score = 1.0
    desc = difflib.SequenceMatcher(None, _norm_text(a.get("description")), _norm_text(b.get("description"))).ratio()
    name = difflib.SequenceMatcher(None, a.get("name", ""), b.get("name", "")).ratio()
    return 0.5 * schema_score + 0.3 * desc + 0.2 * name


def _detect_renames(removed: dict[str, dict], added: dict[str, dict], threshold: float) -> list[tuple[str, str]]:
    scored = []
    for old, a in removed.items():
        for new, b in added.items():
            score = _similarity(a, b)
            if score >= threshold:
                scored.append((score, old, new))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    pairs, used_old, used_new = [], set(), set()
    for _, old, new in scored:
        if old not in used_old and new not in used_new:
            pairs.append((old, new))
            used_old.add(old)
            used_new.add(new)
    return sorted(pairs)


class _Differ:
    def __init__(self, tool: str, changes: list[Change]):
        self.tool = tool
        self.changes = changes

    def add(self, severity: str, kind: str, message: str, path: str = "", before: Any = None, after: Any = None, action: str = "") -> None:
        self.changes.append(Change(severity, kind, self.tool, message, path, before, after, action))

    def schema(self, before: dict, after: dict, path: str, is_input: bool = True) -> None:
        """Compare two schemas. ``is_input`` flips direction for output schemas."""
        self._type(before, after, path, is_input)
        self._enum(before, after, path, is_input)
        self._format(before, after, path, is_input)
        self._bounds(before, after, path, is_input)
        self._pattern(before, after, path, is_input)
        self._default(before, after, path, is_input)
        self._additional(before, after, path, is_input)
        self._properties(before, after, path, is_input)
        bi, ai = before.get("items"), after.get("items")
        if isinstance(bi, dict) and isinstance(ai, dict):
            self.schema(bi, ai, f"{path}[]", is_input)

    def _label(self, path: str, is_input: bool = True) -> str:
        if is_input:
            return f"parameter '{path}'" if path else "input schema"
        return f"output field '{path}'" if path else "output schema"

    def _type(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        bt, at = _types(b), _types(a)
        if bt == at:
            return
        label = self._label(path, is_input)
        before, after = _type_label(b), _type_label(a)
        if at is not None and (bt is None or not bt <= at):
            if is_input:
                self.add(BREAKING, "type-narrowed", f"{label} type narrowed from {before!r} to {after!r}", path, before, after,
                         f"Send {self.tool}.{path or 'arguments'} as {after!r}; other types previously allowed by {before!r} are now rejected.")
            else:
                self.add(WARNING, "output-type-changed", f"{label} type changed from {before!r} to {after!r}", path, before, after,
                         f"Update parsing of {self.tool} output field '{path}' to accept {after!r}.")
        elif bt is not None and (at is None or not at <= bt):
            if is_input:
                self.add(NON_BREAKING, "type-widened", f"{label} type widened from {before!r} to {after!r}", path, before, after)
            else:
                self.add(BREAKING, "output-type-widened", f"{label} may now be {after!r} (was {before!r})", path, before, after,
                         f"Handle the new {after!r} values in {self.tool} output field '{path}'.")

    def _enum(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        be, ae = b.get("enum"), a.get("enum")
        if be == ae:
            return
        label = self._label(path, is_input)
        if isinstance(ae, list) and not isinstance(be, list):
            sev = BREAKING if is_input else NON_BREAKING
            self.add(sev, "enum-added", f"{label} is now restricted to {ae!r}", path, None, ae,
                     f"Only send one of {ae!r} for {self.tool}.{path}." if is_input else "")
            return
        if isinstance(be, list) and not isinstance(ae, list):
            sev = NON_BREAKING if is_input else WARNING
            self.add(sev, "enum-removed", f"{label} is no longer restricted to {be!r}", path, be, None,
                     "" if is_input else f"Handle arbitrary values in {self.tool} output field '{path}'.")
            return
        if not (isinstance(be, list) and isinstance(ae, list)):
            return
        gone = [v for v in be if v not in ae]
        new = [v for v in ae if v not in be]
        if gone:
            sev = BREAKING if is_input else NON_BREAKING
            self.add(sev, "enum-values-removed", f"{label} enum values removed: {gone!r}", path, be, ae,
                     f"Stop sending {gone!r} for {self.tool}.{path}; allowed values are {ae!r}." if is_input else "")
        if new:
            sev = NON_BREAKING if is_input else WARNING
            self.add(sev, "enum-values-added", f"{label} enum values added: {new!r}", path, be, ae,
                     "" if is_input else f"Handle new values {new!r} in {self.tool} output field '{path}'.")

    def _format(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        bf, af = b.get("format"), a.get("format")
        if bf == af:
            return
        label = self._label(path, is_input)
        if af is not None:
            sev = BREAKING if is_input else WARNING
            what = f"format changed from {bf!r} to {af!r}" if bf is not None else f"must now use format {af!r}"
            self.add(sev, "format-narrowed", f"{label} {what}", path, bf, af,
                     f"Ensure {self.tool}.{path} values are valid '{af}' strings." if is_input else f"Re-check parsing of {self.tool} output field '{path}' ({af}).")
        else:
            self.add(NON_BREAKING, "format-relaxed", f"{label} no longer requires format {bf!r}", path, bf, None)

    def _bounds(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        label = self._label(path, is_input)
        for key in _LOWER_BOUNDS + _UPPER_BOUNDS:
            bv, av = b.get(key), a.get(key)
            if bv == av or isinstance(bv, bool) or isinstance(av, bool):
                continue
            if not all(v is None or isinstance(v, (int, float)) for v in (bv, av)):
                continue
            lower = key in _LOWER_BOUNDS
            if av is None:
                narrowed = False
            elif bv is None:
                narrowed = True
            else:
                narrowed = av > bv if lower else av < bv
            if narrowed and is_input:
                msg = f"{label} {key} tightened from {bv!r} to {av!r}" if bv is not None else f"{label} now has {key}={av!r}"
                self.add(BREAKING, "constraint-narrowed", msg, path, bv, av,
                         f"Keep {self.tool}.{path} within {key}={av!r}.")
            else:
                self.add(NON_BREAKING, "constraint-relaxed" if not narrowed else "output-constraint-narrowed",
                         f"{label} {key} changed from {bv!r} to {av!r}", path, bv, av)

    def _pattern(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        bp, ap = b.get("pattern"), a.get("pattern")
        if bp == ap:
            return
        label = self._label(path, is_input)
        if ap is not None and is_input:
            what = f"pattern changed from {bp!r} to {ap!r}" if bp is not None else f"must now match pattern {ap!r}"
            self.add(BREAKING, "pattern-narrowed", f"{label} {what}", path, bp, ap,
                     f"Validate {self.tool}.{path} against /{ap}/ before calling.")
        else:
            self.add(NON_BREAKING, "pattern-relaxed", f"{label} pattern changed from {bp!r} to {ap!r}", path, bp, ap)

    def _default(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        if "default" not in b and "default" not in a:
            return
        bd, ad = b.get("default"), a.get("default")
        if "default" in b and "default" in a and bd == ad:
            return
        label = self._label(path, is_input)
        self.add(WARNING, "default-changed", f"{label} default changed from {bd!r} to {ad!r}", path, bd, ad,
                 f"Pass {self.tool}.{path} explicitly if you relied on the old default {bd!r}.")

    def _additional(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        ba, aa = b.get("additionalProperties", True), a.get("additionalProperties", True)
        if ba is not False and aa is False and is_input:
            self.add(BREAKING, "additional-properties-closed", f"{self._label(path, is_input)} no longer accepts unknown properties", path, ba, aa,
                     f"Remove any undocumented arguments sent to {self.tool}{'.' + path if path else ''}.")

    def _properties(self, b: dict, a: dict, path: str, is_input: bool) -> None:
        bprops, aprops = _props(b), _props(a)
        breq, areq = _required(b), _required(a)
        closed = a.get("additionalProperties") is False
        prefix = f"{path}." if path else ""
        for name in sorted(set(bprops) - set(aprops)):
            p = prefix + name
            if not is_input:
                self.add(BREAKING, "output-field-removed", f"output field '{p}' was removed", p, bprops[name], None,
                         f"Stop reading '{p}' from {self.tool} output.")
            elif name in breq or closed:
                why = f"required parameter '{p}' was removed" if name in breq else f"parameter '{p}' was removed and unknown properties are rejected"
                self.add(BREAKING, "parameter-removed", why, p, bprops[name], None,
                         f"Stop sending '{p}' to {self.tool}.")
            else:
                self.add(WARNING, "optional-parameter-removed", f"optional parameter '{p}' was removed and will be ignored or rejected", p,
                         bprops[name], None, f"Stop sending '{p}' to {self.tool}; check whether its behaviour moved elsewhere.")
        for name in sorted(set(aprops) - set(bprops)):
            p = prefix + name
            if is_input and name in areq:
                self.add(BREAKING, "required-parameter-added", f"new required parameter '{p}'", p, None, aprops[name],
                         f"Send '{p}' ({_type_label(aprops[name]) or 'any'}) on every {self.tool} call.")
            else:
                kind = "optional-parameter-added" if is_input else "output-field-added"
                what = f"new optional parameter '{p}'" if is_input else f"new output field '{p}'"
                self.add(NON_BREAKING, kind, what, p, None, aprops[name])
        for name in sorted(set(bprops) & set(aprops)):
            p = prefix + name
            if is_input:
                if name in areq and name not in breq:
                    self.add(BREAKING, "parameter-became-required", f"parameter '{p}' became required", p, "optional", "required",
                             f"Always send '{p}' to {self.tool}.")
                elif name in breq and name not in areq:
                    self.add(NON_BREAKING, "parameter-became-optional", f"parameter '{p}' became optional", p, "required", "optional")
            elif name in breq and name not in areq:
                self.add(WARNING, "output-field-optional", f"output field '{p}' may now be absent", p, "required", "optional",
                         f"Handle a missing '{p}' in {self.tool} output.")
            bp, ap = bprops[name], aprops[name]
            if isinstance(bp, dict) and isinstance(ap, dict):
                bdesc, adesc = _norm_text(bp.get("description")), _norm_text(ap.get("description"))
                if bdesc != adesc:
                    self.add(NON_BREAKING, "parameter-description-changed", f"parameter '{p}' description changed", p,
                             bp.get("description"), ap.get("description"))
                self.schema(bp, ap, p, is_input)


def _annotations(tool: dict) -> dict:
    a = tool.get("annotations")
    return a if isinstance(a, dict) else {}


def compare(before: list[dict], after: list[dict], rename_threshold: float = 0.75) -> Report:
    """Compare two tool lists and return a :class:`Report` sorted by severity."""
    b = {t["name"]: t for t in before}
    a = {t["name"]: t for t in after}
    report = Report(sorted(b), sorted(a))
    changes = report.changes

    removed = {n: b[n] for n in b if n not in a}
    added = {n: a[n] for n in a if n not in b}
    renames = _detect_renames(removed, added, rename_threshold) if rename_threshold <= 1 else []
    for old, new in renames:
        changes.append(Change(BREAKING, "tool-renamed", old, f"tool '{old}' appears to be renamed to '{new}'", "", old, new,
                              f"Replace calls to '{old}' with '{new}' and re-check its parameters."))
        removed.pop(old)
        added.pop(new)
        _compare_tool(old, b[old], a[new], changes)
    for name in sorted(removed):
        changes.append(Change(BREAKING, "tool-removed", name, f"tool '{name}' was removed", "", name, None,
                              f"Remove or replace every call to '{name}'."))
    for name in sorted(added):
        changes.append(Change(NON_BREAKING, "tool-added", name, f"tool '{name}' was added", "", None, name))
    for name in sorted(set(a) & set(b)):
        _compare_tool(name, b[name], a[name], changes)

    changes.sort(key=lambda c: (_RANK[c.severity], c.tool, c.path, c.kind))
    return report


def _compare_tool(name: str, bt: dict, at: dict, changes: list[Change]) -> None:
    d = _Differ(name, changes)
    bdesc, adesc = _norm_text(bt.get("description")), _norm_text(at.get("description"))
    if bdesc != adesc:
        d.add(WARNING, "description-changed", f"tool '{name}' description changed (possible behaviour change)", "",
              bt.get("description"), at.get("description"), f"Review the new description of '{name}' and confirm prompts still match its behaviour.")
    if bt.get("title") != at.get("title"):
        d.add(NON_BREAKING, "title-changed", f"tool '{name}' title changed", "", bt.get("title"), at.get("title"))
    ba, aa = _annotations(bt), _annotations(at)
    for hint, risky in (("readOnlyHint", False), ("destructiveHint", True), ("idempotentHint", False), ("openWorldHint", True)):
        if ba.get(hint) != aa.get(hint) and hint in aa:
            sev = WARNING if aa.get(hint) is risky else NON_BREAKING
            d.add(sev, "annotation-changed", f"tool '{name}' {hint} changed from {ba.get(hint)!r} to {aa.get(hint)!r}", "",
                  ba.get(hint), aa.get(hint), f"Re-approve '{name}': its {hint} is now {aa.get(hint)!r}." if sev == WARNING else "")
    d.schema(_schema(bt), _schema(at), "", True)
    bo, ao = _schema(bt, "outputSchema"), _schema(at, "outputSchema")
    if bo and not ao:
        d.add(WARNING, "output-schema-removed", f"tool '{name}' no longer declares an outputSchema", "", None, None,
              f"Stop relying on structured output from '{name}'.")
    elif bo and ao:
        d.schema(bo, ao, "", False)
    elif ao and not bo:
        d.add(NON_BREAKING, "output-schema-added", f"tool '{name}' now declares an outputSchema", "", None, None)


def dumps(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2, sort_keys=False, default=str)
