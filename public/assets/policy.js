"use strict";
(() => {
  const { rows, events, refs, panel, queries } = globalThis.CR12;
  const $ = (id) => document.getElementById(id);
  const put = (id, s) => ($(id).textContent = s);
  const labels = {
    implemented: "Implemented",
    revision: "Plan withdrawn",
    proposal: "Proposal only",
    retained: "Rate retained",
    placebo: "Prior day control",
  };
  const descriptions = {
    revision:
      "Hold 1 May fixed. The March plan projected 15.5%. The April withdrawal restored the 15% expectation before the target day.",
    proposal:
      "The March edition projected an increase for 1 May. This comparison reproduces a withdrawn plan.",
    retained:
      "After withdrawal, the boundary passes with the rate still at 15%.",
    placebo:
      "The withdrawal affects the May plan. It leaves the projection for 30 April unchanged.",
    implemented:
      "Hold the information date fixed. Advance the effective day across the rate boundary.",
  };
  const rate = (bps) => Number(bps) / 100 + "%";
  const text = (tag, content) => {
    const node = document.createElement(tag);
    node.textContent = content;
    return node;
  };
  const title = (r) =>
    r.country +
    " · " +
    r.rate_class +
    " · " +
    (r.kind === "implemented" ? r.on_b : labels[r.kind]);
  function filter(search, pattern) {
    const sorted = rows
      .slice()
      .sort(
        (a, b) => Number(b.kind === "revision") - Number(a.kind === "revision"),
      );
    const joint = $("mode12").value === "joint";
    for (const r of sorted) {
      const response = joint
        ? r.joint_delta
          ? "changed"
          : "offset"
        : r.delta_bps
          ? "changed"
          : "constant";
      if (
        pattern &&
        (pattern === "interaction"
          ? !(joint && r.interaction)
          : pattern !== response)
      )
        continue;
      if ((title(r) + " " + r.id + " " + r.on_b).toLowerCase().includes(search))
        $("pair").add(new Option(title(r), r.id));
    }
  }
  function lookup(id) {
    const mode = $("mode12").value;
    const r = rows.find((x) => x.id === id);
    return ["policy", queries[id + "." + mode], r[mode + "_sha256"]];
  }
  function show(id) {
    const r = rows.find((x) => x.id === id);
    const country = id.slice(0, 2),
      event = events[id.split(".")[0]],
      joint = $("mode12").value === "joint";
    put("title12", r.country + " · " + r.rate_class);
    put(
      "kind12",
      labels[r.kind] +
        " · " +
        (r.delta_bps > 0 ? "+" : "") +
        r.delta_bps +
        " basis points",
    );
    $("clocks12").replaceChildren();
    for (const side of ["a", "b"]) {
      const cell = document.createElement("div");
      cell.append(
        text("b", side.toUpperCase()),
        text("strong", rate(r["bps_" + side])),
        text("span", "Effective " + r["on_" + side]),
        text("span", "Known by " + r["cut_" + side]),
      );
      $("clocks12").append(cell);
    }
    let scenario = joint
      ? "The 20% increase in the base is hypothetical."
      : "Both calculations use 10,000 abstract units.";
    if (joint && r.joint_delta === 0)
      scenario += " The larger base exactly offsets the rate cut.";
    if (joint && r.delta_bps * r.joint_delta < 0)
      scenario += " The larger base reverses the direction of the change.";
    put("interpret12", descriptions[r.kind] + " " + scenario);
    put(
      "scope12",
      country === "EC"
        ? "General treatment outside Manabí and Esmeraldas."
        : country === "CA"
          ? "Federal GST only. Provincial components are excluded."
          : event.annex
            ? "The main cut uses the 24 April statement. A later account refers to 23 April. Only the 23 April cut changes under that alternative."
            : "The information date follows the selected public announcement or notice. Later records provide a cross-check.",
    );
    put(
      "grid12",
      `Fixed-base sensitivity over 1–${r.grid} units · ${r.unchanged} unchanged rounded outputs. Maximum absolute error in the difference is ${r.peak_error} units with ties to even.`,
    );
    $("links12").replaceChildren();
    for (const k of [event.anchor, ...event.corroboration.split(" ")]) {
      const s = refs[k],
        item = text("li", ""),
        link = text(
          "a",
          s.publisher + (s.posted ? " · " + s.posted : "") + " ↗",
        );
      link.href = s.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      item.append(link, document.createTextNode(" — " + s.locator));
      $("links12").append(item);
    }
    $("policy12").hidden = false;
  }
  $("csv12").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([panel], { type: "text/csv" }));
    a.download = "panel.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  globalThis.PolicyLab = { filter, lookup, show };
})();
