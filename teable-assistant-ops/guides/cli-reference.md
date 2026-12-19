# CLI Operations Reference

Use the selected deployment and CLI context. Confirm configuration or authentication when relevant to the task or an observed error.

## Common Pitfalls

| Pitfall | Fix |
|---------|-----|
| Guessing table enumeration or project-free discovery | Enumerate tables with `table get` in the selected Project. `tools list` also needs that Project; use command-group help before one is selected. |
| Missing Project context, or treating `--base-id` as universal | Pass the selected Project ID on metadata, record reads/writes, SQL, view, app, automation and generic API commands that require it. `record count/stats` are table-scoped and reject this option; use their table ID instead. Keep the supplied IDs tied to the selected Project. |
| `record get` defaults to all fields | Use `--projection '["fldXXX","fldYYY"]'` to select specific fields |
| `record create/update` with `{"fields":{...}}` object format | Object format auto-converts; canonical form: `--header '[...]' --records '[[...]]'` |
| `--search "keyword"` scope | Older Baijia deployments may return no results for unscoped search. Specify fields with `--search '{"value":"keyword","fieldId":"fldXXX"}'` or `fieldIds` for several fields. Field names are accepted in place of IDs. Multi-word queries match the whole phrase by default; add `"match":"all-terms"` (every word present) or `"exact"`. |
| Same values for many matching rows | Use `record update --filter … --fields …`; for deletions, query IDs first — see [Updating and deleting by condition](#updating-and-deleting-by-condition) |
| `field update --name "X"` | `--name` is a convenience flag; for other properties use `--updates '{"name":"X"}'` |
| `table create --fields '[{...}]'` object format | Object format auto-converts; canonical shorthand: `--fields '["X:text"]'` |
| Treating `table delete` as permanent | It moves the table to project trash. Verify the table ID first; restore from trash after an accidental deletion. |

## Response Shapes

Use the selected command's response shape when parsing JSON:

| Command | Successful response to use |
| --- | --- |
| `base list` | `bases` array and `hasMore`; retain each Project's `id`, `name` and `spaceId` |
| `table get` | `tables` array; table metadata supplies `id` and `dbTableName` |
| `field get` | `fields` array; field metadata supplies `id`, `name`, `type` and `dbFieldName` |
| `record get` | Tabular `header` and `rows`, with `total`; pair each row's cells with its header entries. The identity column is `id`; this is not a `records`/`items` array of objects |
| `record count` | `{"rowCount": 42}` |
| `record stats` | Array of `{"fieldId":"fldXXX","func":"unique","value":218}` entries |

Preserve JSON values when parsing, and check failure objects before interpreting data. A missing expected array/header calls for inspecting the raw output; it does not establish an empty dataset.

**`record get` tabular shape** (do not guess `records`, `items`, or object-per-row):

```json
{
  "success": true,
  "format": "tabular",
  "header": ["id", "Name", "Status"],
  "rows": [
    ["recXXX", "Task A", "Done"],
    ["recYYY", "Task B", "Todo"]
  ],
  "total": 2
}
```

Pair cells by position: `row[i]` corresponds to `header[i]`. The first column is always `id` (the record ID). Cell values may be `null` for empty or hidden fields — preserve them. `meta` supplies a field-id→type map when present and needed for type-aware parsing.

## Field Type Aliases

When creating tables or fields, use these shorthand type aliases:

| Alias | Type | Example |
|-------|------|---------|
| `text` | Single-line text | `"Title:text"` |
| `long` | Long text (rich text) | `"Notes:long"` |
| `num` | Number | `"Amount:num"` |
| `date` | Date | `"Due:date"` |
| `check` | Checkbox | `"Done:check"` |
| `rate` | Rating | `"Score:rate"` |
| `user` | User | `"Assignee:user"` |
| `file` | Attachment | `"Files:file"` |
| `auto` | Auto-number | `"ID:auto"` |
| `created` | Created time | `"Created:created"` |
| `modified` | Last modified time | `"Modified:modified"` |
| `sel:A,B,C` | Single select | `"Status:sel:Todo,Done"` |
| `mul:A,B,C` | Multi-select | `"Tags:mul:Bug,Feature"` |

Advanced types (link, lookup, rollup, formula, AI) require `field create` with options — see [field.simple.md](../api-reference/field.simple.md).

**Name resolution**: `field create` accepts table/field names in place of IDs (e.g., `foreignTableName: "Projects"` instead of `foreignTableId: "tblXXX"`). This reduces the need to look up IDs before creating link/lookup/rollup fields.

## Data Queries

For choosing a supported read entry, permissions and query failures, read the [Data Query Guide](data-query-guide.md).

**Choose the needed input** — use `record get` for fixed-record identities/current values, and `sql-query` for complex analytics. A same-value condition update follows [condition operations](#updating-and-deleting-by-condition): field metadata and a canonical filter; a record-ID list is not required.

- **record get** — fixed-record identities, current values, view-relative reads and search. Returns compact tabular output with an `id` column per row; it is not a prerequisite for every write.
- **sql-query** — JOINs across tables, aggregations (COUNT/SUM/AVG/GROUP BY), complex WHERE, subqueries. Returns flat rows without record IDs. Read-only (SELECT only).
- **record count / record stats** — whole-table, view or filter-scoped row counts and per-field statistics (sum, average, unique, …), the numbers under a grid view. Read access only; the filter uses the view filter shape ([view.filter.md](../api-reference/view.filter.md)). A field hidden in `--view-id` returns `null` with a note.
- **Aggregation**: use `record count/stats` for a single number per field over a table, view or filter; use `sql-query` with GROUP BY for grouping, buckets or cross-table figures. Alternatively, `search-api --query "aggregation"` + `call-api` for the dedicated aggregation endpoint.

```bash
# record get defaults to all fields; use --projection to select specific ones
teable record get --base-id bseXXX --table-id tblXXX --projection '["fldXXX","fldYYY"]'
# SQL: must use dbTableName/dbFieldName from table get/field get, double-quote identifiers
teable sql-query --base-id bseXXX --sql 'SELECT "name" FROM "bseXXX"."tbl_users" LIMIT 100'
```

### SQL Critical Rules

1. **Must use database names**: get `dbTableName` from `table get`, `dbFieldName` from `field get` — display names won't work
2. **Table format**: `dbTableName` from `table get` is one dotted value (e.g. `bseXXX.tbl_users`); split it on the dot into two quoted identifiers: `"bseXXX"."tbl_users"`
3. **Double-quote all identifiers, including output aliases**: `SELECT "fieldName" AS "title" FROM "schema"."table"`
4. **SELECT only** — read-only (PostgreSQL 15.4), no INSERT/UPDATE/DELETE
5. **SQL pagination** uses `LIMIT` / `OFFSET`, rather than the record command's `--take` / `--skip`. Choose projections and result scope for the requested analysis or export.
6. **JSON fields**: `json_extract_path_text("field"::json, 'key')`
7. **Dates are UTC** — convert with `timezone('Asia/Shanghai', col)` for local time

**System fields** (always available, use these exact column names): `__id`, `__auto_number`, `__created_time`, `__last_modified_time`, `__created_by`, `__last_modified_by`, `__version`

**View types**: `grid` (default), `kanban`, `form`, `gallery`, `calendar`, `plugin` — see [view.filter.md](../api-reference/view.filter.md) and related view docs for configuration.

### View Configuration

`view create` creates a bare view. Use `view update` to configure filters, sorts, grouping, and column visibility afterward:

```bash
teable view update --base-id bseXXX --table-id tblXXX --view-id viwXXX --filter '<json>' --sort '<json>' --group '<json>' --column-meta '<json>'
```

See [view.filter.md](../api-reference/view.filter.md), [view.sort.md](../api-reference/view.sort.md), [view.group.md](../api-reference/view.group.md), [view.column.md](../api-reference/view.column.md) for JSON formats.

## Record Operations

> **Tip**: for exact value formats without typecast, see [record.value-format.md](../api-reference/record.value-format.md)

**Single record**: `record get --base-id bseXXX --table-id tblXXX --record-id recXXX` fetches one record by ID, ignoring `--search`/`--take`/`--skip`.

**Value semantics**: in records mode `""` = skip field (no change), `null` = clear cell; in condition mode `""` is a real value. Checkbox: `true` = checked, `null` = unchecked

**`--typecast`**: auto-converts human-readable values (user name/email → user ID, record name → link record ID). See value types table below. `record update` typecasts by default; pass `--no-typecast` only when values are already exact ([record.value-format.md](../api-reference/record.value-format.md)).

**Value types in compact array format:**

| Type | Format | Notes |
|------|--------|-------|
| Text | `"string"` | |
| Number | `42` or `123.45` | |
| Checkbox | `true` / `null` | `true` = checked, `null` = unchecked (NOT `false`) |
| Date | `"2025-01-27"` | ISO string, with or without time |
| Select | `"Done"` | |
| Multi-select | `["A","B"]` | Array of strings |
| Link | `"Record Name"` | With `--typecast`; without: `[{"id":"recXXX"}]` |
| User | `"name"` or `"email"` | With `--typecast`; without: `{"id":"usrXXX","title":"Name"}` |
| Attachment | `[{"name":"f.png","token":"xxx"}]` | Always array of objects; update **replaces all** |

**Batch limits**: `record create` and records-mode `record update` max 2000 per call; `record delete --record-ids` max 1000 IDs per call. `--take` (alias `--limit`) max 1000 per `record get`. For larger datasets, split into multiple calls.

**Attachment handling**: Get tokens via `upload-attachment --file-path /path/to/file`. On update, passing attachments **replaces** all existing — not appends.

**Create/write responses**: a response containing only counts or record IDs confirms those values, not every stored cell. Use projected pages or individual-ID reads as appropriate for checking the changed records.

**View-relative queries**: `record get --view-id viwXXX` returns rows in view order with view's filter/sort/group applied; group headers excluded — use for positional references ("the 3rd row").

For a view export, use its view ID and requested field IDs in `--projection`; page through all rows when a complete export is requested. Preserve the requested headers and timezone in the file.

**Record reordering**: `record update --base-id bseXXX --table-id tblXXX --header '["recordId"]' --records '[["recXXX"]]' --order '{"viewId":"viwXXX","anchorId":"recYYY","position":"before"}'`; swap = two calls.

**User fields**: use `get-collaborators --search "name"` to find users, then pass user ID or `--typecast` with display name.

### Updating and deleting by condition

Read [record.bulk-update.md](../api-reference/record.bulk-update.md) before the first condition write; it carries the filter shapes and permission errors.

| Situation | Use |
|-----------|-----|
| One set of values for every row matching a condition | Condition mode: `record update --filter … --fields …` |
| Delete matching rows | Baijia requires record IDs: query all matching pages with `record get`, show the count and target summary, then delete only the approved IDs with `record delete --record-ids` (max 1000 per call). Filter-based deletion is unsupported. |
| Rows the user selected, explicit IDs, different values per row, or reordering | Records mode: `--header` + `--records`, `record delete --record-ids` (max 1000) |

- Filters need real field IDs (resolve with `field get`); update `--fields` keys may be names or IDs. A condition update requires both a nonempty `--filter` and nonempty `--fields`. Keep condition mode separate from explicit-record inputs.
- A condition update selects rows when the write executes. When previewing its scope, `record count --filter` needs an equivalent **view filter** (`conjunction`/`filterSet`; see [view.filter.md](../api-reference/view.filter.md)), rather than assuming the write-filter JSON is interchangeable. Report `updatedCount` as the actual changed count; a preview does not freeze the matching rows.
- A chat selection, approved deletion list or earlier read is a fixed ID set: use records mode, not a filter that could match different rows.
- Deletion approval applies to the agreed record set. If the target changes or remains ambiguous, resolve that scope before deleting.
- A permission or unreadable-predicate rejection must not be bypassed by changing selectors, scope or identity. For capability errors such as unsupported relation writes, report the returned records-mode guidance and assess that documented path against the same authorized target; do not silently switch modes. See the mirrored bulk-update reference for domain-specific errors.

## Sending Email

`teable send-email` sends an email **directly** via the Teable mail sender (system SMTP by default). This is a one-off send — for event-driven emails *inside a workflow*, use the automation SendEmail action instead (see [automation.send-email.md](../api-reference/automation.send-email.md) and [Baijia email behavior](automation-guide.md#baijia-email-behavior)).

```bash
teable send-email \
  --to "a@example.com,b@example.com" \
  --subject "Weekly report" \
  --body "## Summary\nAll green." \
  --body-type markdown
```

| Flag | Notes |
|------|-------|
| `--subject` | Email subject |
| `--body` | Body string **or a path to a file** |
| `--to` | Comma-separated recipients (required unless `--bcc` given) |
| `--cc` / `--bcc` | Comma-separated; `--bcc` satisfies the recipient requirement on its own |
| `--body-type` | `markdown` (default) or `html` |
| `--reply-to` | Reply-to address |
| `--smtp` | Custom SMTP transport as a JSON string (omit to use system SMTP) |

## Node & Folder Management

Organize nodes (tables, folders, dashboards, etc.) in a project: `get-node-tree`, `folder create`, `folder update` (rename), `folder delete`, `folder move`.

On Baijia, `folder delete` permanently deletes an **empty** folder; it cannot be restored from trash. Non-empty folders are refused, and recursive deletion and operation previews are unsupported. Inspect the node tree and obtain approval for permanent deletion first.

Always `get-node-tree` first to see current structure. Reorder with: `folder move --node-id <nodeId> --parent-id <parentId> --anchor-id <siblingId> --position before|after`.

To create a table directly inside a folder, pass `--folder-id` to `table create` or `import file` (also supported by `import airtable` with `--base-id`, and `app create`).

## Authority Matrix (Advanced Permissions)

Per-table / per-view / per-row / per-field access control for project collaborators via the `authority` command group. All config changes go through export → edit → diff → apply. Read [authority-guide.md](authority-guide.md) before running any `authority` command.

## Multi-Table Relationship Design

> **Required**: `api-reference/field.link.md` — Link field configuration
> **Optional**: `api-reference/field.lookup.md`, `api-reference/field.rollup.md` — Lookup/Rollup configuration

When building multiple related tables, plan relationships before creating anything — retrofitting Link/Lookup/Rollup wastes time and often results in poorly connected data.

**Link relationship type selection:**

| Relationship | Type | Example |
|-------------|------|---------|
| One parent, many children | `oneMany` | Department → Employees |
| Many children, one parent | `manyOne` | Tasks → Project |
| One-to-one | `oneOne` | User ↔ Profile |
| Many-to-many | `manyMany` | Tasks ↔ Tags |

**Computed field type selection:**

| Scenario | Field type | Prerequisite |
|----------|-----------|-------------|
| Display value from linked record | Lookup (`--is-lookup`) | Link field exists |
| Display value from ANY table (no link) | Conditional Lookup (`--is-conditional-lookup`) | None |
| Aggregate linked records (SUM, COUNT) | Rollup (`type: rollup`) | Link field exists |
| Aggregate ANY table (no link) | Conditional Rollup (`type: condRollup`) | None |

**Design-first workflow:**
1. **Map relationships** — identify which tables reference each other and choose Link types from the table above
2. **Build referenced tables first** — create "parent" or "lookup target" tables and populate records before the main table
3. **Create Link fields upfront** — include Link fields from the start instead of using plain text/select fields to simulate relationships
4. **Populate Link values with `--typecast`** — pass the linked table's primary field value and it auto-resolves to the correct record ID

**Common mistake:** Creating a "Category" singleSelect field instead of a Link field to a Categories table. This blocks Rollup aggregation and Lookup cross-referencing later.

## search-api + call-api

Use this pair to access any Teable API not covered by dedicated CLI commands.

1. `search-api --query "duplicate record"` — find the API
2. `call-api --method POST --url "/path" --params '{...}'` — execute it

**Narrowing results**: `--tags '["record"]'` filters by API category; `--limit 10` returns up to 10 results (default 5, max 10).

**Note**: `call-api` can execute any method (GET/POST/PUT/PATCH/DELETE).

## One-Time Data Visualization

For charts or reports shown only in the conversation, use HTML code blocks (` ```html `) with already-queried data. For a page, tool or shareable link, follow [Page delivery](../SKILL.md#page-delivery).

- HTML must start with `<!DOCTYPE html>` or `<html>` to enable preview
- Recommended: Tailwind CSS + ECharts CDN
- Only generate when user clearly requests it; may actively recommend

## Error Troubleshooting

Distinguish CLI failures from local parsing failures using the exit status, response body and stderr. A parsing failure calls for inspecting the raw response.

| Failure | Next action |
|---------|-------------|
| Unknown command/option, missing argument or validation error | Use the command's help or payload reference to correct the named input while preserving the intended target. |
| Authentication failure / expired credentials | Use `teable auth status` for credential state and the authentication guide for recovery. Configuration precedence can explain an endpoint/identity mismatch; auth status does not prove write permission. |
| Permission / restricted resource / unreadable predicate | Report the actual code and selected target, preserving known results and unresolved effects. Check identity, token scopes or resource permissions when relevant evidence calls for it. A generic denial alone does not establish specific permission flags or a backend cause; see [condition writes](#updating-and-deleting-by-condition). |
| Missing or mismatched resource | Verify the selected parent and ID with the appropriate metadata read, then ask if the target cannot be established. |
| Pending or unknown async result | Retain the original request ID, use the module's bounded status checks, and report an unconfirmed result if it does not finish. |
