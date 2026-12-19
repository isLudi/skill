# Feishu Bitable in Teable Apps

Use when locally developing a Teable App that queries or edits Feishu Bitable through a user-owned Feishu enterprise self-built app. The local agent writes the integration; the resulting App server calls Feishu. Teable's own tables continue to use the Teable SDK.

Required: use [Local App Development](app-development-guide.md) for a Teable checkout or [Local App Publishing](local-app-publish-guide.md) for standalone source. Read [Secrets](secret-guide.md) when binding credentials. This guide permits the official Feishu SDK alongside the Teable CLI.

Consultation requests need only an explanation. Implement the operations the user actually requests; adding this integration does not authorize changes to existing business records. Chat-only Feishu operations, message sending and bot event subscriptions belong to their respective tools. Cloud `app create/update` keeps its existing prompt-driven workflow; this local guide is not automatically delivered to the cloud builder.

## Bind an identity and target

Inspect the target App's configured variable **names** and credential bindings first. Reuse matching configuration; replace credentials or the target only when requested. Explain missing items together: App ID, App Secret and a complete Bitable link. Have the user enter secrets through the supported credential UI or an authorized protected input, not chat.

If the user explicitly identifies and authorizes an existing local credential source, reuse only the required keys to configure the target App through the Secrets workflow, preserving existing bindings. Do not ask for the same credentials again, echo their values or upload the source file. Runtime code continues to read named environment variables only.

| Server variable | Source |
| --- | --- |
| `LARK_APP_ID` | Required: Feishu developer console, Credentials & Basic Info; usually `cli_...` |
| `LARK_APP_SECRET` | Required: secret of that same self-built app |
| `BITABLE_URL` | Required: complete `https://<tenant>.feishu.cn/base/<token>?table=<id>&view=<id>` or `/wiki/<token>` link |
| `BITABLE_TABLE_ID` | Optional: overrides the link's table parameter |
| `BITABLE_VIEW_ID` | Optional: overrides the link's view parameter; query behavior only |

Keep these `LARK_*` / `BITABLE_*` names; Feishu notification variables such as `FEISHU_BOT_APP_*` belong to a separate binding.

Follow the Secrets guide for App grants and the verified Baijia legacy resource-env fallback. Personal chat env variables do not provision App credentials. Refresh local configuration and platform preview through the existing App workflow; saving configuration does not update an already-running published container. Preserve platform `.env` files and exclude credentials from source uploads and Git.

The helper reads only these named environment variables. If local credentials are unavailable, use user-approved local debug configuration or verify in platform preview. Do not automatically search other projects or credential files. App Secret and tenant tokens stay server-side; never expose them through public env prefixes, responses or logs. The SDK obtains, caches and renews tenant_access_token; users need not supply a short-lived token. Platform robot credentials and group webhooks are not substitutes.

### Feishu authorization

