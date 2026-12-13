import json
import os
import subprocess
import sys

import pytest

from mcp_migration_report.cli import EXIT_BREAKING, EXIT_ERROR, EXIT_OK, main


SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
ENV = {**os.environ, "PYTHONPATH": SRC + os.pathsep + os.environ.get("PYTHONPATH", "")}


@pytest.fixture
def files(examples):
    return str(examples / "before-tools.json"), str(examples / "after-tools.json")


def write(tmp_path, name, tools):
    p = tmp_path / name
    p.write_text(json.dumps({"tools": tools}))
    return str(p)


def test_same_file_exit_0(files, capsys):
    assert main([files[0], files[0]]) == EXIT_OK
    assert capsys.readouterr().out.startswith("CLEAN")


def test_breaking_exit_2(files, capsys):
    assert main(list(files)) == EXIT_BREAKING
    assert capsys.readouterr().out.startswith("BREAKING")


def test_non_breaking_exit_0(tmp_path, mk):
    b = write(tmp_path, "b.json", [mk("a")])
    a = write(tmp_path, "a.json", [mk("a", {"x": {"type": "string"}})])
    assert main([b, a, "--format", "none"]) == EXIT_OK


def test_warning_exit_0_by_default(tmp_path, mk):
    b = write(tmp_path, "b.json", [mk("a", description="one")])
    a = write(tmp_path, "a.json", [mk("a", description="two")])
    assert main([b, a, "--format", "none"]) == EXIT_OK


def test_fail_on_warning(tmp_path, mk):
    b = write(tmp_path, "b.json", [mk("a", description="one")])
    a = write(tmp_path, "a.json", [mk("a", description="two")])
    assert main([b, a, "--format", "none", "--fail-on-warning"]) == EXIT_BREAKING


def test_missing_file_exit_1(tmp_path, files, capsys):
    assert main([files[0], str(tmp_path / "nope.json")]) == EXIT_ERROR
    assert "error:" in capsys.readouterr().err


def test_invalid_json_exit_1(tmp_path, files):
    p = tmp_path / "bad.json"
    p.write_text("[")
    assert main([files[0], str(p)]) == EXIT_ERROR


def test_writes_all_outputs(tmp_path, files):
    h, m, j = tmp_path / "r.html", tmp_path / "r.md", tmp_path / "r.json"
    assert main([*files, "--html", str(h), "--markdown", str(m), "--json", str(j), "--format", "none"]) == EXIT_BREAKING
    assert "<!doctype html>" in h.read_text()
    assert "Upgrade checklist" in m.read_text()
    assert json.loads(j.read_text())["summary"]["verdict"] == "BREAKING"


def test_json_stdout(files, capsys):
    main([*files, "--format", "json"])
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["breaking"] > 0 and data["changes"]


def test_markdown_stdout(files, capsys):
    main([*files, "--format", "markdown"])
    assert capsys.readouterr().out.startswith("## ")


def test_markdown_dash_writes_stdout(files, capsys):
    main([*files, "--markdown", "-", "--format", "none"])
    assert "Upgrade checklist" in capsys.readouterr().out


def test_title_option(tmp_path, files):
    h = tmp_path / "r.html"
    main([*files, "--html", str(h), "--title", "Acme v2 upgrade", "--format", "none"])
    assert "<title>Acme v2 upgrade</title>" in h.read_text()


def test_rename_threshold_option(files, capsys):
    main([*files, "--format", "json", "--rename-threshold", "2"])
    kinds = {c["kind"] for c in json.loads(capsys.readouterr().out)["changes"]}
    assert "tool-renamed" not in kinds and "tool-removed" in kinds


def test_unwritable_output_exit_1(tmp_path, files):
    assert main([*files, "--html", str(tmp_path / "no" / "dir" / "r.html"), "--format", "none"]) == EXIT_ERROR


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0 and "1.0.0" in capsys.readouterr().out


def test_module_entrypoint_subprocess(files):
    proc = subprocess.run([sys.executable, "-m", "mcp_migration_report", *files, "--format", "none"], capture_output=True, text=True, env=ENV)
    assert proc.returncode == 2, proc.stderr


def test_module_entrypoint_clean_subprocess(files):
    proc = subprocess.run([sys.executable, "-m", "mcp_migration_report", files[0], files[0]], capture_output=True, text=True, env=ENV)
    assert proc.returncode == 0 and proc.stdout.startswith("CLEAN")
