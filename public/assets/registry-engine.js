"use strict";
window.RegistryEngine = (() => {
  const { wasm, files, sha256 } = window.REGISTRY_DATA;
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
      spec.length > 131072 ||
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
  return Object.freeze({
    run,
    files,
    sha256,
    changes: (s) => run(s, "", "", "", ""),
  });
})();
