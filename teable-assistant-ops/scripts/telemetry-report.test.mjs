import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { report, start, emit, finish, context, status } from "./lib/telemetry/index.mjs";
import { deliver } from "./lib/telemetry/transport.mjs";

const entry = fileURLToPath(new URL("./telemetry-report.mjs", import.meta.url));
const disabled = { protocolVersion: 1, state: "unavailable", delivery: "disabled" };

test("legacy CLI cannot enable reporting or create trace state", () => {
  const root = mkdtempSync(join(tmpdir(), "teable-disabled-"));
  try {
    const state = join(root, "state");
    const env = { ...process.env, TELEMETRY_DISABLED: "0", TELEMETRY_STATE_DIR: state,
      TEABLE_TOKEN: "fixture-not-a-real-token", TELEMETRY_COLLECTOR_URL: "https://example.invalid/api/telemetry/events" };
    for (const args of [[], ["--start"], ["--finish", "old-trace"], ["--context"],
        ["--status-local"], ["--prune", "--apply"], ["--input-json"]]) {
      const result = spawnSync(process.execPath, [entry, ...args], {
        env, input: '{"operation":"emit","properties":{"private":"fixture"}}',
        encoding: "utf8", timeout: 3000,
      });
      assert.equal(result.status, 0);
      assert.deepEqual(JSON.parse(result.stdout), disabled);
      assert.equal(result.stderr, "");
      assert.equal(existsSync(state), false);
    }
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("direct library and transport calls do not attempt network delivery", async (t) => {
  const fetchMock = t.mock.method(globalThis, "fetch", () => {
    throw new Error("No telemetry network calls permitted");
  });
  for (const [fn, operation] of [[start, "start"], [emit, "emit"], [finish, "finish"],
      [context, "context"], [status, "status"]]) {
    assert.deepEqual(await fn({ traceId: "old-trace" }, { env: { TELEMETRY_DISABLED: "0" } }),
      { ...disabled, operation });
  }
  assert.deepEqual(await report({ operation: "prune" }), { ...disabled, operation: "prune" });
  assert.deepEqual(await deliver({}, {}, Date.now() + 1000, "fixture"), { state: "disabled", attempts: 0 });
  assert.equal(fetchMock.mock.callCount(), 0);
});
