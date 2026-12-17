"use strict";
(() => {
  const el = (id) => document.getElementById(id);
  const lab = el("validation"),
    status = el("studyStatus");
  let requested = false;
  function save(name, content, type) {
    const link = document.createElement("a");
    link.download = name;
    link.href = URL.createObjectURL(new Blob([content], { type }));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  }
  function node(tag, text, cls) {
    const r = document.createElement(tag);
    if (text) r.textContent = text;
    if (cls) r.className = cls;
    return r;
  }
  function display(data) {
    const names = { rust: "Rust", wasm: "WebAssembly", python: "Python" };
    const labels = {
      inversion: "Table reconstruction",
      efficiency: "Total contribution",
      minimality: "Minimal subsets",
      order_average: "Order average",
      dummy: "Null factor",
      symmetry: "Factor symmetry",
      safe_extreme: "Arithmetic bound",
      one_beyond: "Overflow at bound + 1",
      neighbors_only: "Missed smaller subset",
      wrong_sign: "Wrong subtraction sign",
      lost_interaction: "Omitted interaction",
    };
    const count = el("count11"),
      graph = el("graph11"),
      claim = el("claim11");
    for (let n = 0; n <= 8; n++) count.add(new Option(String(n), String(n)));
    count.value = "8";
    const controls = data.claims.filter((r) => r.control).length;
    status.textContent = `Z3 and cvc5 agreed on ${data.claims.length - controls} properties and ${controls} controls. Rust matched the independent calculation on ${data.bridge} tables.`;
    const ms = (x) =>
      (x / 1e6).toLocaleString("en-US", {
        minimumFractionDigits: 3,
        maximumFractionDigits: 3,
      });
    function plot() {
      const rows = data.cells.filter(
        (r) => r.n === +count.value && r.graph === graph.value,
      );
      const upper = Math.max(...rows.map((r) => r.median_ns));
      const plot = el("plot11");
      plot.replaceChildren();
      for (const engine of ["rust", "wasm", "python"]) {
        const r = rows.find((x) => x.engine === engine);
        const box = node("article"),
          top = node("div", "", "row"),
          rail = node("span", "", "rail11"),
          bar = node("i");
        top.append(
          node("span", names[engine]),
          node("strong", ms(r.median_ns) + " ms"),
        );
        bar.style.width = (100 * r.median_ns) / upper + "%";
        rail.append(bar);
        box.append(
          top,
          rail,
          node("small", `${ms(r.min_ns)}–${ms(r.max_ns)} ms · 36 requests`),
        );
        plot.append(box);
      }
    }
    function details() {
      const r = data.claims.find((x) => x.id === claim.value);
      el("detail11").textContent = r.control
        ? "Both solvers found a counterexample to the deliberately invalid claim."
        : "Both solvers found the premises satisfiable and the negated claim unsatisfiable.";
    }
    function refresh() {
      plot();
      const n = +count.value,
        p = data.radii[n];
      el("size11").textContent =
        `${2 ** n} table entries · ${p.forms.toLocaleString("en-US")} linear forms · maximum coefficient norm ${p.largest_norm.toLocaleString("en-US")}`;
      el("bound11").textContent = p.bound;
      const previous = claim.value.split("-")[0];
      claim.replaceChildren();
      for (const r of data.claims.filter((r) => r.n === n))
        claim.add(
          new Option(
            (r.control ? "Control · " : "") + labels[r.property],
            r.id,
          ),
        );
      if ([...claim.options].some((o) => o.value === previous + "-" + n))
        claim.value = previous + "-" + n;
      details();
    }
    count.onchange = refresh;
    graph.onchange = plot;
    claim.onchange = details;
    el("smt11").onclick = () =>
      save(claim.value + ".smt2", data.formula[claim.value], "text/plain");
    el("csv11").onclick = () => save("raw.csv", data.raw, "text/csv");
    el("kit11").onclick = () =>
      save(
        "cr11-suite.zip",
        Uint8Array.from(atob(data.kit), (c) => c.charCodeAt(0)),
        "application/zip",
      );
    refresh();
    el("studyBody").hidden = false;
  }
  function load() {
    if (requested || !lab.open) return;
    requested = true;
    status.textContent = "Reading local archive…";
    const s = node("script");
    s.src = "assets/validation-data.js";
    s.onload = () => display(globalThis.CR11);
    s.onerror = () => {
      status.textContent =
        "Local evidence missing. Extract the complete distribution and reopen this page.";
      requested = false;
    };
    document.head.append(s);
  }
  lab.addEventListener("toggle", load);
  if (location.hash === "#validation") lab.open = true;
  load();
})();
