import { createInterface } from "node:readline";
import "../public/assets/coalition-engine.js";
import "../public/assets/coalition-api.js";

for await (const row of createInterface({
  input: process.stdin,
  crlfDelay: Infinity,
})) {
  let reply;
  try {
    reply = globalThis.CR10.run(JSON.parse(row));
  } catch (error) {
    reply = JSON.stringify({ error: error.message }) + "\n";
  }
  process.stdout.write(reply);
}
