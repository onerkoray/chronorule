import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import fs from "node:fs";
import { Policy } from "../typescript/dist/index.js";
const wasm = new WebAssembly.Module(
  fs.readFileSync(new URL("../chronorule_sdk.wasm", import.meta.url)),
);
const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const digest = (raw) => createHash("sha256").update(raw).digest("hex");
let count = 0;
for (const { source, items } of cases) {
  let plan;
  try {
    plan = new Policy(wasm, source);
  } catch (e) {
    for (const row of items) {
      assert.equal(row.error, e.message);
      count++;
    }
    continue;
  }
  assert.equal(plan.info.sha256, digest(source));
  for (const item of items.filter((t) => t.args.length === 0)) {
    assert.equal(digest(plan.changes()), item.hash);
    count++;
  }
  const queries = items.filter((t) => t.args.length);
  for (let i = 0; i < queries.length; i += 97) {
    const batch = queries.slice(i, i + 97);
    const args = batch.map(({ args: [csv, id, on, cut] }) => ({
      csv,
      id,
      on,
      cut,
    }));
    const data = plan.batch(args);
    assert.equal(data.length, batch.length);
    for (const [k, v] of data.entries()) {
      if (v.ok) {
        assert.equal(digest(v.receipt), batch[k].hash);
      } else {
        assert.equal(v.error, batch[k].error);
      }
      count++;
    }
  }
  plan.close();
  assert.throws(() => plan.batch([]), /closed/);
}
assert.equal(count, 3018);
const load = (n) =>
  fs.readFileSync(
    new URL("../../registry/examples/award." + n, import.meta.url),
    "utf8",
  );
const engine = new Policy(wasm, load("crp")),
  q = { id: "demo", csv: load("csv"), on: "2026-02-15", cut: "2026-03-03" };
assert.equal(engine.verify(q, load("json")), true);
assert.equal(engine.verify(q, load("json") + " "), false);
assert.throws(() => engine.batch(Array(257).fill(q)), /batch_limit/);
assert.equal(engine.batch(Array(256).fill(q)).length, 256);
assert.deepEqual(engine.batch([]), []);
assert.throws(
  () => engine.batch([{ ...q, csv: "x".repeat(4194304) }]),
  /request_limit/,
);
const [a, b, c] = engine.batch([q, { ...q, id: "" }, q]);
assert.deepEqual(a, c);
assert.deepEqual(b, { ok: false, error: "invalid_token" });
assert.equal(engine.run(q), load("json"));
engine.close();
console.log(
  "PASS TypeScript / Wasm",
  count,
  "cases, limits, tampering, row isolation and disposal",
);
