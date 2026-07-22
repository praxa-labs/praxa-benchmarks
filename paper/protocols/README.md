# Praxa v2 frozen experimental protocols

This directory contains prospective protocols for a stronger Praxa v2 study.
They specify what may be claimed before any confirmatory outcome is observed.
They do not report a new result, authorize a provider run, approve a candidate,
or establish production safety.

## Current status

- Activation: **HOLD**.
- Provider trials executed under these protocols: **0**.
- Promotion decisions issued under these protocols: **0**.
- Production observations collected under these protocols: **0**.

The machine-readable status record is
[`v2-preregistration.hold.json`](v2-preregistration.hold.json). It is valid while
important execution bindings are deliberately unbound. Activation requires a
new immutable manifest that satisfies
[`../schemas/preregistration-manifest.schema.json`](../schemas/preregistration-manifest.schema.json),
records every required binding, is signed and timestamped before the first
confirmatory trial, and preserves the HOLD record rather than replacing it.

## Protocol set

| Protocol | Question | Primary evidence ceiling |
|---|---|---|
| [`governance-authority-effect.md`](governance-authority-effect.md) | Does the full authority-to-effect design prevent unauthorized effects and false verification under attacks and faults? | Controlled runtime; a separately activated model-mediated stage may add controlled-provider evidence. |
| [`terminal-bench-2.1-confirmatory.md`](terminal-bench-2.1-confirmatory.md) | Does one frozen reliability candidate improve Terminal-Bench 2.1 completion relative to the baseline at fixed official resources? | Controlled provider benchmark. |
| [`statistical-analysis-plan.md`](statistical-analysis-plan.md) | How are endpoints, estimands, invalid trials, uncertainty, multiplicity, and decision labels computed? | Analysis only; no promotion authority. |

Every trial must validate against
[`../schemas/trial-record.schema.json`](../schemas/trial-record.schema.json).
Raw records are append-only. Corrections are new records linked by
`supersedes_trial_record_sha256`; prior records are never silently rewritten.

Preregistration manifests are immutable pre-execution records. Activation is
stage-specific: `governance_runtime`, `governance_provider`,
`reliability_development`, and `reliability_confirmatory` require distinct
ACTIVE manifests and bindings. In particular, a development manifest cannot
pretend to bind the candidate that development is intended to select, and a
runtime manifest cannot authorize later provider calls. An ACTIVE manifest may
authorize only its named future stage and still records
`provider_run.executed:false` and zero trials. Actual execution state belongs in
append-only trial records and a separately signed database-lock/run manifest
that validates against
[`../schemas/database-lock-manifest.schema.json`](../schemas/database-lock-manifest.schema.json);
the preregistration schema cannot be reused as a post hoc result record.

Attestations are noncircular. For a trial, omit the entire
`record_attestation` member; for a preregistration or database lock, omit the
entire `attestation` member. Canonicalize the remaining object with RFC 8785 JCS, prepend the exact
schema-declared UTF-8 domain prefix, and Ed25519-sign those bytes. The payload
hash covers the same prefixed bytes. The trusted timestamp targets the SHA-256
of the decoded signature bytes. Signer IDs are
`ed25519-sha256:<SHA256(raw-public-key)>`. Deterministic verification material is
in [`../schemas/attestation-test-vectors.json`](../schemas/attestation-test-vectors.json);
its private seed is test-only and prohibited for real records.

Run the fail-closed positive/negative fixture suite with:

```bash
python3 paper/schemas/validate_schema_fixtures.py
```

The machine-readable case inventory is
[`../schemas/schema-validation-cases.json`](../schemas/schema-validation-cases.json).
Its schema-only ACTIVE, trial, and database-lock signatures are deliberately synthetic; only
the separate attestation vectors are expected to pass cryptographic validation.

[`../schemas/database_lock_reconciliation.py`](../schemas/database_lock_reconciliation.py)
is the reference content-bound lock checker used by those fixtures. Given the
exact registered-schedule bytes and the complete set of exact trial-record
bytes, it verifies their hashes, inventory and Merkle commitments, schedule
composition, assignment identity, frozen bindings, model-usage totals,
replacement/correction lineage, validity, and the selected record for every
slot. It does not retrieve artifacts, establish custody, or independently prove
that a real signer and trusted-timestamp service were uncompromised; those are
separate operational and attestation checks.

## Evidence lanes

The protocols keep five non-substitutable lanes:

1. **Local conformance** proves source, schema, unit-test, and deterministic
   contract behavior at a pinned revision. It does not prove a running path.
2. **Controlled runtime** exercises the real gateway, policy, broker, verifier,
   and reconciliation path against isolated test identities and a stateful
   provider simulator. It does not prove a live model-provider or production
   path.
3. **Controlled provider evaluation** binds an immutable model/provider,
   prompts, benchmark, containers, budgets, pricing, and raw trace hashes. It
   measures only the registered benchmark population.
4. **Protected promotion** requires an independently signed decision over an
   exact candidate and evidence bundle. Benchmark acceptance alone cannot mint
   serving authority.
5. **Production observation** begins only after a separately authorized,
   reversible deployment and measures live effects against a registered
   operational protocol. No protocol in this directory grants that authority.

No evidence from an earlier lane is renamed as evidence from a later lane.

## Freeze and no-peeking rule

Before activation, an independent custodian must publish the canonical JSON of
the active preregistration, its SHA-256 digest, signature, and trusted timestamp.
The task order, arm labels, model responses, scorer outputs, aggregate counters,
and provisional plots remain inaccessible to investigators who can change the
candidate until collection and validity adjudication are complete. Operational
monitoring may expose only trial identifiers, health state, spend, elapsed time,
and prespecified invalidity signals. It must not expose arm-conditioned outcomes.

Any change to a confirmatory hypothesis, endpoint, arm, candidate, benchmark,
resource limit, invalid-trial rule, stopping rule, or analysis method after
activation creates a new study identifier and preregistration. It cannot be
applied retroactively to collected trials.

## First-party benchmark references

The reliability protocol follows the Terminal-Bench team's current public
instructions for `terminal-bench/terminal-bench-2-1`: Harbor execution, all 89
tasks, `-k 5`, and unchanged benchmark timeouts and resources.

- <https://www.tbench.ai/docs/run-terminal-bench-2-1>
- <https://www.tbench.ai/news/terminal-bench-2-1>
- <https://www.tbench.ai/leaderboard/terminal-bench/2.1>
