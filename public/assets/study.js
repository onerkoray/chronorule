"use strict";
window.CropReplay = (() => {
  const panel = window.CROP_PANEL,
    engine = window.ChronoRule;
  function ledger(rows) {
    const lines = [
      "id,key,valid_from,valid_until,known_from,known_until,value,unit,source",
    ];
    rows.forEach((r, i) => {
      const end = rows[i + 1]?.cut || "";
      function add(id, key, value, unit, line) {
        lines.push(
          [
            id + "." + r.doc,
            key,
            r.year + "-01-01",
            r.year + 1 + "-01-01",
            r.cut,
            end,
            value,
            unit,
            r.doc + ".L" + line,
          ].join(","),
        );
      }
      add("y", "rate", r.yield_tenths * 1000, "bps", r.output_line);
      add("a", "basis", r.area_kac, "credit", r.area_line);
    });
    return lines.join("\n") + "\n";
  }
  function replay(id, checkPrefixes = false) {
    if (!Object.hasOwn(panel, id)) throw Error("Unknown series");
    const rows = panel[id],
      raw = ledger(rows),
      on = rows[0].year + "-07-01";
    function call(op, from, to = "", data = raw) {
      const r = engine.call(op, data, id, on, from, to);
      if (!r.ok) throw Error(r.text);
      return r.text;
    }
    const history = JSON.parse(call("history", rows[0].cut, rows.at(-1).cut));
    if (history.states.length !== rows.length)
      throw Error("Unexpected history length");
    const diffs = [];
    for (const [i, r] of rows.entries()) {
      if (
        checkPrefixes &&
        call("replay", r.cut) !==
          call("replay", r.cut, "", ledger(rows.slice(0, i + 1)))
      )
        throw Error("Prefix drift");
      if (i) diffs.push(JSON.parse(call("diff", rows[i - 1].cut, r.cut)));
    }
    return {
      diffs,
      format: "crop-replay/1",
      history,
      observations: rows,
      series: id,
    };
  }
  // All keys are ASCII and ordered by the CR1 encoder and study generator.
  const encode = (b) => JSON.stringify(b) + "\n";
  return Object.freeze({ replay, encode });
})();
(() => {
  const $ = (id) => document.getElementById(id),
    panel = window.CROP_PANEL;
  const num = (n) => Number(n).toLocaleString("en-US"),
    sign = (n) => (Number(n) > 0 ? "+" : "") + num(n);
  const yieldText = (r) => (r.yield_tenths / 10).toFixed(1);
  const date = (t) =>
    new Date(t + "T00:00:00Z").toLocaleDateString("en-GB", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  const stage = (i) =>
    i < 4 ? "Forecast" : i === 4 ? "First annual" : "Later summary";
  const series = () =>
    [$("crop").value, $("year").value, $("place").value].join(".");
  let data,
    version = 0;
  function options(k, entries) {
    $(k).replaceChildren(...entries.map(([v, s]) => new Option(s, v)));
  }
  function places(geo = "united_states") {
    const keys = Object.keys(panel).filter((s) =>
      s.startsWith($("crop").value + "." + $("year").value + "."),
    );
    const opts = keys
      .map((k) => [k.split(".")[2], panel[k][0].geo])
      .sort(
        (a, b) =>
          Number(b[0] === "united_states") - Number(a[0] === "united_states"),
      );
    options("place", opts);
    $("place").value = opts.some((v) => v[0] === geo) ? geo : "united_states";
  }
  function select(id, idx) {
    const [crop, year, geo] = id.split(".");
    $("crop").value = crop;
    $("year").value = year;
    places(geo);
    load(idx);
  }
  function load(idx = 1) {
    version++;
    $("output").hidden = true;
    $("problem").hidden = true;
    $("download").disabled = $("verify").disabled = true;
    try {
      data = TypedRule.series(series());
      options(
        "pair",
        data.observations
          .slice(1)
          .map((r, i) => [
            i + 1,
            date(data.observations[i].cut) + " → " + date(r.cut),
          ]),
      );
      $("pair").value = String(idx);
      render();
      $("status").classList.add("ready");
      $("status").textContent = "Local engine";
      $("download").disabled = $("verify").disabled = false;
      $("output").hidden = false;
    } catch (err) {
      $("problem").textContent = "Replay failed. " + err.message;
      $("problem").hidden = false;
      $("status").textContent = "Unavailable";
    }
  }
  function render() {
    const i = Number($("pair").value),
      rows = data.observations,
      b = rows[i],
      a = rows[i - 1],
      termsByName = Object.fromEntries(
        data.comparisons[i - 1].outputs.map((v) => [v.id, Number(v.value)]),
      );
    const delta = termsByName.published_delta,
      q = termsByName.delta,
      rem = termsByName.remainder_change;
    $("reported").textContent = sign(delta);
    $("replayed").textContent = sign(q);
    $("net").textContent = sign(delta);
    $("finding").textContent =
      delta * q < 0
        ? "The two changes point in opposite directions."
        : delta &&
            a.area_kac === b.area_kac &&
            a.yield_tenths === b.yield_tenths
          ? "The published total changed while both displayed inputs stayed fixed."
          : delta === q
            ? "Both series show the same change across these editions."
            : "The change in the published total differs from the change in the product.";
    const fields = [
      ["Area · 1,000 ac", num(a.area_kac), num(b.area_kac)],
      ["Yield · bu/ac", yieldText(a), yieldText(b)],
      ["Published", num(a.published_kbu), num(b.published_kbu)],
      [
        "Replayed",
        num(data.receipts[i - 1].outputs[0].value),
        num(data.receipts[i].outputs[0].value),
      ],
    ];
    $("comparison").innerHTML =
      `<table><thead><tr><th>Measure</th><th>${date(a.cut)}</th><th>${date(b.cut)}</th></tr></thead><tbody>${fields.map((r) => "<tr>" + r.map((v) => "<td>" + v + "</td>").join("") + "</tr>").join("")}</tbody></table>`;
    const terms = [
      ["Yield effect", Number(termsByName.yield_effect), "blue"],
      ["Area effect", Number(termsByName.area_effect), "teal"],
      ["Interaction", Number(termsByName.interaction), "amber"],
      ["Change in remainder", rem, "muted"],
    ];
    if (terms.reduce((s, t) => s + t[1], 0) !== delta)
      throw Error("Reconciliation failed");
    const max = Math.max(1, ...terms.map((t) => Math.abs(t[1])));
    $("effects").innerHTML = terms
      .map(
        ([name, value, c]) =>
          `<div class="row"><span>${name}</span><strong>${sign(value)}</strong></div><div class="track"><span style="width:${(Math.abs(value) * 100) / max}%;background:var(--${c})"></span></div>`,
      )
      .join("");
    $("timeline").innerHTML = rows
      .map((r, n) => {
        const result = Number(data.receipts[n].outputs[0].value);
        const link = (page) =>
          `<a target="_blank" rel="noopener noreferrer" href="https://release.nass.usda.gov/reports/${r.doc}.pdf#page=${page}">p. ${page}</a>`;
        return `<tr class="${n === i ? "chosen" : n === i - 1 ? "former" : ""}" data-index="${n}"><td><button class="datebtn">${date(r.cut)}</button></td><td>${stage(n)}</td><td>${num(r.area_kac)}</td><td>${yieldText(r)}</td><td>${num(r.published_kbu)}</td><td>${num(result)}</td><td>${sign(result - r.published_kbu)}</td><td>${[...new Set([r.area_page, r.output_page])].map(link).join(" · ")}</td></tr>`;
      })
      .join("");
    $("cmd").textContent =
      ($("format").value === "2"
        ? "python rules/migrate.py --verify "
        : "python research/nass/audit.py --verify ") +
      series() +
      " claim.json";
    for (const b of document.querySelectorAll("[data-case]"))
      b.setAttribute(
        "aria-pressed",
        String(b.dataset.case === series() && Number(b.dataset.index) === i),
      );
  }
  $("timeline").onclick = (e) => {
    if (e.target.closest("a")) return;
    const row = e.target.closest("tr");
    if (row) {
      $("pair").value = String(Math.max(1, +row.dataset.index));
      render();
    }
  };
  $("year").onchange = $("crop").onchange = () => {
    places($("place").value);
    load();
  };
  $("place").onchange = () => load();
  $("pair").onchange = render;
  for (const b of document.querySelectorAll("[data-case]"))
    b.onclick = () => select(b.dataset.case, +b.dataset.index);
  function save(name, content, type) {
    const url = URL.createObjectURL(new Blob([content], { type })),
      a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function seriesBytes() {
    return CropReplay.encode(
      $("format").value === "2" ? data : CropReplay.replay(series()),
    );
  }
  $("format").onchange = () => {
    version++;
    if (data) render();
  };
  $("download").onclick = () =>
    save("claim.json", seriesBytes(), "application/json");
  $("saveTable").onclick = () => {
    const rows = data.observations.map((r, i) =>
      [
        data.series,
        r.doc,
        r.cut,
        r.area_kac,
        yieldText(r),
        r.published_kbu,
        data.receipts[i].outputs[0].value,
      ].join(","),
    );
    save(
      data.series + ".csv",
      [
        "series,edition,cut,area_kac,yield_bu_ac,published_kbu,replayed_kbu",
        ...rows,
        "",
      ].join("\n"),
      "text/csv",
    );
  };
  $("verify").onclick = () => {
    version++;
    $("claim").value = "";
    $("verdict").textContent = "";
    $("expected").textContent =
      "Expected series · " + series() + " · v" + $("format").value;
    $("checker").showModal();
  };
  $("close").onclick = () => $("checker").close();
  $("claim").onchange = async () => {
    const file = $("claim").files[0],
      v = ++version;
    $("verdict").textContent = "";
    if (!file) return;
    try {
      const expected = new TextEncoder().encode(seriesBytes());
      const claim =
        file.size === expected.length
          ? new Uint8Array(await file.arrayBuffer())
          : null;
      if (v !== version) return;
      const ok = claim && claim.every((n, i) => n === expected[i]);
      $("verdict").className = ok ? "positive" : "negative";
      $("verdict").textContent = ok
        ? "Verified · Exact match."
        : "Rejected · File differs from this series.";
    } catch {
      if (v === version) $("verdict").textContent = "Cannot read file.";
    }
  };
  select("soybeans.2022.united_states", 5);
})();
