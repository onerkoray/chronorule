# cr-coalition/1 · Query and certificate

## Context

The wire query is one JSON array of exactly eight ASCII strings in this order.

| Index | Value |
|---:|---|
| 0 | Complete [registry program](../registry/SPEC.md) |
| 1 | Original ledger with the CR2 header |
| 2 | Decision identifier |
| 3, 4 | Effective day and knowledge cut A |
| 5, 6 | Effective day and knowledge cut B |
| 7 | Name of one emitted root output |

Dates are canonical ISO days and cut A cannot be later than cut B. Effective days are named separately. At equal cuts it is possible to compare years under different schedules. At the same effective day a comparison can isolate retroactive corrections. If both clocks change the result is a joint comparison.

The native `crcoalition` command consumes one array per LF-terminated line, at most 1 MiB including LF, and emits one canonical JSON record per line. An invalid request returns an error object with an `error` field in its slot. Oversized or unterminated frames abort the stream. The in-process Rust API exposes `certify([&str;8])` and `verify(query, claim)`. The API accepts already decoded fields. Registry and CR2 input bounds continue to apply. Claims are capped at 65,536 bytes in the verifiers.

## Intervention semantics

1. Replay both endpoints using the complete registry and ledger. Each original receipt hash binds the selected clock pair, admitted registry prefix and authorized facts. A later disclosure can be sensitive even if the earlier endpoint is public.
2. Require identical active node keys, per-node named input and output units, and identical alias-to-upstream edges at both endpoints. Reject incompatible graphs. The selected output must exist at both ends. This prevents the accidental mixing of different dependency structures. Compatible ports do not prove that substitutions make sense in a particular domain.
3. Each external key whose **numeric value** changes is one factor, even if several nodes consume it. A key with only a source or version change remains part of the endpoint hashes. Each changed node revision is a separate factor, even for equivalent programs. Imported values are never independent switches. Facts sort by ASCII key before rules in ASCII key order. Identifiers are prefixed with `fact/` or `rule/`.
4. For every binary mask, use B for a set bit and A otherwise. Bit zero is the first factor. Build one hypothetical edition using exactly those active node bodies. Global revision identity was already checked by the original parser. Synthetic effective intervals and ledger rows are open from day 0001-01-01. CR2 operations cannot read the date, so this fixes selection without introducing a numerical operand. The independent checker instead evaluates nodes directly on a fixed day in 2000. All downstream nodes consume newly computed upstream outputs.
5. Check the empty and full masks against the observed endpoint values. Every cell must be defined. A single overflow, negative import or rejected hybrid invalidates the entire analysis. No replacement value is inserted. If a hypothetical graph violates a registry limit, the producer fails. Equal endpoints permit a nonconstant table. Zero factors produce one cell.

A maximum of eight changed factors bounds execution to 256 mixed graphs plus two original endpoint runs. Higher-dimensional requests return `too_many_factors`. Do not split them and add results. That can lose interactions.

## Mathematical contract

Let \(N\) denote the factor set and \(v(S)\) the selected output after switching exactly the subset \(S\). Store the baseline \(d(\varnothing)=v(\varnothing)\) for inversion. All nonempty terms are the Harsanyi dividends of the normalized game \(v(S)-v(\varnothing)\).

\[
d(S)=\sum_{T\subseteq S}(-1)^{|S|-|T|}v(T),\qquad
v(S)=\sum_{T\subseteq S}d(T).
\]

The Rust transform visits each bit in factor order and subtracts the entry with that bit cleared. Python computes the alternating sum directly. A nonzero higher-order term indicates nonadditivity for the chosen factors and scale.

\[
\phi_i=\sum_{S\ni i} \frac{d(S)}{|S|},\qquad
\sum_i\phi_i = v(N)-v(\varnothing).
\]

In a random ordering the dividend for a subset enters the marginal contribution of the last member of that subset. Each member is last with probability \(1/|S|\). This proves the equal division identity and leads to an independent check by averaging all permutations. The denominator used internally by Rust is the least common multiple of 1 through the factor count, or 1 for the empty set. It is at most 840. Scaled sums and transforms use checked signed i128, including intermediate differences and the scaled net change. An overflow returns `effect_overflow` even if a reduced rational might fit. Python checks that range contract separately from its unbounded arithmetic.

`minimal_change` lists inclusion-minimal masks where the value differs from baseline. `minimal_target` lists inclusion-minimal masks reproducing B. Every proper subset matters. An immediate-neighbor test alone fails on nonmonotone tables. When A equals B, the sole minimal target is mask zero. This definition does not minimize a cost or imply necessity.

## Canonical data

The certificate is compact JSON with lexicographically sorted keys, no spaces and one LF. The top-level fields are `format`, `decision`, `output`, `unit`, `endpoints`, `factors`, `values` and `effects`. See the [complete example](examples/award.claim.json).

* Endpoints in A,B order list `on`, `cut` and SHA-256 over the complete original registry receipt including its LF.
* Each factor lists its prefixed ID, old and new values (`from` and `to`) and unit. Revision identifiers carry a null unit. Values and dividends are arrays in increasing mask order. Quantities are canonical signed decimal strings.
* Effects include delta, dividends, reduced Shapley pairs [numerator, positive denominator] ordered by factor and two increasing arrays of minimal masks. Masks are JSON integers. Zero shares use ["0","1"].

Supply the trusted query independently. Neither a self-consistent certificate nor a matching digest attests to the publisher, the ledger's completeness or the causal validity of an intervention. Incompatible inputs and unverifiable claims are rejected. There is no signature or upload service.

## Mathematical references

* Lloyd S. Shapley (1953). [A Value for n-Person Games](https://doi.org/10.1515/9781400881970-018). In *Contributions to the Theory of Games II*, 307–318.
* Manfred Besner (2020). [Value dividends, the Harsanyi set and extensions, and the proportional Harsanyi solution](https://doi.org/10.1007/s00182-019-00701-4). *International Journal of Game Theory* 49, 851–873. Background on dividend representations and allocation rules.

The implementation uses equal division of nonempty dividends. It does not implement a proportional allocation rule.
