//! Compiled, loop-free rules over bitemporal integer observations.
#![deny(unsafe_code)]
use asof_contract::time_rules::{Catalog, Day};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

#[cfg(all(target_arch = "wasm32", not(feature = "embedded")))]
#[allow(unsafe_code)]
mod wasm;
pub const SPEC_LIMIT: usize = 8192;
pub const DATA_LIMIT: usize = 524288;
pub const CLAIM_LIMIT: usize = 131072;
pub const HEADER: &str = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source";
pub type Outcome<T> = Result<T, &'static str>;
fn digest(s: &str) -> String {
    format!("{:x}", Sha256::digest(s.as_bytes()))
}
fn token(s: &str) -> bool {
    (1..=64).contains(&s.len())
        && s.bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_.-".contains(&c))
}
fn symbol(s: &str) -> bool {
    (1..=32).contains(&s.len())
        && s.as_bytes()[0].is_ascii_lowercase()
        && s.bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'_')
}
fn date(s: &str) -> Outcome<Day> {
    s.parse().map_err(|_| "invalid_day")
}
fn number(s: &str) -> Outcome<i128> {
    let n: i128 = s.parse().map_err(|_| "invalid_value")?;
    if n < 0 || n.to_string() != s {
        return Err("invalid_value");
    }
    Ok(n)
}
fn unit(u: &str) -> Outcome<&str> {
    match u {
        "kac" | "dbu_per_ac" | "kbu" | "credit" | "bps" | "count" | "wh" | "watt" | "hour" => Ok(u),
        _ => Err("unknown_unit"),
    }
}
fn product_unit(a: &str, b: &str) -> Outcome<(&'static str, i128)> {
    match (a, b) {
        ("kac", "dbu_per_ac") | ("dbu_per_ac", "kac") => Ok(("kbu", 10)),
        ("credit", "bps") | ("bps", "credit") => Ok(("credit", 10000)),
        ("watt", "hour") | ("hour", "watt") => Ok(("wh", 1)),
        ("count", "bps") | ("bps", "count") => Ok(("count", 10000)),
        _ => Err("unit_mismatch"),
    }
}
fn rounded(x: i128, d: i128, mode: &str) -> i128 {
    let q = x / d;
    let r = x % d;
    if mode == "floor" {
        return x.div_euclid(d);
    }
    let twice = 2 * r.abs();
    if twice > d || (twice == d && (mode == "away" || q % 2 != 0)) {
        q + x.signum()
    } else {
        q
    }
}

#[derive(Debug)]
struct Node<'a> {
    op: &'a str,
    name: &'a str,
    unit: &'a str,
    args: Vec<usize>,
    literal: i128,
    divisor: i128,
    mode: &'a str,
}
#[derive(Debug)]
pub struct Program<'a> {
    name: &'a str,
    hash: String,
    nodes: Vec<Node<'a>>,
    outputs: Vec<usize>,
    inputs: BTreeMap<&'a str, &'a str>,
}

