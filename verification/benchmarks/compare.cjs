"use strict";
const fs = require("node:fs"),
  path = require("node:path"),
  crypto = require("node:crypto"),
  os = require("node:os");
const assert = require("node:assert/strict");
const logic = require("json-logic-js"),
  { Engine } = require("json-rules-engine");
const root = path.resolve(__dirname, "../..");
const file = (name) => fs.readFileSync(path.join(root, name), "utf8");
const results = path.join(__dirname, "../results");
const sha = (bytes) => crypto.createHash("sha256").update(bytes).digest("hex");
const readCSV = (name) =>
  file("registry/study/" + name + ".csv")
    .trim()
    .split("\n")
    .slice(1)
    .map((l) => l.split(","));
const policy = file("registry/study/atlas.crp");
const encode = new TextEncoder(),
  decode = new TextDecoder("utf-8", { fatal: true });
function moduleFor(name) {
  const src = file("public/assets/" + name + "-data.js");
  const bundle = JSON.parse(
    src
      .slice(src.indexOf("=") + 1)
      .trim()
      .slice(0, -1),
  );
  const bytes = Buffer.from(bundle.wasm, "base64");
  assert.equal(sha(bytes), bundle.sha256);
  const mod = new WebAssembly.Module(bytes);
  assert.deepEqual(WebAssembly.Module.imports(mod), []);
  const api = new WebAssembly.Instance(mod).exports;
  return {
    hash: bundle.sha256,
    run(frame) {
      const ptr = api.cr_reserve(frame.length);
      if (!ptr) throw Error("input rejected");
      new Uint8Array(api.memory.buffer, ptr, frame.length).set(frame);
      const status = api.cr_invoke();
      const raw = decode.decode(
        new Uint8Array(api.memory.buffer, api.cr_output(), api.cr_length()),
      );
      if (status) throw Error(raw);
      return Number(JSON.parse(raw).outputs[0].value);
    },
  };
}
const reg = moduleFor("registry"),
  typed = moduleFor("typed");
const schedules = new Map();
for (const [year, fy, date, ...values] of readCSV("thresholds")) {
  const bounds = values.map(Number);
  const [a, b, c] = bounds;
  const spec =
    policy
      .split("node income " + fy + " ")[1]
      .split("\nend\n")[0]
      .split("\n")
      .slice(1)
      .join("\n") + "\n";
  const x = { var: "amount" };
  const formula = {
    if: [{ "<=": [x, a] }, 1, { "<=": [x, b] }, 2, { "<=": [x, c] }, 3, 4],
  };
  const engine = new Engine();
  for (let i = 0; i < 4; i++) {
    const all = [];
    if (i > 0)
      all.push({
        fact: "amount",
        operator: "greaterThan",
        value: bounds[i - 1],
      });
    if (i < 3)
      all.push({
        fact: "amount",
        operator: "lessThanInclusive",
        value: bounds[i],
      });
    engine.addRule({
      conditions: { all },
      event: { type: "band" + (i + 1), params: { band: i + 1 } },
    });
  }
  schedules.set(year, { date, bounds, spec, formula, engine });
}
const rows = [];
function add(year, x, kind) {
  const amount = Number(x);
  assert.ok(Number.isSafeInteger(amount) && amount >= 0);
  const s = schedules.get(year);
  const expected = 1 + s.bounds.filter((v) => v < amount).length;
  const csv =
    "id,key,valid_from,valid_until,known_from,known_until,value,unit,source\n" +
    [
      "i",
      "atlas_usd",
      s.date,
      "",
      "2026-12-16",
      "",
      amount,
      "count",
      "benchmark",
    ].join(",") +
    "\n";
  const frame = (spec) =>
    encode.encode(["case", s.date, "2026-12-16", spec, csv].join("\0"));
  rows.push({
    year,
    kind,
    s,
    facts: { amount },
    expected,
    full: frame(policy),
    single: frame(s.spec),
  });
}
for (const [, year, , amount] of readCSV("observations"))
  if (amount !== "") add(year, amount, "observation");
