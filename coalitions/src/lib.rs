//! Exact two-endpoint counterfactuals. Only verified registry executions provide values.
#![deny(unsafe_code)]
mod effects;
#[cfg(target_arch = "wasm32")]
#[allow(unsafe_code)]
mod wasm;

use chronorule_registry::{Outcome, Registry};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

pub type Request = [String; 8];
pub const MAX_FRAME: usize = 1_048_576;
pub const MAX_FACTORS: usize = 8;
const HEADER: &str = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source\n";
const DAY: &str = "0001-01-01";
type Map = BTreeMap<String, String>;
struct Snapshot {
    digest: String,
    ports: Map,
    revisions: Map,
    links: BTreeMap<String, Value>,
    facts: Map,
    value: i128,
    unit: String,
    root: String,
}
fn string<'a>(item: &'a Value, key: &str) -> Outcome<&'a str> {
    item[key].as_str().ok_or("trace")
}
fn array<'a>(item: &'a Value, key: &str) -> Outcome<&'a [Value]> {
    item[key].as_array().map(Vec::as_slice).ok_or("trace")
}
fn output<'a>(v: &'a Value, key: &str) -> Outcome<(i128, &'a str)> {
    let entry = array(v, "outputs")?
        .iter()
        .find(|o| o["id"] == key)
        .ok_or("unknown_output")?;
    Ok((
        string(entry, "value")?.parse().map_err(|_| "trace")?,
        string(entry, "unit")?,
    ))
}
impl Snapshot {
    fn read(bytes: Vec<u8>, target: &str) -> Outcome<Self> {
        let v: Value = serde_json::from_slice(&bytes).map_err(|_| "trace")?;
        let (value, unit) = output(&v, target)?;
        let mut s = Self {
            digest: format!("{:x}", Sha256::digest(bytes)),
            root: string(&v, "root")?.into(),
            value,
            unit: unit.into(),
            ports: Map::new(),
            revisions: Map::new(),
            links: BTreeMap::new(),
            facts: Map::new(),
        };
        for entry in array(&v, "graph")? {
            let k = string(entry, "node")?;
            s.revisions
                .insert(k.into(), string(entry, "revision")?.into());
            s.links.insert(k.into(), entry["links"].clone());
            let rec = &entry["receipt"];
            for port in array(rec, "outputs")? {
                s.ports.insert(
                    format!("out/{}/{}", k, string(port, "id")?),
                    string(port, "unit")?.into(),
                );
            }
            for n in array(rec, "nodes")?.iter().filter(|n| n["op"] == "input") {
                let id = string(n, "id")?;
                let unit = string(n, "unit")?;
                s.ports.insert(format!("in/{k}/{id}"), unit.into());
                if entry["links"].get(id).is_none() {
                    s.ports.insert(format!("fact/{id}"), unit.into());
                    s.facts.insert(id.into(), string(n, "value")?.into());
                }
            }
        }
        Ok(s)
    }
}

// Copy bodies only after Registry::parse validated syntax, identity reuse and every graph.
// A node key and revision identify a unique program and import map across all editions.
fn bodies(spec: &str) -> Outcome<BTreeMap<(&str, &str), &str>> {
    let mut result = BTreeMap::new();
    let mut lines = spec.split_inclusive('\n');
    let mut offset = 0;
    while let Some(line) = lines.next() {
        offset += line.len();
        if let Some(s) = line.strip_prefix("node ") {
            let mut fields = s.split_ascii_whitespace();
            let key = fields.next().ok_or("trace")?;
            let rev = fields.next().ok_or("trace")?;
            let start = offset;
            for row in lines.by_ref() {
                offset += row.len();
                if row == "end\n" {
                    result.insert((key, rev), &spec[start..offset]);
                    break;
                }
            }
        }
    }
    Ok(result)
}

struct Design<'a> {
    bodies: BTreeMap<(&'a str, &'a str), &'a str>,
    a: Snapshot,
    b: Snapshot,
    bits: BTreeMap<String, usize>,
}

