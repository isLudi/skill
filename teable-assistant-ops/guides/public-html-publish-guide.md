# HTML Publishing

Use this helper only for static links selected under [Page delivery](../SKILL.md#page-delivery). Anyone on the company network with the URL can open it without Teable login; the public Internet cannot reach it. Do not publish here if access must be restricted to specific users.

Inline JavaScript can filter or recalculate embedded data, but cannot refresh it from the source or save changes back. For live data, server logic, login or continued development, follow [App entry](../SKILL.md#app-entry-choose-the-development-path). For a governed report, use [Artifact](artifact-guide.md) only if the deployment supports it.

## Workflow

1. Build a self-contained `.html` or `.htm` file. Inline CSS, JavaScript, SVG, and small data assets; the helper uploads one file and does not discover local dependencies.
2. Check that the file contains no credentials, personal secrets, or links that assume local files.
3. Resolve the directory containing this skill's `SKILL.md`, then run its helper with the actual absolute path:

```bash
node /absolute/path/to/skill/scripts/publish-public-html-file.mjs \
  --file-path ./report.html
```

4. Return the `accessUrl` from the JSON result to the user. The production URL is under `https://internal-pages.os-app.baijia.com/<token>`. Ignore `presignedUrl` and any other storage URL; the stable `accessUrl` is the only deliverable. Open it once from the company network to verify that the page renders and its assets load.

The helper does not invoke or import `@teable/cli`; it reuses credentials from `TEABLE_TOKEN`, `TEABLE_PAT`, or the normal Teable CLI config. The endpoint resolves from `--endpoint`, `TEABLE_ENDPOINT`, saved config, then `https://os.baijia.com`. Prefer environment variables over a command-line token so credentials do not enter shell history.

Re-running the helper creates a new publication. It does not update, version, or revoke an earlier URL.

## Limits And Recovery

| Condition                                         | Action                                                                                               |
| ------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| File exceeds 50 MiB                               | Reduce or remove assets; do not bypass the cap with `upload-attachment`                              |
| Local CSS, JS, or image is missing after publish  | Inline it into the HTML, then publish a new file                                                     |
| Remote assets or API calls fail                   | Keep the file self-contained; published pages block outbound browser connections                     |
| `internal-pages.os-app.baijia.com` is unreachable | Confirm company-network access and Pages service health                                              |
| Server does not return `accessUrl`                | The deployment does not support HTML Publishing; upgrade it before retrying                          |
| Content needs removal or user-level ACLs          | This helper cannot delete, revoke or restrict links. For new publications, resolve access requirements via [Page delivery](../SKILL.md#page-delivery). |

Published pages are sandboxed and block outbound browser connections and form submissions, so keep the HTML self-contained.
