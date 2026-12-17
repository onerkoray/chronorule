use chronorule_margins::{certify, verify};
use chronorule_rules::HEADER;
use serde_json::Value;

const DAY: &str = "2026-01-01";
fn example(body: &str, x: i128, hi: &str) -> [String; 9] {
    [
        format!("rule example\ninput x count\n{body}\nemit out\n"),
        format!("{HEADER}\na,x,{DAY},,{DAY},,{x},count,observed\n"),
        "demo".into(),
        DAY.into(),
        DAY.into(),
        "x".into(),
        "out".into(),
        "0".into(),
        hi.into(),
    ]
}
fn outcome(q: &[String; 9]) -> Result<Value, &'static str> {
    let args = q.each_ref().map(String::as_str);
    let mut claim = certify(args)?;
    verify(args, &claim)?;
    claim.pop();
    assert_eq!(verify(args, &claim), Err("certificate_mismatch"));
    Ok(serde_json::from_slice(&claim).unwrap())
}
#[test]
fn one_point_island() {
    let body = "const a count 900\nconst b count 901\nconst zero count 0\nchoose_ge flag x a a zero\nchoose_ge out x b zero flag";
    let hi = i128::MAX.to_string();
    let q = example(body, 1, &hi);
    assert_eq!(outcome(&q).unwrap()["above"]["x"], "900");
    let q = example(body, i128::MAX, &hi);
    assert_eq!(outcome(&q).unwrap()["below"]["x"], "900");
    let q = example(body, 900, &hi);
    assert_eq!(
        outcome(&q).unwrap()["stable"],
        serde_json::json!(["900", "900"])
    );
}
#[test]
fn never_certify_an_overflow() {
    let body = "const a count 170141183460469231731687303715884105727\nadd hidden x a\nchoose_ge out a a a hidden";
    assert_eq!(outcome(&example(body, 0, "10")), Err("domain_overflow"));
    // A witness before a later overflow is sufficient.
    let body = "const a count 170141183460469231731687303715884105726\nadd out x a";
    assert_eq!(outcome(&example(body, 0, "10")).unwrap()["above"]["x"], "1");
}
#[test]
fn unresolved_dependency_budget() {
    assert_eq!(
        outcome(&example("sub out x x", 0, "5000")),
        Err("inconclusive")
    );
    assert!(outcome(&example("sub out x x", 0, "32")).unwrap()["above"].is_null());
}
#[test]
fn ports_and_domain() {
    let mut q = example("max out x x", 2, "2");
    assert!(outcome(&q).unwrap()["above"].is_null());
    for invalid in [
        "1",
        "-1",
        "02",
        "+2",
        "170141183460469231731687303715884105728",
    ] {
        q[8] = invalid.into();
        assert_eq!(outcome(&q), Err("domain"));
    }
    q[8] = "3".into();
    q[6] = "x".into();
    assert_eq!(outcome(&q), Err("unknown_output"));
    q[6] = "out".into();
    q[5] = "out".into();
    assert_eq!(outcome(&q), Err("unknown_input"));
}
#[test]
fn later_disclosure_does_not_change_margin() {
    let mut q = example("max out x x", 1, "7");
    let original = outcome(&q);
    q[1] = q[1].replace(",,1,count", ",2026-01-02,1,count");
    q[1].push_str("b,x,2026-01-01,,2026-01-02,,4,count,new\n");
    assert_eq!(outcome(&q), original);
    q[4] = "2026-01-02".into();
    assert_eq!(outcome(&q).unwrap()["x"], "4");
}
