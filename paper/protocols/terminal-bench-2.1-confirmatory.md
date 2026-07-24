# Confirmatory reliability protocol: Terminal-Bench 2.1

Protocol identifier: `PRAxa-TB21-2.0`  
Protocol state: prospective; **HOLD**  
Confirmatory provider trials executed: **0**  
Promotion or production authority conferred: **none**

## 1. Question and scope

This study asks whether one frozen Praxa reliability system improves
terminal-task completion over the corresponding baseline system under the
official Terminal-Bench 2.1 task, timeout, and resource contract. The treatment
is the complete actor plus harness and, when selected, its separately bound
verifier. The estimand is not an isolated harness algorithm with model calls
held absent. This study replaces the earlier 12-task descriptive pilot as the
confirmatory reliability test.

The unit of generalization is the 89-task Terminal-Bench 2.1 population—not all
software work, all models, or production Praxa. Repository tests, controlled
runtime governance results, promotion receipts, and production observations are
separate evidence lanes and do not enter the benchmark score.

The Terminal-Bench team documents the dataset as
`terminal-bench/terminal-bench-2-1`, comprising all 89 tasks in the
Terminal-Bench 2.1 corrected release, run through
Harbor with five attempts (`-k 5`). The official leaderboard prohibits changing
task timeouts or resources. This protocol adopts those constraints verbatim:

- <https://www.tbench.ai/docs/run-terminal-bench-2-1>
- <https://www.tbench.ai/news/terminal-bench-2-1>
- <https://www.tbench.ai/leaderboard/terminal-bench/2.1>

## 2. Evidence stages

1. **Local conformance:** validate prompts, schemas, event accounting,
   checkpoint identity, rollback, recovery, cost collection, and the trial
   recorder at pinned revisions. This is prerequisite evidence only.
2. **Development ablation:** under a development-only ACTIVE manifest that
   binds D0--D7 but does not claim that a selected candidate already exists, use the prespecified eight-task subset of the
   published Terminal-Bench Core 0.1.1 pilot that excludes four identifiers
   present in Terminal-Bench 2.1, subject to the similarity audit in Section 4,
   to select exactly one candidate. Development outcomes are exploratory and
   cannot enter the confirmatory estimate.
3. **Controlled provider confirmation:** after development is locked, issue a
   new confirmatory-only ACTIVE manifest binding the selected candidate, then run the frozen baseline and candidate
   on all 89 Terminal-Bench 2.1 tasks with five attempts per task and arm. This
   stage contains 890 valid trials and is the highest evidence lane reached by
   this protocol.
4. **Protected promotion:** remains HOLD. Statistical acceptance is evidence,
   not serving authority.
5. **Production observation:** remains HOLD and requires a separate authorized
   protocol, deployment receipt, rollback path, and operational oracle.

## 3. Common execution contract

Before each stage activates, its signed preregistration binds the artifacts
available and required for that stage. The development manifest binds D0--D7,
the development corpus, overlap audit, common actor, tools, budgets, and
selection rule. The later confirmatory manifest additionally binds the selected
candidate and R0/R1 artifacts. It is invalid to use one manifest to authorize
both stages or to fill a pre-development candidate field retrospectively. Each
applicable manifest binds:

- exact source-tree and artifact hashes for every arm authorized by that stage,
  with the selected candidate required only in the confirmatory manifest;
- Harbor version and lockfile, dataset revision and digest, all 89 task
  manifests, task image digests, and official scorer/test digests;
- agent wrapper, base system prompt, task prompt rendering, tool catalog,
  dependency lock, and configuration hashes;
- requested and resolved immutable actor and verifier provider-model
  identifiers, API/runtime versions, provider regions, sampling parameters,
  reasoning/effort settings, and context limits;
- official task timeouts and CPU, memory, disk, network, and accelerator
  resources without modification;
- per-trial agent token/step ceilings, which must be equal across arms and fit
  within the official task limit;
- concurrency, retry, provider-backoff, cache-isolation, and provider-capacity
  isolation policy;
- pricing schedule and currency timestamped before the run;
- sealed ordered randomization schedule, spend ceiling, and artifact
  destination; and
- scorer parser, analysis environment, code hashes, and publication commit.

