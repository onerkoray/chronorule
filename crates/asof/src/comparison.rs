//! Test-only alpha.2 scan preserved for paired comparison.
use super::*;
use std::collections::BTreeSet;
/// One catalog, queried only at distinct effective versions' admission or
/// withdrawal dates. Same-day changes are atomic, without transient states.
fn scan(input: &str, on: Day, start: Day, through: Day) -> Outcome<Timeline> {
    if start > through {
        return Err("invalid_comparison");
    }
    let ledger = prepare(input, through)?;
    let mut cuts = BTreeSet::from([start]);
    if let Some(catalog) = &ledger.catalog {
        for (_, rules) in catalog.groups() {
            for rule in rules.iter().filter(|r| r.effective_on(on)) {
                for d in [Some(rule.known_from()), rule.known_until()]
                    .into_iter()
                    .flatten()
                {
                    if d > start && d <= through {
                        cuts.insert(d);
                    }
                }
            }
        }
    }
    let mut states = Vec::with_capacity(cuts.len());
    for from in cuts {
        let find = |key| ledger.catalog.as_ref().and_then(|c| c.get(key, on, from));
        let (rate, basis) = (find("rate"), find("basis"));
        let result = match (rate, basis) {
            (None, _) => Err("missing_rate"),
            (_, None) => Err("missing_basis"),
            (Some(r), Some(b)) => evaluate(
                Rate(validate_value(r.value_and_unit().value)?),
                Basis(validate_value(b.value_and_unit().value)?),
            )
            .map(|x| x.result)
            .map_err(|e| e.code()),
        };
        states.push(State {
            from,
            rate_id: rate.map(|r| r.source().into()),
            basis_id: basis.map(|b| b.source().into()),
            result,
        });
    }
    Ok(Timeline {
        states,
        prefix: ledger.prefix,
    })
}

use std::{hint::black_box, time::Instant};

const ON: &str = "2010-01-01";

/// Fixed local generator. Seeds are failure IDs, never cryptographic material.
struct Generator(u64);
impl Generator {
    fn next(&mut self) -> usize {
        self.0 = self
            .0
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        (self.0 >> 32) as usize
    }
}
fn date_at(i: usize) -> String {
    format!("{}-01-01", 1900 + i)
}
fn d(i: usize) -> Day {
    day(&date_at(i)).unwrap()
}
fn ledger(rows: &[String]) -> String {
    format!("{HEADER}\n{}\n", rows.join("\n"))
}

#[test]
fn generated_histories_match_scan() {
    for seed in 0..1024u64 {
        let mut rng = Generator(seed);
        let mut rows = vec![];
        for (key, unit) in [("rate", "bps"), ("basis", "credit")] {
            let mut offset = rng.next() % 4;
            let count = 1 + rng.next() % 22;
            for i in 0..count {
                let start = date_at(offset);
                offset += 1 + rng.next() % 4;
                let end = if i + 1 == count && rng.next() % 2 == 0 {
                    String::new()
                } else {
                    date_at(offset)
                };
                offset += rng.next() % 3;
                let (vf, vu) = match rng.next() % 5 {
                    0 => ("1999-01-01", "2010-01-01"),
                    1 => ("2010-01-02", ""),
                    _ => ("2010-01-01", "2010-01-02"),
                };
                let value = [0, 1, 5, 1000, 5000, 10000, i128::MAX][rng.next() % 7];
                rows.push(format!(
                    "{key}{i},{key},{vf},{vu},{start},{end},{value},{unit},test"
                ));
            }
        }
        let on = day(ON).unwrap();
        let start = d(rng.next() % 40);
        let through = d(rng.next() % 56 + 40);
        let expected = scan(&ledger(&rows), on, start, through).unwrap();
        for i in (1..rows.len()).rev() {
            rows.swap(i, rng.next() % (i + 1));
        }
        let input = ledger(&rows);
        let actual = timeline(&input, on, start, through).unwrap();
        assert_eq!(actual, expected, "seed {seed}");
        let split = actual.states[rng.next() % actual.states.len()].from;
        let clipped = timeline(&input, on, split, through).unwrap();
        assert_eq!(
            clipped.states,
            actual
                .states
                .into_iter()
                .filter(|r| r.from >= split)
                .collect::<Vec<_>>(),
            "suffix seed {seed}"
        );
    }
}

fn workload(shape: &str, n: usize) -> String {
    let mut rows = Vec::with_capacity(n);
    for i in 0..n {
        let (key, unit) = if i % 2 == 0 {
            ("rate", "bps")
        } else {
            ("basis", "credit")
        };
        let j = i / 2;
        let (vf, vu, kf, ku) = match shape {
            "adjacent" => (ON.into(), String::new(), date_at(j), date_at(j + 1)),
            "gapped" => (ON.into(), String::new(), date_at(2 * j), date_at(2 * j + 1)),
            "sparse" => (date_at(j), date_at(j + 1), date_at(0), String::new()),
            _ => unreachable!(),
        };
        rows.push(format!(
            "v{i},{key},{vf},{vu},{kf},{ku},{},{unit},fixture",
            1000 + i
        ));
    }
    ledger(&rows)
}

type Method = fn(&str, Day, Day, Day) -> Outcome<Timeline>;
fn measure(f: Method, input: &str, query: (Day, Day, Day), batch: u32) -> u128 {
    let begin = Instant::now();
    for _ in 0..batch {
        black_box(f(black_box(input), query.0, query.1, query.2).unwrap());
    }
    begin.elapsed().as_nanos()
}

#[test]
#[ignore = "Run explicitly in release mode via scripts/benchmark.py"]
fn paired_timings() {
    assert!(!std::hint::black_box(cfg!(debug_assertions)));
    for shape in ["adjacent", "gapped", "sparse"] {
        for n in [16, 128, 512, 1024] {
            let input = workload(shape, n);
            let q = (day(ON).unwrap(), d(0), d(1100));
            let expected = scan(&input, q.0, q.1, q.2).unwrap();
            assert_eq!(expected, timeline(&input, q.0, q.1, q.2).unwrap());
            let count = expected.states.len();
            let batch = match n {
                16 => 36,
                128 => 9,
                512 => 3,
                _ => 2,
            };
            for _ in 0..3 {
                measure(scan, &input, q, batch);
                measure(timeline, &input, q, batch);
            }
            for pair in 0..24 {
                let (a, b, first) = if pair % 2 == 0 {
                    (
                        measure(scan, &input, q, batch),
                        measure(timeline, &input, q, batch),
                        "scan",
                    )
                } else {
                    let b = measure(timeline, &input, q, batch);
                    (measure(scan, &input, q, batch), b, "sweep")
                };
                println!("CRBENCH,{shape},{n},{count},{batch},{pair},{first},{a},{b}");
            }
        }
    }
}
