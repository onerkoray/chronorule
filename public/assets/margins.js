"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    put = (id, s) => ($(id).textContent = s),
    fmt = (n) => n.toLocaleString("en-US"),
    amount = (n) => "$" + fmt(n),
    percent = (n) => n.toFixed(2) + "%";
  const names = ["", "L", "LM", "UM", "H"],
    data = window.MARGIN_DATA,
    files = window.REGISTRY_DATA.files;
  const limits = [50, 100, 200, 500, 1000],
    PAGE = 8;
  let rows = [],
    shown = [],
    page = 0,
    selected,
    policy,
    header,
    revision = 0;
  function need(b) {
    if (!b) throw Error("archive mismatch");
  }
  function fail() {
    $("problem").hidden = false;
    put(
      "problem",
      "The evidence could not be checked. Reopen the page with an intact release and a browser supporting WebAssembly and Web Crypto.",
    );
    put("status", "Check failed");
    $("status").classList.remove("ready");
    document
      .querySelectorAll("main button,main input,main select")
      .forEach((el) => (el.disabled = true));
    $("editor").hidden = true;
  }
  async function digest(s) {
    const d = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(s),
    );
    return Array.from(new Uint8Array(d), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
  }
  function save(name, text) {
    const a = document.createElement("a");
    a.download = name;
    a.href = URL.createObjectURL(
      new Blob([text], { type: "application/octet-stream" }),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  function query(r, x, observed = false) {
    const id = r.code + "." + r.year,
      on = +r.year + 1 + "-07-01",
      cut = data.cut;
    const csv =
      files["award.csv"].split("\n")[0] +
      "\n" +
      [
        id,
        "atlas_usd",
        on,
        +r.year + 2 + "-07-01",
        cut,
        "",
        x,
        "count",
        observed ? "WDI.NY.GNP.PCAP.CD" : "hypothetical.margin",
      ].join(",") +
      "\n";
    return { id, on, cut, csv };
  }
  function test() {
    if (!selected?.raw) return;
    const x = $("trial").value;
    if (!/^(0|[1-9][0-9]{0,5})$/.test(x) || +x > 200000) {
      put("outcome", "Enter 0–200,000");
      $("outcome").className = "bad";
      return;
    }
    try {
      const rec = JSON.parse(policy.run(query(selected, x)));
      const label = names[+rec.outputs[0].value];
      put(
        "outcome",
        selected.band +
          " → " +
          label +
          (label === selected.band ? " · same" : " · changed"),
      );
      $("outcome").className = "";
    } catch {
      fail();
    }
  }
  async function inspect(r) {
    const stamp = ++revision;
    selected = r;
    $("editor").hidden = true;
    put("picked", r ? r.code + " · " + r.year : "Selected decision");
    put("check", "");
    document
      .querySelectorAll("#records tr")
      .forEach((tr) => tr.classList.toggle("chosen", tr.dataset.id === r?.id));
    if (!r?.raw) {
      put(
        "interval",
        r
          ? "Income is missing. No decision or certificate is available."
          : "No records match these filters.",
      );
      return;
    }
    put("check", "Checking…");
    put("interval", "");
    const c = JSON.parse(r.raw),
      q = query(r, r.x, true);
    const base = JSON.parse(policy.run(q));
    const tests = [
      [+c.stable[0], c.y],
      [+c.stable[1], c.y],
    ];
    for (const key of ["below", "above"])
      if (c[key]) tests.push([+c[key].x, c[key].y]);
    const checks = policy.batch(tests.map(([x]) => query(r, x)));
    need(
      checks.every(
        (z, i) =>
          z.ok && JSON.parse(z.receipt).outputs[0].value === tests[i][1],
      ),
    );
    need(
      (await digest(r.raw)) === r.hash &&
        (await digest(JSON.stringify(base.graph[0].receipt) + "\n")) ===
          c.receipt_sha256,
    );
    need(
      +c.x === r.x && names[+c.y] === r.band && base.outputs[0].value === c.y,
    );
    if (stamp !== revision) return;
    put("check", "Boundaries checked");
    $("check").classList.add("good");
    put(
      "interval",
      amount(r.x) +
        " falls in " +
        r.band +
        ". The band holds from " +
        amount(+c.stable[0]) +
        " to " +
        amount(+c.stable[1]) +
        " inclusive.",
    );
    const tryValue = (x) => {
      $("trial").value = x;
      test();
    };
    for (const key of ["below", "above"]) {
      const w = c[key];
      $(key).disabled = !w;
      put(key, w ? (key === "below" ? "↓ " : "↑ ") + amount(+w.x) : "—");
      $(key).onclick = w ? () => tryValue(w.x) : null;
      $(key).title = w
        ? "Test the nearest change"
        : "No change in this direction within the domain";
    }
    $("reset").onclick = () => tryValue(r.x);
    put(
      "target",
      !r.recorded
        ? "Historical band unavailable."
        : r.edit === 0
          ? "The replay agrees with the recorded band."
          : "Reaching the recorded band " +
            r.recorded +
            " requires " +
            (r.edit < 0 ? "a decrease" : "an increase") +
            " of at least " +
            amount(Math.abs(r.edit)) +
            ".",
    );
    $("claim").onclick = () => save(q.id + ".claim.json", r.raw);
    $("query").onclick = () =>
      save(
        q.id + ".query.json",
        JSON.stringify([
          data.rules[r.year],
          q.csv,
          q.id,
          q.on,
          q.cut,
          "atlas_usd",
          "band",
          "0",
          "200000",
        ]) + "\n",
      );
    $("editor").hidden = false;
    tryValue(r.x);
  }
  const near = (r, b) => r.x > 0 && r.dist * 10000 <= r.x * b;
  function table() {
    const slice = shown.slice(page * PAGE, (page + 1) * PAGE);
    const total = Math.ceil(shown.length / PAGE);
    put("size", fmt(shown.length) + " rows");
    put("page", total ? page + 1 + " / " + total : "0 / 0");
    $("prev").disabled = page === 0;
    $("next").disabled = page + 1 >= total;
    $("savePanel").disabled = !total;
    $("records").replaceChildren();
    for (const r of slice) {
      const tr = document.createElement("tr");
      tr.dataset.id = r.id;
      const button = document.createElement("button");
      button.textContent = r.code;
      button.setAttribute("aria-label", "Inspect " + r.id);
      button.onclick = () => {
        inspect(r).catch(fail);
        if (matchMedia("(max-width:900px)").matches)
          $("focus").scrollIntoView({ block: "start" });
      };
      tr.insertCell().append(button);
      const direction = r.down === r.up ? "±" : r.dist === r.down ? "−" : "+";
      for (const text of [
        r.year,
        r.x ? fmt(r.x) : "—",
        r.recorded || "—",
        r.band || "—",
        r.x ? direction + amount(r.dist) : "—",
        r.x ? percent((100 * r.dist) / r.x) : "—",
        r.x ? (near(r, +$("budget").value) ? "Yes" : "No") : "—",
      ])
        tr.insertCell().textContent = text;
      $("records").append(tr);
    }
    inspect(slice[0]).catch(fail);
  }
  function render() {
    page = 0;
    const code = $("code").value.trim().toUpperCase(),
      year = $("year").value,
      scope = $("scope").value,
      b = +$("budget").value;
    const all = rows.filter(
        (r) => (!year || r.year === year) && r.code.includes(code),
      ),
      ready = all.filter((r) => r.x),
      diff = ready.filter((r) => r.result === "different");
    const count = ready.filter((r) => near(r, b)).length;
    put("coverage", fmt(ready.length) + " / " + fmt(all.length));
    put("sensitive", fmt(count));
    put("share", ready.length ? percent((100 * count) / ready.length) : "—");
    put(
      "reconciled",
      diff.length
        ? diff.filter((r) => Math.abs(r.edit) * 10000 <= b * r.x).length +
            " / " +
            diff.length
        : "—",
    );
    put(
      "coverageNote",
      all.length
        ? fmt(all.length - ready.length) +
            " missing incomes. Counting none or all of them as sensitive gives " +
            percent((100 * count) / all.length) +
            " to " +
            percent((100 * (count + all.length - ready.length)) / all.length) +
            " of all selected records."
        : "No records match these filters.",
    );
    const totals = limits.map((k) => ready.filter((r) => near(r, k)).length);
    $("bars").replaceChildren();
    limits.forEach((k, i) => {
      const bar = document.createElement("button"),
        track = document.createElement("span"),
        fill = document.createElement("span"),
        val = document.createElement("strong");
      bar.textContent = k / 100 + "%";
      bar.setAttribute("aria-pressed", String(b === k));
      track.className = "track";
      fill.style.width = (totals[i] * 100) / Math.max(1, ...totals) + "%";
      track.append(fill);
      val.textContent = totals[i];
      bar.append(track, val);
      bar.onclick = () => {
        $("budget").value = k;
        render();
        $("bars").children[i].focus({ preventScroll: true });
      };
      $("bars").append(bar);
    });
    shown = all.filter(
      (r) =>
        !scope ||
        (scope === "near"
          ? near(r, b)
          : scope === "missing"
            ? !r.x
            : r.result === scope),
    );
    table();
  }
  async function start() {
    need(
      (await digest(JSON.stringify(data))) ===
        "60d7d64763adfeef2e873b7a66c939a1e6456273aa06112300d2b1836be5d4bb",
    );
    need(
      (await digest(files["atlas.crp"])) ===
        "62c955a6561533a7fe75e3cc0d86090f4784ebb1aa95628eaf2c0bbf8e6fe744",
    );
    policy = ChronoBatch.compile(files["atlas.crp"]);
    const lines = data.panel.trimEnd().split("\n"),
      claims = data.claims.trimEnd().split("\n");
    header = lines.shift();
    let i = 0;
    rows = lines.map((line) => {
      const [
        code,
        year,
        x,
        recorded,
        band,
        result,
        ,
        ,
        down,
        up,
        dist,
        edit,
        hash,
      ] = line.split(",");
      return {
        code,
        year,
        x: +x,
        recorded,
        band,
        result,
        down: +down,
        up: +up,
        dist: +dist,
        edit: +edit,
        hash,
        line,
        id: code + "." + year,
        raw: x ? claims[i++] + "\n" : null,
      };
    });
    need(i === claims.length);
    rows.sort(
      (a, b) =>
        Number(!a.x) - Number(!b.x) ||
        a.dist * b.x - b.dist * a.x ||
        a.id.localeCompare(b.id, "en"),
    );
    for (const y of Object.keys(data.rules)) $("year").add(new Option(y, y));
    for (const k of limits)
      $("budget").add(new Option("±" + k / 100 + "%", k, false, k === 100));
    $("budget").onchange =
      $("scope").onchange =
      $("year").onchange =
      $("code").oninput =
        render;
    $("prev").onclick = () => {
      page--;
      table();
    };
    $("next").onclick = () => {
      page++;
      table();
    };
    $("trial").oninput = test;
    $("savePanel").onclick = () =>
      save(
        "margins.csv",
        [header, ...shown.map((r) => r.line)].join("\n") + "\n",
      );
    put("status", "Local engine");
    $("status").classList.add("ready");
    render();
  }
  start().catch(fail);
})();
