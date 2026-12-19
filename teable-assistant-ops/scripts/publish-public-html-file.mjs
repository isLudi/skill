#!/usr/bin/env node

import { readFile, stat } from "node:fs/promises";
import { basename, extname, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { TextDecoder } from "node:util";
import { resolveAuth } from "./lib/teable-auth.mjs";

export const PUBLIC_HTML_UPLOAD_TYPE = 1000;
export const MAX_PUBLIC_HTML_FILE_SIZE = 50 * 1024 * 1024;

const CONTENT_TYPE = "text/html; charset=utf-8";

function usage() {
  return [
    "Usage: node publish-public-html-file.mjs --file-path <file> [options]",
    "",
    "Options:",
    "  --file-path <file>  Self-contained .html or .htm file (required)",
    "  --endpoint <url>    Teable origin; defaults to saved config or https://os.baijia.com",
    "  --token <token>     PAT override; prefer TEABLE_TOKEN or TEABLE_PAT",
    "  --pretty            Pretty-print the JSON result",
    "  -h, --help          Show this help",
  ].join("\n");
}

function parseArgs(argv) {
  const options = { pretty: false, help: false };
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === "--pretty") {
      options.pretty = true;
      continue;
    }
    if (arg === "--help" || arg === "-h") {
      options.help = true;
      continue;
    }

    const match = arg.match(/^--(file-path|endpoint|token)(?:=(.*))?$/);
    if (!match) throw new Error(`Unknown argument: ${arg}`);
    const value = match[2] ?? argv[++index];
    if (!value || value.startsWith("--"))
      throw new Error(`Missing value for --${match[1]}`);
    options[match[1].replace("-path", "Path")] = value;
  }
  return options;
}

async function responseJson(response, operation) {
  const text = await response.text();
  let data;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = undefined;
  }
  if (!response.ok) {
    const serverMessage =
      (typeof data?.message === "string" && data.message) ||
      (typeof data?.error === "string" && data.error) ||
      text ||
      response.statusText;
    throw new Error(
      `${operation} failed (${response.status}): ${serverMessage}`,
    );
  }
  if (!data || typeof data !== "object") {
    throw new Error(`${operation} returned invalid JSON`);
  }
  return data;
}

function apiHeaders(token, withJsonBody = false) {
  const headers = {
    Accept: "application/json",
    Authorization: `Bearer ${token}`,
  };
  if (withJsonBody) headers["Content-Type"] = "application/json";
  if (process.env.TEABLE_TRAFFIC_ENV)
    headers["traffic-env"] = process.env.TEABLE_TRAFFIC_ENV;
  return headers;
}

function normalizeUploadHeaders(rawHeaders) {
  if (
    !rawHeaders ||
    typeof rawHeaders !== "object" ||
    Array.isArray(rawHeaders)
  ) {
    throw new Error("Upload signature returned invalid requestHeaders");
  }
  const headers = {};
  for (const [key, value] of Object.entries(rawHeaders)) {
    if (value == null || key.toLowerCase() === "content-length") continue;
    headers[key] = String(value);
  }
  return headers;
}

async function publish(options) {
  if (!options.filePath) throw new Error("--file-path is required");
  const filePath = resolve(process.cwd(), options.filePath);
  const fileInfo = await stat(filePath);
  if (!fileInfo.isFile()) throw new Error(`Not a file: ${filePath}`);
  if (![".html", ".htm"].includes(extname(filePath).toLowerCase())) {
    throw new Error("Published HTML file must use the .html or .htm extension");
  }

  const fileBuffer = await readFile(filePath);
  if (fileBuffer.length < 1 || fileBuffer.length > MAX_PUBLIC_HTML_FILE_SIZE) {
    throw new Error(
      `Published HTML file must be between 1 and ${MAX_PUBLIC_HTML_FILE_SIZE} bytes`,
    );
  }
  try {
    new TextDecoder("utf-8", { fatal: true }).decode(fileBuffer);
  } catch {
    throw new Error("Published HTML file must contain valid UTF-8 text");
  }

  const auth = await resolveAuth(options);
  const signatureResponse = await fetch(
    `${auth.endpoint}/api/attachments/signature`,
    {
      method: "POST",
      headers: apiHeaders(auth.token, true),
      body: JSON.stringify({
        contentLength: fileBuffer.length,
        contentType: CONTENT_TYPE,
        type: PUBLIC_HTML_UPLOAD_TYPE,
      }),
    },
  );
  const signature = await responseJson(
    signatureResponse,
    "Upload signature request",
  );
  if (
    typeof signature.url !== "string" ||
    typeof signature.uploadMethod !== "string" ||
    typeof signature.token !== "string"
  ) {
    throw new Error("Upload signature response is incomplete");
  }

  const uploadResponse = await fetch(signature.url, {
    method: signature.uploadMethod,
    headers: normalizeUploadHeaders(signature.requestHeaders),
    body: fileBuffer,
  });
  if (!uploadResponse.ok) {
    const message = await uploadResponse.text().catch(() => "");
    throw new Error(
      `Object upload failed (${uploadResponse.status}): ${message || uploadResponse.statusText}`,
    );
  }

  const notifyUrl = new URL(
    `${auth.endpoint}/api/attachments/notify/${encodeURIComponent(signature.token)}`,
  );
  notifyUrl.searchParams.set("filename", basename(filePath));
  const notifyResponse = await fetch(notifyUrl, {
    method: "POST",
    headers: apiHeaders(auth.token),
  });
  const uploaded = await responseJson(notifyResponse, "Upload registration");
  if (typeof uploaded.accessUrl !== "string") {
    throw new Error(
      "Teable server did not return accessUrl; upgrade the backend before retrying.",
    );
  }
  let accessUrl;
  try {
    accessUrl = new URL(uploaded.accessUrl);
  } catch {
    throw new Error("Teable server returned an invalid accessUrl");
  }
  if (!["http:", "https:"].includes(accessUrl.protocol)) {
    throw new Error("Teable server returned a non-HTTP(S) accessUrl");
  }

  return {
    success: true,
    accessUrl: accessUrl.toString(),
    file: {
      name: basename(filePath),
      path: filePath,
      size: fileBuffer.length,
      contentType: CONTENT_TYPE,
    },
    upload: {
      type: PUBLIC_HTML_UPLOAD_TYPE,
      path: uploaded.path,
      mimetype: uploaded.mimetype,
    },
  };
}

export async function main(argv = process.argv.slice(2)) {
  const options = parseArgs(argv);
  if (options.help) {
    process.stdout.write(`${usage()}\n`);
    return;
  }
  const result = await publish(options);
  process.stdout.write(
    `${JSON.stringify(result, null, options.pretty ? 2 : undefined)}\n`,
  );
}

const isMain =
  process.argv[1] &&
  import.meta.url === pathToFileURL(resolve(process.argv[1])).href;
if (isMain) {
  main().catch((error) => {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(
      `${JSON.stringify({ success: false, error: { message } })}\n`,
    );
    process.exitCode = 1;
  });
}