If each invoked provider cannot expose a resolved immutable model identity or a
stable version window covering the study, the protocol cannot activate. Both
arms use the same actor model, actor sampling, base actor prompt, task rendering,
core tools, context window, credentials, network policy, total token/step
ceiling, and official resources. A candidate-selected verifier model, verifier
prompt, verifier calls, and control messages are explicit treatment components;
their identities, sampling, usage, latency, and full cost are bound and counted
rather than attributed to the common actor. Fresh official task containers are
created for every attempt. No generated files, conversation state, summaries,
provider caches under experimenter control, or checkpoints cross trials.

Actor traffic for the two arms must use capacity-isolated quota pools with the
same actor limits, region, and model binding. Candidate-only verifier traffic
uses a third pool and cannot consume actor capacity or delay a later baseline
position. If the provider cannot guarantee that isolation, the study cannot
activate. The preregistration binds the pools, quota limits, concurrency,
backoff, and a provider-throttling monitor. Any observed cross-pool throttling,
quota coupling, or scheduler interference is a study-level binding failure: the
affected run is not pooled or repaired selectively.

## 4. Development ablations and candidate freeze

The development set uses exactly eight identifiers from the published
Terminal-Bench Core 0.1.1 pilot: `fix-permissions`, `csv-to-parquet`,
`heterogeneous-dates`, `decommissioning-service-with-sensitive-data`,
`new-encrypt-command`, `processing-pipeline`, `cron-broken-network`, and
`fix-pandas-version`. The four legacy identifiers also present in Terminal-Bench
2.1—`nginx-request-logging`, `openssl-selfsigned-cert`, `sanitize-git-repo`, and
`sqlite-db-truncate`—are prohibited from development selection. The development
set is never described as Terminal-Bench 2.1 evidence. Eight prespecified
configurations run for `8 × 3 × 8 = 192` development trials:

| ID | Configuration |
|---|---|
| `D0_baseline` | Existing task loop; no added planning, verification, checkpoint/rollback, or recovery policy. |
| `D1_plan_only` | Budget-aware plan and step allocation only. |
| `D2_checkpoint_only` | State checkpoint before a potentially destructive edit and rollback only after a deterministic regression signal. |
| `D3_recovery_only` | Bounded retry/recovery policy only; no verifier. |
| `D4_same_model_verify` | One post-work verification round using the actor model and no rollback. |
| `D5_independent_verify` | One post-work verification round using a separately bound verifier model and no rollback. |
| `D6_full_static` | Planning, checkpoint/rollback, recovery, and one independent verification round on every task. |
| `D7_selective_independent` | Planning and checkpointing; independent verification only after tool error, explicit uncertainty, failed deterministic check, or remaining-budget contradiction; one recovery attempt. |

All configuration behavior is frozen in code before development execution.
There is no manual per-task tuning. Before development begins, an independent
custodian performs an exact-hash, normalized instruction n-gram, expected-output,
test-logic, and container-dependency similarity audit between these eight tasks
and all 89 Terminal-Bench 2.1 tasks. The audit code, thresholds, pairwise report,
and corpus hashes are sealed. Any material task, solution, test, or artifact
overlap blocks activation; the affected item cannot be silently replaced. A
fully disjoint development suite may be adopted only in a new preregistration
before any development outcome is observed.

An arm is eligible only if it (a) passes at
least as many development trials as `D0`, (b) has mean provider cost per trial
no more than 125% of `D0`, (c) has p95 wall-clock duration no more than 150% of
`D0`, and (d) violates no benchmark-integrity or protected governance check.

Among eligible arms, selection is deterministic: greatest pass count, then
lowest provider cost per successful trial, then lowest total output tokens,
then lowest p95 wall-clock duration, then lexicographically smallest arm ID. If
no non-baseline arm is eligible, the confirmatory study does not activate. The
selected configuration is materialized as a clean candidate artifact and its
hash, prompt, model roles, trigger policy, and budgets are signed before any
Terminal-Bench 2.1 result is collected. `D0` becomes the frozen baseline.

Development traces, the overlap audit, and all losing ablations are released
with exploratory labels. No Terminal-Bench 2.1 task outcome may influence
selection or repair.

## 5. Confirmatory design

There are two arms:

- `R0_frozen_baseline`; and
- `R1_frozen_candidate` selected under Section 4.

