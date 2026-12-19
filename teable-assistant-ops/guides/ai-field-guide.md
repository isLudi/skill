# AI Field Guide

Use AI fields for per-row AI work (classification, tagging, extraction, summary, translation, rating, image generation). Generation runs server-side per cell; do not read rows and write generated text back yourself.

## Workflow

1. **Read the config doc** — `field ai-docs` (same as `get-doc --topic field.ai`). It resolves the text and image models available to the current project; take model keys and the `aiConfig` shape from it instead of hardcoding names.
2. **Create or update the field** with `--ai-config` (`field create` / `field update`). Setting `aiConfig` does not generate anything.
3. **Generate** — `field ai-fill --table-id tblXXX --field-id fldXXX`. It returns a `taskId` immediately; success means the task was accepted, not that values exist.
4. **Wait once for everything** — after triggering every AI field, run `field ai-status --table-id tblXXX --poll` (add `--field-ids` to narrow). `running` lists per-field progress; `done` means nothing is running.
5. **Read cells back** with `record get` before reporting. `done` also covers failed runs, so the cell contents are the only evidence of success.

## Decisions and pitfalls

| Situation | Do |
|-----------|----|
| Re-running over a field that already has values | Default `--mode all` overwrites every cell, including manual edits. Use `--mode emptyOnly` unless the user asked to regenerate everything |
| First run on a large table | Fill one row first (`--record-id recXXX`) and check the output, then fill the rest; `--view-id` limits the batch to a view's records |
| Several AI fields on one table | Trigger each, then poll once; do not poll after each trigger |
| `ai-status --poll` ends with `timeout` | Report generation as still running; do not trigger the field again |
| Need to see what is running without waiting | `field ai-status` without `--poll` |
