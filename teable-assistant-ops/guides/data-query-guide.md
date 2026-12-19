# Data Query Guide

Use this guide to choose a data-read path or diagnose a query failure. Query execution serves people, scripts, reports, integrations, and apps; it is not specific to AI or App Builder.

## Choose a supported entry

| Need | Choose |
|------|--------|
| Fixed-record identities/current values, view-relative reads, simple search | `record get`; same-value condition updates use the [Records workflow](cli-reference.md#updating-and-deleting-by-condition) instead |
| Row count or per-field statistics (sum, average, unique, …) over a table, view or filter | `record count` / `record stats`; read access only, no SQL or database names needed |
| Grouping, buckets, joins, or metrics combining timezone conversion, text-to-number cleanup and distinct keys | `sql-query`, following [SQL critical rules](cli-reference.md#sql-critical-rules); select the needed fields and aggregate server-side |

Discover an unfamiliar capability through command-group help or Project-scoped `tools list`. Backend implementation, a source PR, and a CLI version number alone do not prove that a target host has enabled a route. This skill follows the released CLI manifest; keep using the supported entry that fits the requested operation.

## Scope and metric definitions

Use the [target-resolution rules](../SKILL.md#existing-targets-and-missing-context) before querying. Resolve field types and the metric's time window, timezone, units, distinct key and denominator from the chosen source. Respect any user-requested confirmation of a metric definition. A zero denominator and a missing denominator are different states, not zero percent. Keep source records and schema unchanged for analytical requests.

Before explaining a comparison, bind each narrative number to its queried grouping keys, measure and unit. A sentence combining dimensions needs a query of that intersection; separate regional and product totals establish separate contributions. Count orders by record identity, sum quantity for units, and compute average order value from amount divided by order count. Keep those measures distinct from unit price. Label partial-period windows consistently in tables and conclusions, and describe different sets of orders as a comparison between sets. Check derived percentages and explanatory sentences against the returned data; leave an additional inference out when its grouping or denominator has not been verified.

For `record count/stats`, use the view-filter envelope with `conjunction` and `filterSet`; condition writes use a different filter contract. Read [view.filter.md](../api-reference/view.filter.md) when constructing a filter. A hidden field reported as `null` is not a measured zero. Use real database identifiers and quoted aliases for SQL. SQL aggregation can reduce large datasets server-side; samples and record reads remain available for discovery and independent verification.

## App data reads

Use the checkout's `@/lib/teable` SDK and SQL helpers for server-side reads. Follow the [App development guide](app-development-guide.md#4-platform-files-variables-and-capability-boundaries) for the platform files and credential boundary. Preserve the existing App's data-read path when making unrelated changes.

## Permissions

The credential's effective identity controls table, row and field access. Verify access using the identity that will execute the read; a successful developer-side read does not prove that the App's identity can read the same data.

For generated apps, login controls admission to the app; it does not by itself establish viewer-specific row/field authorization for server-side data requests. Confirm the effective data identity and server-side access policy when users must see different records. See [App login](app-builder-guide.md#app-login--authentication).

## Failure and performance decisions

- Preserve the selected entry's documented error result. A permission denial, incompatible schema, timeout or missing endpoint is not an empty dataset.
- Compare equivalent queries, identities, row/field scopes and datasets before claiming a performance improvement.
- For slow reads, keep projection and result limits bounded, distinguish client/metadata time from database execution, and report the measured case. Index or schema changes require a separate authorized operation; this guide grants no permission to apply them.
