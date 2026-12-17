# Registry protocol 1 · Research preview

The reference artifacts are the [Rust resolver](src/lib.rs), [Python evaluator](reference/check_registry.py) and [frozen receipt](examples/award.json). The nested rule syntax and input-selection contract are defined in [CR2](../rules/SPEC.md).

## Syntax

```text
registry FAMILY ROOT
edition EDITION ADMITTED SOURCE
node KEY REVISION FROM UNTIL
use LOCAL_INPUT UPSTREAM_KEY OUTPUT
rule NAME
... CR2 instructions ...
emit OUTPUT
end
```

One header precedes one or more editions. Each edition has one or more nodes, each node zero or more imports then a complete CR2 program and a separate `end`. `use` binds a declared input to an emitted symbol of another node. Registry identifiers and source labels match `[A-Za-z0-9_.-]{1,64}`. Program identifiers follow CR2. Dates use Gregorian YYYY-MM-DD. Effective intervals include FROM and exclude UNTIL, with `-` for an open end. Packages require printable ASCII, a single space between tokens and LF after every line, including the last. Blank lines, tabs and comments are excluded.

Each edition is a full replacement schedule, including any retained historical intervals. Admission dates strictly increase and edition IDs are unique. One node key and revision pair always denotes the same program bytes and import map throughout the package. Moving its interval is allowed. Reusing a revision for a changed calculation fails. A new revision label on equivalent code still counts as a revision.

## Resolution

1. Validate the whole package. For each edition, test the active graph at every distinct finite start and end date. Membership is constant between those boundaries. Overlapping definitions of one key fail. Empty slices are permitted gaps. On any nonempty slice there must be one reachable graph rooted at ROOT. Reject cycles, orphan nodes, missing outputs, ambiguous external units, alias collisions with external keys and incompatible imports.
2. Select the greatest admission day at or before the cut. Within that edition use the graph active on the decision day. Reject gaps and cuts before the first edition. Never fall back to a superseded schedule.
3. Traverse depth first in ascending import-alias order. Emit each node once after its dependencies. Python uses an explicit stack. Rust uses a bounded recursive traversal. The [diamond example](examples/diamond.crp) exercises a shared upstream node.
4. Admit [CR2 CSV](../rules/SPEC.md) rows known by the cut. Raw IDs are unique across admitted rows. The reserved `link.` prefix is forbidden. Supply only external keys of the selected graph. An unrelated admitted field is a hard error. If successive schemas differ, project the ledger to the chosen schema before submission. Structurally malformed future rows may still invalidate a request.
5. Project raw rows to each node's external inputs. Bind every imported value as a generated row `link.ALIAS,ALIAS,ON,,CUT,,VALUE,UNIT,UPSTREAM_KEY`. These rows represent query-local arguments. Inspect the parent receipt for actual observation times. CR2 inputs require nonnegative integers, so a negative intermediate cannot cross this interface. All per-node limits apply after injection.
6. Return the root outputs and postorder graph in `cr-registry/1`. Each node binds the effective interval, revision, links and complete CR2 receipt. The outer record includes the decision ID, both dates, family, root, edition, admission day, source and SHA-256 of package bytes through the last admitted edition. Appending a valid later edition leaves an earlier receipt unchanged. The selected edition may already contain future effective dates. The full download and change report expose the whole history.
7. Serialize JSON recursively with sorted keys, no whitespace and one final LF. Values of CR2 quantities are canonical decimal strings. Verify by recalculating from trusted inputs and comparing all bytes. Distinct formats require their own verifier. CR1 and CR2 claims remain usable in their original tools.

## Change detection

For each adjacent pair of editions A and B, take the union of their effective boundaries strictly before admission of B. Add that admission as the final boundary. Compare the active key-to-revision maps on the left end of each successive interval. There can be no internal transition in a slice. Before the earliest boundary both maps are empty.

Omit identical maps. `added` or `withdrawn` signals an empty side. `direct` means the root revision changed, possibly along with dependencies. `upstream` means only dependencies changed. Both maps are retained. The resulting `cr-changes/1` report covers retroactive intervals only. It does not compare input revisions, infer motives, estimate effect size, prove semantic equivalence or merge adjacent slices. A prospective policy may change the prefix hash without causing a retroactive event.

## Limits and compatibility

| Resource | Limit |
|---|---:|
| Registry bytes | 131,072 |
| Rule blocks in all editions | 128 |
| Active nodes | 32 |
| Incoming ledger bytes / rows | 524,288 / 1,024 |
| CR2 program bytes / nested receipt bytes | 8,192 / 131,072 |
| Outer claim bytes | 4,194,304 |

The WebAssembly frame consists of decision ID, ON, CUT, package and CSV, separated by zero bytes. Empty ID, ON, CUT and CSV together request the change report. The host reserves input, invokes once and copies the output before the next call. No host imports are required. `embedded` exposes CR2 port types while disabling its own Wasm entry points in this build. Default standalone CR2 behavior and its producer version remain unchanged. The distribution, registry producer and nested producer have separate versions.

