"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    put = (id, t) => ($(id).textContent = t);
  const { examples, queries, formal, statistics, timings, host } =
    window.VERIFICATION;
  const info = {
    cut_exclusive: [
      "Admission day",
      "The first edition must become available on its admission day. Excluding equality loses the decision.",
    ],
    closed_end: [
      "Closed upper bound",
      "The decision falls on the first day outside the rule interval. Including the upper endpoint silently extends eligibility.",
    ],
    discard_tail: [
      "Missing final interval",
      "A change to an earlier period reaches the admission boundary. Omitting the final boundary hides the correction.",
    ],
    ignore_dependency: [
      "Upstream correction",
      "The cap stays fixed while the gross rate changes. Comparing the root label alone misses the revision.",
    ],
    future_closure: [
      "Future disclosure",
      "The amount stays at one unit in both builds. The altered receipt reveals a closing date that the earlier observer could not have seen.",
    ],
    strict_branch: [
      "Threshold equality",
      "The input is exactly at the minimum. A strict comparison sends the decision down the wrong branch.",
    ],
    wrong_parity: [
      "Tie to even",
      "Half a unit should round to zero. Changing the parity test creates an upward error.",
    ],
    truncate_floor: [
      "Negative floor",
      "Rounding minus one tenth downward must produce minus one. Truncation moves it toward zero.",
    ],
    wrap_product: [
      "Product overflow",
      "The unscaled multiplication exceeds the signed range. Wrapping generates a plausible-looking negative output.",
    ],
  };
  let chosen,
    screen = "mutations",
    nonce = 0;
  put("status", window.RegistryEngine ? "Local engine" : "Unavailable");
  async function replay() {
    const ticket = ++nonce,
      r = chosen;
    put("badge", "Checking");
    $("badge").className = "";
    put("output", "");
    put("result", "");
    try {
      let raw;
      if (!window.RegistryEngine)
        throw Error("The baseline engine could not start.");
      try {
        raw = r.arguments.length
          ? RegistryEngine.run(r.package, ...r.arguments)
          : RegistryEngine.changes(r.package);
      } catch (e) {
        raw = "ERROR " + e.message;
      }
      const hash = await crypto.subtle.digest(
        "SHA-256",
        new TextEncoder().encode(raw),
      );
      if (nonce !== ticket) return;
      const digest = Array.from(new Uint8Array(hash), (b) =>
        b.toString(16).padStart(2, "0"),
      ).join("");
      const ok = digest === r.baseline_sha256;
      put("badge", ok ? "Digest matched" : "Mismatch");
      $("badge").className = ok ? "match" : "error";
      put(
        "output",
        digest +
          "\n\n" +
          (raw.startsWith("ERROR")
            ? raw
            : JSON.stringify(JSON.parse(raw), null, 2)),
      );
      put(
        "result",
        ok
          ? "Local WebAssembly reproduced the baseline bytes. The altered result comes from a separate Rust build."
          : "The local bytes differ from the reference. Check the package and runtime.",
      );
    } catch (e) {
      if (ticket === nonce) {
        put("badge", "Unavailable");
        put("result", e.message);
      }
    }
  }
  function select(r) {
    chosen = r;
    [...$("menu").children].forEach((b) =>
      b.setAttribute("aria-pressed", b.dataset.key === r.id),
    );
    put("caseTitle", info[r.id][0]);
    put("story", info[r.id][1]);
    put("expected", r.expected);
    put("observed", r.observed);
    put("original", "Original   " + r.original);
    put("mutant", "Altered    " + r.mutant);
    put(
      "input",
      r.package +
        "\n" +
        (r.arguments.length ? r.arguments.join("\n") : "changes"),
    );
    put(
      "detail",
      `First difference at candidate ${r.index} of ${r.candidates} in the fixed search order. Source file · ${r.unit}/src/lib.rs`,
    );
    replay();
  }
  for (const [i, r] of examples.entries()) {
    const b = document.createElement("button"),
      n = document.createElement("span");
    n.textContent = String(i + 1).padStart(2, "0");
    b.append(n, info[r.id][0]);
    b.dataset.key = r.id;
    b.onclick = () => select(r);
    $("menu").append(b);
  }
  $("run").onclick = replay;
  for (const b of document.querySelectorAll("[data-screen]")) {
    b.onclick = () => {
      screen = b.dataset.screen;
      for (const t of document.querySelectorAll("[data-screen]")) {
        const show = t === b;
        t.setAttribute("aria-pressed", show);
        $(t.dataset.screen).hidden = !show;
      }
      $("run").hidden = screen !== "mutations";
      put(
        "download",
        screen === "proofs"
          ? "Save proof record"
          : screen === "timing"
            ? "Save timings"
            : screen === "models"
              ? "Save SMT-LIB"
              : "Save evidence",
      );
    };
  }
  const labels = {
    registry: "Registry · policy and nested receipt",
    typed: "CR2 · typed receipt",
    jsonlogic: "JsonLogic · category",
    events: "json-rules-engine · event",
  };
  for (const [k, label] of Object.entries(labels))
    $("path").add(new Option(label, k));
  function chart() {
    const k = $("path").value,
      s = statistics[k];
    put("median", s.median_us.toFixed(2) + " µs");
    put("range", s.q1_us.toFixed(2) + " – " + s.q3_us.toFixed(2) + " µs");
    const values = timings
      .trim()
      .split("\n")
      .slice(1)
      .map((x) => x.split(","))
      .filter((r) => r[2] === k)
      .map((r) => Number(r[4]) / Number(r[3]) / 1000);
    $("bars").replaceChildren();
    $("bars").setAttribute(
      "aria-label",
      "Batch means in microseconds " +
        values.map((v) => v.toFixed(2)).join(", "),
    );
    for (const [i, n] of values.entries()) {
      const bar = document.createElement("span");
      bar.title = "Block " + (i + 1) + " · " + n.toFixed(2) + " µs";
      bar.style.height = (n / Math.max(...values)) * 100 + "%";
      $("bars").append(bar);
    }
  }
  put("raw", timings);
  put(
    "machine",
    host.cpu + " · " + host.os + " " + host.arch + " · Node " + host.node,
  );
  $("path").onchange = chart;
  chart();
  for (const { id } of formal.claims)
    $("formula").add(new Option(id.replaceAll("_", " "), id));
  function query() {
    const name = $("formula").value;
    put("source", queries[name]);
    put(
      "scope",
      name.startsWith("round")
        ? "Rounding is modeled after a successful checked multiplication. The input ranges across all signed 128-bit products."
        : name.startsWith("income")
          ? "A three-threshold classifier over nonnegative integers."
          : "Dates here are integer coordinates. Gregorian parsing is outside this model.",
    );
  }
  put("z3", "Z3 " + formal.z3);
  put("cvc", "cvc5 " + formal.cvc5);
  $("formula").onchange = query;
  query();
  $("download").onclick = () => {
    const key = $("formula").value;
    const [name, data] =
      screen === "proofs"
        ? $("theorem14").dataset.record === "refinement"
          ? ["refinement.json", globalThis.CR15.record]
          : ["theorems.json", globalThis.CR14.record]
        : screen === "timing"
          ? ["timings.csv", timings]
          : screen === "models"
            ? [key + ".smt2", queries[key]]
            : [chosen.id + ".json", JSON.stringify(chosen, null, 2) + "\n"];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([data], { type: "application/octet-stream" }),
    );
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  };
  select(examples.find((r) => r.id === "future_closure"));
  if (location.hash === "#proofs")
    document.querySelector('[data-screen="proofs"]').click();
})();
