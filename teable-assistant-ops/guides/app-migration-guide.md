# Migrate an Existing Application to Teable

Use after the user explicitly chooses to move an existing application into Teable. Follow the [app entry](../SKILL.md#app-entry-choose-the-development-path) for any missing local/cloud choice. An existing local project normally continues local development; source supplied only as a reference stays a reference.

## Understand the source and agree on material changes

Request the source directory, ZIP or repository only after migration intent is clear; reuse material already supplied. Use the user-selected source; if none was supplied, ask for it instead of searching neighboring projects for a substitute. Read the source and project instructions before asking questions the files can answer. A running app or screenshots can help compare behavior, but do not replace missing source.

Identify the pages, business calculations, data sources, login/roles, notifications, scheduled tasks, persistence, build scripts and runtime dependencies. Preserve the original layout, copy and behavior unless the user requests changes. Keep the original source intact and adapt app-owned code in a separate Teable checkout.

Resolve only choices that affect the migration:

| Decision | What to establish |
| --- | --- |
| Data | Keep accessing the original source, migrate data, or configure ongoing sync; where users maintain it afterward |
| Access | Login provider, who may enter, which records each role may see, who may perform privileged actions |
| Integrations | External credentials and resource access, notification identity/recipients, scheduled work |
| Adaptation | Which existing features need changes to run in the target scaffold |

A migration request does not automatically authorize changing the data source, redesigning pages, dropping features or adding new business switches. Present material changes with their impact before implementing them. Reuse decisions already made.

For Feishu data, read [Feishu Bitable](feishu-bitable-guide.md): data may stay in Feishu, with the app server using the official Node SDK. Reading a table as the developer does not prove the deployed application's identity can read it.

## Initialize the target and port the functionality

Use [Local App Development](app-development-guide.md) for target resolution, CLI setup, scaffold instructions, secrets, code saving and conflict handling. Preserve the selected Project and any already-created empty App. Create a new target with `app init`, or use `app clone` for the empty target; follow that guide's scaffold fallback if it has no code yet.

The platform currently builds Next.js standalone on Node/Linux. An Express server or another framework needs actual route/runtime adaptation; importing its files alone does not make it compatible. Keep the platform-owned scaffold files and credentials intact. Move reusable UI, assets and business logic into app-owned files; preserve styles and interactions while using maintainable components. Read the checkout's instructions for the actual build and preview contract.

A user-provided ZIP is input material: extract and adapt its contents. Before copying source into the target, identify bundled business snapshots and runtime caches. Preserve public static data and seed resources required by the application. Apply the confirmed data/storage decisions to business snapshots; ask only when their purpose or destination remains unclear. Keep runtime caches and generated build outputs out of code versions.

Run the appropriate local checks, then save with `app push` through the official CLI checkout/version workflow. Normal migration does not require the legacy source-ZIP import helper.

## Continue in the selected development mode

- **Local**: keep the checkout as the development workspace and use `app pull` / `app push` for later changes.
- **Cloud**: the current agent can read local material and save the adapted code through CLI before handing over to App Builder. Return the actual App editor link, or use `app update` for the user's requested cloud iteration. Read [App Builder](app-builder-guide.md) for completion tracking; pass the user's requirement and verified source context, without starting a second app or regenerating an approximation from a summary.

Using CLI to transfer code does not change the user's chosen development mode. Carry the target, confirmed source/data choices and remaining authorization steps into the handoff. When switching modes, reconcile with the latest saved code before editing.

## Verify the migrated application

Use the agreed source and representative inputs as the comparison baseline. If the source package and running application differ in ways that affect the migration, ask which version to follow only when existing instructions do not resolve the choice. Align inputs and data versions for comparison; identify conditions that could not be aligned instead of attributing every difference to migration.

Check the agreed layout/copy, key interactions, business outputs, login/role boundaries and required external connections. After changing data reads, writes or calculations, verify normal, boundary and relevant permission cases on the affected paths, using authorized test data for write checks. Verify the target preview and one subsequent edit in the selected development mode, so saving code and continuing development are both covered.

Separate mock-data checks from real-source validation. If the original application cannot run, a comparison baseline is missing or external access is unavailable, continue independently verifiable work and list the verified parts and remaining gaps; do not claim full equivalence. Report the target App and saved version; saving and preview are separate from publication. Follow the checkout's publishing instructions only when publication is requested.