for (const [year, s] of schedules)
  for (const v of s.bounds)
    for (const i of [-1, 0, 1]) add(year, v + i, "boundary");
for (const [, a, b, x, y] of readCSV("pairs")) {
  add(a, y, "cross");
  add(b, x, "cross");
}
assert.equal(rows.length, 2589);
const paths = {
  registry: (r) => reg.run(r.full),
  typed: (r) => typed.run(r.single),
  jsonlogic: (r) => logic.apply(r.s.formula, r.facts),
  events: async (r) => {
    const { events } = await r.s.engine.run(r.facts);
    assert.equal(events.length, 1);
    return events[0].params.band;
  },
};
const names = Object.keys(paths);
function permutations(arr) {
  return arr.length
    ? arr.flatMap((n) =>
        permutations(arr.filter((t) => t !== n)).map((t) => [n, ...t]),
      )
    : [[]];
}
function orders() {
  let seed = 61456;
  const list = permutations(names);
  for (let i = list.length - 1; i > 0; i--) {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    const j = seed % (i + 1);
    [list[i], list[j]] = [list[j], list[i]];
  }
  return list;
}
async function main() {
  const inputs = rows
    .map((r) => [r.kind, r.year, r.facts.amount].join(",") + "\n")
    .join("");
  const stats = {
    cases: rows.length,
    distinct: new Set(rows.map((r) => r.year + "-" + r.facts.amount)).size,
    input_sha256: sha(inputs),
    modules: { registry: reg.hash, typed: typed.hash },
    outputs: {},
  };
  for (const n of names) {
    const values = [];
    for (const r of rows) {
      const v = await paths[n](r);
      assert.equal(v, r.expected, n + " " + r.year + " " + r.facts.amount);
      values.push(v);
    }
    stats.outputs[n] = sha(Buffer.from(values));
    console.log("PASS", n, values.length, stats.outputs[n].slice(0, 16));
  }
  const fixed = path.join(results, "comparison.json");
  const serialized = JSON.stringify(stats, null, 2) + "\n";
  if (process.argv.includes("--freeze")) fs.writeFileSync(fixed, serialized);
  assert.equal(fs.readFileSync(fixed, "utf8"), serialized);
  if (!process.argv.includes("--measure")) return;
  const out =
    process.argv[process.argv.indexOf("--measure") + 1] || "local-run";
  const folder = path.resolve(out);
  fs.mkdirSync(folder, { recursive: true });
  const batch = Array.from(
    { length: 128 },
    (_, i) => rows[Math.floor((i * rows.length) / 128)],
  );
  async function run(n) {
    const op = paths[n];
    const start = process.hrtime.bigint();
    for (const r of batch) assert.equal(await op(r), r.expected);
    return Number(process.hrtime.bigint() - start);
  }
  for (let i = 0; i < 3; i++) for (const n of names) await run(n);
  const raw = ["block,position,path,requests,elapsed_ns"];
  for (const [index, order] of orders().entries()) {
    for (const [position, n] of order.entries())
      raw.push(
        [index + 1, position + 1, n, batch.length, await run(n)].join(","),
      );
  }
  const host = {
    node: process.version,
    v8: process.versions.v8,
    os: os.platform(),
    arch: os.arch(),
    release: os.release(),
    cpu: os.cpus()[0]?.model,
    logical_cpus: os.cpus().length,
    parallelism: os.availableParallelism(),
    protocol_sha256: sha(fs.readFileSync(path.join(__dirname, "PROTOCOL.md"))),
    lock_sha256: sha(
      fs.readFileSync(path.join(__dirname, "package-lock.json")),
    ),
    script_sha256: sha(fs.readFileSync(__filename)),
    input_sha256: stats.input_sha256,
  };
  fs.writeFileSync(
    path.join(folder, "host.json"),
    JSON.stringify(host, null, 2) + "\n",
  );
  fs.writeFileSync(path.join(folder, "timings.csv"), raw.join("\n") + "\n");
  console.log("Recorded", raw.length - 1, "batches");
}
main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
