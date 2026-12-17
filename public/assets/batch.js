"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    put = (id, s) => ($(id).textContent = s);
  const fmt = (n) => n.toLocaleString("en-US"),
    f = window.REGISTRY_DATA.files,
    enc = new TextEncoder();
  const source = f["atlas.crp"],
    groups = ["", "L", "LM", "UM", "H"];
  let plan,
    rows = [],
    page = 0,
    selected,
    job = 0;
  const years = JSON.parse(f["summary.json"]).years;
  const catalog = f["results.csv"]
    .trim()
    .split("\n")
    .slice(1)
    .map((row) => {
      const [code, y, fy, x, recorded, , status, hash] = row.split(",");
      const id = code + "." + y,
        on = Number(y) + 1 + "-07-01",
        cut = "2026-12-16";
      const csv =
        f["award.csv"].split("\n")[0] +
        "\n" +
        [
          id,
          "atlas_usd",
          on,
          Number(y) + 2 + "-07-01",
          cut,
          "",
          x,
          "count",
          "WDI.NY.GNP.PCAP.CD",
        ].join(",") +
        "\n";
      return {
        code,
        y,
        fy,
        x,
        recorded,
        status,
        hash,
        query: { id, on, cut, csv },
      };
    });
  for (const y of Object.keys(years)) $("period").add(new Option(y, y));
  function save(name, bytes) {
    const a = document.createElement("a");
    a.download = name;
    a.href = URL.createObjectURL(
      new Blob([bytes], { type: "application/octet-stream" }),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }
  function inspect(r) {
    selected = r;
    put("selectedTitle", r ? r.code + " · " + r.fy : "Selected receipt");
    put(
      "reason",
      !r
        ? "Select an economy to inspect its receipt."
        : !r.x
          ? "No Atlas income value was available. No decision was issued."
          : r.match
            ? "SHA-256 matches the archived receipt."
            : "The output differs from the archived digest.",
    );
    put("digest", r?.actual || "");
    put("receipt", r?.raw ? JSON.stringify(JSON.parse(r.raw), null, 2) : "");
    $("saveOne").disabled = !r?.raw;
    document.querySelector(".batchgrid details").hidden = !r?.raw;
  }
  function render() {
    const filter = $("show").value,
      search = $("search").value.trim().toUpperCase();
    const view = rows.filter(
      (r) => r.code.includes(search) && r.status.startsWith(filter),
    );
    const pages = Math.max(1, Math.ceil(view.length / 8));
    page = Math.min(pages - 1, Math.max(0, page));
    const items = view.slice(page * 8, page * 8 + 8);
    if (!items.includes(selected)) inspect(items[0]);
    $("records").replaceChildren();
    for (const r of items) {
      const tr = document.createElement("tr");
      const go = document.createElement("button");
      go.textContent = r.code;
      go.className = "quiet";
      go.onclick = () => {
        inspect(r);
        for (const line of $("records").children)
          line.classList.toggle("chosen", line === tr);
      };
      tr.className = r === selected ? "chosen" : "";
      tr.insertCell().append(go);
      for (const v of [r.y, r.recorded || "—", r.band || "—"])
        tr.insertCell().textContent = v;
      const check = tr.insertCell();
      check.textContent = !r.x ? "No data" : r.match ? "Matched" : "Mismatch";
      check.className = !r.x ? "small" : r.match ? "good" : "bad";
      $("records").append(tr);
    }
    put("page", page + 1 + " / " + pages);
    put("shown", fmt(view.length) + " rows");
    $("prev").disabled = !page;
    $("next").disabled = page + 1 >= pages;
  }
  function histogram() {
    $("years").replaceChildren();
    for (const y of Object.keys(years)) {
      const all = rows.filter((r) => r.y === y);
      if (!all.length) continue;
      const done = all.filter((r) => r.match).length;
      const div = document.createElement("div"),
        track = document.createElement("progress");
      track.value = done;
      track.max = all.length;
      track.setAttribute("aria-label", y + " matched");
      div.append(y, track, done + " / " + all.length);
      $("years").append(div);
    }
  }
  async function run() {
    const ticket = ++job,
      size = Number($("size").value),
      year = $("period").value;
    $("exportBatch").disabled = $("run").disabled = true;
    rows = [];
    inspect();
    render();
    histogram();
    for (const k of ["runs", "matches", "excluded", "elapsed"]) put(k, "—");
    try {
      if (!plan) {
        plan = ChronoBatch.compile(source);
        put(
          "plan",
          plan.info.editions +
            " editions · " +
            plan.info.boundaries +
            " indexed boundaries. The bars show verified receipts out of 218 economies per year.",
        );
        put("status", "Local engine");
      }
      const list = catalog
          .filter((r) => !year || r.y === year)
          .map((r) => ({ ...r })),
        ready = list.filter((r) => r.x);
      const t = performance.now();
      let count = 0;
      for (let i = 0; i < ready.length; i += size) {
        if (ticket !== job) return;
        put(
          "notice",
          "Checking " + fmt(i) + " of " + fmt(ready.length) + " decisions…",
        );
        const part = ready.slice(i, i + size);
        const values = plan.batch(part.map((r) => r.query));
        await Promise.all(
          values.map(async (v, j) => {
            if (!v.ok) throw Error(v.error);
            const r = part[j];
            r.raw = v.receipt;
            r.band = groups[Number(JSON.parse(r.raw).outputs[0].value)];
            const digest = await crypto.subtle.digest(
              "SHA-256",
              enc.encode(r.raw),
            );
            r.actual = Array.from(new Uint8Array(digest), (b) =>
              b.toString(16).padStart(2, "0"),
            ).join("");
            r.match = r.actual === r.hash;
            if (r.match) count++;
          }),
        );
      }
      if (ticket !== job) return;
      rows = list;
      put(
        "elapsed",
        Math.round(performance.now() - t).toLocaleString("en-US") + " ms",
      );
      put("runs", fmt(ready.length));
      put("matches", fmt(count));
      put("excluded", fmt(list.length - ready.length));
      put(
        "notice",
        count === ready.length
          ? "Completed " +
              Math.ceil(ready.length / size) +
              " batches. All generated receipts matched."
          : fmt(ready.length - count) +
              " receipt mismatches. Review the records below.",
      );
      page = 0;
      render();
      histogram();
      $("exportBatch").disabled = false;
    } catch (e) {
      if (ticket === job) put("notice", "Replay failed · " + e.message);
    } finally {
      if (ticket === job) $("run").disabled = false;
    }
  }
  $("prev").onclick = () => {
    page--;
    render();
  };
  $("next").onclick = () => {
    page++;
    render();
  };
  $("search").oninput = $("show").onchange = () => {
    page = 0;
    render();
  };
  $("saveOne").onclick = () => save(selected.query.id + ".json", selected.raw);
  $("exportBatch").onclick = () =>
    save("receipts.jsonl", rows.map((r) => r.raw || "").join(""));
  $("run").onclick = $("period").onchange = $("size").onchange = run;
  run();
})();
