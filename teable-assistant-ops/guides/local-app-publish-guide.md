# Publish an Existing Local Project as a Teable App

Use for static sites, frontend projects calling external APIs, and ordinary Node full-stack projects. Deliver a real Teable App, its verified published URL, and working local/cloud iteration paths. A one-off HTML attachment is not an App. Miaoda-specific identity/plugins and other proprietary runtimes need separate migration; do not silently strip their features.

Required: read this guide before creating/importing; read [App Builder publishing](app-builder-guide.md#publishing) before deployment. Use [Secrets](secret-guide.md) only when credentials are needed, and [Data Query](data-query-guide.md#permissions) when connecting Teable data. Do not require another locally installed skill or the author's private shell scripts.

When connecting Feishu Bitable or verifying an existing Feishu integration, also read [Feishu Bitable](feishu-bitable-guide.md) for its credential, resource-authorization and server-side access rules. Keep source reconciliation and deployment in this guide.

## 1. Check the project before creating cloud resources

For an already linked App, perform the [cloud-change check](#cloud-change-check-before-local-iteration) **before editing local source**, then repeat it before import. Preserve any local edits that already exist.

Read project instructions, source, package scripts, dependency/lock files and configuration **names**, not secret values. Determine the entry points, build output, dev/production commands, runtime version, native/system dependencies, persistence, external APIs, login and data permissions. Run the project's appropriate build and local smoke checks. A successful build alone does not prove deployability.

The current Baijia Docker App path builds source with `pnpm build`, collects `.next/standalone`, `.next/static` and `public`, and starts `node server.js`. Its runtime is Node 22/Linux. Import also starts the App preview; check a working `dev` command and the host's preview port contract. This is a **source ZIP → cloud preview/build → publish** workflow, not the proposed generic artifact/OCI deployment API. Do not assume `startCommand`, a custom Dockerfile or an arbitrary runtime profile can be supplied by this skill. If the host exposes a newer supported contract, verify it before using it.

| Local project | Dependency check and possible adaptation |
| --- | --- |
| Static HTML/CSS/JS/assets | No business runtime dependency; still needs a supported App source/build wrapper. Preserve asset paths, MIME types and navigation. Do not route an explicit App request to the public-HTML helper. |
| Vite/React/Vue frontend + external API | Check build base, SPA deep links, CORS and the final origin. Browser-safe public/user-authorized APIs can remain direct. Secret keys, server-side signatures or incompatible CORS require an authenticated backend adapter; never expose secrets via `VITE_*`/`NEXT_PUBLIC_*`. |
| Node full stack | Check Node/Linux compatibility, native modules/system libraries, one HTTP listener, build/start scripts and external persistence. A runnable Nest/Express service does **not** automatically satisfy the Next standalone build contract. Python/JVM, multiple services, workers and platform-specific backends are not implicitly supported. |

If already compatible, continue. If incompatible, explain the concrete gap and smallest viable change, then use the host's `AskUserQuestion`/equivalent: adapt locally, choose another supported target, or stop. Ask only for a material change not already authorized. Simple packaging/configuration within the existing supported stack does not require repeated approval. Do not change frameworks, replace data services, remove features, or manufacture a `.next/standalone` directory without an agreed and tested adaptation.

For static/SPA projects, an approved small Next standalone wrapper can retain the frontend's own source/build and serve its resulting files; handle `/`, deep routes and missing assets explicitly. For an incompatible backend, present the actual route/runtime migration required rather than promising a wrapper solves everything. Keep the original project and a reproducible adaptation/build recipe so later local edits remain publishable. Re-run build and behavior checks after adaptation.

**Gate:** record the supported build/preview/production contract, required configuration, external dependencies and checks passed. Do not create a placeholder App and announce success while this gate is unresolved.

## 2. Resolve the user, Project and App

Use `https://os.baijia.com` and follow [Authentication](cli-install.md#authentication) when login is needed. Never use Infra admin keys. A request to publish already authorizes the necessary creation/import/deployment to that destination; do not ask again at each step.

- Existing App URL/ID or a local deployment receipt: fetch and verify its endpoint, baseId and App ID; update that App. A 403/404 is a context/permission problem, not permission to create a duplicate elsewhere.
- Existing Project but no App: list Apps to identify an explicitly intended existing target; otherwise create a new App in that Project.
- Neither supplied: follow [Project selection and personal Space](../SKILL.md#project-selection-and-personal-space), then create a fresh Project and App. The helper may initialize or repair the user's personal Space when the initial query finds none; query failures and ambiguous results stop the operation.

Use `base create` with the resolved spaceId. Create an empty App through the **base-node API** so it also appears in the Project sidebar. `app create`/`app update` invoke AI generation; they are not source-import commands. The non-obvious payload is:

```bash
teable call-api --method POST --url '/base/bseXXX/node' --base-id bseXXX --data '{"resourceType":"app","name":"My local app"}'
```

Use the returned **resourceId** as appId; the node's `id` is not appId. Verify it by fetching the App. If a request times out, re-read the node tree/App list before retrying creation. Resolve flags with installed `--help`; JSON bodies go in `--data`, query values in `--params`.

## 3. Prepare a source ZIP and preserve the cloud baseline

Import **fully replaces the App's source**, creates a saved version and updates preview; it does not publish. For an existing App, read its current version and generation status, and export the source before changing it. If cloud generation/import/deployment is active, let it finish and re-read; do not import into a moving workspace.

### Cloud-change check before local iteration

1. Inspect/export the latest **saved cloud source**, including unpublished changes, and compare it with the last synchronized cloud baseline in the local receipt. Version changes are a signal; compare source paths/contents, not ZIP bytes (timestamps and archive order can differ). Exclude credentials and transient build output, but retain login, authorization, middleware and other meaningful application changes. If no baseline exists, show the cloud/local differences and establish one with the user; do not assume local source is newer.
2. When cloud code changed, summarize the affected behavior/files and use `AskUserQuestion`/equivalent to ask whether to merge those changes into the local project before continuing. Offer **merge into local and continue** or **pause local publication and keep working in the cloud**. Existing authorization to publish is not authorization to discard cloud changes. Do not silently merge or skip the question unless this specific merge has already been authorized.
3. After agreement, merge in a separate working copy using the previous baseline, current local source and latest cloud source. Preserve local edits and cloud-added login/permission behavior. Resolve material semantic conflicts with the user, then run the affected build, login and access-control checks before continuing the requested local iteration. Do not use `reset --hard`, copy cloud `.env` into source, or replace one side wholesale.
4. If the user declines or has not answered, do not import/publish local source over the cloud version. Keep the working copies and report the pending synchronization. Never merely advance `--expected-version` or the receipt to bypass an unmerged change.
5. Before import, re-read the cloud version/source. If new changes appeared since the agreed merge, summarize the new delta and resolve it first. The helper's version check is an additional guard, not a substitute for this workflow.

### Package the reconciled source

- ZIP entries are relative to the project root, without an enclosing project directory. Include the full source, package/build config and required assets; preserve binary files. For a monorepo, include the relevant workspace packages or first prepare a self-contained source project.
- Exclude `.git`, `node_modules`, `.next`, caches, logs, local credential/config directories, `.env*`, tokens, certificates, local receipts/backups and unrelated files. Grant required secrets to the App separately. Exported backups can contain environment values: keep them private and outside the upload tree.
- Normally exclude rebuildable `dist`/`build`/`out`; if a wrapper needs generated static files, put them at its declared non-excluded runtime asset path and verify that the server importer retains them. Keep original source and the rebuild recipe. Check the deployed host's importer exclusions, including lockfile handling; do not promise that importing preserves the exact local dependency resolution.
- Current archive limits: compressed ZIP ≤ 20 MiB, ≤ 20,000 files, ≤ 50 MiB per file, ≤ 512 MiB total uncompressed. Inspect the actual ZIP entries, root, sizes and excluded files before upload. Reject traversal paths and symlinks; do not dereference paths outside the source tree.

Use local ZIP tooling to package the reviewed source into a file **outside** the source directory. Do not send a file path or base64 string as JSON to `import-code`.

### Authenticated source transfer

The bundled [app-source.mjs](../scripts/app-source.mjs) fills the CLI's binary/multipart gap using its saved OAuth/PAT configuration. Requires Node 22+. Resolve the script relative to this installed skill and use its absolute path; run from the intended project so project-level CLI configuration is respected. It is a skill helper, **not a released teable command**. It does not package, rewrite, generate or publish code.

Use its `inspect` result to capture a baseline; `export` writes a private ZIP and checks that the version stayed unchanged during download. `import` requires `--expected-version`, backs up existing cloud code to a new `--backup-path`, rechecks the version, then sends multipart field `file` to `/api/base/{baseId}/app/{appId}/import-code`.

```bash
node /absolute/path/to/skill/scripts/app-source.mjs inspect --base-id bseXXX --app-id appXXX
node /absolute/path/to/skill/scripts/app-source.mjs export --base-id bseXXX --app-id appXXX --output /private/backups/baseline.zip
node /absolute/path/to/skill/scripts/app-source.mjs import --base-id bseXXX --app-id appXXX --file /private/packages/source.zip --expected-version 3 --backup-path /private/backups/before-import-v3.zip
```

This is a client-side conflict check, **not an atomic server lock**. Coordinate local/cloud edits and re-read after import and before publishing. The helper never retries an import: after timeout/network failure, inspect version/history and source to determine whether it saved before deciding to retry. Keep the returned version, file count and preview URL; do not assume the old version survived an error unchanged.

## 4. Verify preview, publish, then verify the published URL

1. Open the returned preview URL. If absent, use the supported App `run` API (`POST /api/base/{baseId}/app/{appId}/run`) and read its returned URL. Verify HTML and real JS/CSS MIME types, deep links, core UI/API behavior and external services. A 200 HTML response for a JS file is a failure. Check login/data isolation with the intended access policy; importing arbitrary source or setting `login-config` does not automatically add the required application auth integration.
2. Apply necessary App secrets/data configuration through the relevant guides, not a wholesale `.env` import. Revalidate affected behavior. Do not equate the developer's table access with visitors' permissions.
3. Confirm the latest saved version is the imported version and no cloud edits intervened. Publish using `app publish` with explicit baseId/appId. Poll `app status` until success/failed with a bounded wait (for example 15 minutes); a timeout is pending/unknown, not success. Read errors/logs and fix the specific failure before another attempt; do not loop imports or create duplicate Apps.
4. Confirm deployment status refers to that version and fetch fresh App details. Use its **published accessUrl**, system/custom domain, or deployment publicUrl; never return previewUrl as the published link or invent a host from appId. An old live URL is not proof the latest version published.
5. Open the published URL and repeat the important browser/API checks, including external API origin restrictions. Report publication and verification separately if browser/auth access prevents full checking. Do not take down a previous live version as an automatic failure-recovery step.

## 5. Return both iteration paths

Save a non-secret local receipt (for example `.teable-deploy.json`, excluded from uploads) with endpoint, baseId, appId, source/adaptation directory, imported/published versions, last synchronized cloud version, source ZIP SHA-256, private baseline path/source-content digest and actual published/editor URLs. Capture the cloud's saved source after import as the synchronization baseline, checking that no intervening cloud edit occurred; import may normalize files, so the uploaded ZIP alone is not that baseline. Update the synchronization baseline only after a completed merge or verified import, not just after observing a newer cloud version. Never put tokens or exported environment contents in the receipt; local Git commits and cloud import commits are not the same identity.

Return:

- **Published app:** the verified URL, published version and concise verification result.
- **Cloud iteration:** `{endpoint}/base/{baseId}/app/{appId}` — the App Builder/editor link, not the published URL. Users can edit there; an authorized cloud-AI change can also use `app update` per [App Builder](app-builder-guide.md), then preview/verify/publish.
- **Local iteration:** the absolute local project/receipt path and the same App/editor link as its cloud target. First check for cloud edits and ask about merging any changes, then continue local development, rebuild/repackage, import, verify and publish to the **same** App. Do not treat `app get-code`'s disposable `~/.teable/refs` snapshot as an editable checkout.

Switching between local and cloud editing requires source reconciliation before the next import, not just reusing the URL. If the host disables cloud editing for the App mode, state that limitation and provide the supported management link; do not promise a nonexistent editor.

### Optional follow-up: company login and permissions

When the user wants company-account login, restricted audiences or per-user data access, direct them to this App's **Teable cloud orchestration/editor page** to enable/configure the supported login provider and complete any needed authorization code changes. Explain the distinction: login controls who enters; table/row/field access still needs server-side enforcement. Use [App login / authentication](app-builder-guide.md#app-login--authentication) for the supported configuration; do not promise that one toggle makes arbitrary imported code enforce company permissions.

After a successful local publication, this can be a brief optional follow-up with the actual editor link: “需要接入公司账号登录或权限控制，可以到[云端编排页]继续配置；需要我引导吗？” Do not enable it automatically or make an optional enhancement block delivery. If the user already requires access control for this release, satisfy and verify it before publishing rather than defer it to a follow-up.

Tell the user that cloud login/permission changes may modify application code. On the next local iteration, check the cloud first and, if changed, ask to merge those changes into local source before proceeding; otherwise a source import could remove the newly added login or authorization behavior. Preserve current cloud configuration, secret grants and user/table bindings when reconciling code; do not restore stale local configuration over them.
