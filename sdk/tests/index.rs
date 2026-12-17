use chronorule_registry::Registry;
use chronorule_sdk::{Engine, MAX_ROWS, Query};
const SPEC: &str = include_str!("../../registry/examples/award.crp");
const CSV: &str = include_str!("../../registry/examples/award.csv");
const EXPECTED: &[u8] = include_bytes!("../../registry/examples/award.json");
const QUERY: Query = Query {
    csv: CSV,
    id: "demo",
    on: "2026-02-15",
    cut: "2026-03-03",
};

#[test]
fn frozen_receipt_and_tampering() {
    let e = Engine::compile(SPEC).unwrap();
    e.verify(QUERY, EXPECTED).unwrap();
    assert_eq!(e.verify(QUERY, &EXPECTED[1..]), Err("receipt_mismatch"));
    assert_eq!(
        e.changes().unwrap(),
        include_bytes!("../../registry/examples/changes.json")
    );
}
#[test]
fn batch_preserves_slots_and_duplicates() {
    let e = Engine::compile(SPEC).unwrap();
    let bad = Query {
        cut: "bad",
        ..QUERY
    };
    let second = Query {
        cut: "2026-02-01",
        ..QUERY
    };
    let result = e.batch(&[QUERY, bad, second, QUERY]).unwrap();
    assert_eq!(
        result,
        [
            Ok(EXPECTED.to_vec()),
            Err("invalid_day"),
            e.run(second),
            Ok(EXPECTED.to_vec())
        ]
    );
    assert!(e.batch(&[]).unwrap().is_empty());
    assert_eq!(e.batch(&[QUERY; MAX_ROWS + 1]).unwrap_err(), "batch_limit");
    assert_eq!(e.request(b"[{}]"), Err("request_format"));
    assert_eq!(e.request(b"[]").unwrap(), b"[]");
    let large = "x".repeat(524288);
    let cases = vec![
        Query {
            csv: &large,
            ..QUERY
        };
        9
    ];
    assert_eq!(e.batch(&cases).unwrap_err(), "request_limit");
}
#[test]
fn append_changes_identity_not_history() {
    let a = Engine::compile(SPEC.split("edition E3").next().unwrap()).unwrap();
    let b = Engine::compile(SPEC).unwrap();
    assert_ne!(a.digest(), b.digest());
    assert_eq!(a.run(QUERY), b.run(QUERY));
    let late = Query {
        cut: "2026-04-01",
        ..QUERY
    };
    assert_ne!(a.run(late), b.run(late));
}
#[test]
fn many_readers_are_isolated() {
    let e = Engine::compile(SPEC).unwrap();
    std::thread::scope(|scope| {
        for i in 0..8 {
            let engine = &e;
            scope.spawn(move || {
                let csv = CSV.replace("10000", &(10000 + i).to_string());
                let q = Query { csv: &csv, ..QUERY };
                let reference = Registry::parse(SPEC).unwrap().run(&csv, q.id, q.on, q.cut);
                for _ in 0..40 {
                    assert_eq!(engine.run(q), reference);
                }
            });
        }
    });
}
#[test]
fn exhaustive_calendar_parity() {
    let days = [
        "2024-02-27",
        "2024-02-28",
        "2024-02-29",
        "2024-03-01",
        "2024-03-02",
    ];
    let ledger = CSV.replace("2026-01-01", "2024-02-28");
    let mut checked = 0;
    for a in 1..27 {
        for b in 1..27 {
            let mut text = String::from("registry test p\n");
            for (name, at, mut code) in [("A", days[1], a), ("B", days[3], b)] {
                text += &format!("edition {name} {at} test\n");
                for i in 1..4 {
                    let rev = code % 3;
                    code /= 3;
                    if rev != 0 {
                        text += &format!(
                            "node p v{rev} {} {}\nrule p\ninput quantity count\nconst bonus count {rev}\nadd out quantity bonus\nemit out\nend\n",
                            days[i],
                            days[i + 1]
                        );
                    }
                }
            }
            let baseline = Registry::parse(&text).unwrap();
            let indexed = Engine::compile(&text).unwrap();
            for cut in days {
                for on in days {
                    let q = Query {
                        csv: &ledger,
                        id: "cal",
                        on,
                        cut,
                    };
                    assert_eq!(
                        indexed.run(q),
                        baseline.run(&ledger, q.id, q.on, q.cut),
                        "calendar {a} {b} {on} {cut}"
                    );
                    checked += 1;
                }
            }
        }
    }
    assert_eq!(checked, 16900);
}
#[test]
fn large_schedule_and_open_end() {
    let mut text = "registry long p\n".to_string();
    for i in 0..128 {
        let y = 1800 + i;
        text += &format!(
            "edition e{i} {y}-01-01 demo\nnode p v 1800-01-01 -\nrule p\ninput quantity count\nemit quantity\nend\n"
        );
    }
    let plan = Engine::compile(&text).unwrap();
    assert_eq!(plan.info()["editions"], 128);
    let reference = Registry::parse(&text).unwrap();
    let csv = CSV.replace("2026-01-01", "1800-01-01");
    for i in 1799..1930 {
        let cut = format!("{i}-01-01");
        let q = Query {
            csv: &csv,
            on: "9999-12-31",
            cut: &cut,
            id: "max",
        };
        assert_eq!(plan.run(q), reference.run(q.csv, q.id, q.on, q.cut));
    }
}
