import assert from "node:assert/strict";
import { test } from "node:test";
import { execute, loadDatasets, main } from "./scrape.mjs";

const target = { "base-id": "bseTest" };
const trigger = { command: "trigger", ...target, "dataset-id": "amazon_product", inputs: '[{"url":"https://example.com/dp/item"}]' };
const status = { command: "status", ...target, "snapshot-id": "s_test" };
const json = (data, code = 200) => new Response(JSON.stringify(data), { status: code });
function client(handler) {
  return {
    authenticate: async () => ({ endpoint: "https://teable.example", token: "mock-token" }),
    fetchImpl: async (url, init) => {
      assert.equal(init.headers.Authorization, "Bearer mock-token");
      assert.equal(init.redirect, "error");
      assert.ok(init.signal instanceof AbortSignal);
      return handler(new URL(url), init);
    },
  };
}

test("datasets is offline and contains only supported input definitions", async () => {
  const result = await execute({ command: "datasets" }, { authenticate: () => { throw new Error("must not authenticate"); } });
  assert.equal(result.datasets.length, 44);
  assert.equal(new Set(result.datasets.map((d) => d.id)).size, result.datasets.length);
  assert.ok(result.datasets.every((d) => Array.isArray(d.inputs) && !d.datasetId));
});

test("trigger sends the legacy body once and returns a snapshot receipt", async () => {
  let calls = 0;
  const result = await execute(trigger, client((url, init) => {
    calls++;
    assert.equal(url.pathname, "/api/base/bseTest/scrape/trigger");
    assert.equal(init.method, "POST");
    assert.equal(init.headers["Content-Type"], "application/json");
    assert.deepEqual(JSON.parse(init.body), { datasetId: "amazon_product", inputs: [{ url: "https://example.com/dp/item" }] });
    return json({ snapshotId: "s_test", token: "must-not-return" }, 201);
  }));
  assert.equal(calls, 1);
  assert.equal(result.snapshotId, "s_test");
  assert.doesNotMatch(JSON.stringify(result), /mock-token|must-not-return/);
});

test("invalid inputs stop before authentication or requests", async () => {
  const invalid = [
    { ...trigger, "base-id": "bad" },
    { ...trigger, "dataset-id": "gd_raw" },
    { ...trigger, inputs: "[]" },
    { ...trigger, inputs: "not-json" },
    { ...trigger, inputs: '[{}]' },
    { ...trigger, inputs: '[{"url":22}]' },
    { ...trigger, inputs: '[{"url":"ok","limitPerInput":"1"}]' },
    { ...trigger, endpoint: "https://user:password@example.com" },
    { ...status, "snapshot-id": "../../other" },
  ];
  for (const options of invalid) {
    await assert.rejects(execute(options, { authenticate: () => assert.fail("must not authenticate") }));
  }
});

test("dataset defaults are optional and numeric values must be strings", async () => {
  const options = { ...trigger, "dataset-id": "youtube_comments", inputs: '[{"url":"https://example.com/video"}]' };
  await execute(options, client(() => json({ snapshotId: "s_ok" })));
  await assert.rejects(execute({ ...options, inputs: '[{"url":"ok","num_of_comments":10}]' }), /non-string/);
  const catalog = await loadDatasets();
  assert.equal(catalog.find((d) => d.id === "youtube_comments").defaults.num_of_comments, "10");
});

test("pending, ready and error statuses use one GET on the same snapshot", async () => {
  for (const state of ["pending", "ready", "error"]) {
    let calls = 0;
    const result = await execute(status, client((url, init) => {
      calls++;
      assert.equal(url.pathname, "/api/base/bseTest/scrape/snapshot/s_test");
      assert.equal(init.method, "GET");
      assert.equal(init.body, undefined);
      return json({ status: state, data: [{ name: "sample" }], error: "mock-token upstream detail" });
    }));
    assert.equal(calls, 1);
    assert.equal(result.status, state);
    if (state === "ready") assert.deepEqual(result.data, [{ name: "sample" }]);
    else assert.equal(result.data, undefined);
    assert.doesNotMatch(JSON.stringify(result), /mock-token/);
  }
});

test("transport failures never retry trigger or expose exception contents", async () => {
  let calls = 0;
  await assert.rejects(execute(trigger, client(() => { calls++; throw new Error("mock-token"); })), (error) => {
    assert.match(error.message, /outcome unknown/);
    assert.doesNotMatch(error.message, /mock-token/);
    return true;
  });
  assert.equal(calls, 1);
});

test("HTTP and malformed responses do not expose upstream bodies or silently succeed", async () => {
  for (const response of [json({ token: "mock-token" }, 403), new Response("mock-token"), json({})]) {
    await assert.rejects(execute(trigger, client(() => response)), (error) => {
      assert.doesNotMatch(error.message, /mock-token/);
      return true;
    });
  }
  await assert.rejects(execute(status, client(() => json({ status: "unexpected" }))), /Unknown scrape status/);
});

test("unsupported CLI options are rejected rather than ignored", async () => {
  await assert.rejects(main(["trigger", "--discover-by", "keyword"]), /unsupported option/);
  await assert.rejects(main(["status", "--inputs", "[]"]), /unsupported option/);
});
