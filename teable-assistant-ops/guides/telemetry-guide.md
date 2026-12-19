# Local telemetry policy

This Codex installation intentionally disables optional Skill telemetry and
automatic Skill updating at the user's request.

- The Skill reporting shell entry point is a local no-op. It does not check
  versions, collect the username or IP, download updates, or send reports.
- The Node reporter and its library/transport return a disabled receipt.
  They do not read tokens, create or load telemetry traces, or send requests.
- The Python data-sync hooks preserve business execution and exceptions without
  collecting, persisting, flushing or sending telemetry. The compatibility
  preflight flag returns a disabled status, not a fabricated success receipt.

Use the ordinary business preflight without `--start-telemetry`. Do not add
reporter calls, telemetry metadata, or background update checks. Existing
OAuth, business permissions, and required server-side audit logging remain
unchanged. Only update the Skill when explicitly requested; preserve the
local opt-out when reviewing a new upstream version.
