//! Narrow ASCII interchange profile over asof-contract 0.4.0.
use asof_contract::time_rules::Catalog;
pub use asof_contract::time_rules::Day;
use chronorule_core::{Basis, Evaluation, Rate, evaluate};
use std::collections::BTreeMap;

pub const HEADER: &str = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source";
pub const MAX_BYTES: usize = 524_288;
pub const MAX_ROWS: usize = 1024;
pub type Outcome<T> = Result<T, &'static str>;

pub fn day(s: &str) -> Outcome<Day> {
    s.parse().map_err(|_| "invalid_day")
}
pub fn token(s: &str) -> bool {
    (1..=64).contains(&s.len())
        && s.bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_.-".contains(&c))
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Selected {
    pub id: String,
    pub source: String,
    pub value: i128,
    pub unit: String,
}
#[derive(Debug)]
pub struct Replay {
    on: Day,
    cut: Day,
    prefix: String,
    rate: Selected,
    basis: Selected,
    eval: Evaluation,
}

impl Replay {
    pub fn prefix(&self) -> &str {
        &self.prefix
    }
    pub fn rate(&self) -> &Selected {
        &self.rate
    }
    pub fn basis(&self) -> &Selected {
        &self.basis
    }
    pub fn eval(&self) -> Evaluation {
        self.eval
    }
    pub fn on(&self) -> Day {
        self.on
    }
    pub fn cut(&self) -> Day {
        self.cut
    }
}

fn validate_value(value: &str) -> Outcome<i128> {
    let n = value.parse::<i128>().map_err(|_| "invalid_value")?;
    if n < 0 || n.to_string() != value {
        return Err("invalid_value");
    }
    Ok(n)
}

// Row IDs are also the link from the library's Catalog back to source metadata.
// A later close must never change the serialization seen by an earlier reader.
struct Prepared<'a> {
    prefix: String,
    catalog: Option<Catalog>,
    rows: BTreeMap<&'a str, [&'a str; 9]>,
}

fn prepare(input: &str, cut: Day) -> Outcome<Prepared<'_>> {
    if input.len() > MAX_BYTES {
        return Err("too_large");
    }
    let mut lines = input.lines();
    if lines.next() != Some(HEADER) {
        return Err("header");
    }
    let mut rows = BTreeMap::new();
    for (i, line) in lines.enumerate() {
        if i >= MAX_ROWS {
            return Err("too_many_rows");
        }
        if line.len() > 320 || !line.is_ascii() {
            return Err("row_format");
        }
        let mut fields: [&str; 9] = line
            .split(',')
            .collect::<Vec<_>>()
            .try_into()
            .map_err(|_| "row_format")?;
        let [id, key, vf, vu, kf, ku, value, unit, source] = fields;
        let known = day(kf)?;
        if known > cut {
            continue;
        }
        if !token(id) || !token(source) {
            return Err("invalid_token");
        }
        match key {
            "rate" if unit == "bps" => (),
            "basis" if unit == "credit" => (),
            "basis" | "rate" => return Err("unit_mismatch"),
            _ => return Err("unknown_key"),
        }
        let valid = day(vf)?;
        if !vu.is_empty() && day(vu)? <= valid {
            return Err("invalid_interval");
        }
        if !ku.is_empty() {
            let end = day(ku)?;
            if end <= known {
                return Err("invalid_interval");
            }
            if end > cut {
                fields[5] = ""
            }
        }
        validate_value(value)?;
        if rows.insert(id, fields).is_some() {
            return Err("duplicate_id");
        }
    }

    let mut prefix = format!("{HEADER}\n");
    let mut csv =
        String::from("key,valid_from,valid_until,known_from,known_until,value,unit,source\n");
    for fields in rows.values() {
        prefix.push_str(&fields.join(","));
        prefix.push('\n');
        csv.push_str(&fields[1..8].join(","));
        csv.push(',');
        csv.push_str(fields[0]);
        csv.push('\n');
    }
    let catalog = if rows.is_empty() {
        None
    } else {
        Some(Catalog::from_reader(csv.as_bytes()).map_err(|err| {
            if err.starts_with("overlapping ") {
                "overlap"
            } else {
                "catalog"
            }
        })?)
    };
    Ok(Prepared {
        prefix,
        catalog,
        rows,
    })
}