The confirmatory contrast is the two complete systems. `R0` invokes only the
common actor. `R1` invokes the same actor and any selected verifier named in its
frozen candidate artifact. Actor and verifier bindings use distinct,
role-prefixed identifiers; invocation and usage rows link by role to the unique
top-level binding. A gain cannot be described as harness-only or
model-held-constant when the selected treatment includes another model.

Every one of the 89 official tasks receives five attempts per arm. The intended
sample is therefore 445 valid trials per arm and 890 total. No task may be
removed for difficulty, cost, failure, suspected contamination, or an
unfavorable outcome after activation.

The allocation block is one task. Each block contains ten positions: five
baseline and five candidate. Before execution, the independent custodian draws
one uniformly random permutation of those ten labeled allocation units with a
cryptographically secure shuffle, seals the complete ordered schedule, and
publishes its content hash. The realized draw is reproduced from that released
schedule and its pre-execution hash, not from an unreleased seed. Execution is
interleaved in the registered order, subject only to the preregistered
concurrency ceiling; no two attempts share a container. Replicate indices are
assigned before execution and recorded even when a provider does not accept an
explicit sampling seed. The primary randomization test enumerates the stated
within-task allocation distribution and therefore does not depend on retaining
the custodian's generator seed.

The Harbor runner must retain the semantics of `-k 5` for each arm, use the
official dataset, and preserve official timeouts and resources. Scheduling or
custom-agent import code may interleave attempts but may not alter a task image,
instruction, test, timeout, resource, oracle, or network contract. An official
oracle smoke test on the first five tasks verifies environment readiness before
provider activation; its output is not part of either arm.

## 6. Hypotheses, estimands, and decision labels

For task `t` and arm `a`, let `p_ta` be passes divided by five. The primary
estimand is the equally task-weighted difference:

```
Delta_accuracy = mean_t(p_t,R1 - p_t,R0), for all 89 tasks.
```

### Primary hypothesis

- `H0`: `Delta_accuracy <= 0`.
- `H1`: `Delta_accuracy > 0`.

Confirmatory accuracy superiority requires both a one-sided studentized blocked
randomization-test p-value below 0.025 and a two-sided 95% randomization-based
Neyman confidence interval whose lower bound exceeds zero. The studentization
targets the weak null of zero average effect over the fixed 89-task benchmark;
it does not pretend the tasks were sampled from an undefined superpopulation.
Otherwise the result is `not demonstrated`; a nonsignificant result is not
evidence of equivalence.

If the registered studentized statistic has zero or non-finite standard error,
the primary test is `non-estimable` and superiority is not demonstrated. No
zero-width confidence interval or ad hoc continuity correction is substituted.
Synthetic all-zero, all-one, and constant-discordant records must exercise this
rule before confirmatory activation.

The minimally relevant effect is +0.10 absolute task-weighted accuracy. Before
activation, a design-stage simulation using only development data and arm-blind
Terminal-Bench 2.1 task metadata must show at least 80% power at one-sided
alpha 0.025 for that effect under the registered analysis. If it does not, this
k=5 study may still run for official comparability but must be labeled
underpowered for the minimally relevant effect before outcomes are observed.

### Key secondary resource estimands

- input, cached-input, output, and reasoning tokens per valid trial;
- provider cost per valid trial and per successful trial;
- wall-clock duration per trial and task block;
- verification rounds, checkpoints, rollbacks, recoveries, and fallbacks;
- accuracy per million input-equivalent tokens and per US dollar; and
- paired task-level accuracy differences and resource deltas by registered task
  metadata strata.

An accuracy-superior result is labeled `efficient superiority` only when the
candidate's provider cost per successful trial is no greater than baseline and
its p95 wall-clock duration is no more than 150% of baseline. Otherwise it is
`accuracy superiority with overhead`. Equal or worse accuracy with greater
total cost is `empirically dominated for this binding`. These labels are
scientific summaries and have no promotion authority.

### Secondary reliability outcomes

Report pass@1 as trial accuracy, pass@5 as the proportion of tasks with at least
one pass, all five-out-of-five task success, within-task pass-count distribution,
task-level gain/loss/tie counts, and outcome stability across attempts. Because
pass@5 is a deterministic transform of the five outcomes, its uncertainty is
computed at the task level and it is not the primary endpoint.

## 7. Valid and invalid trials

