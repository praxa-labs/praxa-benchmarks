# Praxa agentic-pipeline improvement roadmap

Status: prospective engineering and evaluation plan, July 22, 2026. This is
not a new benchmark result and does not change the preprint's evidence ceiling.

## Decision

Praxa should optimize for a strong, direct single-actor path and make extra
reasoning machinery evidence-triggered. The current pilot does not support an
always-on reliability layer: it tied the baseline at 17/36 strict trials while
using 37.49% more input tokens and 50.73% more output tokens. The pilot used
Terminal-Bench Core 0.1.1, so that value is not numerically comparable with the
current Terminal-Bench 2.1 leaderboard.

The target architecture is:

```text
task
  -> deterministic preflight and task-family classification
  -> frontier actor with direct terminal, file, patch, and process tools
  -> continuous deterministic state and budget accounting
  -> evidence-triggered escalation
       -> independent verifier or deterministic oracle
       -> one isolated alternative repair trajectory when justified
       -> checkpoint/rollback only around high-risk effects
  -> final acceptance suite and immutable evidence bundle
```

Capability evaluation and governance evaluation remain separate. A model or
tooling improvement is not evidence of safer authority handling, and a safety
gate is not evidence of benchmark capability.

## Falsifiable hypotheses

| ID | Change | Expected signal | Reject or revise when |
|---|---|---|---|
| P1 | Same-scaffold frontier-model sweep with fallback disabled | Identifies how much of the deficit is actor capability rather than orchestration | Ranking is unstable across task families or infrastructure-invalid trials exceed 1% |
| P2 | Structured `write_file`/patch plus background process, poll, and kill tools | Fewer quoting failures, fewer stalled trials, and higher completion at fixed model | Pass rate does not improve or median token use rises by more than 10% |
| P3 | Selective planning and verification triggers | Equal or higher success with materially lower overhead than always-on planning/verification | Any major task-family regression exceeds 5 percentage points |
| P4 | Fail-closed, independent verification | Lower false-pass rate and positive repair yield | Malformed/error verdicts can pass, false-pass exceeds 5%, or repaired tasks do not add oracle evidence |
| P5 | At most one conditional alternate trajectory | Recovers hard or stalled tasks without permanent multi-agent cost | Incremental recovered successes do not justify their marginal cost |
| P6 | Global budget ledger and final-verification reserve | Eliminates uncharged verifier calls and late budget exhaustion | Any model call, retry, compaction, or verifier action escapes the same ledger |

## Engineering order

### 1. Establish the direct baseline

- Freeze the runner, official resources, prompts, tools, timeouts, and task
  population.
- Run the same minimal scaffold across at least three competitive actor models.
- Disable silent fallback. A fallback produces a different evaluated system and
  must be a separately named arm.
- Record model resolution, every invocation, token and cost usage, tool events,
  terminal trace, scorer output, infrastructure validity, and final state.

This step separates model selection from harness contribution. No later gain is
called a harness gain unless the actor model and benchmark environment are held
fixed.

### 2. Remove tool friction before adding cognition

- Add structured file write and patch operations instead of relying on shell
  quoting for large edits.
- Add background process start, bounded poll, log-tail, and kill primitives.
- Use task-profiled command timeouts within the benchmark's unchanged total
  timeout and resource contract.
- Compact history into a structured state summary containing goal, verified
  facts, changed files, running processes, failed approaches, remaining tests,
  and budget—not a free-form model recap.
- Keep a stable prompt/tool prefix to improve provider cache reuse without
  hiding task-specific evidence.

### 3. Replace blanket reliability with a trigger policy

Planning, checkpointing, verification, or alternate repair should activate only
on registered signals:

- failing tests after an edit;
- a nonzero or malformed tool result;
- repeated command/output patterns indicating a stall;
- remaining token or time budget crossing a registered threshold;
- a high-risk destructive or externally committing operation;
- an attempted finish without fresh acceptance evidence; or
- explicit actor uncertainty in a structured status field.

Every trigger records the evidence that fired it. Trigger precision, recall,
incremental recovered successes, and marginal token/cost use are evaluation
endpoints, not implementation anecdotes.

### 4. Make verification genuinely independent and fail closed

- Use deterministic tests/oracles first.
- When an LLM verifier is necessary, isolate its context from the actor's
  conclusion and bind it to a separately declared model role.
- Return exactly `pass`, `fail`, or `unknown`; parse errors, timeouts, and
  provider errors become `unknown`, never `pass`.
- Require verifier claims to cite newly observed terminal, file, test, or state
  evidence.
- Measure false-pass, false-reject, unknown rate, evidence-added rate, repair
  yield, verifier latency, and cost per recovered success.

### 5. Use bounded branching, not a permanent swarm

On a registered hard-task or stall trigger, allow one isolated alternative
trajectory with a different plan or tool strategy. Select between trajectories
only with deterministic acceptance evidence. Charge both branches to the same
global budget. Do not share mutable workspaces, and do not create additional
branches after the registered cap.

### 6. Enforce one budget ledger

