# Trust boundaries

ChronoRule is experimental software for local research. Use synthetic or suitably authorized ledgers. Keep any sensitive inputs, outputs and log files out of public repositories.

- Independently establish the identity of the subject, decision ID, authorized snapshot and knowledge cut. A label supplied on the command line cannot authenticate a subject. Verification relies on the supplied ledger.
- Receipts expose values, source labels and version IDs. A hash of low-entropy data may also reveal information. No privacy, encryption or access control mechanism is included.
- A party controlling the ledger and the claim can fabricate a consistent history. A SHA-256 digest makes bytes comparable. It supplies no third-party signature, trusted time or proof of completeness. No production decision should depend on this prototype alone.
- The parser accepts a bounded CSV subset and a fixed calculation shape. See [the protocol](docs/PROTOCOL.md) for exact bounds. Use local regular files under your control. No network service, plugin loading or user-defined code execution is part of this interface.
- Receipt comparison checks agreement with a supplied history. The [arithmetic proofs](proofs/REFINEMENT.md) cover a limited model and two translated functions. Different rule interpretations, data omissions and a defective shared specification can survive verification.

## Handling reports

Use a synthetic input and specify the affected version, expected behavior, observed behavior and relevant command. The maintainer should acknowledge receipt privately, reproduce the issue on the affected version, assess exposure and coordinate a fix with a regression test. Publish an advisory after the fix is available when users need to take action. Keep sensitive details out of public issues. No response time is guaranteed during this preview.

## Reporting

Report suspected security issues privately to [iletisim@korayoner.dev](mailto:iletisim@korayoner.dev) with ChronoRule and the version in the subject. Use synthetic examples only. Do not send credentials or real ledgers. The maintainer monitors this address. No OpenSSF badge or audit is claimed.
