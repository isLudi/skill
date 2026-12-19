# Local App Development Guide

Use this guide when the user wants to create or edit a Teable app with a local coding agent, clone an existing app, sync table-schema changes, or push a local app version. All operations use the `teable` CLI through this skill; no additional skill is required.

Existing local app projects continue directly with this guide. For a first build, resolve the development path and app source through [App entry](../SKILL.md#app-entry-choose-the-development-path) before initialization. For migration, read [App Migration](app-migration-guide.md). `app get-code` provides a read-only snapshot, not a pushable checkout.

## 1. Check the environment and target

- Verify `git --version`, Node.js 22+ and pnpm before workspace commands. `app init` creates the remote app and v1 scaffold before cloning; missing Git can leave an already-created app. Install Git before proceeding. If installation is unavailable and the request is read-only, use `app get-code`.
- Confirm `teable app --help` lists `init`, `clone`, `pull` and `push`, and inspect help for options required by the request. If the required command/option is absent, stop before creating or modifying an app, read the CLI target and Node.js requirement from this skill's `metadata.json`, explain the required upgrade, and obtain approval before upgrading. Follow [CLI installation](cli-install.md); a higher version number alone is not proof of deployment compatibility.
- Authenticate against `https://os.baijia.com` following [Authentication](cli-install.md#authentication). Keep credentials out of chat, logs and Git.
- Resolve the project from the user's URL/ID or an existing checkout binding. When resolving by name, use `base list --search`; ask if several projects match. For a new system, confirm its Space and create the required project/tables using the corresponding guides. Do not put new tables into an unrelated project.
- Check `app list` before creating an app. Use the app named by the user; when a similar app already exists, confirm whether to modify it or create another. Choose an empty or absent checkout directory.
- The deployment must provide an app Git registry, and the user must have the required app permissions. A missing registry is not a login failure. For read-only inspection use a snapshot; for development, explain the limitation and obtain the user's agreement before switching to [App Builder](app-builder-guide.md).

## 2. Create or clone a checkout

```bash
teable app init --base-id bseXXXX --name "<App name>" --dir ./<dir>
# Or, for an existing app:
teable app clone --base-id bseXXXX --app-id appXXXX --dir ./<dir>
```

If `init` reports that an app was created but clone failed, retain that `appId`, fix the local problem and use `app clone`; re-running `init` would create a duplicate.

If cloning an ungenerated app returns `409 This app has no code yet`, materialize its scaffold once, then retry clone:

```bash
teable call-api --method POST --url /base/{baseId}/app/{appId}/scaffold --params '{"baseId":"bseXXXX","appId":"appXXXX"}'
```

### Initialize Git identity

Inside the checkout, inspect `git config user.name` and `git config user.email`. Preserve existing nonempty values. For missing values, fetch the signed-in user's real `name` and `email` with `teable call-api --method GET --url /auth/user`, and write only the missing values with `git config --local`. Default OAuth includes `user|email_read`; if the API fails or required identity fields are absent, stop and ask for the missing identity rather than inventing an author. Do not change global Git configuration.

### Read instructions and run locally

Read `AGENTS.md` and `CLAUDE.md` before editing; they are authoritative for the app's stack, coding conventions, permissions and publishing restrictions. Read `teable.md` and `schema/*.json` before writing data access code.

| File | Handling |
|------|----------|
| `AGENTS.md`, `CLAUDE.md` | Platform-generated local instructions, refreshed by pull; excluded from Git |
| `.env` | Platform-issued runtime variables; never print, edit or commit; pull refreshes it |
| `teable.md`, `schema/*.json` | SDK guidance and project schema context; pull refreshes them |
| `.teable/app.json` | App/project/endpoint binding and sync state; excluded from Git; do not edit |

Run `pnpm install` and `pnpm dev`. If port 3000 is occupied, use a free port such as `pnpm dev --port 3100`. Verify the requested behavior in the browser and inspect browser errors and terminal output; an HTTP 200 alone does not prove client-side correctness.

### Package manager environment

The published preview runtime installs the app with pnpm 9.

When the checkout contains a `pnpm-workspace.yaml`, pnpm 9 reads it as workspace configuration and requires a non-empty `packages` entry. The standard content is:

```yaml
packages:
  - "."
```

Keep that `packages` entry in place whenever the file exists. A `pnpm-workspace.yaml` without it is invalid configuration and the install will not complete. If the checkout has no `pnpm-workspace.yaml`, it behaves as a plain project and needs no workspace settings.

Do not remove or rewrite the `packages` entry to work around an install error, and do not replace pnpm with npm or yarn — the preview runtime runs pnpm.

### Open a login-gated app locally

When end-user login is enabled, distinguish the browser OAuth flow from CLI preview sign-in. Both retain the app's member/access rules.

#### Browser OAuth on localhost

1. Inspect the checkout's generated login helper (typically `lib/auth.ts`) for `TEABLE_APP_LOCAL_DEV` and `redirectOrigin` support. For helpers using that contract, check whether the platform-issued `.env` already supplies `TEABLE_APP_LOCAL_DEV=1`, and whether a process or `.env.local` override changes it. Inspect only the relevant non-secret flag; preserve the platform-issued `.env`.
2. If the flag is missing, merge this setting into the checkout's ignored `.env.local`, preserving other local settings. Reconcile an existing conflicting value before replacing it. Keep the flag local; it is not a cloud App environment variable or a credential.

   ```dotenv
   TEABLE_APP_LOCAL_DEV=1
   ```

3. Confirm `.env.local` is ignored and untracked with `git check-ignore -v .env.local` and `git ls-files -- .env.local`, then restart the development server. Next.js local builds also read `.env.local`; ignored files are excluded from normal Git/app version saves, not from local environment loading. Keep build output out of source uploads.
4. Open `http://localhost:<port>/login` on the actual development port and start sign-in there. Verify the helper sends `redirectOrigin` for that same loopback origin in development. The identity provider's callback may still use the Teable API host; the completed flow must return to the local app and show authenticated app-specific content. Reaching SSO or receiving HTTP 200 from a login page is not a completed login check.

This flag works only when the generated helper and server support local return origins. If support is absent, use the existing preview sign-in or Teable Preview flow; changing a variable alone cannot add backend support. Preserve platform-managed login files.

#### CLI preview sign-in

`teable app signin` returns a one-time link that signs the browser in without a password or code. The session works against the local dev server only (localhost), lasts one hour and is not renewed; the app's access rules still apply, so you see what that user sees. Run it again when it expires.

- **It can write data.** By default you are signed in as the user whose email is the CLI account's. If the app's user table has no record with that email, `signin` adds one: a real record, and automations on that table run. Check the user table for that email first. When it is absent, get the user's consent before creating that record, or sign in as an existing user with `--user <email>` (that user must already be in the table; it is never created).
- **As an agent**, pass `--no-open` and hand the link to a cookie-keeping HTTP client or the browser tool you drive, then request pages with that session. Treat the link as a credential: do not paste it into chat, logs or files.
- Availability depends on the deployment. If it fails with a route-level 404 or similar, report that this check is unavailable and verify login behavior in the Teable Preview panel instead.

## 3. Sync, edit and save

1. Run `teable app pull` before editing and after app/table changes in Teable. Review reported schema changes and adjust data reads/writes against refreshed field IDs and types. When only tables or fields changed and no code or instruction refresh is wanted, `teable app schema` rewrites just `teable.md` and `schema/*.json` and lists what changed (`--check` reports without writing); run it before coding against a table you have not looked at recently.
2. Edit app-owned code and verify the requested behavior. Platform files may be rewritten or upgraded by clone/pull; review output notes and resulting diffs.
3. Review `git status` and `git diff`, then save with `teable app push -m "<user-visible result>"`. A message commits outstanding changes; without a message, commit the working tree first.
4. If the push output warns `schemaChanges` (tables changed in Teable since the last sync), run `teable app schema` and re-check the code that uses those tables.
5. Confirm version registration succeeded. `previewRefreshed: false` does not invalidate the saved version; it can mean no preview was running or refresh failed. Verify the app in the web preview separately.

Use local `git status/diff/add/commit` normally, but route remote saves through `teable app push`. Do not obtain credentials to run raw `git push`: the CLI's secret-file and platform-file checks must run before the remote changes. Force-push is prohibited.

### Failure and retry behavior

- Before Git push succeeds, local commits may remain; fix the reported problem and retry `app push`.
- If Git push succeeds but version registration fails, retry `app push` after resolving the error. An unchanged remote HEAD does not need another Git push; registration of an already-recorded commit is idempotent. Do not create another app or an empty commit to retry.
- If the repository moved or HEAD is no longer the remote head, reconcile with `app pull` before retrying. Do not assume a failed command means the remote was unchanged.

## 4. Platform files, variables and capability boundaries

Use the checkout's returned `lockedFiles` as the source of truth. The high-level protection includes `next.config.mjs`, the `lib/request.ts` / `lib/teable.ts` / `lib/teable.types.ts` SDK files, reporter/analytics/data-freshness components, the beacon route and favicon. Move custom logic into app-owned files rather than editing protected files.

Use the cloud App configuration as the shared source for local and cloud credentials, through its web UI or the supported [Secrets](secret-guide.md) workflow. Clone/pull refreshes the platform-issued local `.env` when the deployment provides App environment download. After a change, pull and restart the local dev server; refresh platform preview and republish when the live deployment needs the new configuration. If environment download is unavailable, report that local credential synchronization is unverified rather than inventing a fallback.

Local-only debug values belong in ignored `.env.local`. App push and source import do not upload environment files. In Next.js, `.env.local` and process environment values override matching `.env` keys: check override **names** when cloud and local behavior differ, and reconcile user-owned overrides deliberately. Never print values or ask users to paste secrets into chat. Preserve the platform-issued `.env`.

For an app that displays or edits Feishu Bitable records, read [Feishu Bitable](feishu-bitable-guide.md) before implementing the integration. It uses the user's Feishu app credentials and server-side SDK; its data access is separate from Teable table permissions.

Enable app AI with `app ai-enable` and consult `app ai-docs` for usage. If pull does not provide local AI credentials, use administrator-approved local debug credentials or verify AI in the platform preview; do not copy credentials out of another environment.

When the checkout reports `hasQueryManifest: false`, use its `@/lib/teable` SDK and SQL helpers. Do not create `teable/queries.yaml` or apply named-query repair workflows for that checkout.

Platform skills do not sync through app clone/pull/push. Manage them in the web UI. `*.skill`, `.agents/` and `.claude/` are excluded from app code versions.

## 5. Publish, inspect and restore versions

Push saves an editable version; publishing is separate. Follow the checkout instructions: if they require web UI publishing, direct the user to the Preview panel's publish button. Otherwise use `app publish --wait` only when the user explicitly requests publishing, and confirm the final result rather than treating `deploying` as success.

Inspect `app versions` before rollback and confirm the target version. `app rollback` creates a new saved version without rewriting Git history; run `app pull` afterward. Rollback does not itself publish the restored code.

## Recovery

| Situation | Action |
|-----------|--------|
| `spawn git ENOENT` after `init` created an app | Install Git; clone the reported app ID instead of repeating init |
| `Author identity unknown` | Complete the repo-local identity setup in section 2, then retry push |
| `No Teable app workspace found` | Enter the checkout or clone the intended app |
| `This app has no code yet` | Use the scaffold fallback in section 2 |
| Pull reports `diverged`, or push reports repository moved | Preserve local changes and rebase onto `teable/main`. Restore conflicting platform-owned files from `teable/main`. When cloud and local both changed the same app-owned code, stop and show the user what each side changed; apply their decision (either side or both) before continuing the rebase, then pull and push again |
| Platform-owned files modified | Review the affected diffs, then restore only those paths from `teable/main` and commit; keep business changes elsewhere |
| Outgoing history contains `.env*` or `.teable/cli/*` | A later deletion commit is insufficient. Inspect the baseline and outgoing commits; with confirmation, soft-reset only unpushed commits to the validated baseline, unstage every sensitive path (including nested paths), and recommit reviewed source. If sensitive history already reached the remote, stop and escalate repository repair and credential rotation; do not force-push |
| Web App Builder is generating | Wait for generation to finish, then pull and retry push |
| Registration fails after Git push | Use the retry rules in section 3; an already-recorded commit does not create a duplicate version |
| Local OAuth returns to `*.os-sandbox.baijia.com` | Check local flag/override precedence, restart the dev server, and verify helper/server `redirectOrigin` support under section 2. A 502 at that host is a preview-container failure; it does not establish a localhost service failure |
| Local login callbacks fail | Provider callbacks (OAuth, SSO) may not accept localhost: verify real login after pushing in the Teable Preview panel. To get past the login page locally, use `app signin` (see section 2) |
| `schema/*.json` conflicts | Resolve the Git conflict, then pull to regenerate schema context |
| Instructions show as untracked | Keep them excluded; pull refreshes platform instructions |
| CLI network request blocked by the coding host | Obtain the host's network permission; do not bypass its sandbox |
