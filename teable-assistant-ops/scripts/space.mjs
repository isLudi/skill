#!/usr/bin/env node

import { realpathSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolveAuth } from "./lib/teable-auth.mjs";

const HELP = `Usage: node space.mjs <list|personal-space> [options]

  list            List the current user's owner/creator Space options (read only).
  personal-space  Return the current user's personal Space;
                  initialize or repair it only when a successful query finds none.

  --endpoint <origin>  Override the saved endpoint; use its authorized login.
  --pretty             Indent JSON output.
  -h, --help           Show help.

Requires Node 22+. Auth: TEABLE_TOKEN / TEABLE_PAT, or saved CLI OAuth/PAT.
Neither operation requires a baseId or appId.`;

function parseArgs(argv) {
  if (argv.includes("--help") || argv.includes("-h")) return { help: true };
  const [command, ...args] = argv;
  const options = { command };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--pretty") { options.pretty = true; continue; }
    if (args[i] !== "--endpoint") throw new Error(`Unknown option: ${args[i]}`);
    const value = args[++i];
    if (!value || value.startsWith("--")) throw new Error("Missing value for --endpoint");
    options.endpoint = value;
  }
  return options;
}

function isSpaceOption(space) {
  return /^spc[a-zA-Z0-9]+$/.test(space?.id ?? "")
    && typeof space?.name === "string" && space.name.trim().length > 0
    && ["PERSONAL", "TEAM", "ENTERPRISE"].includes(space.spaceType);
}

export async function execute(options, { authenticate = resolveAuth, fetchImpl = fetch } = {}) {
  const { command } = options;
  if (!["list", "personal-space"].includes(command)) {
    throw new Error("Choose list or personal-space; see --help");
  }
  const auth = await authenticate({ endpoint: options.endpoint });
  const endpoint = new URL(auth.endpoint);
  if (!["http:", "https:"].includes(endpoint.protocol) || endpoint.username || endpoint.password || endpoint.pathname !== "/" || endpoint.search || endpoint.hash) {
    throw new Error("Endpoint must be an HTTP(S) origin without credentials or a path");
  }
  async function request(path, method) {
    const response = await fetchImpl(`${endpoint.origin}/api/teable${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${auth.token}`,
        ...(process.env.TEABLE_TRAFFIC_ENV ? { "traffic-env": process.env.TEABLE_TRAFFIC_ENV } : {}),
      },
      redirect: "error",
      signal: AbortSignal.timeout(30_000),
    });
    if (!response.ok) throw new Error(`Space API ${path} request failed (HTTP ${response.status}); inspect current state before retrying`);
    return response;
  }

  const response = await request("/space-options", "GET");
  const spaces = await response.json();
  if (response.status !== 200 || !Array.isArray(spaces) || !spaces.every(isSpaceOption)) {
    throw new Error("Invalid space-options response; personal Space initialization was not attempted");
  }
  if (command === "list") return spaces;

  const personal = spaces.filter((space) => space.spaceType === "PERSONAL");
  if (personal.length > 1) {
    throw new Error("Multiple personal Spaces were returned; resolve the ambiguity with the user");
  }
  let space = personal[0];
  if (!space) {
    const ensured = await request("/personal-space/ensure", "POST");
    space = await ensured.json();
    if (ensured.status !== 200 || !isSpaceOption(space) || space.spaceType !== "PERSONAL"
      || !["existing", "created", "repaired"].includes(space.result)) {
      throw new Error("Invalid personal-space/ensure response; no personal Space ID can be used");
    }
  }
  return { endpoint: endpoint.origin, spaceId: space.id, spaceName: space.name };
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