impl<'a> Program<'a> {
    #[cfg(feature = "embedded")]
    pub fn ports(&self) -> (BTreeMap<&'a str, &'a str>, BTreeMap<&'a str, &'a str>) {
        (
            self.inputs.clone(),
            self.outputs
                .iter()
                .map(|i| (self.nodes[*i].name, self.nodes[*i].unit))
                .collect(),
        )
    }
    pub fn compile(spec: &'a str) -> Outcome<Self> {
        if spec.len() > SPEC_LIMIT {
            return Err("too_large");
        }
        if !spec.is_ascii() {
            return Err("syntax");
        }
        let lines: Vec<Vec<&str>> = spec
            .lines()
            .map(|s| s.split_ascii_whitespace().collect())
            .collect();
        if lines.len() < 3 || lines.len() > 66 {
            return Err("program_size");
        }
        let ["rule", name] = lines[0].as_slice() else {
            return Err("syntax");
        };
        if !symbol(name) {
            return Err("invalid_name");
        }
        let mut nodes: Vec<Node> = Vec::new();
        let mut seen = BTreeMap::<&str, usize>::new();
        let mut inputs = BTreeMap::new();
        for words in &lines[1..lines.len() - 1] {
            if words.len() < 2 {
                return Err("syntax");
            }
            let (op, id) = (words[0], words[1]);
            if !symbol(id) {
                return Err("invalid_name");
            }
            if seen.contains_key(id) {
                return Err("duplicate_name");
            }
            let mut node = Node {
                op,
                name: id,
                unit: "",
                args: Vec::new(),
                literal: 0,
                divisor: 1,
                mode: "",
            };
            let lookup = |s: &str| seen.get(s).copied().ok_or("undefined");
            match words.as_slice() {
                ["input", _, u] => {
                    node.unit = unit(u)?;
                    inputs.insert(id, node.unit);
                }
                ["const", _, u, val] => {
                    node.unit = unit(u)?;
                    node.literal = number(val)?;
                }
                ["mul", _, x, y, m] => {
                    let (i, j) = (lookup(x)?, lookup(y)?);
                    (node.unit, node.divisor) = product_unit(nodes[i].unit, nodes[j].unit)?;
                    if !matches!(*m, "floor" | "even" | "away") {
                        return Err("rounding");
                    }
                    node.mode = m;
                    node.args = vec![i, j];
                }
                ["add" | "sub" | "min" | "max", _, x, y] => {
                    let (i, j) = (lookup(x)?, lookup(y)?);
                    if nodes[i].unit != nodes[j].unit {
                        return Err("unit_mismatch");
                    }
                    node.unit = nodes[i].unit;
                    node.args = vec![i, j];
                }
                ["choose_ge", _, x, y, t, f] => {
                    let (i, j, k, l) = (lookup(x)?, lookup(y)?, lookup(t)?, lookup(f)?);
                    if nodes[i].unit != nodes[j].unit || nodes[k].unit != nodes[l].unit {
                        return Err("unit_mismatch");
                    }
                    node.unit = nodes[k].unit;
                    node.args = vec![i, j, k, l];
                }
                _ => return Err("syntax"),
            }
            seen.insert(id, nodes.len());
            nodes.push(node);
        }
        let end = &lines[lines.len() - 1];
        if !(2..=9).contains(&end.len()) || end[0] != "emit" || inputs.is_empty() {
            return Err("outputs");
        }
        let outputs = end[1..]
            .iter()
            .map(|id| seen.get(id).copied().ok_or("undefined"))
            .collect::<Outcome<Vec<_>>>()?;
        let mut live: BTreeSet<_> = outputs.iter().copied().collect();
        if live.len() != outputs.len() {
            return Err("outputs");
        }
        for (i, n) in nodes.iter().enumerate().rev() {
            if !live.contains(&i) {
                return Err("unused");
            }
            live.extend(n.args.iter().copied());
        }
        let canonical = lines
            .iter()
            .map(|line| line.join(" ") + "\n")
            .collect::<String>();
        Ok(Self {
            name,
            hash: digest(&canonical),
            nodes,
            outputs,
            inputs,
        })
    }

