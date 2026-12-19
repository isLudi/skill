# CLI Installation and Compatibility

## Existing users

Reuse an installed CLI when the requested command and options are available. Inspect `teable --version` and the relevant command's `--help` when checking compatibility. A skill update does not require every user to upgrade their CLI or Node.js.

If a required command or option is missing, stop before writes and tell the user which capability is unavailable. Read the installation/upgrade target from `engines.teableCli` and the Node.js requirement from `engines.node` in this skill's `metadata.json`. Obtain approval before changing an existing CLI or Node environment; never silently upgrade or downgrade a global installation. A deployment-side 401/403/404/5xx must be diagnosed as authentication, permissions, route availability or a server failure, not automatically treated as a CLI version problem.

The pinned version is a documentation and installation baseline, not a guarantee that every upstream feature is enabled on Baijia. Follow each module's deployment-specific boundaries. Newer versions may change APIs or apply app template migrations and must not be assumed compatible solely from their version number.

## Installation and explicit upgrade

The installer checks the Node.js requirement from `metadata.json` only when it needs to install the configured CLI. It preserves an existing CLI by default and does not change Node.js itself. If Node is insufficient, ask the user to select a compatible environment with their version manager rather than replacing their system Node.

Run from this skill's directory:

```bash
# Reuse an existing CLI, or install the pinned version if absent.
bash scripts/install.sh

# Only after the user approves changing the existing CLI.
bash scripts/install.sh --upgrade
```

Both installation paths read the exact package version from `metadata.json`; neither follows npm latest. After installation, verify `teable --version` matches that configured target. If another binary shadows it on PATH, resolve that before proceeding.

## Authentication

Use browser OAuth against `https://os.baijia.com`. First login and reauthentication use:

```bash
teable auth login --endpoint https://os.baijia.com
```

For new work without a specified Project, continue with [Project selection and personal Space](../SKILL.md#project-selection-and-personal-space).

For SSH/container environments where a local browser callback cannot arrive, consult `teable auth login --help` for device-code support before using it; the deployment must also support that grant.

PAT authentication is an alternative when OAuth is unavailable. Obtain the token from the target deployment's personal-access-token settings; keep it out of chat, logs and source control. Prefer a protected environment variable over a literal token in a shell command, and scope it to the intended operation so it does not override unrelated OAuth use.

## Configuration and verification

The user config is `~/.teable/cli/config.json`. Directory-level authentication writes `<dir>/.teable/cli/config.json`; app checkouts also bind their project and endpoint through `.teable/app.json`. Keep both out of Git and use CLI configuration commands instead of editing credentials manually.

Verify the saved endpoint is `https://os.baijia.com`.

`TEABLE_TOKEN` / `TEABLE_PAT` in the shell take precedence over directory-level OAuth. When the user chooses directory OAuth, exclude them for that command only, from inside the authenticated directory:

```bash
env -u TEABLE_TOKEN -u TEABLE_PAT teable app versions --app-id appXXXX
```

Do not unset them globally or overwrite the global login.

After installation or upgrade, verify the active CLI version. After login, verify the account and endpoint once, then resume the task's required business read or helper. Normal tasks reuse the installed CLI and saved login; authentication failures require authentication diagnosis, while an unavailable command or option requires a compatibility check. Do not print config files containing credentials.