When the user needs help creating or configuring the Feishu app, give them the existing [illustrated Feishu app setup guide](https://appbvlgyjsovnjjfngw.os-app.baijia.com/). It covers app credentials and bot setup; complete the Bitable API scopes and document authorization below as well.

Both API scopes and resource authorization are required. Enable the scopes for the actual read/write methods, then publish the Feishu app version and complete any required administrator approval. Read-only requirements should use read-only permissions.

Show the document authorization path explicitly: open the Bitable → top-right **…** → **… More / 更多** → **Add document app / 添加文档应用** → select the self-built app and grant the required access. Use the current equivalent if Feishu changes the menu. Check table/record/field access when advanced permissions are enabled. Possessing App ID/Secret alone does not grant table access.

Wiki resolution additionally needs the Wiki endpoint's scope and node access. If unavailable, ask for the `/base/` link after opening the target Bitable. Distinguish invalid credentials, missing API scopes, missing document authorization and advanced-permission restrictions; do not switch identity to bypass them. The bot messaging feature, group ID, webhook, Verification Token and Encrypt Key are not needed for table API calls.

## Server helper and failures

Use the app's package manager and commit its dependency changes. For a pnpm app, the reference SDK version is pinned:

```bash
pnpm add --save-exact @larksuiteoapi/node-sdk@1.64.0
```

Create an app-owned server module, respecting the checkout's stack and locked files. This Next.js reference is server-only; use the equivalent boundary for another supported Node stack. Configuration is read at request time so a build can succeed before runtime credentials are provisioned. Keep the native `client.bitable.v1.*` methods available; the helper does not limit operations to a fixed action list.

The SDK can log exceptions before the caller catches them. In 1.64.0, token acquisition even swallows the HTTP error before a subsequent error reaches the caller. Replace the default logger: retain only normalized HTTP diagnostics in the App's server logs and discard other SDK output. Setting `loggerLevel: error` alone does not make raw exceptions safe.

```ts
// lib/feishu-bitable.ts
import "server-only";
import * as lark from "@larksuiteoapi/node-sdk";

function property(value: unknown, key: string): unknown {
  return typeof value === "object" && value !== null && key in value
    ? Reflect.get(value, key)
    : undefined;
}

function diagnostic(value: unknown): string {
  return (typeof value === "string" || typeof value === "number") &&
    /^[-A-Za-z0-9_.]{1,100}$/.test(String(value))
    ? String(value)
    : "unknown";
}

function requestFailure(value: unknown): Error {
  const response = property(value, "response");
  const body = property(response, "data") ?? value;
  const logId = property(body, "log_id") ??
    property(property(body, "error"), "log_id") ??
    property(property(response, "headers"), "x-tt-logid");
  return new Error(`Feishu request failed: status=${diagnostic(property(response, "status"))}, ` +
    `code=${diagnostic(property(body, "code"))}, log_id=${diagnostic(logId)}`);
}

export async function feishuCall<T extends { code?: number }>(request: () => Promise<T>): Promise<T> {
  let response: T;
  try {
    response = await request();
  } catch (error) {
    throw requestFailure(error);
  }
  if (response.code !== 0) throw requestFailure(response);
  return response;
}

export async function getBitableContext() {
  const appId = process.env.LARK_APP_ID?.trim();
  const appSecret = process.env.LARK_APP_SECRET?.trim();
  const bitableUrl = process.env.BITABLE_URL?.trim();
  const missing = [
    ["LARK_APP_ID", appId], ["LARK_APP_SECRET", appSecret], ["BITABLE_URL", bitableUrl],
  ].filter(([, value]) => !value).map(([name]) => name);
  if (!appId || !appSecret || !bitableUrl) {
    throw new Error("Missing Feishu configuration: " + missing.join(", "));
  }
  let target: URL;
  try {
    target = new URL(bitableUrl);
  } catch {
    throw new Error("Provide a complete Feishu Bitable URL");
  }
  const match = target.pathname.match(/^\/(base|wiki)\/([A-Za-z0-9]+)\/?$/);
  const linkToken = match?.[2];
  if (target.protocol !== "https:" || !/(^|\.)feishu\.cn$/i.test(target.hostname) ||
    target.username || target.password || target.port || !match || !linkToken) {
    throw new Error("Use an HTTPS Feishu /base/ or /wiki/ link");
  }
  const discard = () => {};
  const logSdkError = (...values: unknown[]) => {
    for (const value of values.flat(2)) {
      if (property(value, "response")) console.error(requestFailure(value).message);
    }
  };
  const client = new lark.Client({
    appId, appSecret, appType: lark.AppType.SelfBuild, domain: lark.Domain.Feishu,
    logger: { error: logSdkError, warn: discard, info: discard, debug: discard, trace: discard },
  });
  let appToken = linkToken;
  if (match[1] === "wiki") {
    const response = await feishuCall(() => client.wiki.v2.space.getNode({ params: { token: appToken } }));
    const node = response.data?.node;
    if (node?.obj_type !== "bitable" || !node.obj_token) {
      throw new Error("Wiki target must resolve to a Bitable");
    }
    appToken = node.obj_token;
  }
  const tableId = process.env.BITABLE_TABLE_ID?.trim() || target.searchParams.get("table")?.trim() || undefined;
  const viewId = process.env.BITABLE_VIEW_ID?.trim() || target.searchParams.get("view")?.trim() || undefined;
  return { client, appToken, tableId, viewId };
}

export function tablePath(context: { appToken: string; tableId?: string }) {
  if (!context.tableId) throw new Error("Select a data table and configure BITABLE_TABLE_ID");
  return { app_token: context.appToken, table_id: context.tableId };
}
```

The link supplies identifiers only; SDK requests always use the fixed Feishu API domain. This reference supports mainland Feishu. International Lark requires an explicitly chosen domain/identity; do not derive a credential destination from an arbitrary URL.

The normalizer handles thrown HTTP/SDK errors and HTTP-success responses with nonzero or missing code. Preserve code, HTTP status and log_id when available; classify them using the relevant API documentation. For token-acquisition HTTP 400, the sanitized SDK log retains those diagnostics even if the later SDK error has none; inspect that server log instead of inferring the cause from a generic page error. Do not log the original error, its cause, request headers/config or raw response body. Add a user-facing explanation without reproducing arbitrary upstream messages. Successful calls still require method-specific shape/result validation.

### Resolve the data table and schema

When table ID is absent, use the returned `client` and `appToken` to call `client.bitable.v1.appTable.list` with `path: { app_token: appToken }`. Paginate and validate `data.items`. A unique candidate can be selected and reported; ask the user when multiple exist. Persist the chosen ID in App configuration before normal page requests. An empty or forbidden result is not permission to guess a table.

Read fields with `client.bitable.v1.appTableField.list({ path: tablePath(context), params: { page_size: 100, page_token: pageToken } })`, wrapped in `feishuCall`. Read subsequent pages too. Build forms and filters from actual field names, types, options and writability. Validate table/view ownership through real calls; errors must not silently redirect to another resource. Retain record_id rather than identifying records by nonunique display names.

## Enforce access before SDK calls

Feishu sees the bound app's identity. Neither the visitor's personal Feishu permissions nor Teable table permissions automatically apply to these calls. App login alone does not provide row/field enforcement.

- Authenticate the visitor and validate the requested business operation in every exposed Server Action/Route Handler, using the App's existing trusted server helpers. Keep credentials and the target Base/table server-controlled.
- Accept only validated pagination/filter inputs, record IDs and allowed fields. Derive user-specific scope from the trusted server session, not a browser-supplied user ID. Apply the same scope to records, totals and pagination; recheck record membership before update/delete.
- Treat `BITABLE_VIEW_ID` as a query option, not an authorization boundary. A view filter does not authorize writes or isolate visitors.
- For explicitly requested public displays, expose only a fixed, reviewed read-only projection. Anonymous writes require a separate agreed access/abuse-control design. Do not expose a general anonymous CRUD proxy.

The examples below are SDK patterns inside those checks, not complete public routes. Add the App's actual server-side access policy before connecting UI actions.

## Query and paginate

```ts
// Inside an authorized server-side query function; pageToken is validated input.
const context = await getBitableContext();
const path = tablePath(context);
const response = await feishuCall(() => context.client.bitable.v1.appTableRecord.search({
  path,
  params: { page_size: 100, ...(pageToken ? { page_token: pageToken } : {}) },
  data: {
    ...(context.viewId ? { view_id: context.viewId } : {}),
    // Add the server-enforced business scope and validated user filter here.
    // filter: { conjunction: "and", conditions: [{ field_name: "状态", operator: "is", value: ["进行中"] }] },
  },
}));
if (!response.data || !Array.isArray(response.data.items) ||
  typeof response.data.has_more !== "boolean") {
  throw new Error("Invalid Feishu search response");
}
const { items, has_more, page_token, total } = response.data;
if (has_more && (typeof page_token !== "string" || !page_token.trim() || page_token === pageToken)) {
  throw new Error("Invalid Feishu pagination token");
}
```

Search takes filter/view_id in a POST body and pagination in params. Use explicit page requests: in SDK 1.64.0, `searchWithIterator` catches request errors and can yield `{}` instead of surfacing failure. Preserve empty results as valid only after a successful, structurally valid response.

For a page UI, return items and pagination state explicitly. For export or whole-table statistics, follow has_more until completion; when true, require a nonempty, previously unseen page_token and fail on missing/repeated tokens. Track visited tokens for the whole traversal. Do not call one page “all records” or discard an incomplete traversal's failure. Set page size and traversal bounds to the operation and current API limits; the example uses 100 records/page.

## Create, update and delete

Use the native SDK methods as needed. These are **independent operation examples**, not initialization steps to run together. `client`/`path` come from the bound context; `fields` and `recordId` have passed schema and business-policy checks.

```ts
const created = await feishuCall(() => client.bitable.v1.appTableRecord.batchCreate({
  path, params: { user_id_type: "open_id" },
  data: { records: [{ fields }] },
}));
const updated = await feishuCall(() => client.bitable.v1.appTableRecord.batchUpdate({
  path, params: { user_id_type: "open_id" },
  data: { records: [{ record_id: recordId, fields }] },
}));
const deleted = await feishuCall(() => client.bitable.v1.appTableRecord.batchDelete({
  path, data: { records: [recordId] },
}));
```

- Validate returned data.records, result counts and record IDs for every batch. For update/delete compare the requested IDs; for deletion also require deleted === true. Preserve completed items/batches on partial failure instead of reporting blanket success or failure.
- Use conservative batches of at most 500 for these reference operations, within the pinned SDK's documented limits; check the current official contract before increasing them. Other SDK methods remain available when required and authorized.
- Send only changed fields. Distinguish omission from explicit clearing using each field type's documented semantics. Feishu dates use milliseconds; people fields use the selected ID type in objects such as `{ id: openId }`. Teable filter/value formats do not apply. Handle links, attachments and read-only/computed fields using the actual Feishu schema and method contract; verify complex fields separately.
- Prevent duplicate UI submissions. On a create timeout or incomplete result, inspect by known record IDs or a genuine business identifier before retrying; report an unknown outcome when it cannot be established. Do not apply generic retries to writes. Read retries may be bounded for transient failures/rate limits and should honor Retry-After when supplied.
- Show the concrete records and obtain confirmation before deletion. Functional verification uses explicitly authorized test records; users' existing records are not test fixtures.

## Verify and save

Use the existing App workflow for building, previewing, pushing/importing and publishing. Changing Feishu configuration may require preview refresh and a new publication; do not manually alter platform-managed servers.

Verify real field/record reads and pagination against the bound identity. With authorized test data, verify create → read-back → update → read-back → confirmed delete and its result. Test unauthenticated and out-of-scope calls, including forged record/field/target inputs. Check that browser responses, bundles and logs contain no secrets. A mock or successful build does not prove live authorization.

Report code checks, live reads, live writes and publication separately. Missing credentials or write authorization leave those checks unverified; provide the missing configuration/authorization steps. Saving an App version is not publishing it. Follow the target workspace's publishing restrictions and the user's actual deployment request.

Official references: [Node SDK](https://github.com/larksuite/node-sdk), [record search](https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/bitable-v1/app-table-record/search), [batch create](https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/bitable-v1/app-table-record/batch_create), [batch update](https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/bitable-v1/app-table-record/batch_update), [batch delete](https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/bitable-v1/app-table-record/batch_delete), [Wiki get node](https://open.feishu.cn/document/ukTMukTMukTM/uUDN04SN0QjL1QDN/wiki-v2/space/get_node).
