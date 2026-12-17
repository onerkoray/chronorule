import "../../public/assets/independent.js";
import { readFileSync } from "node:fs";
const { verify, effects, line } = globalThis.CR13;
const rows = readFileSync(0, "utf8").trimEnd().split("\n");
for (const row of rows) {
  const [q, bytes] = JSON.parse(row);
  if (process.argv[2] === "effects") {
    try {
      process.stdout.write(line(effects(bytes.map(BigInt), q)));
    } catch (e) {
      if (e.message !== "effect_overflow") throw e;
      process.stdout.write(line({ error: e.message }));
    }
  } else {
    try {
      await verify(q, Uint8Array.from(bytes));
      console.log(true);
    } catch (e) {
      if (!["certificate_size", "certificate_mismatch"].includes(e.message))
        throw e;
      console.log(false);
    }
  }
}
