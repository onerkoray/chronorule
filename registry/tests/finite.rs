//! Exhaustive small-state oracle. No interval search or schedule merger in the oracle.
use chronorule_registry::Registry;
use chronorule_rules::{HEADER, Program};
use serde_json::Value;

const DAYS: [&str; 4] = ["2024-02-28", "2024-02-29", "2024-03-01", "2024-03-02"];
const CUTS: [&str; 5] = [
    "2024-02-27",
    "2024-02-28",
    "2024-02-29",
    "2024-03-01",
    "2024-03-02",
];
fn cells(n: u32) -> [u32; 3] {
    [n % 3, n / 3 % 3, n / 9]
}
fn edition(name: &str, at: &str, state: [u32; 3]) -> String {
    let mut text = format!("edition {name} {at} demo\n");
    for (i, v) in state.into_iter().enumerate() {
        if v != 0 {
            text += &format!(
                "node award v{v} {} {}\nrule award\ninput units count\nconst bonus count {v}\nadd total units bonus\nemit total\nend\n",
                DAYS[i],
                DAYS[i + 1]
            );
        }
    }
    text
}
#[test]
fn every_two_edition_calendar() {
    let csv = format!(
        "{HEADER}\na,units,2024-02-28,,2024-02-28,2024-02-29,10,count,test\nb,units,2024-02-28,,2024-02-29,,20,count,test\n"
    );
    let prefix_csv = format!("{HEADER}\na,units,2024-02-28,,2024-02-28,,10,count,test\n");
    let (mut runs, mut selected, mut changed) = (0, 0, 0);
    for x in 1..27 {
        let first = cells(x);
        let prefix = String::from("registry points award\n") + &edition("A", DAYS[0], first);
        let base = Registry::parse(&prefix).unwrap();
        for y in 1..27 {
            let second = cells(y);
            let text = prefix.clone() + &edition("B", DAYS[2], second);
            let r = Registry::parse(&text).unwrap();
            let events: Value = serde_json::from_slice(&r.changes().unwrap()).unwrap();
            let rows = events["changes"].as_array().unwrap();
            let mut i = 0;
            for d in 0..2 {
                if first[d] == second[d] {
                    continue;
                }
                let kind = match (first[d], second[d]) {
                    (0, _) => "added",
                    (_, 0) => "withdrawn",
                    _ => "direct",
                };
                assert_eq!(rows[i]["kind"], kind, "calendar {x} {y} day {d}");
                assert_eq!(rows[i]["valid"][0], DAYS[d]);
                assert_eq!(rows[i]["valid"][1], DAYS[d + 1]);
                i += 1;
            }
            assert_eq!(i, rows.len());
            changed += i;
            for (c, cut) in CUTS.into_iter().enumerate() {
                for (d, on) in DAYS[..3].iter().enumerate() {
                    let result = r.run(&csv, "test", on, cut);
                    runs += 1;
                    if c < 3 {
                        let ledger = if c < 2 { &prefix_csv } else { &csv };
                        assert_eq!(
                            result,
                            base.run(ledger, "test", on, cut),
                            "prefix {x} {y} {d} {c}"
                        );
                    }
                    let expected = if c < 3 { first[d] } else { second[d] };
                    if c == 0 {
                        assert_eq!(result, Err("no_edition"));
                        continue;
                    }
                    if expected == 0 {
                        assert_eq!(result, Err("no_rule"));
                        continue;
                    }
                    let receipt: Value = serde_json::from_slice(&result.unwrap()).unwrap();
                    let units = if c == 1 { 10 } else { 20 };
                    assert_eq!(receipt["edition"], if c < 3 { "A" } else { "B" });
                    assert_eq!(receipt["graph"][0]["revision"], format!("v{expected}"));
                    assert_eq!(
                        receipt["outputs"][0]["value"],
                        (expected + units).to_string()
                    );
                    selected += 1;
                }
            }
        }
    }
    assert_eq!(runs, 10140);
    println!("FINITE calendars=676 queries={runs} selected={selected} events={changed}");
}

#[test]
fn rounding_postconditions() {
    let mut probes = 0;
    for (unit, scale, divisor) in [
        ("count", "bps", 10_000i128),
        ("kac", "dbu_per_ac", 10),
        ("watt", "hour", 1),
    ] {
        for mode in ["floor", "away", "even"] {
            let spec = format!(
                "rule rounding\ninput left {unit}\ninput right {unit}\nsub net left right\nconst scale {scale} 1\nmul result net scale {mode}\nemit result\n"
            );
            let program = Program::compile(&spec).unwrap();
            for x in (-2 * divisor..=2 * divisor).chain([i128::MAX, -i128::MAX]) {
                let csv = format!(
                    "{HEADER}\na,left,2024-02-28,,2024-02-28,,{},{unit},test\nb,right,2024-02-28,,2024-02-28,,{},{unit},test\n",
                    x.max(0),
                    (-x).max(0)
                );
                let bytes = program.run(&csv, "r", DAYS[0], DAYS[0]).unwrap();
                let value: Value = serde_json::from_slice(&bytes).unwrap();
                let y: i128 = value["outputs"][0]["value"]
                    .as_str()
                    .unwrap()
                    .parse()
                    .unwrap();
                // Compute error without overflowing near the signed limits.
                let error = (x / divisor - y) * divisor + x % divisor;
                match mode {
                    "floor" => assert!((0..divisor).contains(&error)),
                    _ => {
                        assert!(2 * error.abs() <= divisor);
                        if 2 * error.abs() == divisor {
                            if mode == "even" {
                                assert_eq!(y % 2, 0)
                            } else {
                                assert_ne!(error.signum(), x.signum())
                            }
                        }
                    }
                }
                probes += 1;
            }
        }
    }
    println!("ROUND probes={probes}");
    assert_eq!(probes, 120159);
}
