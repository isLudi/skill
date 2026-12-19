# App Builder Guide

## When to Use

- Use cloud generation when the user has chosen Teable App Builder (Teable 应用构建器) or is continuing an existing cloud app. Publishing and login settings below also apply to locally developed apps.
- For a chart shown only in the conversation, use an inline HTML block. For other page requests, follow [Page delivery](../SKILL.md#page-delivery).
- **Do NOT duplicate**: basic CRUD / admin interfaces — the database already has built-in UI

## Workflow

For a first build, complete the [app entry](../SKILL.md#app-entry-choose-the-development-path) before generation. Reuse an established cloud choice; existing cloud apps continue directly. If the user chooses migration, read [App Migration](app-migration-guide.md) and save the adapted source to the target before cloud iteration. Source attachments alone do not imply migration.

Carry the user's confirmed cloud mode and scratch/migration choice into the generation prompt as brief factual context, preserving their original task wording. This lets the builder continue without asking the same entry questions again.

1. `app list` — check existing apps (update existing instead of creating duplicate)
2. `app create` / `app update` — create or update app
3. Include `--table-ids` to give the app data access
4. The app runtime includes an AI API for text and image generation — pass AI-related features in `--prompt` and the builder handles integration

**Optional capabilities** (applied to an app independently, in any order):
- **AI access** — `app ai-enable` + `app ai-docs` (see [AI in apps](#ai-in-apps))
- **End-user login** — `app login-config` (see [App login / authentication](#app-login--authentication))
- **Publishing** — `app publish` / `app status` / `app unpublish` (see [Publishing](#publishing))

```bash
# Create new app
teable app create \
  --name "Sales Dashboard" \
  --prompt "build a sales dashboard showing monthly revenue trends" \
  --table-ids '["tblXXX","tblYYY"]'

# Update existing app
teable app update \
  --app-id appXXX \
  --prompt "add a filter by date range"

# Redirect work that is currently generating (otherwise updates queue by default)
teable app update \
  --app-id appXXX \
  --prompt "keep the current layout; change the chart to weekly totals" \
  --send-mode steer

# Read an existing app's source code (to answer questions or ground an update)
teable app get-code --app-id appXXX
```

`app get-code` writes a **read-only snapshot** to `~/.teable/refs/<appId>/` (`.env*` files excluded; requires app update permission). `app list --search <keyword>` filters by name.

Downloads for the same app share a snapshot directory, so run them sequentially. Report source retrieval separately from generation completion; if retrieval remains unconfirmed, retain the existing app/version IDs rather than start another generation.

`get-code` depends on the deployment serving `GET /base/{baseId}/app/{appId}/code`. A 404 means the route is unavailable or the app has no saved code; a 409 means a duplicated or imported app is still copying its code (retry later) or the copy failed. Do not substitute `app clone`: it creates credentials, migrations and Git state.

`app create` / `app update` return once generation starts; `started` is not completion. Poll the generation status at a bounded interval:

```bash
teable call-api --method GET \
  --url '/base/{baseId}/app/{appId}/chat/generation/status' \
  --params '{"baseId":"bseXXX","appId":"appXXX"}'
```

`state` is `active` while generating and `completed` / `failed` when finished. The generation can take tens of seconds to register, so `none` right after triggering does not mean finished. Treat the request as finished only when the response's `messageId` equals the one returned by `app update` and `state` is `completed` or `failed`. On `failed`, report `error`; `stalled: true` means no progress for over 5 minutes. Re-fetch the preview after completion. If the wait times out, report it as unconfirmed and do not trigger the same generation again.

### App data access

Use the workspace's `@/lib/teable` SDK and SQL helpers for server-side data reads. Preserve its platform-owned SDK files and follow the [Data Query Guide](data-query-guide.md#permissions) for data-access boundaries.

`app get-code` returns a read-only inspection snapshot, not the live editable workspace.


## Key Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--prompt` | Yes | User's request — pass exactly as stated |
| `--name` | Create only | App name |
| `--app-id` | Update only | Target app ID |
| `--table-ids` | No | JSON array of table IDs for data access |
| `--attachment-tokens` | No | Screenshots or design reference images |
| `--folder-id` | No | Place the new app in a folder (`folderId` from the active tab meta); omit for project root |

## Updates While the Builder Is Busy

The default delivery mode is `queue`: use it for a new or independent request that should run as a separate generation after current work finishes. Use `--send-mode steer` only when the prompt corrects, refines, or adds to the generation in progress; if nothing is running, it falls back to queue. The option applies only to `app update`.

## Key Rules

- **Pass user requirements verbatim** to `--prompt` — do not interpret, expand, or add features
- Do not use markdown formatting in the prompt text
- Do not specify tech stack unless the user explicitly requests it
- Before `app delete`, verify the app ID. Deletion moves the app to the project trash rather than permanently erasing it, so restore it there if deletion was accidental.

## Publishing

A generated app runs in preview until published:

```bash
teable app publish --app-id appXXX     # deploy the app; returns success / failed / deploying
teable app status --app-id appXXX      # check publish status
teable app unpublish --app-id appXXX   # take the published app offline
```

If `app publish` returns `deploying`, poll `teable app status --app-id appXXX` until it reports `success` or `failed`.

## AI in apps

When an app needs to call AI (text/image generation) from its own server-side code, enable the proxy:

```bash
teable app ai-enable --app-id appXXX
```

- **Idempotent** — safe to run when already enabled. `--app-id` falls back to `TEABLE_APP_ID` when omitted (`app login-config` has no such fallback — always pass it there).
- Injects `TEABLE_AI_API_BASE_URL` and `TEABLE_AI_API_KEY` into the app on its **next preview restart**.
- The proxy is **Anthropic-compatible** and **server-side only** — never expose `TEABLE_AI_API_KEY` to the browser. The key value is never printed.
- System-model usage consumes credits; BYOK models run on the space's own key.

For usage patterns and the **available model keys for the current project** (resolved dynamically), read the docs — do not hardcode model names:

```bash
teable app ai-docs            # equivalent to: teable get-doc --topic app.ai
```

## App login / authentication

By default a generated app is open. To require end-users to authenticate before accessing it, set a login config:

App login controls who can enter the app. It does not automatically make server-side data requests run with each visitor's table/row/field permissions. When users must see different records, require a verified server-side data access policy; see [query permissions](data-query-guide.md#permissions).

```bash
teable app login-config --app-id appXXX --login-config '{
  "enabled": true,
  "userTableId": "tblXXX",
  "emailFieldId": "fldXXX",
  "providers": [{ "type": "teable" }]
}'
```

**`loginConfig` shape:**

| Field | Description |
|-------|-------------|
| `enabled` | `true` to require login, `false` to disable |
| `userTableId` | Table ID that stores user records |
| `emailFieldId` | Field ID of the email column in the user table |
| `providers` | Array of `{ "type": ... }`: `"teable"`, `"email-otp"`, `"google"`, or `"oidc"` (SSO through the identity provider the instance admin configured) |
| `access` (optional) | `{ "mode": "open" \| "domain" \| "existing-only", "domains": [...] }` — `domains` only used in `domain` mode |

**Provider selection:** Always use `teable` unless the user explicitly asks for a different provider. Offer `oidc` only when the user asks for SSO.

**`--login-config` replaces the whole config.** To add a provider or change `access`, resend the complete intended config (current values plus the change); anything omitted is dropped.

Pass `--login-config null` to disable login entirely.
