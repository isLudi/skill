#!/usr/bin/env node

// Binary source transfer using the existing CLI auth.
// App packaging, verification and publishing follow local-app-publish-guide.md.
import { lstat, mkdir, readFile, writeFile } from "node:fs/promises";
import { realpathSync } from "node:fs";
import { basename, dirname, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { resolveAuth } from "./lib/teable-auth.mjs";
import { execute as executeSpace } from "./space.mjs";

export const MAX_SOURCE_ZIP_BYTES = 20 * 1024 * 1024;

const HELP = `Usage: node app-source.mjs <inspect|export|import> [options]

  inspect  Read App metadata without exposing credentials.
  export   Download cloud source to a new --output <private.zip>.
  import   Upload --file <source.zip> with --expected-version <integer>.
           Existing code requires --backup-path <new-private.zip>.

  --base-id <id>       Required for inspect/export/import.
  --app-id <id>        Required for inspect/export/import.
  --endpoint <origin>  Override the saved endpoint; use its authorized login.
  --pretty             Indent JSON output.
  -h, --help           Show help.

Requires Node 22+. Auth: TEABLE_TOKEN / TEABLE_PAT, or saved CLI OAuth/PAT.
Import replaces saved source and preview; it does NOT publish.
Version checks detect observed changes; the server has no atomic import CAS.
ZIP content/dependency checks belong to the guide. Imports are never retried.
Legacy personal-space calls delegate to space.mjs personal-space.`;

function parseArgs(argv) {
  if (argv.includes("--help") || argv.includes("-h")) return { help: true };
  const [command, ...args] = argv;
  const options = { command };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--pretty") { options.pretty = true; continue; }
    const name = args[i].replace(/^--/, "");
    if (!args[i].startsWith("--") || !["base-id", "app-id", "endpoint", "file", "output", "backup-path", "expected-version"].includes(name)) {
      throw new Error(`Unknown option: ${args[i]}`);
    }
    const value = args[++i];
    if (!value || value.startsWith("--")) throw new Error(`Missing value for --${name}`);
    options[name] = value;
  }
  return options;
}

function assertZip(buffer, operation) {
  if (buffer.length < 4 || buffer.readUInt32LE(0) !== 0x04034b50) {
    throw new Error(`${operation}: expected a nonempty ZIP archive`);
  }
}

function assertVersion(app, expected) {
  if (app.version !== expected) {
    throw new Error(`Cloud source changed (expected v${expected}, found v${app.version}); reconcile before importing`);
  }
}

async function writePrivateZip(path, bytes) {
  const output = resolve(path);
  await mkdir(dirname(output), { recursive: true, mode: 0o700 });
  await writeFile(output, bytes, { flag: "wx", mode: 0o600 });
  return output;
}

