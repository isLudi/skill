import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { chmod, mkdtemp, mkdir, readFile, readdir, rm, stat, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { refreshOAuthCredentials } from "./lib/teable-auth.mjs";

const helper = new URL("./lib/teable-auth.mjs", import.meta.url).href;
const response = {
  access_token: "fixture-new-access", refresh_token: "fixture-new-refresh",
  expires_in: 600, refresh_expires_in: 86400,
};

async function fixture(t, handler) {
  const dir = await mkdtemp(join(tmpdir(), "teable auth 中文-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, "config.json");
  const requests = [];
  const server = createServer(async (req, res) => {
    try {
      let body = "";
      for await (const part of req) body += part;
      requests.push({ url: req.url, headers: req.headers, body: new URLSearchParams(body) });
      if (handler) await handler(req, res, { path, requests });
      else res.end(JSON.stringify(response));
    } catch (error) { res.destroy(error); }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => new Promise((resolve) => { server.close(resolve); server.closeAllConnections(); }));
  const endpoint = `http://127.0.0.1:${server.address().port}`;
  const oauth = {
    accessToken: "fixture-expired", expiresAt: 0, refreshToken: "fixture-refresh",
    refreshExpiresAt: Date.now() + 60_000, clientId: "fixture-client",
  };
  const config = { endpoint, oauth, custom: "keep-me" };
  await writeFile(path, JSON.stringify(config), { mode: 0o600 });
  return { dir, path, endpoint, oauth, config, requests };
}

test("valid access does not require usable refresh credentials or touch the config", async (t) => {
  const f = await fixture(t);
  for (const refreshExpiresAt of [undefined, 0]) {
    const oauth = { accessToken: "fixture-valid", expiresAt: Date.now() + 10_000, refreshExpiresAt };
    assert.equal(await refreshOAuthCredentials(f.endpoint, oauth, undefined), "fixture-valid");
  }
  assert.equal(f.requests.length, 0);
  assert.deepEqual(JSON.parse(await readFile(f.path)), f.config);
});

test("OAuth refresh rotates both tokens and preserves current non-auth configuration", async (t) => {
  const f = await fixture(t, async (_req, res, { path }) => {
    const current = JSON.parse(await readFile(path));
    await writeFile(path, JSON.stringify({ ...current, updatedWhileRefreshing: true }));
    res.end(JSON.stringify(response));
  });
  const token = await refreshOAuthCredentials(f.endpoint, f.oauth, f.path);
  assert.equal(token, response.access_token);
  assert.equal(f.requests.length, 1);
  assert.equal(f.requests[0].url, "/api/oauth/access_token");
  assert.equal(f.requests[0].body.get("grant_type"), "refresh_token");
  assert.equal(f.requests[0].body.get("refresh_token"), f.oauth.refreshToken);
  const saved = JSON.parse(await readFile(f.path));
  assert.equal(saved.token, response.access_token);
  assert.equal(saved.oauth.refreshToken, response.refresh_token);
  assert.equal(saved.custom, "keep-me");
  assert.equal(saved.updatedWhileRefreshing, true);
  if (process.platform !== "win32") assert.equal((await stat(f.path)).mode & 0o777, 0o600);
  assert.deepEqual(await readdir(f.dir), ["config.json"]);
});

function child(endpoint, oauth, path) {
  return new Promise((resolve, reject) => {
    const source = `import { refreshOAuthCredentials } from ${JSON.stringify(helper)};
const [endpoint, oauth, path] = JSON.parse(process.argv[1]);
process.stdout.write(await refreshOAuthCredentials(endpoint, oauth, path, { deadline: Date.now() + 4000 }));`;
    const proc = spawn(process.execPath, ["--input-type=module", "-e", source, JSON.stringify([endpoint, oauth, path])],
      { stdio: ["ignore", "pipe", "pipe"] });
    let stdout = "", stderr = "";
    const timer = setTimeout(() => { proc.kill(); reject(new Error("Refresh child exceeded deadline")); }, 6000);
    proc.stdout.on("data", (x) => { stdout += x; });
    proc.stderr.on("data", (x) => { stderr += x; });
    proc.on("error", (error) => { clearTimeout(timer); reject(error); });
    proc.on("close", (code) => { clearTimeout(timer); code === 0 ? resolve(stdout) : reject(new Error(stderr)); });
  });
}

test("independent processes share one refresh and reuse the saved credentials", async (t) => {
  const f = await fixture(t, async (_req, res) => {
    await new Promise((resolve) => setTimeout(resolve, 80));
    res.end(JSON.stringify(response));
  });
  assert.deepEqual(await Promise.all(Array.from({ length: 3 }, () => child(f.endpoint, f.oauth, f.path))),
    Array(3).fill(response.access_token));
  assert.equal(f.requests.length, 1);
  assert.deepEqual(await readdir(f.dir), ["config.json"]);
});

test("a concurrent login is reused without overwriting its new credentials", async (t) => {
  const f = await fixture(t, async (_req, res, { path }) => {
    const current = JSON.parse(await readFile(path));
    await writeFile(path, JSON.stringify({ ...current, oauth: {
      accessToken: "fixture-external-login", expiresAt: Date.now() + 60_000,
    } }));
    res.end(JSON.stringify(response));
  });
  assert.equal(await refreshOAuthCredentials(f.endpoint, f.oauth, f.path), "fixture-external-login");
  assert.equal(JSON.parse(await readFile(f.path)).oauth.accessToken, "fixture-external-login");
});

test("deployment changes are rejected before refresh or before saving", async (t) => {
  const f = await fixture(t, async (_req, res, { path }) => {
    await writeFile(path, JSON.stringify({ endpoint: "https://other.test", oauth: {} }));
    res.end(JSON.stringify(response));
  });
  await assert.rejects(refreshOAuthCredentials("https://other.test", f.oauth, f.path),
    { code: "credential_instance_mismatch" });
  assert.equal(f.requests.length, 0);
  await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path),
    { code: "credential_instance_mismatch" });
  assert.equal(JSON.parse(await readFile(f.path)).endpoint, "https://other.test");
});

test("lock waits and refresh requests obey the deadline without deleting foreign locks", async (t) => {
  const f = await fixture(t, (_req, _res) => {});
  const lock = `${f.path}.oauth-refresh.lock`;
  await mkdir(lock);
  await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path, { deadline: Date.now() + 70 }),
    { code: "auth_refresh_timeout" });
  assert.equal(f.requests.length, 0);
  assert.equal((await stat(lock)).isDirectory(), true);
  await rm(lock, { recursive: true });
  await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path, { deadline: Date.now() + 100 }),
    { code: "auth_refresh_timeout" });
  assert.deepEqual(JSON.parse(await readFile(f.path)), f.config);
  assert.deepEqual(await readdir(f.dir), ["config.json"]);
});

