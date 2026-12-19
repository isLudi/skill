# Scraping Guide — Baijia API

Use scraping for structured public data from supported platforms, not for ordinary page reading. This deployment uses a predefined dataset/snapshot API. Run the skill's `scripts/scrape.mjs` helper, not the official CLI's endpoint/job commands: the official `call-api` embedded catalog does not include these legacy routes.

**Official scrape docs do not apply here.** The CLI's `scrape` command group (`search`, `inspect`, `run`, `status`), `get-doc --topic scrape.guide` and the mirrored `api-reference/scrape.guide.md` describe an endpoint catalog with credit billing and job IDs that this deployment does not serve. Do not follow their workflow or reuse their endpoint IDs; use only this guide and the dataset reference below.

## Select the dataset and inputs

**Required:** read [Dataset Reference](../api-reference/scrape.datasets.md) before triggering. Run `node <skill-dir>/scripts/scrape.mjs datasets --pretty` to inspect the supported dataset IDs, input keys and defaults without network access. `<skill-dir>` is the directory of the installed skill; keep the current working directory in the user's intended project so directory-level CLI auth can be found.

- Use the symbolic dataset ID, such as `amazon_product`; raw provider `gd_...` IDs are not accepted.
- Include every required input without a default. All input values must be strings, including numeric counts. Batch only inputs for the same dataset.
- Dataset-specific count fields and discovery behavior are fixed by the Baijia contract. There is no client-controlled `discoverBy`, generic `limitPerInput`, guaranteed ten-record default, or general dataset-search route. Unknown fields are rejected locally rather than silently discarded by the server.
- If no listed dataset supports the user's requested platform or mode, report that boundary; do not guess another dataset or use the official scraper catalog as proof that Baijia supports it.
- Returned successful records are billed by the backend. Keep inputs and dataset-specific counts within the user's requested scope; do not promise a universal result cap.

## Trigger once

Use an explicit project ID and the authorized endpoint. The helper reuses CLI PAT/OAuth configuration, including directory-level auth and token refresh, or scoped `TEABLE_TOKEN` / `TEABLE_PAT` overrides. It forwards `TEABLE_TRAFFIC_ENV` when set. Never expose credentials, request a provider API key, or run helpers in parallel with other commands that refresh the same OAuth login.

```bash
node <skill-dir>/scripts/scrape.mjs trigger \
  --base-id bseXXXX \
  --dataset-id amazon_product \
  --inputs '[{"url":"https://www.amazon.com/dp/B0CFLD1MQ1"}]'
```

The request is `POST /api/base/{baseId}/scrape/trigger` with `{datasetId, inputs}`. Success returns a `snapshotId`; retain it with its project and endpoint. The helper does not retry or publish anything.

If a timeout, transport error or invalid response makes acceptance uncertain, stop and reconcile the original request. The legacy API has no client idempotency key or lookup-by-request endpoint; repeating trigger may create another billed job. A server error is not permission to switch CLI versions or silently try another provider.

## Poll the same snapshot

```bash
node <skill-dir>/scripts/scrape.mjs status \
  --base-id bseXXXX \
  --snapshot-id s_XXXX
```

Each invocation performs one `GET /api/base/{baseId}/scrape/snapshot/{snapshotId}` request:

| Status | Action |
|--------|--------|
| `pending` | Wait before querying the same snapshot again; never re-trigger to resume it |
| `ready` | Use the returned `data`; inspect per-record errors before reporting success |
| `error` | Report failure; the helper exits nonzero and does not retry |

Use a bounded polling period and report a still-pending job with its snapshot ID when that period ends. Authentication/permission failures require fixing the login or access; a missing route or provider configuration requires deployment support. Do not bypass these failures by triggering again.
