"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    engine = window.ChronoRule;
  const paths = {
    folder: "M3 18V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v1M3 19l3-8h16l-3 9H3Z",
    down: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    reset: "M4 10a8 8 0 1 1 1 7M4 4v6h6",
    left: "m15 6-6 6 6 6",
    right: "m9 6 6 6-6 6",
    x: "m6 6 12 12M6 18 18 6",
    info: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18M12 11v5M12 8v.1",
    moon: "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
    sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  };
  const icon = (k) =>
    `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.8" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
  for (const n of document.querySelectorAll("[data-icon]"))
    n.innerHTML = icon(n.dataset.icon);
  if (!engine) {
    $("status").textContent = "Offline";
    $("failure").hidden = false;
    $("failure").textContent =
      "WebAssembly could not start. Open the extracted folder in a current browser with WebAssembly enabled.";
    return;
  }
  $("status").classList.add("ready");
  $("status").textContent = "Local engine";
  $("wasmHash").textContent = engine.sha256;
  const num = (x) => (x == null ? "—" : BigInt(x).toLocaleString("en-US")),
    sign = (x) => (BigInt(x) > 0 ? "+" + num(x) : num(x)),
    tone = (x) =>
      BigInt(x) < 0 ? "negative" : BigInt(x) > 0 ? "positive" : "";
  function pct(hundredths) {
    const m = hundredths < 0n ? -hundredths : hundredths;
    return (
      (hundredths < 0n ? "−" : "") +
      num(m / 100n) +
      ("." + String(m % 100n).padStart(2, "0"))
        .replace(/0+$/, "")
        .replace(/\.$/, "") +
      "%"
    );
  }
  const rate = (x) => (x == null ? "—" : pct(BigInt(x))),
    day = (x) => Date.parse(x + "T00:00:00Z") / 86400000;
  function date(v, short = false) {
    return new Date(v + "T00:00:00Z").toLocaleDateString("en-GB", {
      timeZone: "UTC",
      day: "2-digit",
      month: "short",
      year: short ? undefined : "numeric",
    });
  }
  const errors = {
    header: "Check the CSV header.",
    invalid_interval: "An interval must end after its start.",
    invalid_day: "Use valid calendar dates in YYYY-MM-DD form.",
    invalid_comparison: "The earlier cut must come first.",
    overlap: "More than one version applies at the same time.",
    invalid_token:
      "Use 1–64 letters, digits, dots, underscores or hyphens for identifiers.",
    missing_rate: "No rate is available.",
    missing_basis: "No basis is available.",
    overflow: "The product exceeds the signed 128-bit range.",
    too_large: "The input exceeds the size limit.",
    invalid_value: "Use canonical nonnegative integers.",
    row_format: "Each ASCII row needs nine fields.",
    duplicate_id: "Version identifiers must be unique.",
    unit_mismatch: "Use bps for rate and credit for basis.",
    too_many_rows: "Use at most 1,024 rows.",
    unknown_key: "Keys must be rate or basis.",
    receipt_mismatch: "These bytes differ from the expected record.",
  };
  const message = (code) =>
    (errors[code] || "The request could not be completed.") + " (" + code + ")";
  const notice = (where, text = "") => {
    $(where).hidden = !text;
    $(where).textContent = text;
  };
  const titles = {
    replay: [
      "Decision replay",
      "Track how a past decision changes as new information arrives.",
    ],
    evidence: [
      "Evidence",
      "Download a calculation record or check an existing file against the current query.",
    ],
    methods: [
      "Methods",
      "Understand the time model, the arithmetic and the limits of the evidence.",
    ],
  };
  let source,
    id,
    local,
    query,
    states = [],
    index = 0,
    records = {},
    diff,
    epoch = 0,
    tab,
    coords = [];
  function dates() {
    return ["effective", "early", "late"].map((k) => $(k).value);
  }
  function run(op, ledger, decision, [on, start, end]) {
    if (![on, start, end].every((s) => /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(s)))
      return { ok: false, text: "invalid_day" };
    if (start > end) return { ok: false, text: "invalid_comparison" };
    return engine.call(op, ledger, decision, on, start, end);
  }
  function openTab() {
    tab = Object.hasOwn(titles, location.hash.slice(1))
      ? location.hash.slice(1)
      : "replay";
    [$("heading").textContent, $("intro").textContent] = titles[tab];
    document.title = "ChronoRule · " + titles[tab][0];
    for (const a of document.querySelectorAll(".localtabs a")) {
      if (a.hash === "#" + tab) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    }
    for (const k of Object.keys(titles))
      $(k).hidden = k !== tab || (!states.length && k !== "methods");
    $("filters").hidden = tab === "methods";
    $("failure").hidden = tab === "methods" || !!states.length;
    $("export").disabled = !states.length;
    if (states.length && tab === "replay") draw();
  }
  window.addEventListener("hashchange", () => {
    openTab();
    window.scrollTo(0, 0);
  });
  function load(key) {
    $("example").value = key;
    source = key === "local" ? local.raw : engine.examples[key];
    id = key === "local" ? local.id : "demo";
    $("scope").textContent =
      key === "local" ? "Local ledger" : "Synthetic ledger";
    $("effective").value = $("early").value = "2026-01-15";
    $("late").value = key === "quarter" ? "2026-04-15" : "2026-03-03";
    if (key === "local")
      ["effective", "early", "late"].forEach(
        (k, i) => ($(k).value = local.dates[i]),
      );
    refresh();
  }
  function refresh() {
    const [on, start, end] = (query = dates());
    const history = run("history", source, id, query);
    records = {};
    states = [];
    diff = null;
    clearClaim();
    if (!history.ok) {
      notice("failure", message(history.text));
      openTab();
      return;
    }
    notice("failure");
    records = {
      history,
      early: engine.call("replay", source, id, on, start),
      late: engine.call("replay", source, id, on, end),
      diff: run("diff", source, id, query),
    };
    diff = records.diff.ok ? JSON.parse(records.diff.text) : null;
    // All versions referenced in a successful history have passed Rust validation.
    const rows = new Map();
    for (const line of source.split(/\r?\n/).slice(1)) {
      const f = line.split(",");
      if (f[4] <= end) rows.set(f[0], f[6]);
    }
    states = JSON.parse(history.text).states;
    states.forEach((s, i) => {
      const prev = states[i - 1];
      s.bps = rows.get(s.rate);
      s.base = rows.get(s.basis);
      s.revision = !prev
        ? "Opening state"
        : prev.rate !== s.rate
          ? prev.basis !== s.basis
            ? "Rule + fact"
            : "Rule"
          : "Fact";
      s.change =
        prev?.result != null && s.result != null
          ? BigInt(s.result) - BigInt(prev.result)
          : null;
    });
    render();
    openTab();
    evidence();
  }
  function render() {
    const a = states[0].result,
      d = states.at(-1).result;
    $("count").textContent =
      states.length + (states.length === 1 ? " state" : " states");
    const big = [a, d].some((s) => s?.length > 9);
    $("headline").classList.toggle("long", big);
    let label = "";
    if (diff && BigInt(a) > 0n && diff.delta !== "0") {
      const n = BigInt(diff.delta),
        h = (n * 10000n) / BigInt(a);
      label = `<span class="pill ${tone(n)}">${n > 0n ? "+" : ""}${h === 0n ? (n < 0n ? "−" : "") + "&lt;0.01%" : pct(h)}</span>`;
    }
    $("headline").innerHTML =
      `<span class="before">${num(a)}</span><span class="arrow">→</span><span>${num(d)}</span>${label}`;
    $("total").classList.toggle("long", big);
    $("total").innerHTML = diff
      ? `${sign(diff.delta)}<small>credits</small>`
      : "— <small>Incomplete comparison</small>";
    $("explain").disabled = !diff;
    if (diff?.terms.status === "ok") {
      const abs = (s) => (BigInt(s) < 0n ? -BigInt(s) : BigInt(s));
      const parts = [
        ["rule", "Rule effect", "blue"],
        ["fact", "Fact effect", "teal"],
        ["interaction", "Interaction", "amber"],
      ];
      const sum = parts.reduce((s, [k]) => s + abs(diff.terms[k]), 0n) || 1n;
      $("terms").innerHTML = parts
        .map(
          ([k, t, c]) =>
            `<div><div class="row"><span>${t}</span><strong>${sign(diff.terms[k])}</strong></div><div class="track"><span style="width:${Number((abs(diff.terms[k]) * 10000n) / sum) / 100}%;background:var(--${c})"></span></div></div>`,
        )
        .join("");
    } else
      $("terms").textContent = diff
        ? "A mixed product overflowed. Only the net change is available."
        : query[1] === query[2]
          ? "A single cut has no revision breakdown. Choose a later date to compare."
          : message(records.diff.text) +
            " Choose two cuts with available results.";
    // Only canonical dates, integer renderings, validated tokens and fixed labels enter this template.
    $("changes").innerHTML = states
      .map(
        (s, i) =>
          `<tr data-index="${i}"><td><button class="datebtn">${date(s.from)}</button></td><td>${s.revision}</td><td>${s.rate ?? "—"}</td><td>${rate(s.bps)}</td><td>${s.basis ?? "—"}</td><td>${num(s.base)}</td><td>${s.result == null ? s.status.replaceAll("_", " ") : num(s.result)}</td><td class="${s.change == null ? "" : tone(s.change)}">${s.change == null ? "—" : sign(s.change)}</td></tr>`,
      )
      .join("");
    select(states.length - 1);
  }
  function select(i) {
    if (!states[i]) return;
    $("changes").children[index]?.classList.remove("chosen");
    index = i;
    $("changes").children[index].classList.add("chosen");
    const s = states[i];
    $("previous").disabled = i === 0;
    $("next").disabled = i === states.length - 1;
    $("selected").innerHTML =
      `<strong>${date(s.from)}</strong> &nbsp; · &nbsp; ${s.result == null ? errors[s.status] || s.status : rate(s.bps) + " × " + num(s.base) + " &nbsp; → &nbsp; <strong>" + num(s.result) + " credits</strong>"}`;
    draw();
  }
  $("changes").onclick = (e) => {
    const r = e.target.closest("tr");
    if (r) select(+r.dataset.index);
  };
  $("previous").onclick = () => select(index - 1);
  $("next").onclick = () => select(index + 1);
  function draw() {
    const w = $("chart").clientWidth;
    if (!w || !states.length) return;
    const values = states
      .filter((s) => s.result != null)
      .map((s) => BigInt(s.result));
    $("offset").textContent = "";
    if (!values.length) {
      $("chart").textContent = "No credit is available for this window.";
      coords = [];
      return;
    }
    const min = values.reduce((a, b) => (a < b ? a : b)),
      max = values.reduce((a, b) => (a > b ? a : b));
    const span = max - min || max / 4n || 1n;
    let scale = 1n;
    while (scale * 10n <= span) scale *= 10n;
    const tick =
      [1n, 2n, 5n, 10n].map((n) => n * scale).find((t) => 4n * t >= span) ||
      5n * scale;
    const lo = min === max && min >= tick ? min - tick : (min / tick) * tick,
      hi = max === min ? lo + tick * 2n : ((max + tick - 1n) / tick) * tick;
    const first = day(query[1]),
      last = day(query[2]),
      l = num(hi).length > 9 ? 61 : Math.max(36, num(hi).length * 7 + 11),
      r = w - 13,
      b = 164;
    const x = (v) =>
        last === first
          ? (l + r) / 2
          : l + ((v - first) / (last - first)) * (r - l),
      y = (v) =>
        b - (145 * Number(((BigInt(v) - lo) * 100000n) / (hi - lo))) / 100000;
    let svg = `<defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".16"/><stop offset="1" stop-color="currentColor" stop-opacity=".02"/></linearGradient></defs>`;
    const offset = num(hi).length > 9 && lo > tick * 10n ? lo : 0n;
    $("offset").textContent = offset
      ? "Vertical axis shows credits above " + num(offset) + "."
      : "";
    for (let v = lo; v <= hi; v += tick) {
      const amount = v - offset;
      const t =
        num(amount).length > 9 ? Number(amount).toExponential(1) : num(amount);
      svg += `<path d="M${l} ${y(v)}H${r}" stroke="var(--line)" stroke-dasharray="3 4"/><text x="${l - 10}" y="${y(v) + 4}" text-anchor="end">${t}</text>`;
    }
    const ticks = Math.min(last - first, Math.max(1, Math.floor((r - l) / 88)));
    for (let i = 0; i <= ticks; i++) {
      const d = first + Math.round(((last - first) * i) / (ticks || 1)),
        ds = new Date(d * 86400000).toISOString().slice(0, 10);
      svg += `<text x="${x(d)}" y="191" text-anchor="${ticks && i === ticks ? "end" : i === 0 && ticks ? "start" : "middle"}">${date(ds, true)}${last - first > 365 ? " " + ds.slice(0, 4) : ""}</text>`;
    }
    coords = states.map((s) => x(day(s.from)));
    let line = "",
      area = "",
      dots = "";
    states.forEach((s, i) => {
      if (s.result == null) return;
      const a = coords[i],
        z = coords[i + 1] ?? x(last),
        h = y(s.result);
      line += `M${a} ${h}H${z}`;
      if (states[i + 1]?.result != null) line += `V${y(states[i + 1].result)}`;
      area += `M${a} ${b}V${h}H${z}V${b}Z`;
      if (states.length < 85 || i === index)
        dots += `<circle cx="${a}" cy="${h}" r="4" stroke-width="2.5" stroke="currentColor" fill="var(--paper)"/>`;
    });
    const focus = states[index].result;
    svg += `<path d="${area}" fill="url(#wash)"/><path d="M${coords[index]} 13V${b}" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/><path d="${line}" stroke="currentColor" stroke-width="2.8" stroke-linejoin="round" fill="none"/>${dots}`;
    if (focus != null)
      svg += `<circle cx="${coords[index]}" cy="${y(focus)}" r="10" fill="currentColor" opacity=".16"/><circle cx="${coords[index]}" cy="${y(focus)}" r="5" fill="currentColor" stroke="var(--paper)" stroke-width="2"/>`;
    $("chart").innerHTML =
      `<svg viewBox="0 0 ${w} 205" aria-hidden="true">${svg}</svg>`;
  }
  $("chart").onclick = (e) => {
    const a = e.clientX - $("chart").getBoundingClientRect().left;
    if (coords.length)
      select(
        Math.max(
          0,
          coords.findLastIndex((x) => x <= a + 3),
        ),
      );
  };
  new ResizeObserver(draw).observe($("chart"));

  function inspect() {
    if (!diff) return;
    const { earlier: a, later: d, mixed, terms } = diff;
    const [oldRate, oldBase] = a.computation.nodes,
      [newRate, newBase] = d.computation.nodes;
    const cell = (c) => (c.value == null ? "Overflow" : num(c.value));
    $("matrix").innerHTML =
      `<p>Each cell multiplies the row rate by the column basis. The engine rounds ties to the nearest even credit.</p><div class="scroll"><table><thead><tr><th>Rate / basis</th><th>Earlier · ${num(oldBase.value)}</th><th>Later · ${num(newBase.value)}</th></tr></thead><tbody><tr><th>Earlier · ${rate(oldRate.value)}</th><td>A · ${num(a.result)}</td><td>B · ${cell(mixed.old_rule_new_fact)}</td></tr><tr><th>Later · ${rate(newRate.value)}</th><td>C · ${cell(mixed.new_rule_old_fact)}</td><td>D · ${num(d.result)}</td></tr></tbody></table></div>` +
      (terms.status === "ok"
        ? `<dl><dt>Rule</dt><dd>C − A = ${sign(terms.rule)}</dd><dt>Fact</dt><dd>B − A = ${sign(terms.fact)}</dd><dt>Interaction</dt><dd>D − C − B + A = ${sign(terms.interaction)}</dd><dt>Net</dt><dd>D − A = ${sign(diff.delta)}</dd></dl>`
        : "<p>A hypothetical product overflowed. The allocation is unavailable.</p>") +
      "<p>Bars show each absolute effect as a share of all absolute effects. B and C are hypothetical combinations. These differences do not establish causation.</p>";
    $("detail").showModal();
  }
  $("explain").onclick = inspect;
  $("help").onclick = () => (diff ? inspect() : (location.hash = "methods"));
  $("seeProof").onclick = () => {
    $("detail").close();
    $("kind").value = "diff";
    evidence();
    location.hash = "evidence";
  };
  function clearClaim() {
    epoch++;
    $("verdict").textContent = "";
    $("claim").value = "";
    $("copy").textContent = "Copy command";
  }
  function evidence() {
    clearClaim();
    for (const opt of $("kind").options) opt.disabled = !records[opt.value].ok;
    if (!records[$("kind").value].ok) $("kind").value = "history";
    const k = $("kind").value,
      r = records[k],
      data = JSON.parse(r.text);
    const info = {
      Format: data.format,
      Decision: id,
      Engine: data.engine,
      Bytes: num(r.bytes.length),
    };
    if (k === "diff") {
      info["Earlier snapshot"] = data.earlier.snapshot_sha256;
      info["Later snapshot"] = data.later.snapshot_sha256;
    } else info.Snapshot = data.snapshot_sha256;
    const list = document.createElement("dl");
    for (const [a, b] of Object.entries(info)) {
      const key = document.createElement("dt"),
        val = document.createElement("dd");
      key.textContent = a;
      val.textContent = b;
      list.append(key, val);
    }
    $("context").replaceChildren(list);
    $("json").textContent = JSON.stringify(data, null, 2);
    const [on, start, end] = query,
      sel = $("example").value,
      path =
        sel === "local"
          ? "ledger.csv"
          : sel === "quarter"
            ? "browser/quarter.csv"
            : "examples/" + sel + ".csv";
    const check =
      k === "history"
        ? "history.py"
        : "check.py" + (k === "diff" ? " --later " + end : "");
    const cuts =
      k === "history" ? start + " " + end : k === "late" ? end : start;
    $("command").textContent =
      `python verifier/${check} -- ${path} ${id} ${on} ${cuts} claim.json`;
  }
  $("claim").onchange = async () => {
    const file = $("claim").files[0],
      token = ++epoch;
    $("verdict").textContent = "";
    if (!file) return;
    const k = $("kind").value,
      [on, start, end] = query;
    let response;
    try {
      if (file.size > (k === "history" ? 786432 : 16384))
        throw Error("too_large");
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (token !== epoch) return;
      response = engine.call(
        k === "history"
          ? "verify-history"
          : k === "diff"
            ? "verify-diff"
            : "verify",
        source,
        id,
        on,
        k === "late" ? end : start,
        end,
        bytes,
      );
    } catch (e) {
      response = {
        ok: false,
        text: e.message === "too_large" ? "too_large" : "file_read",
      };
    }
    if (token !== epoch) return;
    $("verdict").className = response.ok ? "positive" : "negative";
    $("verdict").textContent = response.ok
      ? "Verified · The file matches the selected record byte for byte."
      : "Rejected · " + message(response.text);
  };
  $("copy").onclick = async () => {
    const version = epoch;
    try {
      await navigator.clipboard.writeText($("command").textContent);
      if (version === epoch) $("copy").textContent = "Copied";
    } catch {
      if (version === epoch) {
        getSelection().selectAllChildren($("command"));
        $("copy").textContent = "Selected · copy manually";
      }
    }
  };
  $("kind").onchange = evidence;
  function save(name, data) {
    const link = document.createElement("a"),
      url = URL.createObjectURL(
        new Blob([data], {
          type: name.endsWith(".json") ? "application/json" : "text/csv",
        }),
      );
    link.download = name;
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function tableCsv() {
    const token = (s) => (s?.startsWith("-") ? "'" + s : s);
    const rows = states.map((s) =>
      [
        s.from,
        s.status,
        token(s.rate),
        s.bps,
        token(s.basis),
        s.base,
        s.result,
        s.change,
      ].join(","),
    );
    save(
      "states.csv",
      [
        "known_from,status,rule_id,rate_bps,fact_id,basis,credit,change",
        ...rows,
        "",
      ].join("\n"),
    );
  }
  $("csv").onclick = tableCsv;
  $("save").onclick = () => save("claim.json", records[$("kind").value].bytes);
  $("export").onclick = () => {
    $("files").replaceChildren();
    function item(label, fn) {
      const b = document.createElement("button");
      b.textContent = label;
      b.insertAdjacentHTML("beforeend", icon("down"));
      b.onclick = fn;
      $("files").append(b);
    }
    for (const opt of $("kind").options)
      if (records[opt.value].ok)
        item(opt.text + " · JSON", () =>
          save(opt.value + ".json", records[opt.value].bytes),
        );
    item("State table · CSV", tableCsv);
    for (const [label, key, cut] of [
      ["Earlier", "early", query[1]],
      ["Later", "late", query[2]],
    ]) {
      if (!records[key].ok) continue;
      const snapshot = engine.call("view", source, id, query[0], cut);
      if (snapshot.ok)
        item(label + " snapshot · CSV", () =>
          save(key + "-snapshot.csv", snapshot.bytes),
        );
    }
    item("Entire input ledger · CSV", () => save("ledger.csv", source));
    $("downloads").showModal();
  };
  for (const b of document.querySelectorAll(".close"))
    b.onclick = () => b.closest("dialog").close();
  let upload = 0;
  function editor() {
    upload++;
    $("raw").value = source;
    $("decision").value = id;
    $("file").value = "";
    notice("editError");
    $("editor").showModal();
  }
  $("openEditor").onclick = $("editSource").onclick = editor;
  $("file").onchange = async () => {
    const f = $("file").files[0],
      u = ++upload;
    if (!f) return;
    $("raw").value = "";
    notice("editError");
    try {
      if (f.size > 524288) throw Error("too_large");
      const t = new TextDecoder("utf-8", {
        fatal: true,
        ignoreBOM: true,
      }).decode(await f.arrayBuffer());
      if (u === upload) {
        $("raw").value = t;
        notice("editError");
      }
    } catch (e) {
      if (u === upload)
        notice(
          "editError",
          message(e.message === "too_large" ? "too_large" : "row_format"),
        );
    }
  };
  $("raw").oninput = () => {
    upload++;
    notice("editError");
  };
  $("apply").onclick = () => {
    const raw = $("raw").value,
      decision = $("decision").value;
    const trial = run("history", raw, decision, dates());
    if (!trial.ok) {
      notice("editError", message(trial.text));
      return;
    }
    local = { raw, id: decision, dates: dates() };
    $("example").querySelector('[value="local"]').hidden = false;
    $("editor").close();
    load("local");
  };
  $("sourceExport").onclick = () => {
    const raw = $("raw").value,
      r = run("history", raw, $("decision").value, dates());
    if (r.ok) save("ledger.csv", raw);
    else notice("editError", message(r.text));
  };
  $("teach").onclick = () => {
    load("unchanged-result");
    location.hash = "replay";
  };
  $("example").onchange = () => load($("example").value);
  $("reset").onclick = () => load($("example").value);
  for (const k of ["effective", "early", "late"]) $(k).oninput = refresh;
  load("quarter");
  openTab();
})();