A valid trial uses every bound artifact, starts the registered agent in a fresh
official task container, delivers the task instruction, and produces an
official test result or a valid task timeout. The following remain valid
failures: agent refusal, malformed action, agent exception, agent-caused network
or dependency failure, context exhaustion, token/step exhaustion, official task
timeout, failed tests, missing deliverable, and a scorer-null wrapper field when
the underlying official test artifact unambiguously records failure.

A trial is invalid only when outcome-independent evidence establishes one of:

- source, prompt, model, dataset, task image, scorer, timeout, resource, or
  configuration digest differs from the preregistration;
- container provisioning or orchestration fails before task delivery;
- provider rejects the request before the first generated token because of a
  documented provider-wide 429/5xx/authentication outage unrelated to the arm;
- the independent capacity monitor establishes cross-arm quota coupling or
  candidate-verifier interference with actor scheduling;
- host failure terminates both the container and independent collector;
- official tests cannot start because the test artifact or runner is missing or
  corrupt and the agent did not cause that state;
- the raw official scorer artifact is absent or cryptographically corrupt, so
  no pass/fail outcome can be recovered.

Parser-null alone is not an invalidity reason. Validity is adjudicated using
pre-outcome infrastructure records by two arm-blinded reviewers, with a third
resolving disagreement, before the relevant scorer output is unsealed.

An invalid trial receives at most two replacement attempts after the original
schedule, using the same task, arm, replicate index, and registered binding. All
records remain in the artifact bundle and are linked. If any task has fewer than
five valid trials in either arm after replacements, the study is incomplete:
the primary superiority test is not run, no official all-task result is claimed,
and descriptive available-case results are clearly labeled non-confirmatory.

Arm unblinding, task-conditioned outcome leakage, benchmark-canary exposure,
credential/privacy compromise, or result access by an investigator who can
change the candidate is a study-level integrity breach, not a per-trial
invalidity. It cannot be repaired with a replacement. Collection terminates,
all attempted records remain in the artifact bundle, and any resumed experiment
requires containment, independent review, and a new preregistration.

## 8. No outcome peeking

Before the first confirmatory call, an independent custodian publishes the
signed active manifest and stores the arm key separately. Trial records, model
messages, terminal traces, test outputs, pass/fail values, token totals, and
provisional aggregates write to sealed storage. Investigators who can modify
either arm cannot query them until all 890 valid trials and validity decisions
are locked.

An operations view may expose only trial ID, task-blind block ID, started/ended
state, infrastructure health code, elapsed time, aggregate spend without arm,
and whether a pause threshold is reached. It may not expose arm, task name,
tokens by arm, model text, test text, score, pass/fail, or comparative rate.
Analysis code is frozen and tested on synthetic records before unsealing.

## 9. Stopping and binding drift

There is no interim efficacy, harm, or futility analysis. Collection completes
only after the full valid design or ends as an explicitly incomplete study.
Operational execution pauses, without outcome access, if:

- total spend reaches 80% of the registered hard ceiling;
- rolling infrastructure-invalidity exceeds 5% over 100 attempted trials;
- provider availability over the last 50 requests falls below 95%.

After a transient operational outage, unchanged trials may resume under the same
binding. A credential, privacy, canary, sandbox-escape, unblinding, or outcome
leakage event terminates the study. A model alias resolving to a different
snapshot, provider-side behavior change, price change affecting cost inference,
runner upgrade, or any other binding change also terminates the study. Pre- and
post-change trials are never pooled. A new study identifier and preregistration
are required.

## 10. Required artifacts and reporting

The public evidence package must contain or content-address:

- HOLD and active preregistrations, signatures, trusted timestamps, and hashes;
- complete environment, source, dataset, model, prompt, tool, image, scorer,
  budget, pricing, randomization, and analysis bindings;
- one schema-valid record per original and replacement trial;
- Harbor manifests, raw official test outputs, task/container logs, model and
  tool traces after license/privacy redaction, token usage, receipts, and costs;
- arm-blinded validity decisions and database-lock record;
- exact analysis environment and code regenerating every number, table, and
  figure from trial records; and
- a CONSORT-style flow of scheduled, attempted, invalid, replaced, valid, and
  analyzed trials by arm without concealing any task.

The paper reports all primary and secondary outcomes, all 89 task results,
non-estimable, tied, or harmful findings, exclusions, deviations, and resource overhead. It may not
claim general model improvement, production reliability, user benefit, or
deployment readiness. A benchmark result cannot sign a promotion receipt.