impl Design<'_> {
    fn cell(&self, mask: usize, target: &str) -> Outcome<i128> {
        let select = |id: &str| {
            if self.bits.get(id).is_some_and(|bit| mask & bit != 0) {
                &self.b
            } else {
                &self.a
            }
        };
        let mut text = format!(
            "registry mixed {}\nedition M {DAY} hypothetical\n",
            self.a.root
        );
        for k in self.a.revisions.keys() {
            let picked = select(&format!("rule/{k}"));
            let rev = &picked.revisions[k];
            let block = self
                .bodies
                .get(&(k.as_str(), rev.as_str()))
                .ok_or("trace")?;
            text += &format!("node {k} {rev} {DAY} -\n{block}");
        }
        let mut csv = HEADER.to_owned();
        for (i, k) in self.a.facts.keys().enumerate() {
            let id = format!("fact/{k}");
            let value = &select(&id).facts[k];
            let unit = &self.a.ports[&id];
            csv += &format!("f{i},{k},{DAY},,{DAY},,{value},{unit},hypothetical\n");
        }
        let raw = Registry::parse(&text)?.run(&csv, "mixed", DAY, DAY)?;
        let rec: Value = serde_json::from_slice(&raw).map_err(|_| "trace")?;
        Ok(output(&rec, target)?.0)
    }
}

/// Input: policy, ledger, decision id, on A, cut A, on B, cut B, output.
pub fn certify([spec, csv, id, on_a, cut_a, on_b, cut_b, target]: [&str; 8]) -> Outcome<Vec<u8>> {
    let reg = Registry::parse(spec)?;
    let a = Snapshot::read(reg.run(csv, id, on_a, cut_a)?, target)?;
    let b = Snapshot::read(reg.run(csv, id, on_b, cut_b)?, target)?;
    if cut_a > cut_b {
        return Err("cut_order");
    }
    if a.ports != b.ports || a.links != b.links || a.unit != b.unit {
        return Err("incompatible_graph");
    }
    let mut changes = BTreeMap::new();
    for (prefix, before, after) in [
        ("fact", &a.facts, &b.facts),
        ("rule", &a.revisions, &b.revisions),
    ] {
        for (k, old) in before {
            let new = after.get(k).ok_or("incompatible_graph")?;
            if old != new {
                let name = format!("{prefix}/{k}");
                changes.insert(
                    name.clone(),
                    json!({"id":name,"from":old,"to":new,"unit":a.ports.get(&name)}),
                );
            }
        }
    }
    let n = changes.len();
    if n > MAX_FACTORS {
        return Err("too_many_factors");
    }
    let design = Design {
        a,
        b,
        bodies: bodies(spec)?,
        bits: changes
            .keys()
            .enumerate()
            .map(|(i, k)| (k.clone(), 1 << i))
            .collect(),
    };
    let cells: Vec<i128> = (0..1 << n)
        .map(|mask| design.cell(mask, target))
        .collect::<Outcome<_>>()?;
    if cells[0] != design.a.value || cells.last() != Some(&design.b.value) {
        return Err("endpoint_mismatch");
    }
    let effects = effects::analyze(&cells, n)?;
    let claim = json!({"format":"cr-coalition/1","decision":id,"output":target,"unit":design.a.unit,
        "endpoints":[{"on":on_a,"cut":cut_a,"sha256":design.a.digest},{"on":on_b,"cut":cut_b,"sha256":design.b.digest}],
        "factors":changes.into_values().collect::<Vec<_>>(),
        "values":cells.iter().map(i128::to_string).collect::<Vec<_>>(),"effects":effects});
    Ok((claim.to_string() + "\n").into_bytes())
}
pub fn verify(req: [&str; 8], claim: &[u8]) -> Outcome<()> {
    if claim.len() > 65536 || certify(req)? != claim {
        return Err("certificate_mismatch");
    }
    Ok(())
}
