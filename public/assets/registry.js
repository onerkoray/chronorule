"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const put = (id, text) => ($(id).textContent = text);
  if (!window.RegistryEngine) {
    put("status", "Unavailable");
    $("view").hidden = true;
    $("save").disabled = true;
    put("notice", "WebAssembly could not start.");
    return;
  }
  put("status", "Local engine");
  const { files, run, changes } = RegistryEngine;
  const data = files["results.csv"]
    .trim()
    .split("\n")
    .slice(1)
    .map((l) => l.split(","));
  const summary = JSON.parse(files["summary.json"]);
  const groups = ["", "L", "LM", "UM", "H"],
    names = {
      L: "Low",
      LM: "Lower middle",
      UM: "Upper middle",
      H: "High",
      "": "Unavailable",
    };
  const num = (n) => Number(n).toLocaleString("en-US");
  let selected, raw, prior, spec, csv, model;
  function block(id, cls, title, sub) {
    const card = document.createElement("div");
    card.className = cls;
    const t = document.createElement("strong"),
      d = document.createElement("span");
    t.textContent = title;
    d.textContent = sub;
    card.append(t, d);
    $(id).append(card);
  }
  function metric(label, value, extra) {
    const div = document.createElement("div"),
      b = document.createElement("b"),
      small = document.createElement("small");
    b.textContent = value;
    small.textContent = extra;
    div.append(label, b, small);
    $("metrics").append(div);
  }
  function download(name, value) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([value], { type: "application/octet-stream" }),
    );
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }
  $("save").onclick = () => download("receipt.json", raw);
  $("early").onclick = () => download("earlier.json", prior);
  $("policy").onclick = () => download(model + ".crp", spec);
  $("ledger").onclick = () => download("input.csv", csv);
  function evidence() {
    const r = JSON.parse(raw);
    put(
      "command",
      `python registry/reference/check_registry.py verify ${model}.crp input.csv ${r.decision} ${r.on} ${r.cut} receipt.json`,
    );
    put("receipt", JSON.stringify(r, null, 2));
    put("spec", spec);
    $("save").disabled = false;
    $("view").hidden = false;
  }
  function demo() {
    const on = $("on").value,
      b = $("before").value,
      c = $("cut").value;
    if (!on || !b || !c || b >= c)
      throw Error("Choose a decision date and two cuts in increasing order.");
    csv = files["award.csv"];
    prior = run(spec, csv, "demo", on, b);
    raw = run(spec, csv, "demo", on, c);
    const [old, now] = [prior, raw].map((x) => JSON.parse(x)),
      value = (r) => Number(r.outputs[0].value),
      diff = value(now) - value(old);
    metric("Earlier award", num(value(old)), old.edition + " · " + b);
    metric("Later award", num(value(now)), now.edition + " · " + c);
    metric("Change", (diff > 0 ? "+" : "") + num(diff), "Units · " + on);
    put("heading", "Rule dependencies");
    put(
      "hint",
      "10,000 units enter the rate calculation. A separate rule caps the award.",
    );
    now.graph.forEach((g, i) => {
      const a = old.graph[i],
        v = (r) => num(r.receipt.outputs[0].value);
      block(
        "graph",
        "step",
        (i ? "Capped award" : "Gross credits") + " · " + v(a) + " → " + v(g),
        a.revision === g.revision
          ? g.revision + " · unchanged rule"
          : a.revision + " → " + g.revision,
      );
    });
    put("history", "Retroactive changes");
    put(
      "note",
      "Full package history. Highlighted intervals affect this date between the two cuts.",
    );
    for (const {
      kind,
      valid: [s, e],
      admitted,
      from,
      to,
    } of JSON.parse(changes(spec)).changes) {
      const active = on >= s && on < e && b < admitted && admitted <= c;
      block(
        "events",
        "event" + (active ? " focus" : ""),
        from +
          " → " +
          to +
          " · " +
          (kind === "upstream" ? "Rate" : "Cap") +
          " · " +
          admitted,
        s + " until " + e + " (exclusive)",
      );
    }
    put(
      "why",
      `Later receipt · ${now.edition} admitted on ${now.admitted}. Save the package, input and receipt in the project root. The receipt includes only the admitted policy prefix digest.${diff === 0 ? " A rule can change without changing the award." : ""}`,
    );
  }
  function atlas() {
    const [code, year, fy, x, official, , status] =
      selected[$("economy").selectedIndex] || [];
    if (!code)
      throw Error("No records for this selection. Choose a different filter.");
    const date = Number(year) + 1 + "-07-01",
      cut = summary.cut,
      id = code + "." + year;
    csv =
      files["award.csv"].split("\n")[0] +
      "\n" +
      `${id},atlas_usd,${date},${Number(year) + 2}-07-01,${cut},,${x},count,WDI.NY.GNP.PCAP.CD\n`;
    let band = "";
    if (x) {
      raw = run(spec, csv, id, date, cut);
      band = groups[Number(JSON.parse(raw).outputs[0].value)];
    }
    metric(
      code + " · " + year,
      x ? "$" + num(x) : "Missing",
      "Atlas GNI per person",
    );
    metric("Recorded", names[official], fy + " · income group");
    metric(
      "Replay",
      names[band],
      status === "different"
        ? "Different group"
        : status === "match"
          ? "Same group"
          : "Incomplete pair",
    );
    $("corners").replaceChildren();
    const pairs = files["pairs.csv"]
      .trim()
      .split("\n")
      .slice(1)
      .map((line) => line.split(","))
      .filter((r) => r[0] === code);
    const pair =
      pairs.find((r) => r[1] === year) || pairs.find((r) => r[2] === year);
    put("pairtitle", "Year-to-year comparison · " + code);
    put("pairnote", "No adjacent observations for this selection.");
    if (pair) {
      const [, y, z, u, v, a, b, c, d, pattern] = pair;
      put("pairtitle", code + " · " + y + " to " + z);
      put(
        "pairnote",
        ({
          offset:
            "The replayed group stays the same. Changing just one input crosses a threshold.",
          income: "Changing income alone produces the later group.",
          stable: "All four combinations yield the same group.",
        }[pattern] || "The group changes.") +
          " The middle two cases are hypothetical.",
      );
      for (const [label, g, amount, t] of [
        ["Earlier", a, u, y],
        ["Income only", b, v, y],
        ["Thresholds only", c, u, z],
        ["Later", d, v, z],
      ]) {
        block(
          "corners",
          "event" + (g !== a ? " focus" : ""),
          label + " · " + names[g],
          "$" + num(amount) + " · " + t + " GNI schedule",
        );
      }
    }
    put("heading", "Thresholds · " + fy);
    put("hint", "Current US dollars per person. Upper bounds are inclusive.");
    const [, , , a, b, c] = files["thresholds.csv"]
      .split("\n")
      .find((s) => s.startsWith(year + ","))
      .split(",");
    groups
      .slice(1)
      .forEach((g, i) =>
        block(
          "graph",
          "event" + (g === band ? " focus" : ""),
          names[g] +
            " · " +
            [
              "≤ " + num(a),
              num(+a + 1) + " – " + num(b),
              num(+b + 1) + " – " + num(c),
              "> " + num(c),
            ][i],
          g === official
            ? g === band
              ? "Recorded and replayed"
              : "Recorded"
            : g === band
              ? "Replayed"
              : "Other band",
        ),
      );
    put("history", "Coverage · five GNI years");
    put(
      "note",
      "218 economies per year. Each row shows disagreements among comparable records.",
    );
    for (const [y, v] of Object.entries(summary.years)) {
      const n = v.match + v.different;
      block(
        "events",
        "event" + (year === y ? " focus" : ""),
        y + " · " + v.different + " of " + n,
        v.match + " same group · " + (218 - n) + " incomplete",
      );
    }
    put(
      "why",
      "One WDI snapshot observed on " +
        cut +
        " is applied to earlier thresholds. A difference does not establish an error or its cause. July 1 models the start of each schedule. Save the input, package and receipt in the project root.",
    );
    if (!x) {
      $("view").hidden = false;
      put(
        "why",
        "This snapshot has no GNI observation. The record remains visible and no receipt is issued.",
      );
      document.querySelectorAll("details").forEach((el) => (el.hidden = true));
    }
  }
  function draw() {
    model = $("case").value;
    spec = files[model + ".crp"];
    raw = prior = null;
    for (const id of [
      "graph",
      "events",
      "metrics",
      "notice",
      "command",
      "spec",
      "receipt",
    ])
      put(id, "");
    $("save").disabled = true;
    $("view").hidden = true;
    document.querySelectorAll("details").forEach((el) => (el.hidden = false));
    try {
      if (model === "award") demo();
      else atlas();
      if (raw) evidence();
    } catch (e) {
      put(
        "notice",
        e.message === "no_edition"
          ? "The first edition was admitted on 2026-01-01. Choose a later cut."
          : e.message === "no_rule"
            ? "The schedule starts on 2026-01-01."
            : e.message,
      );
    }
  }
  function filter() {
    const y = $("year").value,
      f = $("filter").value;
    selected = data
      .filter((r) => r[1] === y && r[6].startsWith(f))
      .sort(([a], [b]) => a.localeCompare(b));
    $("economy").replaceChildren(
      ...selected.map(([code]) => new Option(code, code)),
    );
    draw();
  }
  function switchCase() {
    const world = $("case").value === "atlas";
    document.querySelectorAll(".demo").forEach((e) => (e.hidden = world));
    document.querySelectorAll(".world").forEach((e) => (e.hidden = !world));
    document.querySelector(".hero p").textContent = world
      ? "Compare historical income groups with a later GNI snapshot."
      : "Hold the decision date fixed and change what was known.";
    filter();
  }
  $("year").replaceChildren(
    ...Object.keys(summary.years).map((y) => new Option(y, y)),
  );
  $("year").onchange = $("filter").onchange = filter;
  $("case").onchange = switchCase;
  for (const id of ["on", "before", "cut", "economy"]) $(id).oninput = draw;
  $("reset").onclick = () => {
    for (const e of document.querySelectorAll("input"))
      e.value = e.defaultValue;
    for (const e of document.querySelectorAll("select")) e.selectedIndex = 0;
    switchCase();
  };
  switchCase();
})();