export async function execute(options, { authenticate = resolveAuth, fetchImpl = fetch } = {}) {
  const { command } = options;
  if (!["personal-space", "inspect", "export", "import"].includes(command)) throw new Error("Choose personal-space, inspect, export or import; see --help");
  if (command === "personal-space") return executeSpace(options, { authenticate, fetchImpl });
  const baseId = options["base-id"];
  const appId = options["app-id"];
  if (!/^bse[a-zA-Z0-9]+$/.test(baseId || "") || !/^app[a-zA-Z0-9]+$/.test(appId || "")) {
    throw new Error("Explicit --base-id and --app-id are required");
  }
  if (command === "export" && !options.output) throw new Error("export requires --output");
  let bytes;
  let expected;
  if (command === "import") {
    if (!options.file || !/^\d+$/.test(String(options["expected-version"] ?? ""))) {
      throw new Error("import requires --file and --expected-version (a nonnegative integer)");
    }
    expected = Number(options["expected-version"]);
    if (!Number.isSafeInteger(expected)) throw new Error("Invalid expected version");
    const info = await lstat(options.file);
    if (!info.isFile() || info.size > MAX_SOURCE_ZIP_BYTES) throw new Error("Source must be a regular ZIP file of at most 20 MiB");
    bytes = await readFile(options.file);
    if (bytes.length > MAX_SOURCE_ZIP_BYTES) throw new Error("Source ZIP exceeds 20 MiB");
    assertZip(bytes, "Import");
  }

  const auth = await authenticate({ endpoint: options.endpoint });
  const endpoint = new URL(auth.endpoint);
  if (!["http:", "https:"].includes(endpoint.protocol) || endpoint.username || endpoint.password || endpoint.pathname !== "/" || endpoint.search || endpoint.hash) {
    throw new Error("Endpoint must be an HTTP(S) origin without credentials or a path");
  }
  const root = `${endpoint.origin}/api/base/${baseId}/app/${appId}`;
  async function request(suffix, init = {}, timeout = 30_000) {
    const response = await fetchImpl(`${root}${suffix}`, {
      ...init,
      headers: {
        Authorization: `Bearer ${auth.token}`,
        ...(process.env.TEABLE_TRAFFIC_ENV ? { "traffic-env": process.env.TEABLE_TRAFFIC_ENV } : {}),
      },
      redirect: "error",
      signal: AbortSignal.timeout(timeout),
    });
    // Error bodies may contain source/configuration. Do not echo them.
    if (!response.ok) throw new Error(`Source API ${suffix || "read"} request failed (HTTP ${response.status}); inspect current state before retrying`);
    return response;
  }
  async function getApp() {
    const app = await (await request("")).json();
    if (app.id !== appId || app.baseId !== baseId || !Number.isSafeInteger(app.version) || typeof app.hasCode !== "boolean") {
      throw new Error("App metadata did not match the requested target or supported source contract");
    }
    return app;
  }
  const app = await getApp();
  const target = { endpoint: endpoint.origin, baseId, appId };
  if (command === "inspect") {
    return {
      ...target, name: app.name, version: app.version, hasCode: app.hasCode,
      accessUrl: app.accessUrl, systemDomainUrl: app.systemDomainUrl,
      previewUrl: app.metaData?.previewUrl, publicUrl: app.metaData?.publicUrl,
      publishedVersion: app.metaData?.publishedVersion,
      deploymentStatus: app.metaData?.deploymentStatus,
      deploymentId: app.metaData?.deploymentId,
    };
  }

  async function exportSnapshot(output) {
    const archive = Buffer.from(await (await request("/export-code", {}, 300_000)).arrayBuffer());
    assertZip(archive, "Export");
    assertVersion(await getApp(), app.version);
    return writePrivateZip(output, archive);
  }
  if (command === "export") {
    if (!app.hasCode) throw new Error("App has no source to export");
    return { ...target, version: app.version, output: await exportSnapshot(options.output) };
  }

  assertVersion(app, expected);
  let backupPath;
  if (app.hasCode) {
    if (!options["backup-path"]) throw new Error("Existing cloud code requires a new private --backup-path");
    backupPath = await exportSnapshot(options["backup-path"]);
  }
  assertVersion(await getApp(), expected);
  const form = new FormData();
  form.append("file", new Blob([bytes], { type: "application/zip" }), basename(options.file));
  let result;
  try {
    result = await (await request("/import-code", { method: "POST", body: form }, 900_000)).json();
  } catch {
    throw new Error("Import outcome is unknown or failed; inspect cloud version/history/source before retrying. No retry was made.");
  }
  if (!Number.isSafeInteger(result.version) || result.version <= expected || !Number.isSafeInteger(result.filesCount) || result.filesCount < 1) {
    throw new Error("Unexpected import response; inspect cloud version/history/source before retrying");
  }
  return { ...target, stage: "imported", version: result.version, filesCount: result.filesCount, previewUrl: result.previewUrl, backupPath };
}

export async function main(argv = process.argv.slice(2)) {
  const options = parseArgs(argv);
  if (options.help) { process.stdout.write(`${HELP}\n`); return; }
  const result = await execute(options);
  process.stdout.write(`${JSON.stringify(result, null, options.pretty ? 2 : undefined)}\n`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  main().catch((error) => {
    process.stderr.write(`${JSON.stringify({ success: false, error: error.message })}\n`);
    process.exitCode = 1;
  });
}
