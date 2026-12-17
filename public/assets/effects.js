"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    put = (id, text) => ($(id).textContent = text);
  const { cases, specs } = globalThis.CR_CASES;
  const fmt = (n) => BigInt(n).toLocaleString("en-US"),
    signed = (n) => (BigInt(n) > 0n ? "+" : "") + fmt(n);
  const abs = (n) => (n < 0n ? -n : n);
  const add = (parent, tag, text) => {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  };
  let epoch = 0,
    local = null,
    current = null;
  const display = (kind, n) =>
    kind === "atlas" ? ["", "L", "LM", "UM", "H"][Number(n)] : fmt(n);
  const names = {
    "fact/quantity": "Quantity",
    "fact/base": "Illustrative base",
    "rule/levy": "Rate",
    "fact/bonus": "Bonus",
    "rule/award": "Award cap",
    "rule/gross": "Gross rate",
    "rule/income": "Thresholds",
    "fact/atlas_usd": "Atlas GNI",
    "fact/published": "Published total",
    "fact/area": "Area",
    "fact/yield": "Yield",
  };

  const save = (name, text) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([text], { type: "application/json" }),
    );
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  const stamp = (s) =>
    crypto.subtle
      .digest("SHA-256", new TextEncoder().encode(s))
      .then((d) =>
        Array.from(new Uint8Array(d), (b) =>
          b.toString(16).padStart(2, "0"),
        ).join(""),
      );
  let validationId = 0;
  function invalidateCheck() {
    ++validationId;
    $("report13").disabled = true;
    $("report13").onclick = null;
    $("reset13").hidden = true;
    for (const id of ["hashq13", "hashc13", "state13"]) put(id, "");
    $("state13").className = "";
  }
  function showCheck(result, uploaded = false) {
    $("reset13").hidden = !uploaded;
    $("state13").className = "verified13";
    put(
      "state13",
      uploaded
        ? "Uploaded certificate matches this query."
        : "Generated certificate verified · JavaScript and Wasm agree",
    );
    put("hashq13", result.query_sha256);
    put("hashc13", result.certificate_sha256);
    $("report13").disabled = false;
    $("report13").onclick = () => save("joint.check.json", CR13.line(result));
  }
  $("choose13").onclick = () => $("upload13").click();
  $("reset13").onclick = () => {
    invalidateCheck();
    if (current) showCheck(current.result);
  };
  $("upload13").onchange = async () => {
    const f = $("upload13").files[0],
      active = current;
    $("upload13").value = "";
    if (!active || !f) return;
    invalidateCheck();
    const seq = validationId;
    put("state13", "Verifying the selected file…");
    try {
      if (f.size > 65536) throw Error("size");
      const bytes = new Uint8Array(await f.arrayBuffer());
      const result = await CR13.verify(active.q, bytes);
      if (seq === validationId) showCheck(result, true);
    } catch {
      if (seq !== validationId) return;
      $("state13").className = "rejected13";
      put(
        "state13",
        f.size > 65536
          ? "Rejected · size exceeds 65,536 bytes."
          : "Rejected · cannot verify this file against the active query.",
      );
      $("reset13").hidden = false;
    }
  };
  function clear() {
    invalidateCheck();
    current = null;
    $("policy12").hidden = true;
    $("results").hidden = true;
    $("save").disabled = true;
    put("raw", "");
    put("check", "");
    $("check").className = "";
    return ++epoch;
  }
  function error(msg) {
    clear();
    put("caption", "No result issued");
    put("check", msg);
    $("check").className = "bad";
  }
  function present(kind, c) {
    const { values: v, effects: e, factors: f } = c;
    const title = (f) => (kind === "local" ? f.id : names[f.id] || f.id);
    const labels = (m) =>
      f
        .filter((_, i) => m & (1 << i))
        .map(title)
        .join(" + ") || "None";
    const checks = [],
      rows = [];
    function select(mask) {
      checks.forEach((ch, i) => (ch.checked = Boolean(mask & (1 << i))));
      rows.forEach((row, i) => row.classList.toggle("chosen", i === mask));
      put("previewValue", display(kind, v[mask]));
      put(
        "active",
        checks.filter((ch) => ch.checked).length +
          " of " +
          f.length +
          " revised",
      );
      put("direction", signed(BigInt(v[mask]) - BigInt(v[0])) + " from A");
    }
    put("first", display(kind, v[0]));
    put("last", display(kind, v.at(-1)));
    put("net", signed(e.delta));
    $("factors").replaceChildren();
    $("chart").replaceChildren();
    $("records").replaceChildren();
    const nums = e.shapley.map(([a, b]) => BigInt(a) * (840n / BigInt(b)));
    const peak = nums.reduce((l, n) => (abs(n) > l ? abs(n) : l), 1n);
    f.forEach((factor, i) => {
      const label = add($("factors"), "label", ""),
        input = add(label, "input", "");
      input.type = "checkbox";
      checks.push(input);
      add(label, "span", title(factor));
      const pretty = (n) =>
        kind === "policy" && factor.id === "rule/levy"
          ? Number(n.slice(1)) / 100 + "%"
          : factor.unit
            ? fmt(n)
            : n;
      add(label, "strong", pretty(factor.from) + " → " + pretty(factor.to));
      input.onchange = () =>
        select(checks.reduce((m, x, j) => (x.checked ? m | (1 << j) : m), 0));
      const r = add($("chart"), "div", "");
      r.className = "contribution";
      add(r, "span", title(factor));
      const track = add(r, "div", "");
      track.className = "track10";
      const bar = add(track, "i", ""),
        width = Number((abs(nums[i]) * 5000n) / peak) / 100;
      bar.style.width = width + "%";
      bar.style.left = (nums[i] < 0n ? 50 - width : 50) + "%";
      if (nums[i] < 0n) bar.className = "neg";
      const [a, b] = e.shapley[i];
      const text = signed(a) + (b === "1" ? "" : "/" + b);
      add(r, "strong", text).title = "Exact contribution in output units";
    });
    if (!f.length) {
      put("factors", "No input value or rule revision changed.");
      put("chart", "No change to allocate.");
    }
    $("none").onclick = () => select(0);
    $("all").onclick = () => select(v.length - 1);
    let best = 0;
    v.forEach((value, m) => {
      const row = add($("records"), "tr", "");
      rows.push(row);
      const button = add(row.insertCell(), "button", labels(m));
      button.onclick = () => {
        select(m);
        $("previewValue").scrollIntoView({ block: "center" });
      };
      row.insertCell().textContent = display(kind, value);
      row.insertCell().textContent = signed(BigInt(value) - BigInt(v[0]));
      row.insertCell().textContent =
        m === 0 ? "Baseline" : signed(e.dividends[m]);
      if (
        (m & (m - 1)) !== 0 &&
        abs(BigInt(e.dividends[m])) >
          (best ? abs(BigInt(e.dividends[best])) : 0n)
      )
        best = m;
    });
    put(
      "largest",
      best ? labels(best) + " · " + signed(e.dividends[best]) : "None",
    );
    put("count", v.length + " combinations");
    put(
      "summary",
      v[0] === v.at(-1)
        ? new Set(v).size === 1
          ? "The output is constant across all combinations."
          : "The endpoints agree, but some partial changes alter the outcome."
        : "The revised output differs from baseline.",
    );
    put(
      "minimal",
      "Minimal sets reaching B: " +
        e.minimal_target.map(labels).join(" or ") +
        ". " +
        (e.minimal_change.length
          ? "Minimal sets changing A: " +
            e.minimal_change.map(labels).join(" or ") +
            "."
          : ""),
    );
    put(
      "context",
      c.decision +
        " · " +
        c.output +
        " · " +
        (kind === "atlas" ? "Band steps, L = 1 to H = 4" : c.unit),
    );
    put(
      "dates",
      c.endpoints
        .map(
          (r, i) => (i ? "B" : "A") + " effective " + r.on + ", known " + r.cut,
        )
        .join(" · "),
    );
    put(
      "explain",
      {
        example:
          "A quantity revision and a bonus correction coincide with changes in the upstream rate and downstream cap. Both endpoints pay 1,200.",
        atlas:
          "Income comes from one later snapshot. Swapping a threshold schedule is an annual comparison. Contributions use an ordinal step index and have no dollar interpretation.",
        nass: "The outcome is the published total minus rounded area times displayed yield, in thousands of bushels. The figures are linked by accounting and should not be treated as independent shocks.",
        policy:
          "The result is an illustrative levy on an abstract base. Projected schedules use documented information dates. Historical confirmation is separate.",
        local:
          "The selected query was evaluated locally. No comparison with the research archive was performed.",
      }[kind],
    );
    put("raw", JSON.stringify(c, null, 2));
    select(
      Math.max(
        0,
        v.findIndex((value) => value !== v[0]),
      ),
    );
  }
  async function run() {
    const ticket = clear(),
      i = $("pair").value;
    if (i === "") {
      put("caption", "No matching comparisons");
      return;
    }
    const [kind, rest, hash] =
      i === "local"
        ? ["local", local, null]
        : $("source").value === "policy"
          ? PolicyLab.lookup(i)
          : cases[+i];
    const q =
      kind === "local" || kind === "policy" ? rest : [specs[kind], ...rest];
    put("check", "Checking…");
    try {
      const raw = globalThis.CR10.run([...q]);
      if (hash && (await stamp(raw)) !== hash)
        throw Error("Archived certificate differs");
      if (epoch !== ticket) return;
      const result = await CR13.verify(q, raw);
      if (epoch !== ticket) return;
      present(kind, JSON.parse(raw));
      if (kind === "policy") PolicyLab.show(i);
      current = { raw, q, result };
      showCheck(result);
      put("check", hash ? "Matches archive" : "Local calculation");
      $("check").className = hash ? "good" : "";
      $("save").disabled = false;
      $("results").hidden = false;
    } catch (err) {
      if (epoch === ticket) error("Cannot evaluate · " + err.message);
    }
  }
  function list(keep) {
    const kind = $("source").value,
      pat = $("pattern").value,
      search = $("search").value.toLowerCase().trim();
    $("pair").replaceChildren();
    $("pattern").disabled = $("search").disabled =
      kind === "example" || kind === "local";
    if (kind === "local") $("pair").add(new Option("Local query", "local"));
    else if (kind === "policy") PolicyLab.filter(search, pat);
    else
      cases.forEach(([k, rest, , p, interaction], i) => {
        if (k !== kind) return;
        if (pat && (pat === "interaction" ? !interaction : pat !== p)) return;
        const [, id, on, cut, on2, cut2] = rest;
        const line =
          k === "example"
            ? "Award · four changes"
            : k === "atlas"
              ? id +
                " · " +
                (+on.slice(0, 4) - 1) +
                " → " +
                (+on2.slice(0, 4) - 1)
              : id.replaceAll("_", " ") + " · " + cut + " → " + cut2;
        if (line.toLowerCase().includes(search))
          $("pair").add(new Option(line, i));
      });
    if (
      typeof keep === "string" &&
      [...$("pair").options].some((o) => o.value === keep)
    )
      $("pair").value = keep;
    const n = $("pair").options.length;
    put(
      "caption",
      n.toLocaleString("en-US") +
        " " +
        (n === 1 ? "comparison" : "comparisons") +
        " · " +
        {
          example: "Synthetic award",
          policy: "VAT and GST · illustrative units",
          atlas: "Annual band index",
          nass: "Accounting gap · thousand bushels",
          local: "User input",
        }[kind],
    );
    run();
  }
  $("open").onclick = () => $("file").click();
  $("file").onchange = async () => {
    const file = $("file").files[0];
    $("file").value = "";
    if (!file) return;
    const t = clear();
    try {
      if (file.size > 1048576) throw Error("size");
      const obj = JSON.parse(await file.text());
      if (epoch !== t) return;
      if (
        !Array.isArray(obj) ||
        obj.length !== 8 ||
        obj.some((x) => typeof x !== "string")
      )
        throw Error("query");
      local = obj;
      if (!$("source").querySelector('[value="local"]'))
        $("source").add(new Option("Local file", "local"));
      $("source").value = "local";
      $("source").onchange();
    } catch {
      if (t === epoch) error("Open an eight-string JSON array up to 1 MiB.");
    }
  };
  $("save").onclick = () => {
    if (current) save("joint.claim.json", current.raw);
  };
  $("query").onclick = () => {
    if (current) save("joint.query.json", JSON.stringify(current.q) + "\n");
  };
  $("source").onchange = () => {
    $("pattern").value = $("search").value = "";
    list();
  };
  $("pattern").onchange = $("search").oninput = list;
  $("mode12").onchange = () => {
    $("pattern").value = "";
    list($("pair").value);
  };
  $("pair").onchange = run;
  if (location.hash === "#policy") $("source").value = "policy";
  put("status", "Local engine");
  $("status").classList.add("ready");
  const target = new URLSearchParams(location.hash.slice(1)).get("case");
  if (target !== null) {
    const i = cases.findIndex((item) => item[2] === target);
    if (i > 0) {
      $("source").value = cases[i][0];
      list(String(i));
    } else {
      const item = CR12.rows.find(
        (row) => row.fixed_sha256 === target || row.joint_sha256 === target,
      );
      if (item) {
        $("source").value = "policy";
        $("mode12").value = item.fixed_sha256 === target ? "fixed" : "joint";
        list(item.id);
      } else {
        $("source").value = "atlas";
        $("search").value = "Unknown certificate";
        list();
        error("This certificate is absent from the local archive.");
      }
    }
  } else list();
})();
