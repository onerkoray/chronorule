"use strict";
(() => {
  if (["#replay", "#evidence", "#methods"].includes(location.hash)) {
    location.replace("replay.html" + location.hash);
    return;
  }
  const $ = (id) => document.getElementById(id);
  const paths = {
    link: "M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 1 0 7 7l2-2",
    down: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    search: "M18 10a7.5 7.5 0 1 0-15 0 7.5 7.5 0 0 0 15 0M16 16l5 5",
    reset: "M4 10a8 8 0 1 1 1 7M4 4v6h6",
    left: "m15 6-6 6 6 6",
    right: "m9 6 6 6-6 6",
    x: "M6 6l12 12M18 6 6 18",
    pin: "M15 3l6 6-3 1-5 5-1 5-8-8 5-1 5-5zM8 16l-6 6",
    filter: "M3 7h6m4 0h8M3 17h11m4 0h3M9 5h4v4H9zM14 15h4v4h-4z",
    help: "M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M9.5 9a2.5 2.5 0 1 1 4 2l-1.5 1.5v1M12 17h.01",
    series: "M3 5h18M3 12h18M3 19h18M7 3v4m9 3v4M9 17v4",
    layers: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
    compare: "M3 7h17l-4-4m5 14H4l4 4",
    nodes: "M4 4h5v5H4zM15 15h5v5h-5zM4 15h5v5H4zM15 4h5v5h-5z",
    check: "M3 12l6 6L21 5",
  };
  const icon = (k) =>
    `<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"><path d="${paths[k]}"/></svg>`;
  for (const el of document.querySelectorAll("[data-i]"))
    el.innerHTML = icon(el.dataset.i);
  const fmt = (n) => n.toLocaleString("en-US"),
    pct = (n, d) => (d ? ((100 * n) / d).toFixed(1) + "%" : "—");
  const title = (s) =>
    s.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
  const outcomes = {
    changed: "Changed",
    offset: "Offset",
    constant: "Constant",
  };
  const cols = ["var(--blue)", "var(--amber)", "var(--third)"];
  const palette = { changed: cols[0], offset: cols[1], constant: cols[2] };
  const groupNames = {
    corn: "Corn",
    soybeans: "Soybeans",
    atlas: "Income bands",
    fixed: "Fixed base",
    joint: "Rising base",
  };
  const pNames = {
    implemented: "Implemented",
    revision: "Plan withdrawn",
    proposal: "Proposal only",
    retained: "Rate retained",
    placebo: "Prior day control",
  };
  const bands = ["", "Low", "Lower middle", "Upper middle", "High"];
  const normalize = (text) =>
    text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
  const rows = CR16.map(
    ([study, id, a, k, b, l, before, after, n, out, mix, hash, mode]) => {
      const crop = study === "nass",
        tax = study === "policy",
        [unit, year, place] = id.split(".");
      const event = tax ? CR12.rows.find((r) => r.id === id) : null;
      const label = tax
        ? event.country + " · " + event.rate_class
        : crop
          ? title(place) + " · " + title(unit)
          : CR16_NAMES[id];
      const sub = tax
        ? pNames[event.kind] + " · " + groupNames[mode]
        : crop
          ? year + " harvest"
          : id + " · Atlas income band";
      const group = tax ? mode : crop ? unit : "atlas";
      const start = crop ? k : a,
        end = crop ? l : b;
      const unitName = tax
        ? "illustrative units"
        : crop
          ? "thousand bushels"
          : "income band";
      const terms = [id, label, sub, groupNames[group], a, b, k, l]
        .join(" ")
        .toLowerCase();
      return {
        study,
        id,
        a,
        k,
        b,
        l,
        before,
        after,
        n,
        out,
        mix,
        hash,
        mode,
        label,
        sub,
        group,
        start,
        end,
        unitName,
        terms,
        year: end.slice(0, 4),
      };
    },
  );
  const index = new Map(rows.map((r) => [r.hash, r]));
  const queries = new Map(
    CR_CASES.cases.map(([g, rest, h]) => [h, [CR_CASES.specs[g], ...rest]]),
  );
  for (const r of rows)
    if (r.mode) queries.set(r.hash, CR12.queries[r.id + "." + r.mode]);
  const size = 8,
    base = {
      study: "research",
      q: "",
      year: "",
      out: "",
      group: "",
      sort: "latest",
      interaction: "",
      id: "",
      pin: "",
      unit: "count",
    };
  let state,
    filtered = [],
    selected,
    token = 0,
    download = null;
  const filter = (list, t) => list.filter((r) => !t || r.out === t);
  const showValue = (r, v) => (r.study === "atlas" ? bands[v] : fmt(v));
  const period = (r) =>
    r.study === "atlas"
      ? r.a.slice(0, 4) + " → " + r.year
      : r.start + " → " + r.end;
  const order = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  function read() {
    const params = new URLSearchParams(location.hash.slice(1));
    state = { ...base };
    for (const key in base) if (params.has(key)) state[key] = params.get(key);
    for (const [key, opts] of Object.entries({
      study: ["research", "atlas", "nass", "policy"],
      unit: ["count", "share"],
      interaction: ["1"],
      sort: ["latest", "old", "key", "factors"],
      out: Object.keys(outcomes),
      group: Object.keys(groupNames),
    })) {
      if (!opts.includes(state[key])) state[key] = base[key];
    }
    if (!index.has(state.pin)) state.pin = "";
    if (state.id && !index.has(state.id)) {
      state.id = "";
      notice("Saved comparison is missing. Showing the first match.");
    }
    state.q = state.q.slice(0, 80);
    $("search").value = state.q;
    render();
  }
  function persist() {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(state))
      if (v !== base[k]) params.set(k, v);
    try {
      history.replaceState(null, "", "#" + params.toString());
    } catch {}
    return location.href.split("#")[0] + "#" + params.toString();
  }
  function change(data, keep = false) {
    Object.assign(state, keep ? {} : { id: "" }, data);
    render();
  }
  function stats(list) {
    const distinct = new Set(list.map((r) => r.id)).size;
    const cells = list.reduce((n, r) => n + 2 ** r.n, 0),
      mix = list.filter((r) => r.mix).length;
    $("stats").innerHTML = [
      ["compare", "Comparisons", list.length, "Endpoint pairs"],
      [
        "layers",
        state.study === "policy" ? "Policy cases" : "Decision series",
        distinct,
        "Distinct identifiers",
      ],
      ["nodes", "Combinations", cells, "All factor subsets"],
      [
        "series",
        "Interactions",
        mix,
        pct(mix, list.length) + " of comparisons",
      ],
    ]
      .map(
        ([symbol, name, value, desc]) =>
          `<div><span>${icon(symbol)}${name}</span><strong>${fmt(value)}</strong><small>${desc}</small></div>`,
      )
      .join("");
  }
  function timeline(all, groups) {
    const years = [...new Set(all.map((r) => r.year))].sort();
    const color = (g) =>
      cols[
        ["atlas", "joint"].includes(g)
          ? 0
          : ["corn", "fixed"].includes(g)
            ? 1
            : 2
      ];
    const points = years.map((y) => {
      const l = all.filter((r) => r.year === y);
      return {
        y,
        total: l.length,
        counts: groups.map((g) => l.filter((r) => r.group === g).length),
      };
    });
    const share = state.unit === "share";
    const high = Math.max(...points.map((p) => p.total), 1);
    const step = [1, 2, 5, 10, 20, 25, 50, 100, 150, 200, 250, 500].find(
      (n) => 4 * n >= high,
    );
    $("legend").innerHTML = groups
      .map(
        (g) =>
          `<button data-group="${g}" aria-pressed="${state.group === g}"><i style="--dot:${color(g)}"></i>${groupNames[g]}</button>`,
      )
      .join("");
    const grid = Array.from(
      { length: 5 },
      (_, i) =>
        `<span class="tick" style="bottom:${i * 25}%"><em>${share ? i * 25 + "%" : fmt(step * i)}</em></span>`,
    ).join("");
    const html = points
      .map(({ y, counts, total }) => {
        const tip = [
          y + " · " + fmt(total) + " pairs",
          ...groups.map(
            (g, i) =>
              groupNames[g] +
              " " +
              fmt(counts[i]) +
              " (" +
              pct(counts[i], total) +
              ")",
          ),
        ].join("\n");
        return `<button class="bar" data-year="${y}" aria-pressed="${y === state.year}" aria-label="${tip}" style="--height:${share ? 100 : (100 * total) / (4 * step)}%"><span class="stack">${counts.map((n, i) => (n ? `<i style="height:${(100 * n) / total}%;background:${color(groups[i])};opacity:${state.group && state.group !== groups[i] ? 0.25 : 1}"></i>` : "")).join("")}</span><strong>${fmt(total)}</strong><em>${y}</em></button>`;
      })
      .join("");
    $("bars").innerHTML = points.length
      ? grid + html
      : "<p>No matching years</p>";
    $("barHint").textContent =
      "Select a bar to filter by ending year. " +
      (share ? "Labels show counts." : "");
  }
  function ring(list) {
    let off = 0;
    const data = Object.entries(outcomes).map(([key, name]) => ({
      key,
      name,
      n: filter(list, key).length,
    }));
    $("arcs").innerHTML =
      '<circle cx="60" cy="60" r="50" fill="none" stroke="var(--line)" stroke-width="13"/>' +
      data
        .map(({ key, n }) => {
          const frac = list.length ? (n * 100) / list.length : 0;
          const arc = `<circle data-out="${key}" cx="60" cy="60" r="50" pathLength="100" stroke="${palette[key]}" opacity="${!state.out || state.out === key ? 1 : 0.24}" stroke-width="13" stroke-dasharray="${Math.max(0, frac - (frac === 100 ? 0 : Math.min(frac / 4, 0.32)))} 100" stroke-dashoffset="${-off}" fill="none"/>`;
          off += frac;
          return arc;
        })
        .join("");
    $("center").innerHTML =
      `<strong>${fmt(filtered.length)}</strong>${outcomes[state.out] || "Total"}`;
    $("classes").innerHTML = data
      .map(
        ({ key, n, name }) =>
          `<button data-out="${key}" aria-pressed="${key === state.out}"><i style="--dot:${palette[key]}"></i>${name}<b>${fmt(n)}</b><em>${pct(n, list.length)}</em></button>`,
      )
      .join("");
    $("finding").textContent = state.out
      ? {
          changed: "A and B have different outputs.",
          offset: "A and B agree, but at least one mixed case differs.",
          constant: "All combinations give the same output.",
        }[state.out]
      : fmt(data[1].n) +
        " pairs have equal endpoints and a different mixed result.";
  }
  function render() {
    stopAudit();
    const s = state;
    const scope = rows.filter((r) =>
      s.study === "research" ? r.study !== "policy" : r.study === s.study,
    );
    const groups = ["atlas", "corn", "soybeans", "fixed", "joint"].filter((g) =>
      scope.some((r) => r.group === g),
    );
    if (!groups.includes(s.group)) s.group = "";
    const years = [...new Set(scope.map((r) => r.year))].sort();
    if (!years.includes(s.year)) s.year = "";
    $("year").replaceChildren(
      new Option("All years", ""),
      ...years.map((y) => new Option(y, y)),
    );
    $("year").value = s.year;
    $("sort").value = s.sort;
    for (const key of ["study", "unit"])
      for (const el of document.querySelectorAll("[data-" + key + "]"))
        el.setAttribute("aria-pressed", el.dataset[key] === s[key]);
    $("interact").setAttribute("aria-pressed", !!s.interaction);
    const subset = scope.filter(
      (r) =>
        (!s.interaction || r.mix) &&
        normalize(r.terms).includes(normalize(s.q.trim())),
    );
    timeline(filter(subset, s.out), groups);
    const pool = subset.filter(
      (r) =>
        (!s.group || r.group === s.group) && (!s.year || r.year === s.year),
    );
    filtered = filter(pool, s.out);
    const rank = { changed: 0, offset: 1, constant: 2 };
    filtered.sort(
      (a, b) =>
        (s.sort === "key"
          ? order(a.label, b.label)
          : s.sort === "factors"
            ? b.n - a.n
            : s.sort === "old"
              ? order(a.end, b.end)
              : 0) ||
        order(b.end, a.end) ||
        rank[a.out] - rank[b.out] ||
        order(a.label, b.label) ||
        order(a.hash, b.hash),
    );
    selected = filtered.find((r) => r.hash === s.id) || filtered[0];
    state.id = selected?.hash || "";
    $("audit").disabled = !filtered.length;
    stats(filtered);
    ring(pool);
    table();
    details();
    persist();
  }

  function table() {
    const n = filtered.length,
      start = n ? Math.floor(filtered.indexOf(selected) / size) * size : 0;
    $("entries").innerHTML = filtered
      .slice(start, start + size)
      .map(
        (r) =>
          `<tr data-id="${r.hash}" aria-selected="${selected === r}"><td><button class="plain" aria-pressed="${selected === r}">${r.label}</button><small>${r.sub}</small><small class="compactPeriod">${period(r)}</small></td><td>${period(r)}</td><td><span class="tag ${r.out}">${outcomes[r.out]}</span></td><td>${r.n}${r.mix ? '<span class="cross" title="Interaction" aria-label="Interaction">✳</span>' : ""}</td></tr>`,
      )
      .join("");
    $("count16").textContent = fmt(n);
    $("nothing").hidden = !!n;
    $("pager").hidden = !n;
    $("csv").disabled = !n;
    $("prev").disabled = start === 0;
    $("next").disabled = start + size >= n;
    $("range").textContent =
      fmt(start + 1) + "–" + fmt(Math.min(n, start + size)) + " of " + fmt(n);
    $("page").textContent =
      fmt(start / size + 1) + " / " + fmt(Math.ceil(n / size));
  }
  const clocks = (r) =>
    `<div class="clocks"><b></b><b>Effective</b><b>Known by</b><b>A</b><time>${r.a}</time><time>${r.k}</time><b>B</b><time>${r.b}</time><time>${r.l}</time></div>`;
  const endpoints = (r) =>
    `<div class="ends"><strong>${showValue(r, r.before)}</strong>${icon("right")}<strong>${showValue(r, r.after)}</strong></div><p class="hint">${r.study === "nass" ? "Accounting gap · " : r.study === "policy" ? "Levy · " : "Atlas · "}${r.unitName}</p>`;
  function details() {
    const r = selected,
      ticket = ++token;
    download = null;
    $("proof").disabled = true;
    $("openEffects").hidden = $("pin").hidden = !r;
    $("checked").className = "";
    $("pin").innerHTML =
      icon("pin") + (state.pin === state.id ? "Unpin" : "Pin");
    const p = index.get(state.pin);
    $("pinned").hidden = !p;
    $("pinned").innerHTML = p
      ? `<span>Pinned · ${p.label} · ${p.end}</span><div><button class="plain" id="both" ${!r || p === r ? "disabled" : ""}>Compare</button><button class="plain" id="unpin" aria-label="Remove pin">${icon("x")}</button></div>`
      : "";
    if (!r) {
      $("selected16").innerHTML =
        "<p>Choose a matching row to review its calculations.</p>";
      $("checked").textContent = "";
      return;
    }
    $("selected16").innerHTML =
      `<h3>${r.label}</h3><p>${r.sub}</p>${endpoints(r)}${clocks(r)}<div id="shares"></div>`;
    $("openEffects").href = "effects.html#case=" + r.hash;
    $("checked").textContent = "Recomputing locally…";
    verify(r, ticket);
  }
  async function compute(r) {
    const q = queries.get(r.hash);
    const bytes = CR10.run(q);
    const proof = await CR13.verify(q, bytes);
    const c = JSON.parse(bytes),
      v = c.values;
    const shape =
      v[0] !== v.at(-1)
        ? "changed"
        : new Set(v).size > 1
          ? "offset"
          : "constant";
    const mixed = c.effects.dividends.some(
      (x, i) => !!(i & (i - 1)) && x !== "0",
    );
    if (
      proof.certificate_sha256 !== r.hash ||
      +v[0] !== r.before ||
      +v.at(-1) !== r.after ||
      shape !== r.out ||
      +mixed !== r.mix ||
      c.factors.length !== r.n ||
      c.decision !== r.id ||
      [r.a, r.k, r.b, r.l].some((x, i) => q[i + 3] !== x)
    )
      throw Error("archive mismatch");
    return { c, bytes, proof };
  }
  async function verify(r, ticket) {
    try {
      const { c, bytes } = await compute(r);
      if (ticket !== token) return;
      const labels = {
        published: "Published total",
        yield: "Yield",
        area: "Area",
        base: "Base",
        levy: "Rate",
        income: "Thresholds",
        atlas_usd: "Atlas GNI",
      };
      $("shares").innerHTML =
        "<b>Contribution to change</b>" +
        (c.factors.length
          ? c.factors
              .map((f, i) => {
                const [num, den] = c.effects.shapley[i];
                const value =
                  (+num > 0 ? "+" : "") +
                  fmt(BigInt(num)) +
                  (den === "1" ? "" : "/" + den);
                const k = f.id.split("/")[1];
                return `<label><input type="checkbox" checked value="${i}"><span>${labels[k] || k}</span><code>${value}</code></label>`;
              })
              .join("")
          : "<p>No changed factors.</p>");
      if (c.factors.length) {
        const mixedValue = document.createElement("output");
        $("shares").append(mixedValue);
        const update = () => {
          const mask = [
            ...$("shares").querySelectorAll("input:checked"),
          ].reduce((m, el) => m | (1 << Number(el.value)), 0);
          mixedValue.textContent =
            (mask === 0
              ? "Endpoint A"
              : mask === c.values.length - 1
                ? "Endpoint B"
                : "Mixed result") +
            " · " +
            showValue(r, Number(c.values[mask]));
        };
        $("shares").onchange = update;
        update();
      }
      $("checked").className = "ok";
      $("checked").innerHTML =
        icon("check") + " Verified · Rust and JavaScript";
      download = bytes;
      $("proof").disabled = false;
    } catch {
      if (ticket !== token) return;
      $("checked").textContent =
        "Verification failed. Review the query in Effects.";
      $("checked").className = "bad";
    }
  }
  function save(name, data, type) {
    const a = document.createElement("a");
    a.download = name;
    a.href = URL.createObjectURL(new Blob([data], { type }));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  function notice(text) {
    $("note").textContent = text;
    $("note").hidden = false;
    clearTimeout(notice.t);
    notice.t = setTimeout(() => ($("note").hidden = true), 3500);
  }
  function reset() {
    state = { ...base };
    $("search").value = "";
    render();
  }
  function pick(hash) {
    selected = index.get(hash);
    state.id = hash;
    table();
    details();
    persist();
  }
  $("csv").onclick = () => {
    const cols = [
      "study",
      "id",
      "label",
      "mode",
      "a",
      "k",
      "b",
      "l",
      "before",
      "after",
      "unitName",
      "n",
      "out",
      "mix",
      "hash",
    ];
    const header =
      "study,decision,label,scenario,effective_a,known_a,effective_b,known_b,value_a,value_b,unit,factors,outcome,interaction,certificate_sha256";
    const line = (r) =>
      cols.map((k) => '"' + String(r[k]).replaceAll('"', '""') + '"').join(",");
    save(
      "chronorule-view.csv",
      [header, ...filtered.map(line)].join("\r\n") + "\r\n",
      "text/csv;charset=utf-8",
    );
  };
  $("proof").onclick = () => {
    if (download) save("joint.claim.json", download, "application/json");
  };
  $("tabs").onclick = (e) => {
    const study = e.target.closest("[data-study]")?.dataset.study;
    if (study) {
      $("search").value = "";
      change({ ...base, study, pin: state.pin, unit: state.unit });
    }
  };
  $("search").oninput = (e) => change({ q: e.target.value });
  $("year").onchange = (e) => change({ year: e.target.value });
  $("sort").onchange = (e) => change({ sort: e.target.value });
  $("reset").onclick = $("clear").onclick = reset;
  $("interact").onclick = () =>
    change({ interaction: state.interaction ? "" : "1" });
  $("units").onclick = (e) => {
    const unit = e.target.closest("[data-unit]")?.dataset.unit;
    if (unit) change({ unit }, true);
  };
  for (const [id, key] of [
    ["bars", "year"],
    ["classes", "out"],
    ["legend", "group"],
    ["ring", "out"],
  ]) {
    $(id).onclick = (e) => {
      const b = e.target.closest("[data-" + key + "]");
      if (!b && id !== "ring") return;
      const v = b?.dataset[key] || "";
      change({ [key]: v === state[key] ? "" : v });
      if (b)
        $(id)
          .querySelector("button[data-" + key + '="' + v + '"]')
          ?.focus({ preventScroll: true });
    };
  }
  $("entries").onclick = (e) => {
    const tr = e.target.closest("tr");
    if (!tr) return;
    pick(tr.dataset.id);
    $("entries")
      .querySelector('[aria-selected="true"] button')
      .focus({ preventScroll: true });
    if (matchMedia("(max-width: 990px)").matches)
      $("details").scrollIntoView({ block: "start" });
  };
  for (const [key, dir] of [
    ["prev", -1],
    ["next", 1],
  ])
    $(key).onclick = () => {
      const i =
        Math.floor(filtered.indexOf(selected) / size) * size + size * dir;
      if (filtered[i]) pick(filtered[i].hash);
    };
  function pin(hash) {
    state.pin = hash;
    persist();
    details();
  }
  $("pin").onclick = () => pin(state.pin === state.id ? "" : state.id);
  $("pinned").onclick = (e) => {
    if (e.target.closest("#unpin")) pin("");
    if (e.target.closest("#both")) {
      const a = index.get(state.pin),
        b = selected;
      $("matrix").innerHTML = [a, b]
        .map(
          (r) =>
            `<section><h3>${r.label}</h3><p>${r.sub}</p>${endpoints(r)}${clocks(r)}<p>${outcomes[r.out]} · ${r.n} factors · ${2 ** r.n} combinations</p><a href="effects.html#case=${r.hash}">Inspect effects →</a></section>`,
        )
        .join("");
      $("compare").showModal();
    }
  };
  $("close").onclick = () => $("compare").close();
  $("aboutOutcomes").onclick = () => {
    const el = $("guide").querySelector("details");
    el.open = true;
    el.querySelector("summary").focus();
    el.scrollIntoView();
  };
  $("share").onclick = async () => {
    const href = persist();
    try {
      await navigator.clipboard.writeText(href);
      notice("View address copied. Local paths work on this device.");
    } catch {
      $("address").value = href;
      $("linkbox").showModal();
      $("address").select();
    }
  };
  $("done").onclick = () => $("linkbox").close();
  for (const type of ["focusin", "pointerover"])
    $("bars").addEventListener(type, (e) => {
      const b = e.target.closest(".bar");
      if (b)
        $("barHint").textContent = b
          .getAttribute("aria-label")
          .replaceAll("\n", " · ");
    });
  for (const type of ["focusout", "pointerleave"])
    $("bars").addEventListener(type, () => {
      $("barHint").textContent =
        "Select a bar to filter by ending year. " +
        (state.unit === "share" ? "Labels show counts." : "");
    });
  let auditId = 0,
    busy = false,
    report = null;
  function stopAudit(message = "") {
    auditId++;
    busy = false;
    report = null;
    $("progress").hidden = $("saveaudit").hidden = true;
    $("audit").textContent = "Verify filtered rows";
    $("auditresult").textContent = message;
  }
  $("audit").onclick = async () => {
    if (busy) {
      stopAudit("Cancelled");
      return;
    }
    const id = ++auditId,
      list = filtered.slice(),
      entries = [];
    busy = true;
    report = null;
    $("saveaudit").hidden = true;
    $("progress").hidden = false;
    $("progress").max = list.length;
    $("progress").value = 0;
    $("audit").textContent = "Cancel";
    $("auditresult").textContent = "Checking…";
    let passed = 0;
    for (const row of list) {
      let check = null;
      try {
        check = (await compute(row)).proof;
      } catch {}
      if (id !== auditId) return;
      if (check) passed++;
      entries.push({ expected: row.hash, verified: !!check, check });
      if (entries.length % 12 === 0) {
        $("progress").value = entries.length;
        $("auditresult").textContent =
          fmt(entries.length) + " / " + fmt(list.length);
        await new Promise((resolve) => setTimeout(resolve, 0));
        if (id !== auditId) return;
      }
    }
    busy = false;
    report = {
      format: "cr16-dashboard/1",
      total: list.length,
      passed,
      failed: list.length - passed,
      entries,
    };
    $("progress").hidden = true;
    $("audit").textContent = "Verify again";
    $("auditresult").textContent =
      fmt(passed) + " verified · " + fmt(list.length - passed) + " failed";
    $("saveaudit").hidden = false;
  };
  $("saveaudit").onclick = () => {
    if (report)
      save(
        "chronorule-audit.json",
        JSON.stringify(report, null, 2) + "\n",
        "application/json",
      );
  };
  $("status").classList.add("ready");
  window.addEventListener("hashchange", () => {
    if (["#replay", "#evidence", "#methods"].includes(location.hash)) {
      location.replace("replay.html" + location.hash);
      return;
    }
    if (location.hash !== "#main") read();
  });
  read();
})();
