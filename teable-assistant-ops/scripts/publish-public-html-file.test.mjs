import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import http from "node:http";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { after, before, beforeEach, describe, it } from "node:test";
import { MAX_PUBLIC_HTML_FILE_SIZE } from "./publish-public-html-file.mjs";

const scriptPath = join(
  dirname(fileURLToPath(import.meta.url)),
  "publish-public-html-file.mjs",
);

let mockServer;
let mockPort;
let tempRoot;
let homeDir;
let projectDir;
let signatureAuth;
let notifyAuth;
let signatureBody;
let uploadedBody;
let refreshBody;

function readBody(request) {
  return new Promise((resolveBody) => {
    const chunks = [];
    request.on("data", (chunk) => chunks.push(chunk));
    request.on("end", () => resolveBody(Buffer.concat(chunks)));
  });
}

function runScript(args, envOverrides = {}) {
  const env = { ...process.env, HOME: homeDir, USERPROFILE: homeDir, ...envOverrides };
  delete env.TEABLE_TOKEN;
  delete env.TEABLE_PAT;
  delete env.TEABLE_ENDPOINT;
  delete env.TEABLE_TRAFFIC_ENV;
  delete env.NODE_OPTIONS;
  Object.assign(env, envOverrides);
  // The child may contact only this test's local server, even if credential
  // discovery regresses. Do not allow redirects out of the fixture.
  const guard = `import { homedir } from "node:os";
    if (homedir() !== ${JSON.stringify(homeDir)}) throw new Error("test home isolation failed");
    const original = globalThis.fetch;
    globalThis.fetch = (input, init) => {
      const origin = new URL(input instanceof Request ? input.url : input).origin;
      if (origin !== ${JSON.stringify("http://127.0.0.1:" + mockPort)})
        throw new Error("test network origin blocked: " + origin);
      return original(input, { ...init, redirect: "error" });
    };`;
  return new Promise((resolveRun) => {
    execFile(
      process.execPath,
      ["--import", "data:text/javascript," + encodeURIComponent(guard), scriptPath, ...args],
      { cwd: projectDir, env },
      (error, stdout, stderr) => {
        resolveRun({ exitCode: error ? error.code ?? 1 : 0, stdout, stderr });
      },
    );
  });
}

async function writeCliConfig(config) {
  const filePath = join(homeDir, ".teable", "cli", "config.json");
  await mkdir(dirname(filePath), { recursive: true });
  await writeFile(filePath, `${JSON.stringify(config)}\n`, "utf8");
  return filePath;
}

before(async () => {
  tempRoot = await mkdtemp(join(tmpdir(), "public-html-skill-"));
  homeDir = join(tempRoot, "home");
  projectDir = join(homeDir, "project");
  await mkdir(homeDir, { recursive: true });
  await mkdir(projectDir, { recursive: true });

  mockServer = http.createServer(async (request, response) => {
    const url = new URL(request.url, "http://127.0.0.1");
    if (
      request.method === "POST" &&
      url.pathname === "/api/oauth/access_token"
    ) {
      refreshBody = (await readBody(request)).toString("utf8");
      response.setHeader("Content-Type", "application/json");
      response.end(
        JSON.stringify({
          access_token: "refreshed-access",
          refresh_token: "rotated-refresh",
          token_type: "Bearer",
          expires_in: 3600,
          refresh_expires_in: 86400,
          scopes: ["base:read"],
        }),
      );
      return;
    }
    if (
      request.method === "POST" &&
      url.pathname === "/api/attachments/signature"
    ) {
      signatureAuth = request.headers.authorization;
      signatureBody = JSON.parse((await readBody(request)).toString("utf8"));
      response.setHeader("Content-Type", "application/json");
      response.end(
        JSON.stringify({
          token: "upload-token",
          url: `http://127.0.0.1:${mockPort}/objects/report.html`,
          uploadMethod: "PUT",
          requestHeaders: { "Content-Type": "text/html; charset=utf-8" },
        }),
      );
      return;
    }
    if (request.method === "PUT" && url.pathname === "/objects/report.html") {
      uploadedBody = await readBody(request);
      response.writeHead(200);
      response.end();
      return;
    }
    if (
      request.method === "POST" &&
      url.pathname === "/api/attachments/notify/upload-token"
    ) {
      notifyAuth = request.headers.authorization;
      response.setHeader("Content-Type", "application/json");
      response.end(
        JSON.stringify({
          path: "published-html/upload-token",
          mimetype: "text/html; charset=utf-8",
          accessUrl: "https://internal-pages.os-app.baijia.com/upload-token",
          presignedUrl: "https://private-oss.example/signed-upload-token",
        }),
      );
      return;
    }
    response.writeHead(404, { "Content-Type": "application/json" });
    response.end(
      JSON.stringify({
        message: `Not found: ${request.method} ${url.pathname}`,
      }),
    );
  });
  await new Promise((resolveListen) => {
    mockServer.listen(0, "127.0.0.1", () => {
      mockPort = mockServer.address().port;
      resolveListen();
    });
  });
});

