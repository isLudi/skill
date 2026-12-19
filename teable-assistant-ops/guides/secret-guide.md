# Secrets Guide

Use `teable secret` for credentials consumed by a specific app or automation. Credentials are personal and write-only; resources receive them through grants under an environment-variable alias. Use [env-guide.md](env-guide.md) only for personal chat environment variables.

## Credential and grant workflow

1. Run `secret list` without a resource to find secrets and OAuth connections you own; values are never returned.
2. For a new plaintext credential, store and grant it atomically with `secret set --grant`. For an existing secret or OAuth connection, use `secret grant`.
3. Run `secret list --resource app:appXXX` or `--resource automation:wflXXX` to verify bindings and find unbound placeholders expected by resource code.
4. Revoke a grant when only one resource should lose access. Delete the secret only when every grant should lose it.

Resource identifiers must use `app:<id>` or `automation:<id>`. Aliases become `process.env.ALIAS` for secrets and must be uppercase identifiers. Prefer the resource's unbound placeholder name when one exists.

## Baijia legacy resource-env fallback

Use this compatibility path only on `https://os.baijia.com` when the resource credential route itself is absent: `teable secret list --resource app:appXXX --endpoint https://os.baijia.com` returns HTTP 404 / `Cannot GET /api/credential/...`. Do not use it for authentication, authorization, validation, or server errors.

1. Confirm the host advertises the legacy contract with `teable search-api --query 'environment variable' --base-id bseXXX --endpoint https://os.baijia.com`. The result must describe `GET` and `POST /env-variable` with `scope` plus `scopeId`.
2. Read the resource metadata before writing:

   ```bash
   teable call-api --method GET --url '/env-variable' \
     --params '{"scope":"app","scopeId":"appXXX"}' \
     --base-id bseXXX --endpoint https://os.baijia.com
   ```

3. Upsert each required key with `POST /env-variable` and a body shaped like `{"scope":"app","scopeId":"appXXX","key":"SERVICE_KEY","value":"<secret>","description":"..."}`. For workflows, use `scope: "automation"` and its workflow ID. Build the body from a protected local source or in-memory value; do not echo it, put it in source control, upload `.env`, or include it in receipts. The API response and later list calls return metadata, never values.
4. Re-list the resource and verify the expected key names. For an App, restart preview to load the new env, test the affected behavior, then publish again so the live deployment receives it. Saving an env row does not update an already-running published container.

The legacy rows are encrypted and injected as `process.env.KEY`, but they are resource-scoped rather than personal credentials with reusable grants. Prefer `teable secret` whenever `/api/credential` exists. The installed CLI may intentionally limit the `env` command to user scope; use `call-api` for this verified legacy contract instead of changing Teable or application code.

## Safety rules

- Treat values as irretrievable after writing; retain them in the user's password manager or source vault.
- A duplicate personal key fails safely. Rotate only when replacement is intentional: every existing grant sees the new value.
- An existing alias is not rebound unless replacement is explicitly requested. Inspect resource bindings before replacing it.
- `secret revoke` keeps the credential and its other grants. `secret delete` removes the credential and **all** grants; verify the secret ID and impacted resources first.
- Granting later can enter a resource approval flow; use atomic set-and-grant when creating a credential specifically for one resource.
