//! Line protocol used only by the property harness. Inputs are whitespace
//! separated signed i128 values. No parsing from the production ledger is reused.
use chronorule_core::{Basis, Error, Rate, compare, evaluate, round_even};
use std::io::{self, BufRead, Write};
fn text(r: Result<i128, Error>) -> String {
    r.map(|n| n.to_string())
        .unwrap_or_else(|e| e.code().to_owned())
}
fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line?;
        let values = line
            .split_whitespace()
            .map(|x| x.parse::<i128>())
            .collect::<Result<Vec<_>, _>>()
            .map_err(io::Error::other)?;
        match values.as_slice() {
            [0, n, d] => writeln!(out, "{}", text(round_even(*n, *d)))?,
            [1, r, f] => writeln!(
                out,
                "{}",
                text(evaluate(Rate(*r), Basis(*f)).map(|e| e.result))
            )?,
            [2, r, f, s, g] => match compare((Rate(*r), Basis(*f)), (Rate(*s), Basis(*g))) {
                Err(err) => writeln!(out, "{}", err.code())?,
                Ok(v) => {
                    let terms = v
                        .terms
                        .map(|t| format!("{} {} {}", t.rule, t.fact, t.interaction))
                        .unwrap_or_else(|| "unavailable".into());
                    writeln!(
                        out,
                        "{} {} {} {} {} {}",
                        v.earlier.result,
                        text(v.old_rule_new_fact),
                        text(v.new_rule_old_fact),
                        v.later.result,
                        v.delta,
                        terms
                    )?;
                }
            },
            _ => return Err(io::Error::other("bad test row")),
        }
    }
    out.flush()
}
