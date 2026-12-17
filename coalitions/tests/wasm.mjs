import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import "../../public/assets/coalition-engine.js";
import "../../public/assets/coalition-api.js";
import "../../public/assets/coalition-data.js";
const load = (name) =>
  readFileSync(new URL("../" + name, import.meta.url), "utf8");
const rows = [
  load("examples/award.claim.json").trimEnd(),
  ...load("results/claims.jsonl").trimEnd().split("\n"),
];
const { cases, specs } = globalThis.CR_CASES;
assert.equal(cases.length, 2226);
assert.equal(rows.length, cases.length);
for (const [i, [key, rest, hash]] of cases.entries()) {
  const raw = globalThis.CR10.run([specs[key], ...rest]);
  assert.equal(raw, rows[i] + "\n");
  assert.equal(createHash("sha256").update(raw).digest("hex"), hash);
}
const q = JSON.parse(load("examples/award.query.json"));
assert.throws(
  () => globalThis.CR10.run([...q.slice(0, -1), "bad"]),
  /unknown_output/,
);
assert.throws(() => globalThis.CR10.run(["A".repeat(1048576)]), /frame_limit/);
assert.throws(() => globalThis.CR10.run([]), /frame/);
assert.equal(globalThis.CR10.run(q), rows[0] + "\n");
console.log(
  "PASS Wasm: 2226 byte-identical claims, malformed and oversized requests, error recovery",
);
