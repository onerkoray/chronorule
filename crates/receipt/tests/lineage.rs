use chronorule_asof::{day, replay};
use chronorule_receipt::diff;
const LEDGER: &str = include_str!("../../../examples/retroactive-credit.csv");

#[test]
fn a_rewritten_past_is_not_a_revision() {
    let d = day("2026-01-15").unwrap();
    let a = replay(LEDGER, d, d).unwrap();
    let rewritten = LEDGER.replace("1000,bps", "950,bps");
    let b = replay(&rewritten, d, day("2026-03-03").unwrap()).unwrap();
    assert_eq!(diff("demo", &a, &b).err(), Some("history_mismatch"));
}

#[test]
fn a_changed_unselected_record_also_breaks_lineage() {
    let d = day("2026-01-15").unwrap();
    let original =
        format!("{LEDGER}prior,basis,2025-12-01,2026-01-01,2026-01-01,,100,credit,prior.source\n");
    let a = replay(&original, d, d).unwrap();
    let b = replay(
        &original.replace("prior.source", "prior.edit"),
        d,
        day("2026-03-03").unwrap(),
    )
    .unwrap();
    assert_eq!(diff("demo", &a, &b).err(), Some("history_mismatch"));
}
