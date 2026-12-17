//! Immutable complete schedules, time-indexed dependency graphs and replay receipts.
#![deny(unsafe_code)]
use asof_contract::time_rules::Day;
pub use chronorule_rules::{DATA_LIMIT, Outcome};
use chronorule_rules::{HEADER, Program};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap as Map, BTreeSet as Set};
#[cfg(feature = "prepared")]
mod prepared;
#[cfg(feature = "prepared")]
pub use prepared::Prepared;
#[cfg(all(target_arch = "wasm32", not(feature = "prepared")))]
#[allow(unsafe_code)]
mod wasm;
pub const SPEC_LIMIT: usize = 131072;
pub const CLAIM_LIMIT: usize = 4194304;
type Ports<'a> = Map<&'a str, &'a str>;
type Edges<'a> = Map<&'a str, (&'a str, &'a str)>;
struct Rule<'a> {
    key: &'a str,
    rev: &'a str,
    start: &'a str,
    end: &'a str,
    links: Edges<'a>,
    inputs: Ports<'a>,
    outputs: Ports<'a>,
    program: Program<'a>,
}
struct Edition<'a> {
    name: &'a str,
    admitted: &'a str,
    source: &'a str,
    hash: String,
    rules: Vec<Rule<'a>>,
}
pub struct Registry<'a> {
    name: &'a str,
    root: &'a str,
    editions: Vec<Edition<'a>>,
}
fn day(s: &str) -> Outcome<()> {
    let parsed = s.parse::<Day>().map_err(|_| "invalid_day")?;
    if s != parsed.to_string() {
        return Err("invalid_day");
    }
    Ok(())
}
fn token(s: &str) -> Outcome<()> {
    if !(1..=64).contains(&s.len())
        || !s
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
    {
        return Err("invalid_token");
    }
    Ok(())
}
fn bytes(v: Value) -> Outcome<Vec<u8>> {
    let raw = (v.to_string() + "\n").into_bytes();
    if raw.len() > CLAIM_LIMIT {
        return Err("too_large");
    }
    Ok(raw)
}
impl<'a> Edition<'a> {
    fn points(&self) -> Set<&'a str> {
        self.rules
            .iter()
            .flat_map(|r| [r.start, r.end])
            .filter(|p| *p != "-")
            .collect()
    }
    fn graph(&self, on: &str, root: &str) -> Outcome<Vec<&Rule<'a>>> {
        let mut active = Map::new();
        for r in &self.rules {
            if r.start <= on && (r.end == "-" || on < r.end) && active.insert(r.key, r).is_some() {
                return Err("overlap");
            }
        }
        if active.len() > 32 {
            return Err("too_many_nodes");
        }
        if active.is_empty() {
            return Ok(vec![]);
        }
        fn visit<'a, 'b>(
            key: &str,
            active: &Map<&'a str, &'b Rule<'a>>,
            seen: &mut Set<&'a str>,
            stack: &mut Set<&'a str>,
            order: &mut Vec<&'b Rule<'a>>,
        ) -> Outcome<()> {
            if seen.contains(key) {
                return Ok(());
            }
            let r = *active.get(key).ok_or("missing_node")?;
            if !stack.insert(r.key) {
                return Err("cycle");
            }
            for (alias, (dep, out)) in &r.links {
                visit(dep, active, seen, stack, order)?;
                if active[dep].outputs.get(out).ok_or("missing_output")? != &r.inputs[alias] {
                    return Err("unit_mismatch");
                }
            }
            stack.remove(key);
            seen.insert(r.key);
            order.push(r);
            Ok(())
        }
        let mut order = Vec::new();
        visit(root, &active, &mut Set::new(), &mut Set::new(), &mut order)?;
        if order.len() != active.len() {
            return Err("orphan");
        }
        let mut schema = Map::new();
        let mut aliases = Set::new();
        for r in &order {
            for (&k, &u) in &r.inputs {
                if r.links.contains_key(k) {
                    aliases.insert(k);
                } else if schema.insert(k, u).is_some_and(|v| v != u) {
                    return Err("unit_mismatch");
                }
            }
        }
        if schema.keys().any(|k| aliases.contains(k)) {
            return Err("shadow");
        }
        Ok(order)
    }
    fn versions(&self, on: &str, root: &str) -> Outcome<Ports<'a>> {
        Ok(self
            .graph(on, root)?
            .iter()
            .map(|r| (r.key, r.rev))
            .collect())
    }
}
impl<'a> Registry<'a> {
    /// Strict canonical package syntax. Require a final LF so appending does not alter a prefix.
    pub fn parse(text: &'a str) -> Outcome<Self> {
        if text.len() > SPEC_LIMIT {
            return Err("too_large");
        }
        if !text.ends_with('\n')
            || !text.bytes().all(|b| b == 10 || (32..=126).contains(&b))
            || text
                .lines()
                .any(|s| s.is_empty() || s.trim() != s || s.contains("  "))
        {
            return Err("syntax");
        }
        let mut lines = text
            .split_inclusive('\n')
            .scan(0, |n, s| {
                let start = *n;
                *n += s.len();
                Some((start, s.trim_end()))
            })
            .peekable();
        let words = |s: &'a str| s.split(' ').collect::<Vec<_>>();
        let head = words(lines.next().ok_or("syntax")?.1);
        let ["registry", name, root] = head.as_slice() else {
            return Err("syntax");
        };
        let (name, root) = (*name, *root);
        token(name)?;
        token(root)?;
        let mut editions: Vec<Edition> = vec![];
        let mut ids = Set::new();
        let mut identities = Map::new();
        let mut total = 0;
        while let Some((_, line)) = lines.next() {
            let header = words(line);
            let ["edition", id, at, source] = header.as_slice() else {
                return Err("syntax");
            };
            token(id)?;
            token(source)?;
            day(at)?;
            if !ids.insert(*id) || editions.last().is_some_and(|e| e.admitted >= *at) {
                return Err("edition_order");
            }
            let mut rules = vec![];
            while lines.peek().is_some_and(|(_, s)| s.starts_with("node ")) {
                total += 1;
                if total > 128 {
                    return Err("too_many_rules");
                }
                let row = words(lines.next().ok_or("syntax")?.1);
                let ["node", key, rev, start, end] = row.as_slice() else {
                    return Err("syntax");
                };
                token(key)?;
                token(rev)?;
                day(start)?;
                if *end != "-" {
                    day(end)?;
                    if start >= end {
                        return Err("invalid_interval");
                    }
                }
                let mut links = Edges::new();
                while lines.peek().is_some_and(|(_, s)| s.starts_with("use ")) {
                    let edge = words(lines.next().ok_or("syntax")?.1);
                    let ["use", alias, dep, out] = edge.as_slice() else {
                        return Err("syntax");
                    };
                    if links.insert(*alias, (*dep, *out)).is_some() {
                        return Err("duplicate_link");
                    }
                }
                let begin = lines.peek().ok_or("syntax")?.0;
                let stop = lines.by_ref().find(|(_, s)| *s == "end").ok_or("syntax")?.0;
                let spec = &text[begin..stop];
                let program = Program::compile(spec)?;
                let (inputs, outputs) = program.ports();
                if links.keys().any(|k| !inputs.contains_key(k)) {
                    return Err("unknown_link");
                }
                if identities
                    .insert((*key, *rev), (spec, links.clone()))
                    .is_some_and(|(old, l)| old != spec || l != links)
                {
                    return Err("revision_reused");
                }
                rules.push(Rule {
                    key,
                    rev,
                    start,
                    end,
                    links,
                    inputs,
                    outputs,
                    program,
                })
            }
            if rules.is_empty() {
                return Err("empty_edition");
            }
            let hash = format!(
                "{:x}",
                Sha256::digest(&text.as_bytes()[..lines.peek().map_or(text.len(), |l| l.0)])
            );
            let ed = Edition {
                name: id,
                admitted: at,
                source,
                hash,
                rules,
            };
            for p in ed.points() {
                ed.graph(p, root)?;
            }
            editions.push(ed)
        }
        if editions.is_empty() {
            return Err("no_edition");
        }
        Ok(Self {
            name,
            root,
            editions,
        })
    }
    pub fn changes(&self) -> Outcome<Vec<u8>> {
        let mut changes = vec![];
        for pair in self.editions.windows(2) {
            let (a, b) = (&pair[0], &pair[1]);
            let mut points = a.points();
            points.extend(b.points());
            points.retain(|p| *p < b.admitted);
            points.insert(b.admitted);
            let dates = points.into_iter().collect::<Vec<_>>();
            for bounds in dates.windows(2) {
                let old = a.versions(bounds[0], self.root)?;
                let new = b.versions(bounds[0], self.root)?;
                if old == new {
                    continue;
                }
                let kind = if old.is_empty() {
                    "added"
                } else if new.is_empty() {
                    "withdrawn"
                } else if old[self.root] != new[self.root] {
                    "direct"
                } else {
                    "upstream"
                };
                changes.push(json!({"from":a.name,"to":b.name,"admitted":b.admitted,"valid":bounds,"kind":kind,"before":old,"after":new}))
            }
        }
        bytes(json!({"format":"cr-changes/1","registry":self.name,"changes":changes}))
    }
    pub fn run(&self, csv: &str, id: &str, on: &str, cut: &str) -> Outcome<Vec<u8>> {
        day(on)?;
        day(cut)?;
        token(id)?;
        let ed = self
            .editions
            .iter()
            .rev()
            .find(|e| e.admitted <= cut)
            .ok_or("no_edition")?;
        let order = ed.graph(on, self.root)?;
        if order.is_empty() {
            return Err("no_rule");
        }
        let external: Set<_> = order
            .iter()
            .flat_map(|r| {
                r.inputs
                    .keys()
                    .filter(|k| !r.links.contains_key(*k))
                    .copied()
            })
            .collect();
        self.execute(ed, order, &external, (csv, id, on, cut))
    }
    fn execute<'r>(
        &'r self,
        ed: &Edition<'a>,
        order: impl IntoIterator<Item = &'r Rule<'a>>,
        external: &Set<&str>,
        query: (&str, &str, &str, &str),
    ) -> Outcome<Vec<u8>> {
        let (csv, id, on, cut) = query;
        if csv.len() > DATA_LIMIT {
            return Err("too_large");
        }
        let mut lines = csv.lines();
        if lines.next() != Some(HEADER) {
            return Err("header");
        }
        let mut ids = Set::new();
        let mut raw = vec![];
        for (i, line) in lines.enumerate() {
            if i >= 1024 {
                return Err("too_many_rows");
            }
            if line.len() > 320 || !line.is_ascii() || line.contains(['\r', '\0']) {
                return Err("row_format");
            }
            let f = line.split(',').collect::<Vec<_>>();
            if f.len() != 9 {
                return Err("row_format");
            }
            day(f[4])?;
            if f[4] > cut {
                continue;
            }
            if !external.contains(f[1]) || f[0].starts_with("link.") {
                return Err("unknown_key");
            }
            if !ids.insert(f[0]) {
                return Err("duplicate_id");
            }
            raw.push((f[1], line))
        }
        let mut results = Map::new();
        let mut graph = vec![];
        for r in order {
            let mut data = format!("{HEADER}\n");
            for (key, line) in &raw {
                if r.inputs.contains_key(*key) {
                    data += line;
                    data.push('\n')
                }
            }
            for (alias, (dep, out)) in &r.links {
                let (value, unit) = results
                    .get(&(*dep, (*out).to_owned()))
                    .ok_or("missing_output")?;
                data += &format!("link.{alias},{alias},{on},,{cut},,{value},{unit},{dep}\n");
            }
            let receipt: Value = serde_json::from_slice(&r.program.run(&data, id, on, cut)?)
                .map_err(|_| "receipt")?;
            graph.push(json!({"node":r.key,"revision":r.rev,"valid":[r.start,r.end],"links":r.links,"receipt":receipt}));
            for entry in receipt["outputs"].as_array().ok_or("receipt")? {
                results.insert(
                    (r.key, entry["id"].as_str().ok_or("receipt")?.to_owned()),
                    (
                        entry["value"].as_str().ok_or("receipt")?.to_owned(),
                        entry["unit"].as_str().ok_or("receipt")?.to_owned(),
                    ),
                );
            }
        }
        let outputs = &graph.last().ok_or("no_rule")?["receipt"]["outputs"];
        bytes(
            json!({"format":"cr-registry/1","engine":env!("CARGO_PKG_VERSION"),"decision":id,"on":on,"cut":cut,"registry":self.name,"root":self.root,"edition":ed.name,"admitted":ed.admitted,"source":ed.source,"prefix_sha256":ed.hash,"graph":graph,"outputs":outputs}),
        )
    }
    pub fn verify(&self, csv: &str, id: &str, on: &str, cut: &str, claim: &[u8]) -> Outcome<()> {
        if claim.len() > CLAIM_LIMIT {
            return Err("too_large");
        }
        if self.run(csv, id, on, cut)? != claim {
            return Err("receipt_mismatch");
        }
        Ok(())
    }
}
