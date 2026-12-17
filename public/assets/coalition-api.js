"use strict";
// Synchronous, local ABI. Each request overwrites the previous module buffers.
(() => {
  const bytes = Uint8Array.from(atob(globalThis.CR_COALITION_WASM), (x) =>
    x.charCodeAt(0),
  );
  const mod = new WebAssembly.Module(bytes);
  if (WebAssembly.Module.imports(mod).length)
    throw Error("Unexpected Wasm imports");
  const w = new WebAssembly.Instance(mod, {}).exports;
  const enc = new TextEncoder(),
    dec = new TextDecoder("utf-8", { fatal: true });
  function run(q) {
    const frame = enc.encode(JSON.stringify(q) + "\n");
    const input = w.cr_reserve(frame.length);
    if (!input) throw Error("frame_limit");
    new Uint8Array(w.memory.buffer, input, frame.length).set(frame);
    const status = w.cr_invoke();
    const value = dec.decode(
      new Uint8Array(w.memory.buffer, w.cr_output(), w.cr_length()),
    );
    if (status !== 0) throw Error(value);
    return value;
  }
  globalThis.CR10 = Object.freeze({ run });
})();
