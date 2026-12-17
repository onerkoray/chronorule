//! Protocol CR1. Closed JSON schema and exact canonical byte comparison.
use chronorule_asof::{Outcome, Replay, Selected, token};
use chronorule_core::{DIVISOR, compare};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

pub const MAX_RECEIPT: usize = 16384;
pub const PROFILE: &str = "service-credit/1";
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub fn encode(value: &Value) -> Vec<u8> {
    // With the workspace's locked serde_json options, object keys are sorted.
    let mut data = value.to_string().into_bytes();
    data.push(b'\n');
    data
}
fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}
fn leaf(key: &str, s: &Selected) -> Value {
    json!({"id":key,"version":s.id,"source":s.source,"unit":s.unit,"value":s.value.to_string()})
}

pub fn receipt(decision: &str, r: &Replay) -> Outcome<Value> {
    if !token(decision) {
        return Err("invalid_token");
    }
    let e = r.eval();
    let graph = json!([
        leaf("rate", r.rate()),
        leaf("basis", r.basis()),
        {
            "id": "product", "op": "multiply", "args": ["rate", "basis"],
            "unit": "bps.credit", "value": e.product.to_string()
        },
        {
            "id": "result", "op": "divide", "args": ["product"],
            "denominator": DIVISOR.to_string(), "round": "nearest_even",
            "unit": "credit", "value": e.result.to_string()
        }
    ]);
    let computation = json!({"profile": PROFILE, "nodes": graph});
    Ok(json!({
        "format": "cr1", "engine": VERSION, "decision": decision,
        "on": r.on().to_string(), "cut": r.cut().to_string(),
        "snapshot_sha256": digest(r.prefix().as_bytes()),
        "computation_sha256": digest(&encode(&computation)),
        "computation": computation, "result": e.result.to_string()
    }))
}

pub fn verify(decision: &str, r: &Replay, claim: &[u8]) -> Outcome<()> {
    if claim.len() > MAX_RECEIPT {
        return Err("too_large");
    }
    if encode(&receipt(decision, r)?) != claim {
        return Err("receipt_mismatch");
    }
    Ok(())
}

fn changes(a: &Selected, b: &Selected) -> Value {
    json!({"version":a.id!=b.id,"value":a.value!=b.value,"source":a.source!=b.source})
}
/// The CLI passes two cuts of the same trusted ledger, at the same effective day.
pub fn diff(decision: &str, a: &Replay, b: &Replay) -> Outcome<Value> {
    chronorule_asof::check_lineage(a, b)?;
    let old = receipt(decision, a)?;
    let new = receipt(decision, b)?;
    let (x, y) = (a.eval(), b.eval());
    let report = compare((x.rate, x.basis), (y.rate, y.basis)).map_err(|e| e.code())?;
    let delta = report.delta;
    let cell = |mixed: Result<i128, chronorule_core::Error>| match mixed {
        Ok(n) => json!({"value":n.to_string()}),
        Err(e) => json!({"error":e.code()}),
    };
    let terms = match report.terms {
        Some(t) => {
            json!({
                "status": "ok", "rule": t.rule.to_string(),
                "fact": t.fact.to_string(), "interaction": t.interaction.to_string()
            })
        }
        _ => json!({"status":"unsupported_mixed_cell"}),
    };
    Ok(json!({
        "format": "cr1-diff", "earlier": old, "later": new, "delta": delta.to_string(),
        "changes": {
            "rate": changes(a.rate(), b.rate()),
            "basis": changes(a.basis(), b.basis()),
            "result": delta != 0
        },
        "mixed": {"old_rule_new_fact": cell(report.old_rule_new_fact), "new_rule_old_fact": cell(report.new_rule_old_fact)},
        "terms": terms
    }))
}

pub fn verify_diff(decision: &str, a: &Replay, b: &Replay, claim: &[u8]) -> Outcome<()> {
    if claim.len() > MAX_RECEIPT {
        return Err("too_large");
    }
    if encode(&diff(decision, a, b)?) != claim {
        return Err("receipt_mismatch");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use chronorule_asof::{day, replay};
    const DATA: &str = include_str!("../../../examples/retroactive-credit.csv");
    fn at(cut: &str) -> Replay {
        replay(DATA, day("2026-01-15").unwrap(), day(cut).unwrap()).unwrap()
    }
    #[test]
    fn canonical_receipt_matches_reference() {
        let a = at("2026-01-15");
        let expected = include_bytes!("../../../examples/retroactive-credit.2026-01-15.json");
        verify("demo", &a, expected).unwrap();
        assert_eq!(verify("other", &a, expected), Err("receipt_mismatch"));
    }
    #[test]
    fn canonical_explanation_matches_reference() {
        let (a, b) = (at("2026-01-15"), at("2026-03-03"));
        let expected = include_bytes!("../../../examples/diffs/retroactive-credit.json");
        verify_diff("demo", &a, &b, expected).unwrap();
        assert_eq!(diff("demo", &b, &a), Err("invalid_comparison"));
    }
    #[test]
    fn same_graph_different_envelope() {
        let a = receipt("demo", &at("2026-01-15")).unwrap();
        let b = receipt("demo", &at("2026-02-09")).unwrap();
        assert_eq!(a["computation_sha256"], b["computation_sha256"]);
        assert_ne!(a, b);
    }
}

pub const MAX_HISTORY: usize = 786432;

/// Compact change points. The last state ends at the inclusive query bound.
pub fn history(
    decision: &str,
    input: &str,
    on: chronorule_asof::Day,
    start: chronorule_asof::Day,
    through: chronorule_asof::Day,
) -> Outcome<Value> {
    if !token(decision) {
        return Err("invalid_token");
    }
    let timeline = chronorule_asof::timeline(input, on, start, through)?;
    let states: Vec<_> = timeline
        .states
        .into_iter()
        .map(|s| {
            json!({
                "from":s.from.to_string(),"rate":s.rate_id,"basis":s.basis_id,
                "status":s.result.err().unwrap_or("ok"),"result":s.result.ok().map(|n|n.to_string())
            })
        })
        .collect();
    Ok(json!({
      "format":"cr1-history","engine":VERSION,"profile":PROFILE,"decision":decision,
      "on":on.to_string(),"start":start.to_string(),"through":through.to_string(),
      "snapshot_sha256":digest(timeline.prefix.as_bytes()),"states":states
    }))
}

pub fn verify_history(
    decision: &str,
    input: &str,
    on: chronorule_asof::Day,
    start: chronorule_asof::Day,
    through: chronorule_asof::Day,
    claim: &[u8],
) -> Outcome<()> {
    if claim.len() > MAX_HISTORY {
        return Err("too_large");
    }
    if encode(&history(decision, input, on, start, through)?) != claim {
        return Err("receipt_mismatch");
    }
    Ok(())
}
