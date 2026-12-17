use chronorule_sdk::{Engine, Outcome, Query};
fn main() -> Outcome<()> {
    let policy = Engine::compile(include_str!("../../registry/examples/award.crp"))?;
    let q = Query {
        csv: include_str!("../../registry/examples/award.csv"),
        id: "demo",
        on: "2026-02-15",
        cut: "2026-03-03",
    };
    policy.verify(q, include_bytes!("../../registry/examples/award.json"))?;
    let queries = ["2026-03-02", "2026-03-03", "2026-04-01"].map(|cut| Query { cut, ..q });
    for result in policy.batch(&queries)? {
        let receipt: serde_json::Value = serde_json::from_slice(&result?).map_err(|_| "receipt")?;
        println!(
            "{} {}",
            receipt["edition"].as_str().unwrap(),
            receipt["outputs"][0]["value"].as_str().unwrap()
        );
    }
    Ok(())
}
