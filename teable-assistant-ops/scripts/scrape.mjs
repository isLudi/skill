#!/usr/bin/env node

import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { resolveAuth } from "./lib/teable-auth.mjs";

const HELP = `Usage: node scrape.mjs <datasets|trigger|status> [options]

  datasets                  Show the supported Baijia dataset inputs; no network.
  trigger --dataset-id <id> --inputs '<JSON array>' --base-id <id>
  status --snapshot-id <id> --base-id <id>

  --endpoint <origin>        Override the saved endpoint; use matching auth.
  --pretty                   Indent JSON output.
  --help                     Show help.

Uses existing CLI OAuth/PAT or TEABLE_TOKEN/TEABLE_PAT. Trigger is billed by
returned records; it is never retried. Status makes one request, with no loop.
Input values must be strings; discovery modes and generic limits are unsupported.`;

export async function loadDatasets() {
  return JSON.parse(await readFile(new URL("./scrape-datasets.json", import.meta.url), "utf8"));
}

function parseArgs(argv) {
  if (argv.includes("--help") || argv.includes("-h")) return { help: true };
  const [command, ...args] = argv;
  const options = { command };
  const allowed = command === "trigger"
    ? ["base-id", "dataset-id", "inputs", "endpoint"]
    : command === "status" ? ["base-id", "snapshot-id", "endpoint"] : [];
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--pretty") { options.pretty = true; continue; }
    const key = args[i].replace(/^--/, "");
    if (!args[i].startsWith("--") || !allowed.includes(key) || Object.hasOwn(options, key)) {
      throw new Error("Unknown, duplicate or unsupported option; see --help");
    }
    const value = args[++i];
    if (!value || value.startsWith("--")) throw new Error("Missing option value; see --help");
    options[key] = value;
  }
  return options;
}

function validateInputs(options, catalog) {
  const dataset = catalog.find((entry) => entry.id === options["dataset-id"]);
  if (!dataset) throw new Error("Unsupported dataset; use datasets to inspect the Baijia catalog");
  let inputs;
  try { inputs = JSON.parse(options.inputs); } catch { throw new Error("inputs must be a JSON array"); }
  if (!Array.isArray(inputs) || !inputs.length) throw new Error("inputs must be a nonempty array");
  for (const input of inputs) {
    if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("Each input must be an object");
    for (const [key, value] of Object.entries(input)) {
      if (!dataset.inputs.includes(key) || typeof value !== "string") {
        throw new Error("Input contains an unsupported field or non-string value; inspect datasets");
      }
    }
    for (const key of dataset.inputs) {
      if (!input[key]?.trim() && !Object.hasOwn(dataset.defaults || {}, key)) {
        throw new Error(`Missing required dataset input: ${key}`);
      }
    }
  }
  return { datasetId: dataset.id, inputs };
}

function origin(value) {
  let url;
  try { url = new URL(value); } catch { throw new Error("Endpoint must be an HTTP(S) origin"); }
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password || url.pathname !== "/" || url.search || url.hash) {
    throw new Error("Endpoint must be an HTTP(S) origin without credentials or a path");
  }
  return url.origin;
}

export async function execute(options, { authenticate = resolveAuth, fetchImpl = fetch } = {}) {
  const catalog = await loadDatasets();
  if (options.command === "datasets") return { datasets: catalog };
  if (!["trigger", "status"].includes(options.command)) throw new Error("Choose datasets, trigger or status; see --help");
  const baseId = options["base-id"];
  if (!/^bse[a-zA-Z0-9]+$/.test(baseId || "")) throw new Error("Explicit --base-id is required");
  const isTrigger = options.command === "trigger";
  const body = isTrigger ? validateInputs(options, catalog) : undefined;
  const snapshotId = options["snapshot-id"];
  if (!isTrigger && !/^[a-zA-Z0-9_-]+$/.test(snapshotId || "")) throw new Error("Invalid or missing --snapshot-id");
  if (options.endpoint) origin(options.endpoint);
  let auth;
  try { auth = await authenticate({ endpoint: options.endpoint }); }
  catch { throw new Error("Authentication failed; check CLI login and the intended endpoint. No scrape request was sent."); }
  const endpoint = origin(auth.endpoint);
  const suffix = isTrigger ? "trigger" : `snapshot/${encodeURIComponent(snapshotId)}`;
  let response;
  try {
    response = await fetchImpl(`${endpoint}/api/base/${baseId}/scrape/${suffix}`, {
      method: isTrigger ? "POST" : "GET",
      headers: {
        Authorization: `Bearer ${auth.token}`,
        Accept: "application/json",
        ...(isTrigger ? { "Content-Type": "application/json" } : {}),
        ...(process.env.TEABLE_TRAFFIC_ENV ? { "traffic-env": process.env.TEABLE_TRAFFIC_ENV } : {}),
      },
      ...(isTrigger ? { body: JSON.stringify(body) } : {}),
      redirect: "error",
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new Error(isTrigger
      ? "Trigger outcome unknown (network/timeout/redirect). No retry was made; reconcile the original request before triggering again."
      : "Status request failed; retry status with the same snapshot ID, not trigger.");
  }
  if (!response.ok) throw new Error(`Scrape API HTTP ${response.status}; no retry was made.${isTrigger ? " If acceptance is uncertain, reconcile before triggering again." : " Keep the original snapshot ID."}`);
  let result;
  try { result = await response.json(); } catch {
    throw new Error(isTrigger ? "Invalid trigger response; outcome unknown. Do not trigger again without reconciliation." : "Invalid status response; keep the original snapshot ID.");
  }
  if (isTrigger) {
    if (!/^[a-zA-Z0-9_-]+$/.test(result?.snapshotId || "")) throw new Error("Trigger returned no valid snapshot ID; outcome unknown. Do not trigger again without reconciliation.");
    return { endpoint, baseId, snapshotId: result.snapshotId };
  }
  if (!["pending", "ready", "error"].includes(result?.status)) throw new Error("Unknown scrape status; keep the original snapshot ID");
  return {
    endpoint, baseId, snapshotId, status: result.status,
    ...(result.status === "ready" ? { data: result.data } : {}),
    ...(result.status === "error" ? { error: "Scrape failed or snapshot unavailable; no retry was made." } : {}),
  };
}

export async function main(argv = process.argv.slice(2)) {
  const options = parseArgs(argv);
  if (options.help) { process.stdout.write(`${HELP}\n`); return; }
  const result = await execute(options);
  process.stdout.write(`${JSON.stringify(result, null, options.pretty ? 2 : undefined)}\n`);
  if (result.status === "error") process.exitCode = 1;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  main().catch((error) => {
    process.stderr.write(`${JSON.stringify({ success: false, error: error.message })}\n`);
    process.exitCode = 1;
  });
}
