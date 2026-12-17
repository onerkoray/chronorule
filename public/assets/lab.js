"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const model = {
    crop: [
      "crop.csv",
      "soybeans.2022.united_states",
      "2022-07-01",
      "2024-01-12",
      "Two USDA-NASS annual observations for 2022. Try 2023-01-12 as the cut. The remainder is published minus reconstructed production in thousand bushels. This two-edition excerpt has its own snapshot hash.",
    ],
    cap: [
      "quarter.csv",
      "demo",
      "2026-01-15",
      "2026-04-15",
      "Synthetic example. Change the cap or threshold and run again. The steps show which branch supplied the payout.",
    ],
    credit: [
      "quarter.csv",
      "demo",
      "2026-01-15",
      "2026-04-15",
      "Synthetic example. Apply a rate in basis points to the recorded usage. Compare the result with Replay.",
    ],
    energy: [
      "energy.csv",
      "meter",
      "2026-01-15",
      "2026-03-01",
      "Synthetic example. A meter correction moves consumption above the allowance. Try a cut of 2026-02-28 to recover the previous reading.",
    ],
  };
  const units = {
    kbu: "thousand bushels",
    kac: "thousand acres",
    dbu_per_ac: "tenths of a bushel / acre",
    bps: "basis points",
    credit: "credits",
    count: "count",
    hour: "hours",
    watt: "watts",
    wh: "watt-hours",
  };
  const errors = {
    unit_mismatch: "The operation or ledger uses incompatible units.",
    unknown_unit: "Use a unit listed under Rule syntax and units.",
    undefined: "Declare each name before referring to it.",
    unused: "Every step must lead to an emitted result.",
    missing_input:
      "No matching version exists for a required input on these dates.",
    overlap: "Two versions of a key overlap on both clocks.",
    invalid_token:
      "Use 1–64 ASCII letters, digits, underscores, dots or hyphens.",
    invalid_name:
      "Start names with a lowercase letter. Use up to 32 lowercase letters, digits or underscores.",
    invalid_day: "Use complete calendar dates.",
    overflow: "An intermediate value exceeds signed 128-bit range.",
    syntax: "Check the instruction names and argument count.",
    unknown_key: "An admitted CSV key has no matching input.",
    invalid_value: "Use nonnegative integers without a sign or leading zeros.",
    header: "Keep the exact CSV header of the example.",
    too_large: "File or input exceeds the size limit.",
    frame: "Remove null characters from the input.",
  };
  let active = "program",
    version = 0,
    raw;
  function text(tag, value) {
    const n = document.createElement(tag);
    n.textContent = value;
    return n;
  }
  const num = (x) => BigInt(x).toLocaleString("en-US");
  function counts() {
    $("limit").textContent =
      active === "program"
        ? $("program").value.trim().split("\n").length + " lines"
        : Math.max(0, $("ledger").value.trim().split("\n").length - 1) +
          " rows";
  }
  function show(id) {
    active = id;
    $("program").hidden = id !== "program";
    $("ledger").hidden = id !== "ledger";
    $("sourceTab").setAttribute("aria-pressed", String(id === "program"));
    $("csvTab").setAttribute("aria-pressed", String(id === "ledger"));
    $("save").textContent = id === "program" ? "Save rule ↓" : "Save CSV ↓";
    counts();
  }
  function clear(code) {
    version++;
    raw = null;
    $("evidence").hidden = true;
    $("cmd").textContent = "Run the rule first.";
    $("badge").hidden = true;
    $("problem").hidden = false;
    $("problem").className = code ? "error" : "";
    $("problem").textContent = code
      ? (errors[code] || "Check your inputs.") + " (" + code + ")"
      : "Inputs changed. Run the rule to update the result.";
    counts();
  }
  function run() {
    clear();
    const id = $("decision").value,
      on = $("on").value,
      cut = $("cut").value;
    try {
      raw = TypedRule.run($("program").value, $("ledger").value, id, on, cut);
      const result = JSON.parse(raw);
      $("out").replaceChildren(
        ...result.outputs.map((o) => {
          const n = text("div", o.id.replaceAll("_", " "));
          n.append(text("strong", num(o.value)), text("small", units[o.unit]));
          return n;
        }),
      );
      $("trace").replaceChildren(
        ...result.nodes.map((o, i) => {
          const row = document.createElement("div"),
            name = text("span", o.id),
            value = text("span", num(o.value));
          const desc =
            o.op === "input"
              ? o.version + " · " + o.source
              : o.op === "mul"
                ? o.args.join(" × ") + " ÷ " + o.divisor + " · " + o.round
                : o.op === "choose_ge"
                  ? "selected " + o.selected
                  : o.op + " " + o.args.join(", ");
          name.append(text("small", desc));
          value.append(text("small", units[o.unit]));
          row.append(text("b", i + 1), name, value);
          return row;
        }),
      );
      $("steps").textContent = result.nodes.length + " steps";
      $("badge").hidden = false;
      $("badge").textContent = "Evaluated";
      $("evidence").hidden = false;
      $("problem").hidden = true;
      $("cmd").textContent =
        "python rules/reference/check_rule.py -- program.rule ledger.csv " +
        id +
        " " +
        on +
        " " +
        cut +
        " receipt.json";
    } catch (e) {
      clear(e.message);
    }
  }
  function reset() {
    const k = $("case").value,
      [ledger, id, on, cut, hint] = model[k];
    $("program").value = TypedRule.files[k + ".rule"];
    $("ledger").value = TypedRule.files[ledger];
    $("decision").value = id;
    $("on").value = on;
    $("cut").value = cut;
    $("hint").textContent = hint;
    show("program");
    run();
  }
  function download(name, content) {
    const a = document.createElement("a"),
      url = URL.createObjectURL(
        new Blob([content], { type: "application/octet-stream" }),
      );
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  for (const id of ["program", "ledger", "on", "cut", "decision"])
    $(id).oninput = () => clear();
  $("reset").onclick = $("case").onchange = reset;
  $("run").onclick = run;
  $("sourceTab").onclick = () => show("program");
  $("csvTab").onclick = () => show("ledger");
  $("save").onclick = () =>
    download(
      active === "program" ? "program.rule" : "ledger.csv",
      $(active).value,
    );
  $("import").onchange = async () => {
    const f = $("import").files[0],
      field = active;
    if (!f) return;
    $("import").value = "";
    clear();
    const current = version;
    try {
      if (f.size > (field === "program" ? 8192 : 524288))
        throw Error("too_large");
      const s = new TextDecoder("utf-8", {
        fatal: true,
        ignoreBOM: true,
      }).decode(await f.arrayBuffer());
      if (current === version) {
        $(field).value = s;
        show(field);
        clear();
      }
    } catch (e) {
      if (current === version)
        clear(e.message === "too_large" ? e.message : "file_read");
    }
  };
  $("download").onclick = () => {
    if (raw) download("receipt.json", raw);
  };
  $("check").onclick = () => {
    version++;
    $("claim").value = "";
    $("verdict").textContent = "";
    $("checker").showModal();
  };
  $("close").onclick = () => $("checker").close();
  $("claim").onchange = async () => {
    const f = $("claim").files[0],
      current = ++version;
    $("verdict").textContent = "";
    if (!f) return;
    try {
      const expected = new TextEncoder().encode(raw);
      const claim =
        f.size === expected.length
          ? new Uint8Array(await f.arrayBuffer())
          : null;
      if (current !== version) return;
      const ok = claim && claim.every((b, i) => b === expected[i]);
      $("verdict").className = ok ? "positive" : "negative";
      $("verdict").textContent = ok
        ? "Verified · Exact match."
        : "Rejected · Receipt differs.";
    } catch {
      if (current === version) $("verdict").textContent = "Cannot read file.";
    }
  };
  if (!window.TypedRule) {
    $("status").textContent = "Unavailable";
    clear("wasm");
    return;
  }
  $("status").textContent = "Local engine";
  $("status").classList.add("ready");
  reset();
})();
