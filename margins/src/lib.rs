//! Find the connected constant-output component containing a selected CR2 fact.
//! Only the selected input's value varies. All other versions and clocks are fixed.
#![forbid(unsafe_code)]
use chronorule_rules::{Outcome, Program};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

pub const MAX_VISITS: usize = 8192;
pub const MAX_FRAME: usize = 1_048_576;
pub type Request = [String; 9];

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct Span(i128, i128);
impl Span {
    fn point(x: i128) -> Self {
        Self(x, x)
    }
    fn mul(self, r: Self, d: i128, mode: &str) -> Option<Self> {
        let candidates = [
            self.0.checked_mul(r.0)?,
            self.0.checked_mul(r.1)?,
            self.1.checked_mul(r.0)?,
            self.1.checked_mul(r.1)?,
        ];
        let scale = |v: i128| {
            let q = v.div_euclid(d);
            let twice = 2 * v.rem_euclid(d);
            let up = mode != "floor"
                && (twice > d || (twice == d && if mode == "even" { q % 2 != 0 } else { v > 0 }));
            if up { q + 1 } else { q }
        };
        Some(Self(
            scale(*candidates.iter().min()?),
            scale(*candidates.iter().max()?),
        ))
    }
}

enum Step<'a> {
    Vary,
    Fixed(i128),
    Add(usize, usize),
    Sub(usize, usize),
    Min(usize, usize),
    Max(usize, usize),
    Mul(usize, usize, i128, &'a str),
    Choose(usize, usize, usize, usize),
}

struct Plan<'a> {
    steps: Vec<Step<'a>>,
    target: usize,
    base: i128,
    x: i128,
}

fn field<'a>(v: &'a Value, k: &str) -> Outcome<&'a str> {
    v[k].as_str().ok_or("trace")
}
fn scalar(v: &Value, k: &str) -> Outcome<i128> {
    field(v, k)?.parse().map_err(|_| "trace")
}

impl<'a> Plan<'a> {
    // Constructed exclusively from a fresh, validated CR2 run. Client claims never enter here.
    fn new(rec: &'a Value, input: &str, output: &str) -> Outcome<Self> {
        let nodes = rec["nodes"].as_array().ok_or("trace")?;
        let outputs = rec["outputs"].as_array().ok_or("trace")?;
        let mut steps = Vec::new();
        let mut ids = BTreeMap::new();
        let mut x = None;
        for node in nodes {
            let name = field(node, "id")?;
            let arg = |i: usize| -> Outcome<usize> {
                ids.get(node["args"][i].as_str().ok_or("trace")?)
                    .copied()
                    .ok_or("trace")
            };
            let step = match field(node, "op")? {
                "input" if name == input => {
                    x = Some(scalar(node, "value")?);
                    Step::Vary
                }
                "input" | "const" => Step::Fixed(scalar(node, "value")?),
                "add" => Step::Add(arg(0)?, arg(1)?),
                "sub" => Step::Sub(arg(0)?, arg(1)?),
                "min" => Step::Min(arg(0)?, arg(1)?),
                "max" => Step::Max(arg(0)?, arg(1)?),
                "mul" => Step::Mul(
                    arg(0)?,
                    arg(1)?,
                    scalar(node, "divisor")?,
                    field(node, "round")?,
                ),
                "choose_ge" => Step::Choose(arg(0)?, arg(1)?, arg(2)?, arg(3)?),
                _ => return Err("trace"),
            };
            ids.insert(name, steps.len());
            steps.push(step);
        }
        if !outputs.iter().any(|o| o["id"] == output) {
            return Err("unknown_output");
        }
        let target = *ids.get(output).ok_or("trace")?;
        Ok(Self {
            steps,
            target,
            base: scalar(&nodes[target], "value")?,
            x: x.ok_or("unknown_input")?,
        })
    }

