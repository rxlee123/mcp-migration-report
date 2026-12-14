# mcp-migration-report

<img src="assets/logo-400.png" alt="mcp-migration-report logo" width="96" height="96">

[![CI](https://github.com/rxlee123/mcp-migration-report/actions/workflows/ci.yml/badge.svg)](https://github.com/rxlee123/mcp-migration-report/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Compare two MCP `tools/list` exports and find out what breaks before your clients do.

`mcp-migration-report` is a zero-dependency Python CLI and library. It reads two JSON exports of an MCP server's tools, classifies every difference as `BREAKING`, `WARNING` or `NON-BREAKING`, and writes:

- a **self-contained offline HTML report** (no CDN, no network requests) with KPI cards, a filterable diff table, dark/light styling and a printable upgrade checklist that remembers ticked items,
- a **Markdown PR comment**,
- a **JSON report** for further tooling,
- a CI-friendly **exit code**: `0` no breaking changes, `2` breaking changes, `1` input error.

Open the [sample report](examples/sample-migration-report.html) (download it and open locally) generated from the synthetic [before](examples/before-tools.json) and [after](examples/after-tools.json) fixtures, or read the [sample PR comment](examples/sample-pr-comment.md).

## Try the browser validator

Before comparing versions, check either manifest with the free [MCP Manifest Validator](https://rxlee123.github.io/tools/mcp-manifest-validator.html) — it runs in your browser with no upload or account.

## Glama listing

[![rxlee123/mcp-migration-report MCP server](https://glama.ai/mcp/servers/rxlee123/mcp-migration-report/badges/score.svg)](https://glama.ai/mcp/servers/rxlee123/mcp-migration-report)

Deploy or inspect the server from its Glama listing, or try it without installing anything in the [MCP Inspector](https://glama.ai/mcp/inspector).

## Install

```bash
pip install git+https://github.com/rxlee123/mcp-migration-report.git@v1.0.5
# or from source
pip install git+https://github.com/rxlee123/mcp-migration-report@v1
```

Python 3.10+. No runtime dependencies.

## MCP server (stdio)

Official MCP Registry ID: `io.github.rxlee123/mcp-migration-report`.

Run the published zero-dependency server with Docker:

```bash
docker run --rm -i ghcr.io/rxlee123/mcp-migration-report:1.0.5
```

It exposes `diff_mcp_manifests` and `generate_migration_checklist` through stdio JSON-RPC.

## Try the tools over stdio

The upgrade removes `list_recent` and makes `search.query` required. Review all changes with `diff_mcp_manifests` or follow the actions in `generate_migration_checklist` to update the client. Both tools accept wrapped results and raw arrays. Rename similarity uses a 0–1 scale and defaults to 0.75.

Run these [sample requests](examples/calls.jsonl) from the repository root. Each line contains a complete `tools/call` with arguments you can reuse after initialization.

```sh
PYTHONPATH=src python -m mcp_migration_report.mcp < examples/calls.jsonl
```

Run the [MCP Stdio Health Probe CLI](https://gist.github.com/rxlee123/e3f600e66ce439f06cbd54da51618377) on each version to compare cold-start and `tools/list` latency alongside the manifest diff.

To compare `tools/list` exchanges before and after an upgrade, inspect each session in the [MCP JSON-RPC Debugger](https://rxlee123.github.io/tools/mcp-jsonrpc-debugger.html) or [lint its JSONL trace offline with Python](https://gist.github.com/rxlee123/b56d9a56025f1196ecb3f33c78b92141).

## Usage

```bash
mcp-migration-report before-tools.json after-tools.json \
  --html migration-report.html \
  --markdown pr-comment.md \
  --json report.json
echo $?   # 2 when there are breaking changes
```

| Option | Effect |
|---|---|
| `--html PATH` | Write the offline HTML report |
| `--markdown PATH` / `--md PATH` | Write a Markdown PR comment (`-` for stdout) |
| `--json PATH` | Write the structured report (`-` for stdout) |
| `--format text\|markdown\|json\|none` | What to print on stdout (default `text`) |
| `--fail-on-warning` | Also exit `2` on warnings |
| `--rename-threshold 0-1` | Similarity needed to call a removed+added pair a rename (default `0.75`; `>1` disables) |
| `--title TEXT` | Report title |

`python -m mcp_migration_report` works too.

### Accepted input shapes

- a bare array of tools: `[{"name": ...}, ...]`
- a `tools/list` result: `{"tools": [...]}`
- a full JSON-RPC response: `{"jsonrpc": "2.0", "id": 2, "result": {"tools": [...]}}`
- an [agent-ci-mcp-server](https://github.com/rxlee123/agent-ci-mcp-server) `lint_mcp_manifest` arguments snapshot: `{"manifest": {"tools": [...]}}`

To capture an export from a stdio server:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"export","version":"1"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  | your-mcp-server | tail -n 1 > after-tools.json
```

## What is checked

| Change | Severity |
|---|---|
| Tool removed or renamed (rename detected by schema/description/name similarity) | BREAKING |
| New required parameter; optional parameter became required | BREAKING |
| Required parameter removed; any parameter removed when `additionalProperties: false` | BREAKING |
| Input type narrowed (e.g. `["integer","string"]` → `"integer"`) | BREAKING |
| Enum values removed or enum introduced; `format` or `pattern` added/changed | BREAKING |
| `minimum`/`maximum`/`minLength`/`maxLength`/`minItems`/`maxItems` tightened | BREAKING |
| Input schema closed with `additionalProperties: false` | BREAKING |
| Output field removed; output type widened | BREAKING |
| Optional parameter removed | WARNING |
| Tool description changed (possible behaviour change) | WARNING |
| Parameter default changed | WARNING |
| `destructiveHint`/`openWorldHint` turned on, `readOnlyHint`/`idempotentHint` turned off | WARNING |
| Output enum gained values, output field became optional, `outputSchema` dropped | WARNING |
| Tool added, optional parameter added, types/enums/bounds widened, titles and parameter descriptions changed | NON-BREAKING |

Nested object properties (`opts.mode`) and array items (`tags[]`) are compared recursively.

## GitHub Actions

```yaml
- run: pip install git+https://github.com/rxlee123/mcp-migration-report.git@v1.0.5
- run: mcp-migration-report baseline/tools.json build/tools.json --html migration-report.html --markdown "$GITHUB_STEP_SUMMARY"
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: mcp-migration-report
    path: migration-report.html
```

## Library

```python
from mcp_migration_report import compare, load_tools
from mcp_migration_report.render import to_html, to_markdown

report = compare(load_tools("before.json"), load_tools("after.json"))
print(report.summary())          # {'verdict': 'BREAKING', 'breaking': 14, ...}
for change in report.breaking:
    print(change.tool, change.message, change.action)
open("report.html", "w").write(to_html(report))
```

## Related

- [agent-ci-mcp-server](https://github.com/rxlee123/agent-ci-mcp-server): MIT MCP server that lints manifests and gates agent evals, LLM cost and RAG retrieval in CI.
- [RannyX AI Agent & MCP Engineering Suite ($39)](https://rxlee3.gumroad.com/l/qklfjg): optional paid kit bundle with ready-made CI gates, fixtures and workflows.
- [RannyX studio](https://rxlee123.github.io/): more tools and contact.

Found a compatibility case this tool gets wrong? Open an issue with the two exports (synthetic is fine).

## License

MIT © RannyX

## RannyX tools, servers & services

Try [MCP Migration Diff](https://rxlee123.github.io/tools/mcp-migration-diff.html) or browse the [full seven-tool directory](https://rxlee123.github.io/tools/) — free browser tools with no CDN dependencies.

Related live Official MCP Registry / GHCR Docker servers: [agent-ci-mcp-server](https://github.com/rxlee123/agent-ci-mcp-server) (`io.github.rxlee123/agent-ci-mcp-server`, `ghcr.io/rxlee123/agent-ci-mcp-server`), [mcp-guard-mcp-server](https://github.com/rxlee123/mcp-guard-mcp-server) (`io.github.rxlee123/mcp-guard-mcp-server`, `ghcr.io/rxlee123/mcp-guard-mcp-server`), and [rag-eval-mcp-server](https://github.com/rxlee123/rag-eval-mcp-server) (`io.github.rxlee123/rag-eval-mcp-server`, `ghcr.io/rxlee123/rag-eval-mcp-server`).

[RannyX Engineering Studio fixed-scope services](https://rxlee123.github.io/#services) · [MCP Server Production Starter Kit ($19)](https://rxlee3.gumroad.com/l/cjxqmp) · [Complete 5-in-1 Suite ($39)](https://rxlee3.gumroad.com/l/qklfjg).

<!-- RannyX ecosystem links -->
