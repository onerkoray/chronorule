// Compare the frozen and prepared registry on identical ledgers and receipt bytes.
import fs from "node:fs";
import { Policy } from "../typescript/dist/index.js";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
const read = (p) => fs.readFileSync(new URL(p, import.meta.url));
const bundle = read("../../public/assets/registry-data.js").toString().trim();
const data = JSON.parse(bundle.slice(bundle.indexOf("=") + 1, -1));
const sha = (b) => createHash("sha256").update(b).digest("hex");
const frozen = Buffer.from(data.wasm, "base64"),
  fresh = read("../chronorule_sdk.wasm");
assert.equal(sha(frozen), data.sha256);
const legacy = new WebAssembly.Instance(new WebAssembly.Module(frozen), {})
  .exports;
const current = new WebAssembly.Module(fresh);
const dec = new TextDecoder("utf-8", { fatal: true }),
  enc = new TextEncoder();
const source = data.files["atlas.crp"];
const header = data.files["award.csv"].split("\n")[0];
const items = data.files["results.csv"]
  .trim()
  .split("\n")
  .slice(1)
  .map((row) => row.split(","))
  .filter((f) => f[3])
  .map(([code, y, , x, , , , hash]) => {
    const id = code + "." + y,
      on = Number(y) + 1 + "-07-01",
      cut = "2026-12-16";
    const csv =
      header +
      "\n" +
      [
        id,
        "atlas_usd",
        on,
        Number(y) + 2 + "-07-01",
        cut,
        "",
        x,
        "count",
        "WDI.NY.GNP.PCAP.CD",
      ].join(",") +
      "\n";
    return { id, on, cut, csv, hash };
  });
assert.equal(items.length, 982);
function old(q) {
  const raw = enc.encode([q.id, q.on, q.cut, source, q.csv].join("\0"));
  const ptr = legacy.cr_reserve(raw.length);
  new Uint8Array(legacy.memory.buffer, ptr, raw.length).set(raw);
  if (legacy.cr_invoke()) throw Error("legacy failure");
  return dec.decode(
    new Uint8Array(
      legacy.memory.buffer,
      legacy.cr_output(),
      legacy.cr_length(),
    ),
  );
}
const number = Number(process.argv[2]);
const start = process.hrtime.bigint();
const handle = new Policy(current, source);
const prepare = Number(process.hrtime.bigint() - start);
const paths = {
  original: (qs) => qs.map(old),
  prepared: (qs) => qs.map((q) => handle.run(q)),
  batch: (qs) =>
    handle.batch(qs).map((r) => {
      if (!r.ok) throw Error(r.error);
      return r.receipt;
    }),
};
const rows = [];
const orders = ["012", "021", "102", "120", "201", "210"];
for (let i = 0; i < 9; i++) {
  const qs = Array.from(
    { length: 64 },
    (_, j) =>
      items[
        (Math.floor((j * items.length) / 64) + 17 * i + number * 71) %
          items.length
      ],
  );
  const expected = qs.map((q) => q.hash);
  const order = orders[(i + number) % 6];
  for (const [p, n] of [...order].entries()) {
    const name = Object.keys(paths)[Number(n)];
    const t = process.hrtime.bigint();
    const output = paths[name](qs);
    const elapsed = Number(process.hrtime.bigint() - t);
    assert.deepEqual(output.map(sha), expected);
    if (i >= 3)
      rows.push(
        [
          number,
          i - 2,
          p + 1,
          name,
          64,
          elapsed,
          prepare,
          sha(expected.join("\n")),
        ].join(","),
      );
  }
}
process.stdout.write(rows.join("\n") + "\n");
