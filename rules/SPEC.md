# CR2 preview 1 · Execution specification

## Inputs and grammar

The normative implementations for this preview are [Rust](src/lib.rs) and the [independent Python checker](reference/check_rule.py). Reject disagreements. Supply an ASCII program of at most 8,192 bytes. A line ends with LF or CRLF. The last line may omit its terminator. A line is a sequence of tokens separated by ASCII space, tab or form feed. Any empty instruction, expression outside this grammar, duplicate definition, self-reference, forward reference, unreachable instruction or implicit unit conversion is invalid.

```text
rule NAME
input NAME UNIT
const NAME UNIT UINT
mul NAME LEFT RIGHT ROUND
add NAME LEFT RIGHT
sub NAME LEFT RIGHT
min NAME LEFT RIGHT
max NAME LEFT RIGHT
choose_ge NAME LEFT RIGHT IF_TRUE IF_FALSE
emit NAME [NAME ...]
```

Exactly one rule header, one to 64 instruction lines including at least one input, and one final emit line listing one to eight distinct outputs. The middle lines above show alternatives. A name starts with a lowercase ASCII letter followed by at most 31 lowercase letters, digits or underscores. The header name is a separate label. Variables are immutable. Each reference targets an earlier instruction. All nodes must contribute to an emitted result. The order of nodes and emitted names is significant.

Literal and ledger values are unsigned canonical decimal strings up to 2^127 − 1. Leading zeros are invalid except for zero. The arithmetic domain is signed 128-bit. Subtraction can produce a negative result. Addition, subtraction and multiplication check their full intermediate value. Overflow fails the whole request even if later scaling would place the result in range. All instructions execute, including the inputs to unselected branches. The language has no loops, recursion, external functions, implicit casts or floating-point operations.

## Units and operations

Addition, subtraction, minimum and maximum preserve a single shared unit. In `choose_ge` the compared quantities must have the same unit. The two alternatives must also match each other. The comparison pair and the alternatives may use different units. Equality selects the first alternative.

Products accept either operand order. The following table is exhaustive.

| Operands | Divisor | Result | Interpretation |
|---|---:|---|---|
| kac × dbu_per_ac | 10 | kbu | Thousand acres × tenths of a bushel per acre, returning thousand bushels |
| watt × hour | 1 | wh | Energy in watt-hours |
| credit × bps | 10,000 | credit | Credits at a basis-point rate |
| count × bps | 10,000 | count | Count at a basis-point rate |

Divide the checked product by the indicated divisor and use the requested rounding mode. `even` chooses the nearest integer with ties to even. `away` chooses the nearest integer with ties away from zero. `floor` rounds toward negative infinity. Thus −2.5 produces −2, −3 and −3, respectively. The receipt preserves the product, divisor, mode and rounded value. Unit symbols describe scales. The engine cannot detect an incorrectly labelled real-world measurement.

## Ledger and clocks

The header is literal. Use ASCII, nine comma-separated fields per row and no quoting. Limit the ledger to 524,288 bytes, 1,024 rows and 320 bytes per data line. IDs, source tags and the decision ID use one to 64 ASCII letters, digits, dots, underscores or hyphens. Dates are Gregorian civil days from 0001-01-01 through 9999-12-31. Empty upper bounds represent open intervals.

```csv
id,key,valid_from,valid_until,known_from,known_until,value,unit,source
```

1. Enforce structural bounds and validate the knowledge start. Skip rows whose start is later than the cut. Validate admitted row IDs, input membership, units, intervals, numbers and source tags. A known end beyond the cut is represented by an empty field. Each admitted ID must be unique.
2. Sort admitted rows by ASCII ID. The authorized prefix includes the header and every normalized admitted row including closed versions. Join fields with commas and terminate every line with LF. Hash those bytes with SHA-256.
3. Reject a pair of versions of the same input if their effective intervals and knowledge intervals both overlap in the admitted snapshot. The visibility intervals include the start and exclude the end. Query both clocks. Every input must have exactly one visible version.
4. Evaluate the checked program in declaration order. A receipt contains every operation, its argument names, unit and exact value. Selected inputs carry the version, source and redacted intervals. A conditional identifies the selected name. There is no implicit substitution for a missing input.

## Canonical record

See [one complete receipt](examples/crop.json). Format `cr2-preview/1`, producer `0.4.0-preview.1`. The envelope includes the decision, effective day (`on`), knowledge date (`cut`), rule label, normalized program digest, prefix digest, ordered nodes and outputs. Normalize the program by joining each line's tokens with one space and terminating each line with LF. UTF-8 SHA-256 digests use lowercase hex. The restricted alphabet makes all canonical record bytes ASCII. Encode integer values as decimal strings. Sort all object keys lexicographically, preserve arrays, omit formatting whitespace and append exactly one LF. Claims are limited to 131,072 bytes. Match the entire byte sequence, including the engine version. A change to a rule can invalidate a record even if the emitted number is the same.

The Rust CLI and the independent checker both rebuild the complete claim from trusted context. These are reproducibility checks. Authenticity, authorship, completeness and permanent availability of the underlying data require separate evidence.
