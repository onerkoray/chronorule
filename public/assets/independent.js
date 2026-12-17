// CR13 reference implementation. No producer hooks, network, libraries or Wasm.
"use strict";
(() => {
  const HEAD =
    "id,key,valid_from,valid_until,known_from,known_until,value,unit,source";
  const text = new TextEncoder();
  const MAX = 1n << 127n;
  class Invalid extends Error {}
  function requireThat(ok, code = "syntax") {
    if (!ok) throw new Invalid(code);
  }
  function checked(v, code = "overflow") {
    requireThat(v >= -MAX && v < MAX, code);
    return v;
  }
  function integer(s) {
    requireThat(
      /^(0|[1-9][0-9]{0,38})$/.test(s) && BigInt(s) < MAX,
      "invalid_value",
    );
    return BigInt(s);
  }
  function token(s) {
    requireThat(/^[A-Za-z0-9_.-]{1,64}$/.test(s), "invalid_token");
  }
  function symbol(s) {
    requireThat(/^[a-z][a-z0-9_]{0,31}$/.test(s), "invalid_name");
  }
  function day(s) {
    requireThat(/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(s), "invalid_day");
    const [y, m, d] = s.split("-").map(Number);
    const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
    requireThat(
      y > 0 &&
        d >= 1 &&
        d <= [0, 31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m],
      "invalid_day",
    );
  }
  function interval(start, end, open = "") {
    day(start);
    if (end !== open) {
      day(end);
      requireThat(start < end, "invalid_interval");
    }
  }
  function contains(t, left, right) {
    return left <= t && (!right || right === "-" || t < right);
  }
  function ordered(x) {
    if (Array.isArray(x)) return x.map(ordered);
    if (x !== null && typeof x === "object")
      return Object.fromEntries(
        Object.keys(x)
          .sort()
          .map((k) => [k, ordered(x[k])]),
      );
    return x;
  }
  function line(x) {
    return JSON.stringify(ordered(x)) + "\n";
  }
  async function digest(s) {
    const bytes = await globalThis.crypto.subtle.digest(
      "SHA-256",
      typeof s === "string" ? text.encode(s) : s,
    );
    return Array.from(new Uint8Array(bytes), (x) =>
      x.toString(16).padStart(2, "0"),
    ).join("");
  }
  const products = new Map([
    ["dbu_per_ac:kac", ["kbu", "10"]],
    ["hour:watt", ["wh", "1"]],
    ["bps:credit", ["credit", "10000"]],
    ["bps:count", ["count", "10000"]],
  ]);
  const units = new Set(
    "kac dbu_per_ac kbu count credit bps watt hour wh".split(" "),
  );

  function compile(lines) {
    const program = lines.join("\n") + "\n";
    requireThat(program.length <= 8192, "too_large");
    requireThat(lines.length >= 3 && lines.length <= 66, "program_size");
    const [header, rule, ...extra] = lines[0].split(" ");
    requireThat(header === "rule" && rule && extra.length === 0);
    symbol(rule);
    const plan = new Map(),
      inputs = new Map();
    function unitOf(k) {
      requireThat(plan.has(k), "undefined");
      return plan.get(k).unit;
    }
    for (const row of lines.slice(1, -1)) {
      const [op, id, ...a] = row.split(" ");
      requireThat(id);
      symbol(id);
      requireThat(!plan.has(id), "duplicate_name");
      const item = { op, id, args: [] };
      if (op === "input" || op === "const") {
        requireThat(a.length === (op === "input" ? 1 : 2));
        requireThat(units.has(a[0]), "unknown_unit");
        item.unit = a[0];
        if (op === "input") inputs.set(id, a[0]);
        else item.value = String(integer(a[1]));
      } else if (op === "mul") {
        requireThat(a.length === 3);
        item.args = a.slice(0, 2);
        const pair = products.get(item.args.map(unitOf).sort().join(":"));
        requireThat(pair, "unit_mismatch");
        [item.unit, item.divisor] = pair;
        requireThat(["even", "away", "floor"].includes(a[2]), "rounding");
        item.round = a[2];
      } else {
        requireThat(
          op === "choose_ge"
            ? a.length === 4
            : ["add", "min", "max", "sub"].includes(op) && a.length === 2,
        );
        const dims = a.map(unitOf);
        requireThat(
          dims[0] === dims[1] && dims.at(-1) === dims.at(-2),
          "unit_mismatch",
        );
        item.unit = dims.at(-1);
        item.args = a;
      }
      plan.set(id, item);
    }
    const [emit, ...names] = lines.at(-1).split(" ");
    requireThat(
      emit === "emit" &&
        names.length > 0 &&
        names.length <= 8 &&
        new Set(names).size === names.length &&
        inputs.size,
      "outputs",
    );
    const outputs = new Map(names.map((k) => [k, unitOf(k)])),
      used = new Set(names);
    for (const n of [...plan.values()].reverse())
      if (used.has(n.id)) for (const a of n.args) used.add(a);
    requireThat(used.size === plan.size, "unused");
    return { program, plan, inputs, outputs, rule };
  }
  function graph(nodes, on, root) {
    const active = new Map(),
      order = [],
      seen = new Set(),
      path = new Set(),
      external = new Map(),
      reserved = new Set();
    for (const r of nodes)
      if (contains(on, ...r.valid)) {
        requireThat(!active.has(r.node), "overlap");
        active.set(r.node, r);
      }
    if (!active.size) return null;
    requireThat(active.size <= 32, "too_many_nodes");
    function visit(key) {
      if (seen.has(key)) return;
      const n = active.get(key);
      requireThat(n, "missing_node");
      requireThat(!path.has(key), "cycle");
      path.add(key);
      for (const alias of [...n.links.keys()].sort()) {
        const [k, out] = n.links.get(alias);
        visit(k);
        reserved.add(alias);
        const ports = active.get(k).outputs;
        requireThat(ports.has(out), "missing_output");
        requireThat(ports.get(out) === n.inputs.get(alias), "unit_mismatch");
      }
      for (const [id, u] of n.inputs)
        if (!n.links.has(id)) {
          requireThat(
            !external.has(id) || external.get(id) === u,
            "unit_mismatch",
          );
          external.set(id, u);
        }
      path.delete(key);
      seen.add(key);
      order.push(n);
    }
    visit(root);
    requireThat(order.length === active.size, "orphan");
    for (const id of reserved) requireThat(!external.has(id), "shadow");
    return { order, external };
  }
  function registry(source) {
    requireThat(source.length <= 131072, "too_large");
    requireThat(source.endsWith("\n"));
    const lines = source.slice(0, -1).split("\n");
    requireThat(
      lines.every((l) => l.length > 0 && !/[^!-~ ]|^ | $|  /.test(l)),
    );
    let index = 0,
      blocks = 0;
    function take(tag, n) {
      const words = lines[index++]?.split(" ");
      requireThat(words?.length === n + 1 && words[0] === tag);
      return words.slice(1);
    }
    const [family, root] = take("registry", 2);
    token(family);
    token(root);
    const editions = [],
      ids = new Set(),
      versions = new Map();
    while (index < lines.length) {
      const [edition, admitted, sourceTag] = take("edition", 3);
      token(edition);
      day(admitted);
      token(sourceTag);
      requireThat(
        !ids.has(edition) &&
          (!editions.length || editions.at(-1).admitted < admitted),
        "edition_order",
      );
      ids.add(edition);
      const nodes = [],
        times = new Set();
      while (lines[index]?.startsWith("node ")) {
        requireThat(++blocks <= 128, "too_many_rules");
        const [node, revision, start, end] = take("node", 4);
        token(node);
        token(revision);
        interval(start, end, "-");
        times.add(start);
        if (end !== "-") times.add(end);
        const links = new Map();
        while (lines[index]?.startsWith("use ")) {
          const [alias, k, out] = take("use", 3);
          requireThat(!links.has(alias), "duplicate_link");
          links.set(alias, [k, out]);
        }
        const stop = lines.indexOf("end", index);
        requireThat(stop >= index);
        const def = compile(lines.slice(index, stop));
        index = stop + 1;
        for (const k of links.keys())
          requireThat(def.inputs.has(k), "unknown_link");
        const ident = node + "/" + revision,
          body = line([def.program, Object.fromEntries(links)]);
        requireThat(
          !versions.has(ident) || versions.get(ident) === body,
          "revision_reused",
        );
        versions.set(ident, body);
        nodes.push({ ...def, node, revision, valid: [start, end], links });
      }
      requireThat(nodes.length, "empty_edition");
      for (const t of [...times].sort()) graph(nodes, t, root);
      editions.push({
        edition,
        admitted,
        source: sourceTag,
        nodes,
        limit: index,
      });
    }
    requireThat(editions.length, "no_edition");
    return { family, root, editions, lines };
  }
  function ledger(csv, ports, on, cut) {
    requireThat(csv.length <= 524288, "too_large");
    const lines = csv.replaceAll("\r\n", "\n").split("\n");
    if (!lines.at(-1)) lines.pop();
    requireThat(lines.shift() === HEAD, "header");
    requireThat(lines.length <= 1024, "too_many_rows");
    const ids = new Set(),
      groups = new Map(),
      visible = new Map();
    for (const row of lines) {
      const f = row.split(",");
      requireThat(
        f.length === 9 && row.length <= 320 && !/[\r\0]/.test(row),
        "row_format",
      );
      const [id, k, v, ve, t, te, val, u, src] = f;
      day(t);
      if (t > cut) continue;
      requireThat(ports.has(k) && !id.startsWith("link."), "unknown_key");
      requireThat(!ids.has(id), "duplicate_id");
      ids.add(id);
      token(id);
      token(src);
      requireThat(u === ports.get(k), "unit_mismatch");
      interval(v, ve);
      interval(t, te);
      integer(val);
      if (te > cut) f[5] = "";
      if (!groups.has(k)) groups.set(k, []);
      const list = groups.get(k);
      for (const prev of list) {
        const disjoint = (j) =>
          (f[j + 1] && f[j + 1] <= prev[j]) ||
          (prev[j + 1] && prev[j + 1] <= f[j]);
        requireThat(disjoint(2) || disjoint(4), "overlap");
      }
      list.push(f);
      if (contains(on, v, ve) && contains(cut, t, te)) visible.set(k, f);
    }
    for (const k of ports.keys()) requireThat(visible.has(k), "missing_input");
    return { visible, groups };
  }
  function divide(p, d, mode) {
    // Start at floor, then choose between its two neighboring integers.
    const rem = ((p % d) + d) % d,
      lo = (p - rem) / d;
    if (mode === "floor" || 2n * rem < d) return lo;
    if (2n * rem > d) return lo + 1n;
    return mode === "away"
      ? p < 0n
        ? lo
        : lo + 1n
      : lo + (lo % 2n === 0n ? 0n : 1n);
  }
  function execute(r, bindings, trace) {
    const env = new Map(),
      nodes = [];
    for (const ins of r.plan.values()) {
      const { op, id, args } = ins,
        [a, b] = args.map((k) => env.get(k));
      let value;
      const extra = {};
      switch (op) {
        case "input": {
          const f = bindings.get(id);
          value = integer(f[6]);
          if (trace)
            Object.assign(extra, {
              version: f[0],
              source: f[8],
              valid: f.slice(2, 4),
              known: f.slice(4, 6),
            });
          break;
        }
        case "const":
          value = BigInt(ins.value);
          break;
        case "mul": {
          const p = checked(a * b);
          value = divide(p, BigInt(ins.divisor), ins.round);
          extra.product = String(p);
          break;
        }
        case "choose_ge":
          extra.selected = args[a >= b ? 2 : 3];
          value = env.get(extra.selected);
          break;
        case "add":
          value = checked(a + b);
          break;
        case "sub":
          value = checked(a - b);
          break;
        case "min":
          value = a < b ? a : b;
          break;
        case "max":
          value = a > b ? a : b;
          break;
        default:
          throw new Invalid("syntax");
      }
      env.set(id, value);
      if (trace) nodes.push({ ...ins, ...extra, value: String(value) });
    }
    const outputs = Array.from(r.outputs, ([id, unit]) => ({
      id,
      unit,
      value: String(env.get(id)),
    }));
    return { nodes, outputs };
  }
  function linked(r, parents, on, cut) {
    const rows = [];
    for (const [alias, [key, out]] of r.links) {
      const v = parents.get(key).find((x) => x.id === out);
      rows.push([
        "link." + alias,
        alias,
        on,
        "",
        cut,
        "",
        v.value,
        v.unit,
        key,
      ]);
    }
    return rows;
  }
  async function endpoint(reg, csv, decision, on, cut, target) {
    day(on);
    day(cut);
    token(decision);
    const ed = reg.editions.findLast((e) => e.admitted <= cut);
    requireThat(ed, "no_edition");
    const g = graph(ed.nodes, on, reg.root);
    requireThat(g, "no_rule");
    const { visible, groups } = ledger(csv, g.external, on, cut);
    const parents = new Map(),
      entries = [],
      ports = {};
    for (const r of g.order) {
      const injected = linked(r, parents, on, cut);
      const rows = [...injected],
        bindings = new Map(injected.map((f) => [f[1], f]));
      for (const k of r.inputs.keys())
        if (!r.links.has(k)) {
          rows.push(...groups.get(k));
          bindings.set(k, visible.get(k));
        }
      requireThat(rows.length <= 1024, "too_many_rows");
      rows.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
      const snapshot = [HEAD, ...rows.map((f) => f.join(",")), ""].join("\n");
      const { nodes, outputs } = execute(r, bindings, true);
      const receipt = {
        format: "cr2-preview/1",
        engine: "0.4.0-preview.1",
        decision,
        on,
        cut,
        rule: r.rule,
        rule_sha256: await digest(r.program),
        snapshot_sha256: await digest(snapshot),
        nodes,
        outputs,
      };
      requireThat(line(receipt).length <= 131072, "too_large");
      const links = Object.fromEntries(r.links);
      entries.push({
        node: r.node,
        revision: r.revision,
        valid: r.valid,
        links,
        receipt,
      });
      parents.set(r.node, outputs);
      ports["/" + r.node] = [
        Object.fromEntries(r.inputs),
        Object.fromEntries(r.outputs),
        links,
      ];
    }
    const outputs = parents.get(reg.root);
    const envelope = {
      format: "cr-registry/1",
      engine: "0.5.0-preview.1",
      registry: reg.family,
      root: reg.root,
      decision,
      on,
      cut,
      edition: ed.edition,
      admitted: ed.admitted,
      source: ed.source,
      prefix_sha256: await digest(
        reg.lines.slice(0, ed.limit).join("\n") + "\n",
      ),
      graph: entries,
      outputs,
    };
    const raw = line(envelope);
    requireThat(raw.length <= 4194304, "too_large");
    const o = outputs.find((x) => x.id === target);
    requireThat(o, "unknown_output");
    return {
      portKey: line(ports),
      visible,
      order: g.order,
      stamp: { on, cut, sha256: await digest(raw) },
      o,
    };
  }
  function gcd(a, b) {
    while (b) [a, b] = [b, a % b];
    return a < 0n ? -a : a;
  }
  function size(mask) {
    let n = 0;
    while (mask) {
      n++;
      mask &= mask - 1;
    }
    return n;
  }
  function effects(v, n) {
    const range = (x) => checked(x, "effect_overflow");
    const delta = range(v.at(-1) - v[0]);
    // Recursive finite differences on selected low bits. Memoize each reached state.
    const memo = new Map();
    function diff(m, bits) {
      if (!bits) return v[m];
      const key = m * 256 + bits;
      if (!memo.has(key)) {
        const bit = 1 << (31 - Math.clz32(bits));
        memo.set(key, range(diff(m, bits ^ bit) - diff(m ^ bit, bits ^ bit)));
      }
      return memo.get(key);
    }
    const dividends = v.map((_, m) => diff(m, m));
    // Enforce the producer's checked intermediate range independently of attribution.
    let den = 1n;
    const factorial = [1n];
    for (let i = 1; i <= n; i++) {
      const z = BigInt(i);
      den = (den * z) / gcd(den, z);
      factorial.push(factorial.at(-1) * z);
    }
    const scaled = Array(n).fill(0n);
    for (let m = 1; m < v.length; m++) {
      const piece = range(dividends[m] * (den / BigInt(size(m))));
      for (let i = 0; i < n; i++)
        if (m & (1 << i)) scaled[i] = range(scaled[i] + piece);
    }
    requireThat(
      scaled.reduce((s, x) => range(s + x), 0n) === range(delta * den),
      "effect_overflow",
    );
    // Marginal value weighted by the count of orders with that predecessor set.
    const shapley = scaled.map((x, i) => {
      const bit = 1 << i;
      let num = 0n;
      for (let m = 0; m < v.length; m++)
        if (!(m & bit)) {
          const k = size(m);
          num += (v[m + bit] - v[m]) * factorial[k] * factorial[n - k - 1];
        }
      requireThat(num * den === x * factorial[n], "allocation");
      const divisor = gcd(num, factorial[n]);
      return [String(num / divisor), String(factorial[n] / divisor)];
    });
    const minimal = (ok) => {
      const good = v.map((x, m) => (ok(x) ? m : -1)).filter((m) => m !== -1);
      return good.filter((m) => !good.some((t) => m !== t && (t & m) === t));
    };
    return {
      delta: String(delta),
      dividends: dividends.map(String),
      shapley,
      minimal_change: minimal((x) => x !== v[0]),
      minimal_target: minimal((x) => x === v.at(-1)),
    };
  }
  async function calculate(q) {
    requireThat(
      Array.isArray(q) &&
        q.length === 8 &&
        q.every((x) => typeof x === "string" && !/[^\x00-\x7f]/.test(x)),
      "frame",
    );
    requireThat(line(q).length <= 1048576, "frame_limit");
    const [source, csv, decision, oa, ca, ob, cb, output] = q;
    const reg = registry(source);
    const a = await endpoint(reg, csv, decision, oa, ca, output),
      b = await endpoint(reg, csv, decision, ob, cb, output);
    requireThat(ca <= cb, "cut_order");
    requireThat(a.portKey === b.portKey, "incompatible_graph");
    const factors = [],
      bits = new Map(),
      rulesB = new Map(b.order.map((r) => [r.node, r]));
    function note(id, from, to, unit) {
      if (from === to) return;
      requireThat(factors.length < 8, "too_many_factors");
      bits.set(id, 1 << factors.length);
      factors.push({ id, from, to, unit });
    }
    for (const key of [...a.visible.keys()].sort()) {
      const f = a.visible.get(key);
      note("fact/" + key, f[6], b.visible.get(key)[6], f[7]);
    }
    const rulesA = new Map(a.order.map((r) => [r.node, r]));
    for (const k of [...rulesA.keys()].sort())
      note("rule/" + k, rulesA.get(k).revision, rulesB.get(k).revision, null);
    const headerBytes = (
      "registry mixed " +
      reg.root +
      "\nedition M 0001-01-01 hypothetical\n"
    ).length;
    const blockBytes = (r) =>
      (
        "node " +
        r.node +
        " " +
        r.revision +
        " 0001-01-01 -\n" +
        r.program +
        "end\n"
      ).length +
      [...r.links].reduce(
        (n, [alias, [dep, out]]) =>
          n + ("use " + alias + " " + dep + " " + out + "\n").length,
        0,
      );
    const lengths = new Map(
      [...a.order, ...b.order].map((r) => [r, blockBytes(r)]),
    );
    const vals = [];
    for (let mask = 0; mask < 1 << factors.length; mask++) {
      const parents = new Map();
      let bytes = headerBytes;
      for (const base of a.order) {
        const r =
          mask & bits.get("rule/" + base.node) ? rulesB.get(base.node) : base;
        bytes += lengths.get(r);
        requireThat(bytes <= 131072, "too_large");
        const bindings = new Map(
          linked(r, parents, oa, ca).map((f) => [f[1], f]),
        );
        for (const id of r.inputs.keys())
          if (!r.links.has(id)) {
            const src = mask & bits.get("fact/" + id) ? b : a;
            bindings.set(id, src.visible.get(id));
          }
        parents.set(r.node, execute(r, bindings, false).outputs);
      }
      vals.push(
        BigInt(parents.get(reg.root).find((x) => x.id === output).value),
      );
    }
    requireThat(
      String(vals[0]) === a.o.value && String(vals.at(-1)) === b.o.value,
      "endpoint_mismatch",
    );
    const result = line({
      format: "cr-coalition/1",
      decision,
      output,
      unit: a.o.unit,
      endpoints: [a.stamp, b.stamp],
      factors,
      values: vals.map(String),
      effects: effects(vals, factors.length),
    });
    requireThat(result.length <= 65536, "too_large");
    return result;
  }
  async function verify(q, raw) {
    // Never parse the untrusted certificate. Compare its complete original bytes.
    const supplied = typeof raw === "string" ? text.encode(raw) : raw;
    requireThat(
      supplied instanceof Uint8Array && supplied.length <= 65536,
      "certificate_size",
    );
    const copy = new Uint8Array(supplied);
    const input = Array.isArray(q) ? [...q] : q;
    const expected = text.encode(await calculate(input));
    if (
      copy.length !== expected.length ||
      !expected.every((c, i) => c === copy[i])
    )
      throw new Invalid("certificate_mismatch");
    return {
      format: "cr13-check/1",
      query_sha256: await digest(line(input)),
      certificate_sha256: await digest(expected),
      verified: true,
    };
  }
  async function reply(q) {
    try {
      return await calculate(q);
    } catch (e) {
      if (e instanceof Invalid) return line({ error: e.message });
      throw e;
    }
  }
  globalThis.CR13 = Object.freeze({
    calculate,
    verify,
    reply,
    line,
    digest,
    effects,
  });
})();
