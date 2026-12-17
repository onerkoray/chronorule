import fs from "node:fs";
import { Policy } from "../typescript/dist/index.js";
const read = (name) =>
  fs.readFileSync(
    new URL("../../registry/examples/award." + name, import.meta.url),
    "utf8",
  );
const wasm = new WebAssembly.Module(
  fs.readFileSync(new URL("../chronorule_sdk.wasm", import.meta.url)),
);
const policy = new Policy(wasm, read("crp"));
const qs = ["2026-03-02", "2026-03-03", "2026-04-01"].map((cut) => ({
  csv: read("csv"),
  id: "demo",
  on: "2026-02-15",
  cut,
}));
if (!policy.verify(qs[1], read("json"))) throw Error("claim mismatch");
for (const result of policy.batch(qs)) {
  if (!result.ok) throw Error(result.error);
  const r = JSON.parse(result.receipt);
  console.log(r.edition, r.outputs[0].value);
}
policy.close();
