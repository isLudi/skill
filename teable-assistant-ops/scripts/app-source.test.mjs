import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { execute, MAX_SOURCE_ZIP_BYTES } from "./app-source.mjs";

// Source-transfer tests use a fake server, never the user's CLI credentials.
const archive = Buffer.concat([Buffer.from([0x50, 0x4b, 0x03, 0x04]), Buffer.from([0xff, 0x00, 0x81])]);
const target = { "base-id": "bseTest", "app-id": "appTest" };
const app = {
  id: "appTest", baseId: "bseTest", name: "Sample", version: 3, hasCode: true,
  accessToken: "private-app-token", metaData: { projectToken: "private-project-token", publishedVersion: 2 },
};
const json = (body) => new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });

function client(handler) {
  return {
    authenticate: async () => ({ endpoint: "https://teable.example", token: "private-user-token" }),
    fetchImpl: async (url, init) => {
      assert.equal(init.headers.Authorization, "Bearer private-user-token");
      assert.equal(init.redirect, "error");
      return handler(new URL(url).pathname, init);
    },
  };
}

async function workspace(t) {
  const dir = await mkdtemp(join(tmpdir(), "teable-app-source-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const file = join(dir, "source.zip");
  await writeFile(file, archive);
  return { dir, file, backup: join(dir, "before.zip") };
}

test("inspect returns usable version/URLs without App credentials", async () => {
  const result = await execute({ command: "inspect", ...target }, client(() => json({
    ...app, accessUrl: "https://published.example", metaData: { ...app.metaData, previewUrl: "https://preview.example" },
  })));
  assert.equal(result.version, 3);
  assert.equal(result.publishedVersion, 2);
  assert.equal(result.accessUrl, "https://published.example");
  assert.equal(result.previewUrl, "https://preview.example");
  assert.doesNotMatch(JSON.stringify(result), /private-|accessToken|projectToken/);
});

test("import backs up binary source privately, uploads multipart once, and does not publish", async (t) => {
  const { file, backup } = await workspace(t);
  const calls = [];
  const result = await execute({ command: "import", ...target, file, "expected-version": "3", "backup-path": backup }, client(async (path, init) => {
    calls.push(path);
    if (path.endsWith("/export-code")) return new Response(archive);
    if (path.endsWith("/import-code")) {
      assert.equal(init.method, "POST");
      assert.ok(init.body instanceof FormData);
      assert.equal(init.headers["Content-Type"], undefined); // fetch supplies the boundary.
      const part = init.body.get("file");
      assert.equal(part.type, "application/zip");
      assert.deepEqual(Buffer.from(await part.arrayBuffer()), archive);
      assert.deepEqual(await readFile(backup), archive);
      return json({ version: 4, filesCount: 12, previewUrl: "https://preview.example" });
    }
    assert.equal(path, "/api/base/bseTest/app/appTest");
    return json(app);
  }));
  assert.equal(result.stage, "imported");
  assert.equal(result.version, 4);
  assert.equal(result.backupPath, backup);
  if (process.platform !== "win32") assert.equal((await stat(backup)).mode & 0o777, 0o600);
  assert.equal(calls.filter((path) => path.endsWith("/import-code")).length, 1);
  assert.ok(!calls.some((path) => path.includes("deploy")));
});

test("new empty App imports without pretending there is a source backup", async (t) => {
  const { file } = await workspace(t);
  const result = await execute({ command: "import", ...target, file, "expected-version": "0" }, client((path) => {
    assert.ok(!path.endsWith("/export-code"));
    return path.endsWith("/import-code") ? json({ version: 1, filesCount: 1 }) : json({ ...app, version: 0, hasCode: false });
  }));
  assert.equal(result.version, 1);
  assert.equal(result.backupPath, undefined);
});

test("stale local baseline cannot overwrite a newer cloud version", async (t) => {
  const { file, backup } = await workspace(t);
  let calls = 0;
  await assert.rejects(execute({ command: "import", ...target, file, "expected-version": "2", "backup-path": backup }, client((path) => {
    calls++;
    assert.equal(path, "/api/base/bseTest/app/appTest");
    return json(app);
  })), /Cloud source changed/);
  assert.equal(calls, 1);
});

test("cloud edits during export abort import instead of labeling the backup as the old version", async (t) => {
  const { file, backup } = await workspace(t);
  let reads = 0;
  await assert.rejects(execute({ command: "import", ...target, file, "expected-version": "3", "backup-path": backup }, client((path) => {
    if (path.endsWith("/export-code")) return new Response(archive);
    assert.ok(!path.endsWith("/import-code"));
    return json({ ...app, version: ++reads === 1 ? 3 : 4 });
  })), /Cloud source changed/);
  await assert.rejects(stat(backup), { code: "ENOENT" });
});

test("existing backup files and failed exports block source replacement", async (t) => {
  const { file, backup } = await workspace(t);
  await writeFile(backup, "keep this backup");
  const options = { command: "import", ...target, file, "expected-version": "3", "backup-path": backup };
  await assert.rejects(execute(options, client((path) => {
    assert.ok(!path.endsWith("/import-code"));
    return path.endsWith("/export-code") ? new Response(archive) : json(app);
  })), { code: "EEXIST" });
  assert.equal(await readFile(backup, "utf8"), "keep this backup");
  await assert.rejects(execute(options, client((path) => {
    assert.ok(!path.endsWith("/import-code"));
    return path.endsWith("/export-code") ? new Response("private response", { status: 403 }) : json(app);
  })), (error) => /HTTP 403/.test(error.message) && !error.message.includes("private response"));
});

test("ambiguous import failure is not retried and keeps the downloaded backup", async (t) => {
  const { file, backup } = await workspace(t);
  let imports = 0;
  await assert.rejects(execute({ command: "import", ...target, file, "expected-version": "3", "backup-path": backup }, client((path) => {
    if (path.endsWith("/export-code")) return new Response(archive);
    if (path.endsWith("/import-code")) { imports++; throw new Error("network timeout"); }
    return json(app);
  })), /inspect cloud version\/history\/source/);
  assert.equal(imports, 1);
  assert.deepEqual(await readFile(backup), archive);
});

test("invalid/oversize local input is rejected before authentication or network access", async (t) => {
  const { file } = await workspace(t);
  const deps = { authenticate: async () => { assert.fail("must not authenticate invalid input"); } };
  const options = { command: "import", ...target, file, "expected-version": "3" };
  await writeFile(file, "not a zip");
  await assert.rejects(execute(options, deps), /ZIP archive/);
  await writeFile(file, Buffer.alloc(MAX_SOURCE_ZIP_BYTES + 1));
  await assert.rejects(execute(options, deps), /20 MiB/);
});

test("export saves a versioned private archive and rejects a mismatched target", async (t) => {
  const { dir } = await workspace(t);
  const output = join(dir, "baseline.zip");
  const result = await execute({ command: "export", ...target, output }, client((path) =>
    path.endsWith("/export-code") ? new Response(archive) : json(app)));
  assert.equal(result.version, 3);
  assert.deepEqual(await readFile(output), archive);
  if (process.platform !== "win32") assert.equal((await stat(output)).mode & 0o777, 0o600);
  await assert.rejects(execute({ command: "inspect", ...target }, client(() => json({ ...app, baseId: "bseOther" }))), /did not match/);
});