beforeEach(async () => {
  signatureAuth = undefined;
  notifyAuth = undefined;
  signatureBody = undefined;
  uploadedBody = undefined;
  refreshBody = undefined;
  await rm(join(homeDir, ".teable"), { recursive: true, force: true });
  await rm(join(projectDir, ".teable"), { recursive: true, force: true });
});

after(async () => {
  await new Promise((resolveClose) => mockServer.close(resolveClose));
  await rm(tempRoot, { recursive: true, force: true });
});

describe("publish-public-html-file skill script", () => {
  it("uses a 50 MiB client-side limit", () => {
    assert.equal(MAX_PUBLIC_HTML_FILE_SIZE, 50 * 1024 * 1024);
  });

  it("publishes through Teable and returns the internal Pages URL", async () => {
    const html = "<!doctype html><title>Report</title><h1>Hello</h1>";
    const filePath = join(projectDir, "report.html");
    await writeFile(filePath, html, "utf8");

    const result = await runScript(["--file-path", filePath], {
      TEABLE_TOKEN: "environment-token",
      TEABLE_ENDPOINT: `http://127.0.0.1:${mockPort}`,
    });

    assert.equal(result.exitCode, 0, result.stderr);
    assert.equal(signatureAuth, "Bearer environment-token");
    assert.equal(notifyAuth, "Bearer environment-token");
    assert.deepEqual(signatureBody, {
      contentLength: Buffer.byteLength(html),
      contentType: "text/html; charset=utf-8",
      type: 1000,
    });
    assert.equal(uploadedBody.toString("utf8"), html);
    const output = JSON.parse(result.stdout);
    assert.equal(
      output.accessUrl,
      "https://internal-pages.os-app.baijia.com/upload-token",
    );
    assert.equal("presignedUrl" in output, false);
    assert.equal(output.upload.type, 1000);
    assert.equal("token" in output.upload, false);
  });

  it("reads and refreshes OAuth credentials from the CLI-compatible config", async () => {
    const filePath = join(projectDir, "oauth-report.html");
    await writeFile(filePath, "<!doctype html><title>OAuth</title>", "utf8");
    const configFile = await writeCliConfig({
      endpoint: `http://127.0.0.1:${mockPort}`,
      oauth: {
        accessToken: "expired-access",
        refreshToken: "saved-refresh",
        expiresAt: Date.now() - 1,
        refreshExpiresAt: Date.now() + 60_000,
        clientId: "teable-cli",
      },
    });

    const result = await runScript(["--file-path", filePath]);

    assert.equal(result.exitCode, 0, result.stderr);
    assert.equal(signatureAuth, "Bearer refreshed-access");
    assert.match(refreshBody, /grant_type=refresh_token/);
    assert.match(refreshBody, /refresh_token=saved-refresh/);
    const savedConfig = JSON.parse(await readFile(configFile, "utf8"));
    assert.equal(savedConfig.token, "refreshed-access");
    assert.equal(savedConfig.oauth.refreshToken, "rotated-refresh");
  });

  it("refreshes directory OAuth without overwriting the global login", async () => {
    const filePath = join(projectDir, "directory-oauth.html");
    await writeFile(filePath, "<!doctype html><title>Local</title>", "utf8");
    const globalFile = await writeCliConfig({ endpoint: "https://production.example", token: "global-token" });
    const before = await readFile(globalFile, "utf8");
    const localFile = join(projectDir, ".teable", "cli", "config.json");
    await mkdir(dirname(localFile), { recursive: true });
    await writeFile(localFile, JSON.stringify({
      endpoint: `http://127.0.0.1:${mockPort}`,
      oauth: { accessToken: "local-expired", refreshToken: "local-refresh", expiresAt: 0,
        refreshExpiresAt: Date.now() + 60_000, clientId: "teable-cli" },
    }));
    const result = await runScript(["--file-path", filePath]);
    assert.equal(result.exitCode, 0, result.stderr);
    assert.equal(await readFile(globalFile, "utf8"), before);
    assert.equal(JSON.parse(await readFile(localFile, "utf8")).oauth.refreshToken, "rotated-refresh");
    assert.match(refreshBody, /refresh_token=local-refresh/);
  });

  it("rejects an OAuth endpoint override before sending a refresh request", async () => {
    const filePath = join(projectDir, "wrong-endpoint.html");
    await writeFile(filePath, "<!doctype html><title>Local</title>", "utf8");
    await writeCliConfig({ endpoint: "https://production.example",
      oauth: { accessToken: "global-expired", refreshToken: "global-refresh", expiresAt: 0,
        refreshExpiresAt: Date.now() + 60_000, clientId: "teable-cli" } });
    const result = await runScript(["--file-path", filePath, "--endpoint", `http://127.0.0.1:${mockPort}`]);
    assert.notEqual(result.exitCode, 0);
    assert.equal(refreshBody, undefined);
    assert.equal(signatureAuth, undefined);
    assert.doesNotMatch(result.stderr, /global-refresh|global-expired/);
  });

  it("lets the nearest project PAT replace user OAuth without leaking the global token", async () => {
    const filePath = join(projectDir, "project-report.html");
    await writeFile(filePath, "<!doctype html><title>Project</title>", "utf8");
    await writeCliConfig({
      endpoint: "https://user-config.invalid",
      oauth: { accessToken: "user-token", expiresAt: Date.now() + 60_000 },
    });
    const projectConfigFile = join(projectDir, ".teable", "cli", "config.json");
    await mkdir(dirname(projectConfigFile), { recursive: true });
    await writeFile(
      projectConfigFile,
      `${JSON.stringify({
        endpoint: `http://127.0.0.1:${mockPort}`,
        token: "project-token",
      })}\n`,
      "utf8",
    );

    const result = await runScript(["--file-path", filePath]);

    assert.equal(result.exitCode, 0, result.stderr);
    assert.equal(signatureAuth, "Bearer project-token");
    assert.equal(notifyAuth, "Bearer project-token");
  });

  it("rejects a project endpoint override without credentials for that instance", async () => {
    const filePath = join(projectDir, "wrong-instance.html");
    await writeFile(filePath, "<!doctype html><title>Test</title>", "utf8");
    await writeCliConfig({
      endpoint: "https://user-config.invalid", token: "unrelated-user-token",
    });
    const projectConfigFile = join(projectDir, ".teable", "cli", "config.json");
    await mkdir(dirname(projectConfigFile), { recursive: true });
    await writeFile(projectConfigFile, JSON.stringify({ endpoint: `http://127.0.0.1:${mockPort}` }));
    const result = await runScript(["--file-path", filePath]);
    assert.notEqual(result.exitCode, 0);
    assert.equal(signatureAuth, undefined);
    assert.equal(refreshBody, undefined);
  });
});