pub fn replay(input: &str, on: Day, cut: Day) -> Outcome<Replay> {
    let Prepared {
        prefix,
        catalog,
        rows,
    } = prepare(input, cut)?;
    let catalog = catalog.ok_or("missing_rate")?;
    let select = |key: &str, missing: &'static str| -> Outcome<Selected> {
        let rule = catalog.get(key, on, cut).ok_or(missing)?;
        let id = rule.source();
        let pair = rule.value_and_unit();
        Ok(Selected {
            id: id.into(),
            source: rows.get(id).ok_or("catalog")?[8].into(),
            value: validate_value(pair.value)?,
            unit: pair.unit.into(),
        })
    };
    let rate = select("rate", "missing_rate")?;
    let basis = select("basis", "missing_basis")?;
    let eval = evaluate(Rate(rate.value), Basis(basis.value)).map_err(|e| e.code())?;
    Ok(Replay {
        on,
        cut,
        prefix,
        rate,
        basis,
        eval,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    fn run(rows: &str) -> Outcome<Replay> {
        replay(
            &format!("{HEADER}\n{rows}"),
            day("2026-01-15")?,
            day("2026-02-10")?,
        )
    }
    #[test]
    fn future_closure_is_hidden() {
        let old = "a,rate,2026-01-01,,2026-01-01,,1000,bps,s\nb,basis,2026-01-01,,2026-01-02,,35,credit,t\n";
        let full = old.replace(",,1000", ",2026-03-03,1000")
            + "c,rate,2026-01-01,,2026-03-03,,1200,bps,s\n";
        let early = run(old).unwrap();
        assert_eq!(early.prefix, run(&full).unwrap().prefix);
        assert_eq!(early.eval.result, 4)
    }
    #[test]
    fn invalid_dates() {
        for s in ["0000-01-01", "2025-02-29", "2026-1-01", "2026-01-01T00:00"] {
            assert!(day(s).is_err())
        }
        assert!(day("2024-02-29").is_ok())
    }
    #[test]
    fn value_grammar() {
        for s in ["-0", "-2", "+1", "1.00", "02", "1e2", ""] {
            assert!(validate_value(s).is_err())
        }
    }
    #[test]
    fn overlap_rejected() {
        assert_eq!(
            run("a,rate,2026-01-01,,2026-01-01,,1,bps,s\nb,rate,2026-01-01,,2026-01-02,,2,bps,s")
                .unwrap_err(),
            "overlap"
        )
    }
}

/// Projecting the later prefix to the earlier cut must reproduce every earlier
/// row. This includes closed rows and versions outside the query's effective day.
pub fn check_lineage(a: &Replay, b: &Replay) -> Outcome<()> {
    if a.on != b.on || a.cut >= b.cut {
        return Err("invalid_comparison");
    }
    let prior = prepare(&b.prefix, a.cut).map_err(|_| "history_mismatch")?;
    if prior.prefix != a.prefix {
        return Err("history_mismatch");
    }
    Ok(())
}

/// A compact state at a knowledge boundary. Both identities survive gaps.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct State {
    pub from: Day,
    pub rate_id: Option<String>,
    pub basis_id: Option<String>,
    pub result: Outcome<i128>,
}
#[derive(Debug, PartialEq, Eq)]
pub struct Timeline {
    pub states: Vec<State>,
    pub prefix: String,
}

/// At one effective date the catalog guarantees disjoint knowledge intervals
/// per key. Sweep their endpoints once and apply both channels atomically.
#[derive(Default)]
struct Event<'a> {
    opens: [Option<&'a asof_contract::time_rules::Rule>; 2],
    closes: [bool; 2],
}

pub fn timeline(input: &str, on: Day, start: Day, through: Day) -> Outcome<Timeline> {
    if start > through {
        return Err("invalid_comparison");
    }
    let ledger = prepare(input, through)?;
    let mut events: BTreeMap<Day, Event<'_>> = BTreeMap::new();
    events.entry(start).or_default();
    if let Some(catalog) = &ledger.catalog {
        for (slot, key) in ["rate", "basis"].into_iter().enumerate() {
            for r in catalog.rules(key) {
                if !r.effective_on(on) || r.known_until().is_some_and(|end| end <= start) {
                    continue;
                }
                let admission = r.known_from().max(start);
                let entry = &mut events.entry(admission).or_default().opens[slot];
                if entry.replace(r).is_some() {
                    return Err("overlap");
                }
                if let Some(end) = r.known_until() {
                    events.entry(end).or_default().closes[slot] = true;
                }
            }
        }
    }
    let mut states = Vec::with_capacity(events.len());
    let mut live = [None, None];
    for (from, event) in events {
        for (i, current) in live.iter_mut().enumerate() {
            if event.closes[i] {
                *current = None
            }
            if let Some(new) = event.opens[i] {
                *current = Some(new)
            }
        }
        let [rate, basis] = live;
        let result = match (rate, basis) {
            (None, _) => Err("missing_rate"),
            (_, None) => Err("missing_basis"),
            (Some(r), Some(f)) => evaluate(
                Rate(validate_value(r.value_and_unit().value)?),
                Basis(validate_value(f.value_and_unit().value)?),
            )
            .map(|e| e.result)
            .map_err(|e| e.code()),
        };
        states.push(State {
            from,
            rate_id: rate.map(|r| r.source().into()),
            basis_id: basis.map(|f| f.source().into()),
            result,
        });
    }
    Ok(Timeline {
        states,
        prefix: ledger.prefix,
    })
}

#[cfg(test)]
mod comparison;

#[cfg(test)]
mod timeline_tests {
    use super::*;
    #[test]
    fn empty_initial_state() {
        let d = day("2026-01-01").unwrap();
        let h = timeline(HEADER, d, d, d).unwrap();
        assert_eq!(h.states[0].result, Err("missing_rate"));
        assert_eq!(h.states.len(), 1);
    }
    #[test]
    fn same_day_swap() {
        let x = day("2026-01-01").unwrap();
        let y = day("2026-01-02").unwrap();
        let input = format!(
            "{HEADER}\nold,rate,{x},,{x},{y},1000,bps,s\nf,basis,{x},,{x},{y},10000,credit,s\nnew,rate,{x},,{y},,1250,bps,t\ng,basis,{x},,{y},,8000,credit,t\n"
        );
        let h = timeline(&input, x, x, y).unwrap();
        assert_eq!(h.states.len(), 2);
        assert_eq!(h.states[0].result, Ok(1000));
        assert_eq!(h.states[1].result, Ok(1000));
        assert_eq!(h.states[1].rate_id.as_deref(), Some("new"));
        assert_eq!(h.states[1].basis_id.as_deref(), Some("g"));
        assert!(matches!(
            timeline(&input, x, y, x),
            Err("invalid_comparison")
        ));
    }
}
