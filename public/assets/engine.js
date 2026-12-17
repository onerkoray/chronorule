"use strict";
window.ChronoRule = (() => {
  const utf8 = new TextEncoder(),
    decode = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  const raw = Uint8Array.from(atob(window.CHRONO_DATA.wasm), (c) =>
    c.charCodeAt(0),
  );
  const compiled = new WebAssembly.Module(raw);
  if (WebAssembly.Module.imports(compiled).length)
    throw Error("Unexpected runtime dependency");
  const api = new WebAssembly.Instance(compiled, {}).exports;
  function call(op, ledger, id, on, start, end = "", claim = new Uint8Array()) {
    const error = (text) => ({ ok: false, text, bytes: utf8.encode(text) });
    if (
      ![
        "history",
        "view",
        "replay",
        "diff",
        "verify",
        "verify-diff",
        "verify-history",
      ].includes(op)
    )
      return error("usage");
    if (!/^[A-Za-z0-9_.-]{1,64}$/.test(id)) return error("invalid_token");
    if (
      [on, start, end].some(
        (x) => typeof x !== "string" || x.length > 10 || /[\r\n]/.test(x),
      )
    )
      return error("invalid_day");
    if (typeof ledger !== "string") return error("row_format");
    if (ledger.length > 524288 || claim.length > 786432)
      return error("too_large");
    const input = utf8.encode(ledger);
    const header = utf8.encode(
      [op, id, on, start, end, input.length, ""].join("\n"),
    );
    const length = header.length + input.length + claim.length;
    const ptr = api.cr_reserve(length);
    if (!ptr) return error("too_large");
    const mem = new Uint8Array(api.memory.buffer, ptr, length);
    mem.set(header);
    mem.set(input, header.length);
    mem.set(claim, header.length + input.length);
    const status = api.cr_invoke(),
      p = api.cr_output(),
      n = api.cr_length();
    const bytes = new Uint8Array(api.memory.buffer, p, n).slice();
    return { ok: status === 0, bytes, text: decode.decode(bytes) };
  }
  return Object.freeze({
    call,
    sha256: window.CHRONO_DATA.sha256,
    examples: Object.freeze(window.CHRONO_DATA.examples),
  });
})();
