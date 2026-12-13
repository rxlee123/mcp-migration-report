import re
from html.parser import HTMLParser

from mcp_migration_report import compare, load_tools
from mcp_migration_report.render import SERVER_URL, STUDIO_URL, SUITE_URL, to_html, to_markdown


def example_report(examples):
    return compare(load_tools(examples / "before-tools.json"), load_tools(examples / "after-tools.json"))


class Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def parse(text):
    p = Collect()
    p.feed(text)
    return p.tags


def test_html_is_document(examples):
    out = to_html(example_report(examples))
    assert out.startswith("<!doctype html>") and out.rstrip().endswith("</html>")


def test_html_no_external_resources(examples):
    tags = parse(to_html(example_report(examples)))
    for tag, attrs in tags:
        if tag in ("script", "img", "link", "iframe"):
            assert not attrs.get("src") and not attrs.get("href"), (tag, attrs)
    assert "@import" not in to_html(example_report(examples))


def test_html_footer_links(examples):
    out = to_html(example_report(examples))
    for url in (SUITE_URL, STUDIO_URL, SERVER_URL):
        assert f'href="{url}"' in out


def test_html_kpis(examples):
    r = example_report(examples)
    out = to_html(r)
    s = r.summary()
    assert f'<div class="kpi BREAKING"><b>{s["breaking"]}</b>' in out
    assert f'<div class="kpi WARNING"><b>{s["warning"]}</b>' in out


def test_html_rows_match_changes(examples):
    r = example_report(examples)
    out = to_html(r)
    assert len(re.findall(r"<tr data-severity=", out)) == len(r.changes)


def test_html_checklist_items(examples):
    r = example_report(examples)
    tags = parse(to_html(r))
    boxes = [a for t, a in tags if t == "input" and a.get("type") == "checkbox"]
    assert len(boxes) == len(r.checklist)
    assert len({b["id"] for b in boxes}) == len(boxes)


def test_html_has_dark_mode_and_print(examples):
    out = to_html(example_report(examples))
    assert "prefers-color-scheme:dark" in out and "@media print" in out


def test_html_escapes_untrusted_values(mk):
    evil = '<script>alert(1)</script>'
    r = compare([mk("a", description="x")], [mk("a", description=evil)])
    out = to_html(r, title='"><img src=x>')
    assert "<script>alert(1)" not in out
    assert '<img src=x>' not in out


def test_html_clean_report(mk):
    out = to_html(compare([mk("a")], [mk("a")]))
    assert "Verdict: CLEAN" in out and "No differences found" in out and 'type="checkbox"' not in out


def test_html_report_id_stable(examples):
    a, b = to_html(example_report(examples)), to_html(example_report(examples))
    assert a == b


def test_markdown_summary(examples):
    r = example_report(examples)
    md = to_markdown(r)
    s = r.summary()
    assert md.startswith("## 🔴 MCP migration report")
    assert f"| {s['tools_before']} | {s['tools_after']} | {s['breaking']} | {s['warning']} | {s['non_breaking']} |" in md


def test_markdown_checklist(examples):
    r = example_report(examples)
    md = to_markdown(r)
    assert md.count("- [ ] ") == len(r.checklist)


def test_markdown_escapes_pipes(mk):
    r = compare([mk("a", description="a|b")], [mk("a", description="c|d")])
    md = to_markdown(r)
    assert "a\\|b" in md and "c\\|d" in md


def test_markdown_truncates(examples):
    md = to_markdown(example_report(examples), max_rows=3)
    assert "more changes omitted" in md


def test_markdown_clean(mk):
    md = to_markdown(compare([mk("a")], [mk("a")]))
    assert "CLEAN" in md and "Upgrade checklist" not in md


def test_sample_report_in_repo_is_current(examples):
    sample = (examples / "sample-migration-report.html").read_text(encoding="utf-8")
    r = example_report(examples)
    assert "Verdict: BREAKING" in sample
    assert len(re.findall(r"<tr data-severity=", sample)) == len(r.changes)
