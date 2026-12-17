use chronorule_rules::{CLAIM_LIMIT, HEADER, Program};
use serde_json::{Value, json};
const SPEC: &str = include_str!("../examples/crop.rule");
const DATA: &str = include_str!("../examples/crop.csv");
const CLAIM: &[u8] = include_bytes!("../examples/crop.json");
const DATE: &str = "2022-07-01";
const CUT: &str = "2024-01-12";
fn exec(s: &str, raw: &str) -> Result<Vec<u8>, &'static str> {
    Program::compile(s)?.run(raw, "demo", DATE, CUT)
}
#[test]
fn fixture() {
    assert_eq!(exec(SPEC, DATA).unwrap(), CLAIM)
}
#[test]
fn equivalent_spacing() {
    assert_eq!(
        exec(
            &SPEC.replace(' ', "\t  ").replace('\n', "\r\n"),
            &DATA.replace('\n', "\r\n")
        )
        .unwrap(),
        CLAIM
    );
}
#[test]
fn changed_spec_same_value() {
    let altered = SPEC.replace("even", "floor");
    let claim = exec(&altered, DATA).unwrap();
    let obj = |v: &[u8]| serde_json::from_slice::<Value>(v).unwrap();
    assert_eq!(obj(CLAIM)["outputs"], obj(&claim)["outputs"]);
    assert_ne!(obj(CLAIM)["rule_sha256"], obj(&claim)["rule_sha256"]);
    assert_eq!(
        Program::compile(&altered)
            .unwrap()
            .verify(DATA, "demo", DATE, CUT, CLAIM),
        Err("receipt_mismatch")
    );
}
#[test]
fn date_boundaries() {
    let compiled = Program::compile(SPEC).unwrap();
    let r = |on, cut| compiled.run(DATA, "demo", on, cut);
    assert!(r("2022-01-01", "2023-01-12").is_ok());
    assert_eq!(r("2023-01-01", CUT), Err("missing_input"));
    assert_eq!(r(DATE, "2023-01-11"), Err("missing_input"));
    assert_eq!(r(DATE, "2023-02-29"), Err("invalid_day"));
    assert_eq!(r(DATE, CUT).unwrap(), CLAIM)
}
#[test]
fn no_future_leakage() {
    let compiled = Program::compile(SPEC).unwrap();
    let limited = DATA
        .lines()
        .take(4)
        .collect::<Vec<_>>()
        .join("\n")
        .replace("2024-01-12", "");
    let early = |raw: &str| compiled.run(raw, "demo", DATE, "2023-12-31").unwrap();
    assert_eq!(early(&limited), early(DATA));
    assert_eq!(
        early(&DATA.replace("4270381", "not_an_integer")),
        early(DATA)
    );
    assert_eq!(
        exec(SPEC, &DATA.replace("4270381", "not_an_integer")),
        Err("invalid_value")
    );
}
#[test]
fn tamper() {
    let compiled = Program::compile(SPEC).unwrap();
    let verify = |v: &[u8]| compiled.verify(DATA, "demo", DATE, CUT, v);
    assert_eq!(verify(CLAIM), Ok(()));
    assert_eq!(verify(&vec![0; CLAIM_LIMIT + 1]), Err("too_large"));
    let mut claim: Value = serde_json::from_slice(CLAIM).unwrap();
    claim["nodes"][2]["value"] = json!("42");
    let modified = claim.to_string() + "\n";
    assert_eq!(verify(modified.as_bytes()), Err("receipt_mismatch"))
}
#[test]
fn unit_contract() {
    for (a, b, err) in [
        (
            "mul production area yield even",
            "add production area yield",
            "unit_mismatch",
        ),
        ("even", "ceil", "rounding"),
        ("kac", "acres", "unknown_unit"),
        ("emit production remainder", "emit production", "unused"),
        ("input yield", "input area", "duplicate_name"),
        (
            "production area yield",
            "production area production",
            "undefined",
        ),
        (
            "emit production remainder",
            "emit remainder remainder",
            "outputs",
        ),
    ] {
        assert_eq!(exec(&SPEC.replace(a, b), DATA), Err(err))
    }
    assert_eq!(
        exec(SPEC, &DATA.replace("kbu", "kac")),
        Err("unit_mismatch")
    );
}
#[test]
fn bad_rows() {
    assert_eq!(
        exec(SPEC, &DATA.replace("a.cropan24", "a.cropan23")),
        Err("duplicate_id")
    );
    assert_eq!(
        exec(SPEC, &DATA.replace("2023-01-12,2024-01-12", "2023-01-12,")),
        Err("overlap")
    );
    assert_eq!(
        exec(SPEC, &DATA.replace("86174", "086174")),
        Err("invalid_value")
    );
    assert_eq!(
        exec(
            SPEC,
            &DATA.replace("2024-01-12,,86174", "2024-01-12,2024-01-12,86174")
        ),
        Err("invalid_interval")
    );
}
#[test]
fn limits() {
    assert_eq!(
        Program::compile(&"a".repeat(8193)).unwrap_err(),
        "too_large"
    );
    assert_eq!(exec(SPEC, &"x".repeat(524289)), Err("too_large"));
    let mut raw = format!("{HEADER}\n");
    for i in 0..1025 {
        raw += &format!("a{i},area,2022-01-01,,2025-01-01,,1,kac,a\n");
    }
    assert_eq!(exec(SPEC, &raw), Err("too_many_rows"))
}
#[test]
fn hard_overflow() {
    let max = i128::MAX.to_string();
    assert_eq!(exec(SPEC, &DATA.replace("86174", &max)), Err("overflow"));
    let q = "rule plus\ninput x count\nadd s x x\nemit s";
    assert_eq!(
        exec(
            q,
            &format!("{HEADER}\na,x,2022-01-01,,2022-01-01,,{max},count,s\n")
        ),
        Err("overflow")
    );
}
#[test]
fn signed_ties() {
    let spec = "rule change\ninput x count\nconst y count 0\nsub n y x\nconst b bps 5000\nmul v n b even\nemit v";
    let csv = format!("{HEADER}\na,x,2022-01-01,,2022-01-01,,5,count,s\n");
    for (mode, expected) in [("even", "-2"), ("floor", "-3"), ("away", "-3")] {
        let r: Value =
            serde_json::from_slice(&exec(&spec.replace("even", mode), &csv).unwrap()).unwrap();
        assert_eq!(r["outputs"][0]["value"], expected)
    }
}
#[test]
fn threshold_equal() {
    let spec = "rule branch\ninput x count\nconst t count 5\nconst a wh 1\nconst b wh 2\nchoose_ge k x t a b\nemit k";
    let csv = format!("{HEADER}\na,x,2022-01-01,,2022-01-01,,5,count,s\n");
    let r: Value = serde_json::from_slice(&exec(spec, &csv).unwrap()).unwrap();
    assert_eq!(r["nodes"][4]["selected"], "a")
}
