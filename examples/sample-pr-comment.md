## 🔴 Issue tracker MCP server: v1 → v2

**Verdict: BREAKING** — Breaking changes found: clients must be updated before upgrading.

| Tools before | Tools after | 🔴 Breaking | 🟡 Warning | 🟢 Non-breaking |
|---:|---:|---:|---:|---:|
| 6 | 6 | 14 | 5 | 7 |

| Severity | Tool | Change | Before | After |
|---|---|---|---|---|
| 🔴 BREAKING | `create_issue` | parameter 'due' must now use format 'date' |  | date |
| 🔴 BREAKING | `create_issue` | parameter 'labels' now has maxItems=10 |  | 10 |
| 🔴 BREAKING | `create_issue` | output field 'number' was removed | {"type": "integer"} |  |
| 🔴 BREAKING | `create_issue` | parameter 'priority' enum values removed: ['urgent'] | ["low", "medium", "high", "urgent"] | ["low", "medium", "high"] |
| 🔴 BREAKING | `create_issue` | parameter 'priority' became required | optional | required |
| 🔴 BREAKING | `create_issue` | parameter 'title' maxLength tightened from 255 to 120 | 255 | 120 |
| 🔴 BREAKING | `export_csv` | tool 'export_csv' was removed | export_csv |  |
| 🔴 BREAKING | `get_issue` | tool 'get_issue' appears to be renamed to 'fetch_issue' | get_issue | fetch_issue |
| 🔴 BREAKING | `get_issue` | parameter 'number' type narrowed from ['integer', 'string'] to 'integer' | ["integer", "string"] | integer |
| 🔴 BREAKING | `search_issues` | input schema no longer accepts unknown properties | true | false |
| 🔴 BREAKING | `search_issues` | parameter 'include_archived' was removed and unknown properties are rejected | {"description": "Also search archived projects.", "type": "boolean"} |  |
| 🔴 BREAKING | `search_issues` | parameter 'limit' maximum tightened from 100 to 50 | 100 | 50 |
| 🔴 BREAKING | `search_issues` | parameter 'state' enum values removed: ['all'] | ["open", "closed", "all"] | ["open", "closed"] |
| 🔴 BREAKING | `search_issues` | new required parameter 'workspace' |  | {"description": "Workspace slug.", "type": "string"} |
| 🟡 WARNING | `close_issue` | tool 'close_issue' destructiveHint changed from False to True | false | true |
| 🟡 WARNING | `close_issue` | tool 'close_issue' description changed (possible behaviour change) | Close an issue with an optional comment. | Close an issue with an optional comment. Also unassigns everyone and deletes op… |
| 🟡 WARNING | `create_issue` | output field 'url' must now use format 'uri' |  | uri |
| 🟡 WARNING | `search_issues` | tool 'search_issues' description changed (possible behaviour change) | Search issues in a project by text query. Returns up to `limit` matches. | Search issues in a workspace by text query. Results are paginated with `cursor`. |
| 🟡 WARNING | `search_issues` | parameter 'limit' default changed from 25 to 20 | 25 | 20 |
| 🟢 NON-BREAKING | `add_comment` | tool 'add_comment' was added |  | add_comment |
| 🟢 NON-BREAKING | `close_issue` | new optional parameter 'reason' |  | {"enum": ["completed", "not_planned"], "type": "string"} |
| 🟢 NON-BREAKING | `create_issue` | new optional parameter 'assignee' |  | {"type": "string"} |
| 🟢 NON-BREAKING | `create_issue` | new output field 'created_at' |  | {"format": "date-time", "type": "string"} |
| 🟢 NON-BREAKING | `create_issue` | parameter 'due' description changed | Due date. | Due date (YYYY-MM-DD). |
| 🟢 NON-BREAKING | `list_projects` | parameter 'page' type widened from 'integer' to ['integer', 'null'] | integer | ["integer", "null"] |
| 🟢 NON-BREAKING | `search_issues` | new optional parameter 'cursor' |  | {"description": "Pagination cursor from a previous call.", "type": "string"} |

### Upgrade checklist

- [ ] **create_issue**: Ensure create_issue.due values are valid 'date' strings.
- [ ] **create_issue**: Keep create_issue.labels within maxItems=10.
- [ ] **create_issue**: Stop reading 'number' from create_issue output.
- [ ] **create_issue**: Stop sending ['urgent'] for create_issue.priority; allowed values are ['low', 'medium', 'high'].
- [ ] **create_issue**: Always send 'priority' to create_issue.
- [ ] **create_issue**: Keep create_issue.title within maxLength=120.
- [ ] **export_csv**: Remove or replace every call to 'export_csv'.
- [ ] **get_issue**: Replace calls to 'get_issue' with 'fetch_issue' and re-check its parameters.
- [ ] **get_issue**: Send get_issue.number as 'integer'; other types previously allowed by ['integer', 'string'] are now rejected.
- [ ] **search_issues**: Remove any undocumented arguments sent to search_issues.
- [ ] **search_issues**: Stop sending 'include_archived' to search_issues.
- [ ] **search_issues**: Keep search_issues.limit within maximum=50.
- [ ] **search_issues**: Stop sending ['all'] for search_issues.state; allowed values are ['open', 'closed'].
- [ ] **search_issues**: Send 'workspace' (string) on every search_issues call.
- [ ] **close_issue**: Re-approve 'close_issue': its destructiveHint is now True.
- [ ] **close_issue**: Review the new description of 'close_issue' and confirm prompts still match its behaviour.
- [ ] **create_issue**: Re-check parsing of create_issue output field 'url' (uri).
- [ ] **search_issues**: Review the new description of 'search_issues' and confirm prompts still match its behaviour.
- [ ] **search_issues**: Pass search_issues.limit explicitly if you relied on the old default 25.

<sub>Generated by [mcp-migration-report](https://github.com/rxlee123/mcp-migration-report) v1.0.0.</sub>