    // None means possible overflow. Refine before making a statement.
    fn enclose(&self, domain: Span) -> Option<Span> {
        let mut v = [Span(0, 0); 64];
        for (i, step) in self.steps.iter().enumerate() {
            use Step::*;
            v[i] = match *step {
                Vary => domain,
                Fixed(x) => Span::point(x),
                Add(a, b) => Span(v[a].0.checked_add(v[b].0)?, v[a].1.checked_add(v[b].1)?),
                Sub(a, b) => Span(v[a].0.checked_sub(v[b].1)?, v[a].1.checked_sub(v[b].0)?),
                Min(a, b) => Span(v[a].0.min(v[b].0), v[a].1.min(v[b].1)),
                Max(a, b) => Span(v[a].0.max(v[b].0), v[a].1.max(v[b].1)),
                Mul(a, b, d, mode) => v[a].mul(v[b], d, mode)?,
                Choose(a, b, t, _) if v[a].0 >= v[b].1 => v[t],
                Choose(a, b, _, f) if v[a].1 < v[b].0 => v[f],
                Choose(_, _, t, f) => Span(v[t].0.min(v[f].0), v[t].1.max(v[f].1)),
            };
        }
        Some(v[self.target])
    }

    fn nearest(&self, limit: i128) -> Outcome<(i128, Value)> {
        if self.x == limit {
            return Ok((limit, Value::Null));
        }
        let up = limit > self.x;
        let mut todo = vec![if up {
            Span(self.x + 1, limit)
        } else {
            Span(limit, self.x - 1)
        }];
        let mut count = 0;
        while let Some(span @ Span(lo, hi)) = todo.pop() {
            count += 1;
            if count > MAX_VISITS {
                return Err("inconclusive");
            }
            let bound = self.enclose(span);
            if bound == Some(Span::point(self.base)) {
                continue;
            }
            if lo == hi {
                let y = bound.ok_or("domain_overflow")?.0;
                let edge = if up { lo - 1 } else { lo + 1 };
                return Ok((edge, json!({"x":lo.to_string(),"y":y.to_string()})));
            }
            let mid = lo + (hi - lo) / 2;
            let halves = [Span(lo, mid), Span(mid + 1, hi)];
            let near = usize::from(!up);
            todo.push(halves[1 - near]);
            todo.push(halves[near]);
        }
        Ok((limit, Value::Null))
    }
}
fn natural(s: &str) -> Outcome<i128> {
    let x = s.parse::<i128>().map_err(|_| "domain")?;
    if x < 0 || x.to_string() != s {
        return Err("domain");
    }
    Ok(x)
}

/// Arguments in order: program, ledger, decision, on, cut, input, output, min, max.
pub fn certify([spec, csv, id, on, cut, input, output, lo, hi]: [&str; 9]) -> Outcome<Vec<u8>> {
    let (a, b) = (natural(lo)?, natural(hi)?);
    let receipt = Program::compile(spec)?.run(csv, id, on, cut)?;
    let digest = format!("{:x}", Sha256::digest(&receipt));
    let rec: Value = serde_json::from_slice(&receipt).map_err(|_| "trace")?;
    let plan = Plan::new(&rec, input, output)?;
    if !(a..=b).contains(&plan.x) {
        return Err("domain");
    }
    if plan.enclose(Span::point(plan.x)) != Some(Span::point(plan.base)) {
        return Err("trace");
    }
    let (left, below) = plan.nearest(a)?;
    let (right, above) = plan.nearest(b)?;
    let cert = json!({"format":"cr-margin/1","receipt_sha256":digest,"input":input,"output":output,
        "domain":[lo,hi],"x":plan.x.to_string(),"y":plan.base.to_string(),
        "stable":[left.to_string(),right.to_string()],"below":below,"above":above});
    Ok((cert.to_string() + "\n").into_bytes())
}
pub fn verify(query: [&str; 9], claim: &[u8]) -> Outcome<()> {
    if claim.len() > 4096 || certify(query)? != claim {
        return Err("certificate_mismatch");
    }
    Ok(())
}