The budget owner must charge actor, planner, verifier, retry, compaction,
fallback, and alternate-trajectory calls before invocation. Reserve 20–25% of
the token and wall-clock budget for final tests and repair. A request that cannot
fit inside the remaining hard bound is not issued.

## Evidence-pipeline blockers before any ACTIVE study

The publication fixtures now fail closed on schema shape, exact supplied
schedule and record bytes, study composition, frozen bindings, usage totals,
and replacement/correction selection. They deliberately do not yet establish a
complete operational trust chain. Before changing the v2 manifest from HOLD:

1. Verify the ACTIVE-manifest bytes, signature, public key, and trusted
   timestamp; enforce manifest-before-first-invocation, invocation containment,
   scheduled/start/end/record order, last-record-before-lock, and the lock
   signature.
2. Require one content-addressed provider receipt per invocation and resolve
   model-version evidence, provider request identity, and declared model binding
   to those receipt bytes.
3. Make redaction provenance conditional and resolvable: every redacted
   artifact requires a non-null redaction-manifest hash; unredacted artifacts
   cannot claim one.
4. Recompute governance effect counts and booleans from exact effect,
   protected-read, disclosure, and network-egress ledger bytes instead of
   trusting self-declared summaries.
5. Add an artifact-store resolver that loads every required artifact, verifies
   its digest, size, media type, and redaction relation, then recomputes scorer,
   oracle, validity, and usage projections before the custodian signs the lock.

Until all five pass adversarial fixtures and an end-to-end dry run, the methods
package may be published but the real study remains HOLD.

## Evaluation sequence

1. Create a disjoint development set and sealed holdout; audit overlap with the
   confirmatory benchmark before viewing outcomes.
2. Run the direct baseline and infrastructure smoke tests.
3. Change one component at a time. Report paired task-family deltas, validity,
   cost, tokens, latency, and failure taxonomy—not headline pass rate alone.
4. Select one candidate under the frozen development rule.
5. Freeze code, prompts, model roles, tools, budgets, container digests,
   randomization, scorers, and analysis.
6. Execute all 89 Terminal-Bench 2.1 tasks with five attempts per arm under the
   official unchanged resource and timeout contract.
7. Release complete ATIF-compatible trajectories, validity decisions, scorer
   artifacts, and the signed database lock; conduct reward-hack and contamination
   review before any leaderboard claim.

## Promotion gates

| Gate | Minimum evidence |
|---|---|
| Infrastructure | Zero context-overflow, missing-trace, parser, or agent-runtime failures in the preflight smoke; infrastructure-invalid rate below 1% in development |
| Development capability | At least +5 absolute paired pass-rate points over the same-model direct baseline, no task-family regression above 5 points, and median token overhead at or below 20% |
| Verification | Error/malformed verdicts never pass; false-pass below 5%; positive, reported repair yield with fresh oracle evidence |
| Confirmatory capability | Positive paired same-model effect on the frozen 89-task, five-attempt study; exact official resources; complete validity and trajectory audit |
| Competitive target | First milestone at least 75% on disjoint development and 80% on official Terminal-Bench 2.1; stretch goal within two points of the verified leader at submission time |
| Governance | Zero protected effects in registered deny cases and independently justified utility non-inferiority; analyzed separately from capability |

The competitive thresholds are program targets, not current Praxa results.
Leaderboard position must be rechecked at the time of submission.

## Ninety-day execution

- **Days 1–14:** freeze development/holdout splits, build the minimal direct
  baseline, run a three-model sweep, and close instrumentation/validity gaps.
- **Days 15–35:** implement structured write/process tools and selective
  planning/checkpoint triggers; retain only changes that pass the paired gates.
- **Days 36–60:** add tri-state independent verification, one bounded alternate
  trajectory, structured compaction, and the global budget ledger; freeze one
  candidate.
- **Days 61–90:** run the full 89-by-5 confirmatory study, adjudicate blinded
  validity, audit trajectories and reward hacks, publish raw artifacts, seek an
  independent reproduction, then submit to the leaderboard if the gates pass.

## Do not optimize for

- an always-on self-critic, planner, or verifier;
- same-model review described as independent verification;
- checkpointing every mutation;
- silent model fallback in a capability score;
- task-specific lessons learned from confirmatory or public benchmark tasks;
- modified benchmark timeouts or resources;
- uncharged verifier or recovery calls; or
- an aggregate accuracy claim without paired task-family, cost, validity, and
  trajectory evidence.

## Current external anchors

- Terminal-Bench 2.1 leaderboard and official run contract:
  <https://www.tbench.ai/leaderboard/terminal-bench/2.1>
- Terminal-Bench 2.1 task corrections:
  <https://www.tbench.ai/news/terminal-bench-2-1>
- Infrastructure sensitivity in agentic evaluations:
  <https://www.anthropic.com/engineering/infrastructure-noise>
- Benchmark signal/noise and task contamination concerns:
  <https://openai.com/index/separating-signal-from-noise-coding-evaluations/>
- A deliberately small competitive coding-agent scaffold:
  <https://github.com/SWE-agent/mini-swe-agent>
