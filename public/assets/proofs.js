(() => {
  "use strict";
  const { record, bridge } = globalThis.CR14;
  const sources = { ...globalThis.CR14.sources, ...globalThis.CR15.sources };
  const extra = JSON.parse(globalThis.CR15.record);
  const { theorems } = JSON.parse(record);
  Object.assign(theorems, extra.theorems);
  const $ = (id) => document.getElementById(id);
  const meaning = {
    parity:
      "A truncating remainder detects an odd integer exactly when a Euclidean remainder does.",
    quotient:
      "For a positive divisor, truncation increases the floor quotient by one exactly for a negative, nonintegral ratio.",
    magnitude:
      "The absolute truncating remainder can be recovered from the Euclidean remainder for either sign.",
    signed_round:
      "For every positive divisor, the translated Rust rounding rule agrees with the model in all three modes. Machine bounds are checked separately.",
    rounding_range:
      "Rounding a signed 128-bit integer divided by a positive integer stays inside the same range.",
    core_refines:
      "For a positive divisor and a signed 128-bit numerator, the translated core returns the checked nearest-even value.",
    core_invalid: "The core rejects zero and negative divisors.",
    division_bounds:
      "For valid signed 128-bit operands and a positive divisor, the quotient, remainder, magnitude and complementary distance all fit.",
    twice_safe:
      "Doubling the absolute remainder fits when the divisor is positive and at most 10,000.",
    product_refines:
      "After a checked multiplication, the translated product rule and the earlier model agree on success and overflow for every positive divisor.",
    accumulation_sound:
      "Successful checked accumulation equals ordinary addition from the same starting value.",
    balance_sound:
      "A successful balance check certifies a representable total equal to the scaled change.",
    scale_exact:
      "For at most eight factors, the computed denominator is positive, divides 840 and supports exact division by every group size.",
    scale_efficiency:
      "The unbounded transform allocates the entire change using the denominator calculated for the actual number of factors.",
    accepted_total:
      "Whenever the bounded model succeeds, the sum of its scaled shares equals the scaled change. This check alone cannot establish each individual share.",
    halfOpen: "A window includes its starting day and excludes its ending day.",
    mask_preserves:
      "Hiding a later closure preserves membership at the knowledge cut.",
    mask_idempotent:
      "Redacting the same record twice gives the same result as redacting it once.",
    closure_hidden: "A closure after the cut appears as an open end.",
    future_invisible:
      "A row learned after the cut is invisible for every valid date.",
    view_append_future:
      "Appending rows learned later preserves the entire earlier view.",
    select_append_future:
      "Appending rows learned later preserves the selected record, including its masked end.",
    projected_candidates:
      "Filtering the projected view gives exactly the eligible rows after redaction.",
    select_view:
      "Selection returns the same record on the projected view and on the original ledger.",
    disjoint_unique:
      "When no two rows can be visible together, at most one candidate remains.",
    selection_exact:
      "For disjoint rows, a result exists exactly when a visible row redacts to that result.",
    selection_perm:
      "Reordering rows preserves the selection, even when no unique row exists.",
    latest_maximal:
      "With editions ordered newest first, the first eligible edition has the latest eligible admission date.",
    replay_future:
      "Prepending editions admitted after the cut preserves replay.",
    no_fallback:
      "When the selected edition has a gap, replay returns no rule. Older editions stay out of scope.",
    sound: "Every successful derivation agrees with the executable evaluator.",
    complete:
      "Every successful evaluation has a derivation under the formal rules.",
    deterministic:
      "Two derivations for the same expression and inputs must give the same value.",
    product_before_scale:
      "A product outside the signed 128-bit range fails before any division can reduce it.",
    checked_range:
      "A successful bounds check preserves the integer and certifies its range.",
    result_in_range:
      "Every successfully derived result fits in a signed 128-bit integer.",
    context_equivalent:
      "If all projected rows agree up to order for each key, both ledgers supply identical inputs.",
    no_future_effect:
      "Adding only facts first learned after the cut preserves the earlier result, including failure.",
    transform_length: "The transform produces exactly 2ⁿ terms for n factors.",
    reconstruct_top:
      "Adding all dividends recovers the value when every factor has changed.",
    reconstruct_any:
      "Add the dividends whose members all belong to a chosen subset to recover its value.",
    reconstruct_base:
      "Terms with no members account for the full baseline value.",
    support_bound:
      "Each term contains distinct factor indices in range, at most n in total.",
    efficiency:
      "At any scale divisible by all possible group sizes, the shares sum to the scaled change.",
    scale840:
      "Every possible nonempty group size up to eight divides 840 exactly.",
    bounded_efficiency:
      "For up to eight factors, the shares in units of 1/840 account for the entire change.",
  };
  const menu = $("theorem14");
  for (const title of [
    "Temporal",
    "Execution",
    "Attribution",
    "Arithmetic",
    "Bounded",
  ]) {
    const group = document.createElement("optgroup");
    group.label = title;
    for (const [key, t] of Object.entries(theorems).sort(
      (a, b) => a[1].line - b[1].line,
    )) {
      if (t.module === title)
        group.append(new Option(title + " · " + key, key));
    }
    menu.append(group);
  }
  function update() {
    const key = menu.value;
    const t = theorems[key];
    menu.dataset.record = Object.hasOwn(extra.theorems, key)
      ? "refinement"
      : "model";
    const src = sources[t.module]
      .split("\n")
      .slice(t.line - 1)
      .join("\n");
    const body = src.split(/\n(?=\S)/, 1)[0];
    $("meaning14").textContent = meaning[key];
    $("statement14").textContent = t.statement;
    $("loc14").textContent = t.module + ".lean · line " + t.line;
    $("axioms14").textContent = t.axioms.join(", ");
    $("body14").textContent = body;
    $("body14").scrollTop = 0;
  }
  menu.value = "signed_round";
  menu.addEventListener("change", update);
  update();
  const sum = Object.values(extra.rows).reduce((a, b) => a + b, 0);
  $("matches14").textContent =
    "The original model matched " +
    bridge.lean_rows.toLocaleString("en-US") +
    " comparisons. The refinement run checked " +
    sum.toLocaleString("en-US") +
    " rows, including all nine effect overflows. The two runs share cases. The Rust translation covers two rounding functions. The bounded effect loop is a separate Lean implementation.";
})();