    pub fn run(&self, csv: &str, id: &str, on: &str, cut: &str) -> Outcome<Vec<u8>> {
        if !token(id) {
            return Err("invalid_token");
        }
        let (on, cut) = (date(on)?, date(cut)?);
        let snapshot = Snapshot::new(csv, cut, &self.inputs)?;
        let mut trace = Vec::new();
        let mut vals = Vec::<i128>::new();
        for n in &self.nodes {
            let mut entry = json!({"id":n.name,"op":n.op,"unit":n.unit,"args":n.args.iter().map(|i|self.nodes[*i].name).collect::<Vec<_>>()});
            let v = |i: usize| vals[n.args[i]];
            let x = match n.op {
                "input" => {
                    let picked = snapshot
                        .catalog
                        .get(n.name, on, cut)
                        .ok_or("missing_input")?;
                    let fields = snapshot.rows.get(picked.source()).ok_or("catalog")?;
                    entry["version"] = json!(fields[0]);
                    entry["source"] = json!(fields[8]);
                    entry["valid"] = json!([fields[2], fields[3]]);
                    entry["known"] = json!([fields[4], fields[5]]);
                    number(fields[6])?
                }
                "const" => n.literal,
                "add" => v(0).checked_add(v(1)).ok_or("overflow")?,
                "sub" => v(0).checked_sub(v(1)).ok_or("overflow")?,
                "max" => v(0).max(v(1)),
                "min" => v(0).min(v(1)),
                "choose_ge" => {
                    let idx = if v(0) >= v(1) { 2 } else { 3 };
                    entry["selected"] = json!(self.nodes[n.args[idx]].name);
                    v(idx)
                }
                "mul" => {
                    let p = v(0).checked_mul(v(1)).ok_or("overflow")?;
                    entry["product"] = json!(p.to_string());
                    entry["divisor"] = json!(n.divisor.to_string());
                    entry["round"] = json!(n.mode);
                    rounded(p, n.divisor, n.mode)
                }
                _ => return Err("syntax"),
            };
            entry["value"] = json!(x.to_string());
            vals.push(x);
            trace.push(entry);
        }
        let outputs=self.outputs.iter().map(|i|json!({"id":self.nodes[*i].name,"unit":self.nodes[*i].unit,"value":vals[*i].to_string()})).collect::<Vec<_>>();
        let out = json!({"format":"cr2-preview/1","engine":env!("CARGO_PKG_VERSION"),"rule":self.name,"rule_sha256":self.hash,"snapshot_sha256":snapshot.hash,"decision":id,"on":on.to_string(),"cut":cut.to_string(),"nodes":trace,"outputs":outputs});
        let bytes = (out.to_string() + "\n").into_bytes();
        if bytes.len() > CLAIM_LIMIT {
            return Err("too_large");
        }
        Ok(bytes)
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

struct Snapshot<'a> {
    rows: BTreeMap<&'a str, [&'a str; 9]>,
    catalog: Catalog,
    hash: String,
}
impl<'a> Snapshot<'a> {
    fn new(csv: &'a str, cut: Day, schema: &BTreeMap<&str, &str>) -> Outcome<Self> {
        if csv.len() > DATA_LIMIT {
            return Err("too_large");
        }
        let mut lines = csv.lines();
        if lines.next() != Some(HEADER) {
            return Err("header");
        }
        let mut rows = BTreeMap::new();
        for (i, line) in lines.enumerate() {
            if i >= 1024 {
                return Err("too_many_rows");
            }
            if line.len() > 320 || !line.is_ascii() || line.contains(['\r', '\0']) {
                return Err("row_format");
            }
            let mut f: [&str; 9] = line
                .split(',')
                .collect::<Vec<_>>()
                .try_into()
                .map_err(|_| "row_format")?;
            let k = date(f[4])?;
            if k > cut {
                continue;
            }
            if !token(f[0]) || !token(f[8]) {
                return Err("invalid_token");
            }
            if *schema.get(f[1]).ok_or("unknown_key")? != f[7] {
                return Err("unit_mismatch");
            }
            let valid = date(f[2])?;
            if !f[3].is_empty() && date(f[3])? <= valid {
                return Err("invalid_interval");
            }
            if !f[5].is_empty() {
                let end = date(f[5])?;
                if end <= k {
                    return Err("invalid_interval");
                }
                if end > cut {
                    f[5] = ""
                }
            }
            number(f[6])?;
            if rows.insert(f[0], f).is_some() {
                return Err("duplicate_id");
            }
        }
        if rows.is_empty() {
            return Err("missing_input");
        }
        let mut snapshot = format!("{HEADER}\n");
        let mut source =
            String::from("key,valid_from,valid_until,known_from,known_until,value,unit,source\n");
        for f in rows.values() {
            snapshot += &f.join(",");
            snapshot.push('\n');
            source += &f[1..8].join(",");
            source.push(',');
            source += f[0];
            source.push('\n')
        }
        let catalog = Catalog::from_reader(source.as_bytes()).map_err(|e| {
            if e.starts_with("overlapping ") {
                "overlap"
            } else {
                "catalog"
            }
        })?;
        Ok(Self {
            hash: digest(&snapshot),
            rows,
            catalog,
        })
    }
}
