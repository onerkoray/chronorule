use chronorule_registry::Registry;
use serde_json::Value;

const PKG: &str = include_str!("../examples/award.crp");
const CSV: &str = include_str!("../examples/award.csv");
fn value(on: &str, cut: &str) -> String {
    let data = Registry::parse(PKG)
        .unwrap()
        .run(CSV, "demo", on, cut)
        .unwrap();
    serde_json::from_slice::<Value>(&data).unwrap()["outputs"][0]["value"]
        .as_str()
        .unwrap()
        .to_string()
}
#[test]
fn cut_and_valid_edges() {
    assert_eq!(value("2026-01-15", "2026-03-02"), "1000");
    assert_eq!(value("2026-01-15", "2026-03-03"), "1200");
    assert_eq!(value("2026-02-28", "2026-04-01"), "1100");
    assert_eq!(value("2026-03-01", "2026-04-01"), "1000");
}
#[test]
fn future_editions_and_input_closures_are_hidden() {
    let first = PKG.split("edition E2").next().unwrap();
    let earlier = Registry::parse(first)
        .unwrap()
        .run(CSV, "a", "2026-01-15", "2026-02-28")
        .unwrap();
    let csv = CSV.replace("01,,10000", "01,2026-03-01,10000")
        + "q2,quantity,2026-01-01,,2026-03-01,,200,count,meter\n";
    Registry::parse(PKG)
        .unwrap()
        .verify(&csv, "a", "2026-01-15", "2026-02-28", &earlier)
        .unwrap();
}
#[test]
fn history_exact_partition() {
    let bytes = Registry::parse(PKG).unwrap().changes().unwrap();
    let v: Value = serde_json::from_slice(&bytes).unwrap();
    let c = v["changes"].as_array().unwrap();
    assert_eq!(c.len(), 3);
    assert_eq!(c[0]["kind"], "upstream");
    assert_eq!(
        c[0]["valid"],
        serde_json::json!(["2026-01-01", "2026-03-01"])
    );
    assert_eq!(c[2]["valid"][1], "2026-04-01");
}
#[test]
fn bad_edges_and_unstable_revisions() {
    for (a, b, e) in [
        ("rate1200", "rate1000", "revision_reused"),
        (
            "use earned gross credits",
            "use earned award total",
            "cycle",
        ),
        ("gross credits", "gross unknown", "missing_output"),
        ("gross credits", "absent credits", "missing_node"),
        ("2026-03-03", "2026-01-01", "edition_order"),
        ("2026-01-01 2026-03-01", "2026-01-01 2026-03-02", "overlap"),
        (
            "2026-01-01 2026-03-01",
            "2026-01-01 2026-02-28",
            "missing_node",
        ),
    ] {
        assert_eq!(Registry::parse(&PKG.replace(a, b)).err(), Some(e));
    }
}
#[test]
fn modified_claim_and_external_injection() {
    let p = Registry::parse(PKG).unwrap();
    let c = "2026-03-03";
    let d = "2026-02-15";
    let mut receipt = p.run(CSV, "a", d, c).unwrap();
    receipt.pop();
    assert_eq!(p.verify(CSV, "a", d, c, &receipt), Err("receipt_mismatch"));
    assert_eq!(
        p.run(&CSV.replace("quantity", "earned"), "a", d, c),
        Err("unknown_key")
    );
}
#[test]
fn graph_with_shared_ancestor() {
    let text = include_str!("../examples/diamond.crp");
    let reg = Registry::parse(text).unwrap();
    let raw = reg.run(CSV, "a", "2026-01-01", "2026-01-01").unwrap();
    let result: Value = serde_json::from_slice(&raw).unwrap();
    assert_eq!(result["graph"].as_array().unwrap().len(), 4);
    assert_eq!(result["outputs"][0]["value"], "20003");
}
#[test]
fn backfill_withdrawal_and_prospective_only() {
    let rule = |id: &str, date: &str, start: &str| {
        format!(
            "edition {id} {date} demo\nnode cost v1 {start} -\nrule cost\ninput quantity count\nemit quantity\nend\n"
        )
    };
    let spec = "registry demo cost\n".to_owned()
        + &rule("first", "2026-01-01", "2026-02-01")
        + &rule("second", "2026-03-01", "2026-01-01")
        + &rule("third", "2026-04-01", "2026-05-01");
    let r = Registry::parse(&spec).unwrap();
    let c: Value = serde_json::from_slice(&r.changes().unwrap()).unwrap();
    assert_eq!(c["changes"][0]["kind"], "added");
    assert_eq!(c["changes"][1]["kind"], "withdrawn");
    assert_eq!(c["changes"][1]["valid"][1], "2026-04-01");
    assert_eq!(r.run(CSV, "a", "2026-03-01", "2026-04-02"), Err("no_rule"));
    let atlas = Registry::parse(include_str!("../study/atlas.crp")).unwrap();
    let c: Value = serde_json::from_slice(&atlas.changes().unwrap()).unwrap();
    assert_eq!(c["changes"], serde_json::json!([]));
}