test("refresh rejection does not expose server bodies or follow redirects", async (t) => {
  const other = await fixture(t);
  const f = await fixture(t, (_req, res) =>
    res.writeHead(307, { Location: `${other.endpoint}/api/oauth/access_token` }).end("secret-body"));
  await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path), (error) => {
    assert.ok(["auth_refresh_rejected", "auth_refresh_failed"].includes(error.code));
    assert.doesNotMatch(error.message, /secret-body/);
    return true;
  });
  assert.equal(other.requests.length, 0);
  assert.deepEqual(JSON.parse(await readFile(f.path)), f.config);
});

test("invalid refresh responses cannot replace saved credentials", async (t) => {
  for (const invalid of [{ ...response, expires_in: -1 }, { ...response, access_token: "bad\r\ntoken" }, {}]) {
    const f = await fixture(t, (_req, res) => res.end(JSON.stringify(invalid)));
    await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path), { code: "auth_refresh_invalid" });
    assert.deepEqual(JSON.parse(await readFile(f.path)), f.config);
  }
});

test("a failed refresh reuses a concurrent login without retrying the refresh request", async (t) => {
  const f = await fixture(t, async (_req, res, { path }) => {
    await writeFile(path, JSON.stringify({
      endpoint: f.endpoint, oauth: { accessToken: "fixture-new-login", expiresAt: Date.now() + 60_000 },
    }));
    res.writeHead(400).end("fixture-refresh-private");
  });
  assert.equal(await refreshOAuthCredentials(f.endpoint, f.oauth, f.path), "fixture-new-login");
  assert.equal(f.requests.length, 1);
});

test("read-only configuration directories do not result in in-memory-only success", async (t) => {
  if (process.platform === "win32" || process.getuid?.() === 0) {
    t.skip("POSIX permission check requires a non-root account");
    return;
  }
  const f = await fixture(t);
  await chmod(f.dir, 0o500);
  try {
    await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path), { code: "auth_refresh_unavailable" });
    assert.equal(f.requests.length, 0);
    assert.deepEqual(JSON.parse(await readFile(f.path)), f.config);
  } finally {
    await chmod(f.dir, 0o700);
  }
});

test("removing the configured endpoint during refresh is not silently saved", async (t) => {
  const f = await fixture(t, async (_req, res, { path }) => {
    const current = JSON.parse(await readFile(path));
    delete current.endpoint;
    await writeFile(path, JSON.stringify(current));
    res.end(JSON.stringify(response));
  });
  await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path), { code: "auth_refresh_conflict" });
  assert.equal(JSON.parse(await readFile(f.path)).oauth.accessToken, f.oauth.accessToken);
});

test("a save failure after successful refresh never returns an unsaved token", async (t) => {
  if (process.platform === "win32" || process.getuid?.() === 0) {
    t.skip("POSIX permission check requires a non-root account");
    return;
  }
  const f = await fixture(t, async (_req, res) => {
    await chmod(f.dir, 0o500);
    res.end(JSON.stringify(response));
  });
  try {
    await assert.rejects(refreshOAuthCredentials(f.endpoint, f.oauth, f.path), { code: "auth_refresh_unavailable" });
    assert.equal(f.requests.length, 1);
    assert.deepEqual(JSON.parse(await readFile(f.path)), f.config);
  } finally {
    await chmod(f.dir, 0o700);
  }
});
