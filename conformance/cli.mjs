// Node entry point for the independent checker and the public response profile.
import { createReadStream, readFileSync, statSync } from "node:fs";
import { createHash } from "node:crypto";
import { once } from "node:events";
import "../public/assets/independent.js";
const { verify, line, reply } = globalThis.CR13;
const file = (name) => new URL(name, import.meta.url);
function need(ok, code) {
  if (!ok) throw Error(code);
}
const hash = () => createHash("sha256");
const hex = (x) => hash().update(x).digest("hex");
const kernel = hex(readFileSync(file("../public/assets/independent.js")));
const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
async function* frames(input, cap) {
  const stream = input === process.stdin ? input : createReadStream(input);
  let parts = [],
    n = 0;
  for await (const chunk of stream) {
    let from = 0;
    while (from < chunk.length) {
      const lf = chunk.indexOf(10, from),
        end = lf < 0 ? chunk.length : lf + 1;
      n += end - from;
      need(n <= cap, "oversize");
      parts.push(chunk.subarray(from, end));
      if (lf >= 0) {
        yield Buffer.concat(parts, n);
        parts = [];
        n = 0;
      }
      from = end;
    }
  }
  need(n === 0, "unterminated");
}
function parse(b) {
  try {
    return JSON.parse(decoder.decode(b));
  } catch {
    throw Error("invalid_json");
  }
}
async function produce() {
  for await (const frame of frames(process.stdin, 1048576)) {
    let q;
    try {
      q = parse(frame);
    } catch {
      q = null;
    }
    const response = await reply(q);
    if (!process.stdout.write(response)) await once(process.stdout, "drain");
  }
}
async function report(queryPath, claimPath, suite) {
  const qh = hash(),
    ch = hash(),
    pairs = hash();
  const claims = frames(claimPath, 65536);
  let count = 0,
    negative = 0;
  try {
    for await (const raw of frames(queryPath, 1048576)) {
      const record = await claims.next();
      need(!record.done, "missing_reply");
      const bytes = record.value,
        tag = hex(raw),
        result = hex(bytes),
        q = parse(raw);
      if (suite) {
        const item = suite.cases[count];
        need(item && item.request === tag, "fixture_mismatch");
        need(item.response === result, "response_mismatch " + item.id);
        need(
          Buffer.from(await reply(q)).equals(bytes),
          "oracle_mismatch " + item.id,
        );
        if (item.error) {
          need(line({ error: item.error }) === bytes.toString(), "error_class");
          negative++;
        } else await verify(q, bytes);
      } else await verify(q, bytes);
      qh.update(raw);
      ch.update(bytes);
      pairs.update(line([count + 1, tag, result]));
      count++;
    }
    need(count > 0, "empty_stream");
    need((await claims.next()).done, "extra_reply");
  } catch (e) {
    throw Error("row " + (count + 1) + " " + e.message);
  } finally {
    await claims.return();
  }
  const out = {
    format: "cr13-report/1",
    profile: suite ? "cr13-synthetic/1" : "cr-coalition/1",
    rows: count,
    certificates: count - negative,
    expected_errors: negative,
    queries_sha256: qh.digest("hex"),
    replies_sha256: ch.digest("hex"),
    pairs_sha256: pairs.digest("hex"),
    checker_sha256: kernel,
  };
  if (suite) {
    need(
      count === suite.cases.length &&
        out.queries_sha256 === suite.queries &&
        out.replies_sha256 === suite.replies,
      "suite_drift",
    );
    out.manifest_sha256 = hex(readFileSync(file("fixtures/manifest.json")));
  }
  return line(out);
}
async function main([mode, ...args]) {
  if (mode === "check" && (args.length === 2 || args.length === 3)) {
    const readOne = async (path, cap) => {
      const stream = frames(path, cap);
      try {
        const first = await stream.next();
        need(!first.done && (await stream.next()).done, "one_record_required");
        return first.value;
      } finally {
        await stream.return();
      }
    };
    const out = line(
      await verify(
        parse(await readOne(args[0], 1048576)),
        await readOne(args[1], 65536),
      ),
    );
    if (args.length === 3)
      need(
        (await readOne(args[2], 1024)).equals(Buffer.from(out)),
        "check_mismatch",
      );
    process.stdout.write(out);
    return;
  }
  if (mode === "produce" && !args.length) return produce();
  if (
    (mode === "verify" && args.length === 2) ||
    (mode === "audit" && args.length === 3)
  ) {
    const out = await report(args[0], args[1]);
    if (mode === "audit") {
      need(
        statSync(args[2]).size === Buffer.byteLength(out) &&
          readFileSync(args[2]).equals(Buffer.from(out)),
        "report_mismatch",
      );
    }
    process.stdout.write(out);
  } else if (
    (mode === "suite" && !args.length) ||
    (mode === "compare" && args.length === 1)
  ) {
    const raw = readFileSync(file("fixtures/manifest.json"));
    need(
      hex(raw) ===
        "4b9958171783ae43dd77dced64932abd850b26652ed27e3a61b241aee048a159",
      "manifest_digest",
    );
    const m = parse(raw);
    need(
      m.format === "cr13-synthetic/1" &&
        new Set(m.cases.map((c) => c.id)).size === m.cases.length,
      "manifest",
    );
    process.stdout.write(
      await report(
        file("fixtures/queries.jsonl"),
        args[0] ?? file("fixtures/replies.jsonl"),
        m,
      ),
    );
  } else
    throw Error(
      "Use check QUERY CLAIM [CHECK] | produce | verify QUERIES CLAIMS | audit QUERIES CLAIMS REPORT | suite | compare REPLIES",
    );
}
main(process.argv.slice(2)).catch((err) => {
  console.error("FAIL", err.message);
  process.exitCode = 1;
});
