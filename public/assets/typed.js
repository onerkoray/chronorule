"use strict";
window.TypedRule = (() => {
  const { wasm, files, sha256 } = window.TYPED_DATA;
  const mod = new WebAssembly.Module(
    Uint8Array.from(atob(wasm), (c) => c.charCodeAt(0)),
  );
  if (WebAssembly.Module.imports(mod).length)
    throw Error("Unexpected host dependency");
  const api = new WebAssembly.Instance(mod, {}).exports;
  const encode = new TextEncoder(),
    decode = new TextDecoder("utf-8", { fatal: true });
  function run(spec, csv, id, on, cut) {
    if ([id, on, cut, spec].some((s) => s.includes("\0"))) throw Error("frame");
    if (
      spec.length > 8192 ||
      csv.length > 524288 ||
      id.length > 64 ||
      on.length > 10 ||
      cut.length > 10
    )
      throw Error("too_large");
    const frame = encode.encode([id, on, cut, spec, csv].join("\0"));
    const ptr = api.cr_reserve(frame.length);
    if (!ptr) throw Error("too_large");
    new Uint8Array(api.memory.buffer, ptr, frame.length).set(frame);
    const status = api.cr_invoke(),
      p = api.cr_output(),
      n = api.cr_length();
    const raw = decode.decode(new Uint8Array(api.memory.buffer, p, n));
    if (status !== 0) throw Error(raw);
    return raw;
  }
  function ledger(rows, paired = false) {
    const lines = [
      "id,key,valid_from,valid_until,known_from,known_until,value,unit,source",
    ];
    for (const [i, r] of rows.entries()) {
      const from = paired ? rows.at(-1).cut : r.cut,
        until = paired ? "" : rows[i + 1]?.cut || "";
      function add(key, value, unit, line) {
        const prefix = key[0];
        lines.push(
          [
            prefix + "." + r.doc,
            paired ? prefix + i : key,
            r.year + "-01-01",
            r.year + 1 + "-01-01",
            from,
            until,
            value,
            unit,
            r.doc + ".L" + line,
          ].join(","),
        );
      }
      add("area", r.area_kac, "kac", r.area_line);
      add("yield", r.yield_tenths, "dbu_per_ac", r.output_line);
      add("published", r.published_kbu, "kbu", r.output_line);
    }
    return lines.join("\n") + "\n";
  }
  function series(id, check = false) {
    const rows = window.CROP_PANEL[id],
      csv = ledger(rows),
      on = rows[0].year + "-07-01";
    const receipts = [],
      comparisons = [];
    rows.forEach((r, i) => {
      const raw = run(files["crop.rule"], csv, id, on, r.cut);
      if (
        check &&
        raw !==
          run(files["crop.rule"], ledger(rows.slice(0, i + 1)), id, on, r.cut)
      )
        throw Error("prefix_mismatch");
      receipts.push(JSON.parse(raw));
      if (i)
        comparisons.push(
          JSON.parse(
            run(
              files["revision.rule"],
              ledger(rows.slice(i - 1, i + 1), true),
              id,
              on,
              r.cut,
            ),
          ),
        );
    });
    return {
      comparisons,
      format: "crop-replay/2",
      observations: rows,
      receipts,
      series: id,
    };
  }
  return Object.freeze({
    run,
    series,
    ledger,
    files: Object.freeze(files),
    sha256,
  });
})();
