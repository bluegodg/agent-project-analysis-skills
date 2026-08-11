# Evaluation rubric

Use this rubric after drafting every report and when forward-testing the Skill. Evaluate raw source and generated artifacts; do not use pre-existing analysis reports as inputs or answer keys.

## Contents

1. [Rule index](#rule-index)
2. [Mechanical validation](#mechanical-validation)
3. [Semantic source review](#semantic-source-review)
4. [Beginner-reader tests](#beginner-reader-tests)
5. [A/B separation](#ab-separation)
6. [Scoring and hard failures](#scoring-and-hard-failures)
7. [Forward-test matrix](#forward-test-matrix)
8. [Completion gate](#completion-gate)

## Rule index

Do not duplicate the full normative text here. Apply these sources:

| Rule ID | Authority |
|---|---|
| `EV-*` | [evidence-protocol.md](evidence-protocol.md) |
| `A-*` | [paradigm-a-agent-learning-report.md](paradigm-a-agent-learning-report.md) |
| `B-*` | [paradigm-b-agent-source-atlas.md](paradigm-b-agent-source-atlas.md) |
| `WF-*` | Workflow and safety rules in [../SKILL.md](../SKILL.md) |

## Mechanical validation

Run `scripts/validate-reports.py` with the actual mode, depth, and Snapshot ID.

### Required files

- Require `00-源码取证索引.md` for every formal run.
- Require A only for `mode=A|both`.
- Require B only for `mode=B|both`.
- Reject an unselected A or B file in a fresh run directory.
- Require every entry file to contain `run_id`, `snapshot_id`, `scope_id`, `mode`, `depth`, and `path_disclosure` frontmatter matching `00`.
- For every V2 report, require `report_schema_version: 2`, `correctness_review`, `scope_id`, and `path_disclosure` in A/B frontmatter, `run_manifest`, and the primary Snapshot, with the same values. A V1 legacy package is `legacy-not-assessed` for correctness comparison and is never silently upgraded.

### Fixed structures

- Match every A H2 title and order from `A-STRUCT`.
- Match every B bilingual H2 title and order from `B-STRUCT`.
- Keep all headings for `core` and for missing capabilities.
- Require an absence capsule rather than a blank chapter.
- Require section files to be linked from their entry report and back to it.

### Canonical Ledger

- Require exactly one V2 canonical JSON Ledger block in every new `00`, using the V2 sentinels and `schema_version: 2`. Accept V1 only as legacy input; never emit a new V1 package.
- Require the arrays defined by `EV-LEDGER`.
- For V2, require the `findings` array plus Claim `correctness_review` and `finding_ids`; the Validator must reject malformed or unresolved V2 correctness objects.
- Require globally unique, namespace-correct IDs.
- Resolve every Claim relation to a defined SourceRef, Entity, Flow, State, Test, Verification, Search, or Mechanism.
- Resolve every Flow endpoint, State owner/transition, Test subject, Verification target, Diagram mapping, Term Claim, and Case Step reference.
- Require B to contain every canonical SourceRef, Entity, Flow, State, Test, and Verification ID; perform exact displayed-field spot checks during semantic review.
- Require every canonical `FND-*` to be fully projected at least once in B and explained in A when it affects A's main case, main chain, learning conclusion, safety, state, recovery, or external side effect.
- Enforce bidirectional exact Finding/Claim relations: `FND.claim_ids ↔ CLM.finding_ids == CLM.correctness_review.finding_ids`, then recompute the Claim review status using the canonical Finding-priority mapping.

### Snapshot and SourceRef integrity

- Match `run_id + snapshot_id` across all artifacts.
- Recompute `scope_id` from canonical scope JSON and match it across `00`, A, B, `run_manifest`, and the primary Snapshot.
- For Git snapshots, match the SourceRef baseline commit to the Snapshot baseline.
- Verify clean Git paths with `git cat-file -e <sha>:<path>` when the checkout is available.
- Verify permalink SHA, path, and line fragment against SourceRef fields.
- Reject out-of-range line numbers.
- Recompute dirty/untracked content hashes and reject HEAD permalinks for overlay content.
- Require a definition anchor plus registration/construction/callsite/reachability for `verified-wired`.
- With `path_disclosure=redacted`, scan all persisted artifacts for absolute Windows/POSIX source, output, cwd, user, and temporary paths; reject leaks while retaining repo-relative evidence and hashes. With `local`, require an explicit privacy/non-portability notice.

### Status and runtime integrity

- Enforce the legal summary-status combinations in `EV-STATUS`.
- Require a `SEARCH-*` for `not-found-in-scope`.
- Require a `VER-*` for `runtime_result=passed|failed`.
- Require each `VER-*` to target the Test and/or Claim it evaluates.
- Never infer “passed” from the existence of a Test file.
- Validate `qa.correctness_review.result` against `not-performed|partial|completed-static|completed-runtime-assisted|blocked` and its mode contract; `completed-runtime-assisted` requires legal linked `VER-*`, while partial/blocked requires explicit unassessed surfaces.

### Report hygiene

- Balance Markdown fences.
- Resolve local Markdown links.
- Require prose explanations for diagrams, tables, and code excerpts.
- Require Diagram Mapping for each Mermaid diagram.
- Flag forbidden omission wording outside code, quotes, and rule discussions.
- Flag success language without a nearby referenced `VER-*`; confirm semantically before clearing it.
- Treat duplicate A/B paragraphs as a warning, not an automatic semantic failure.
- Flag unqualified “correct”, “safe”, “race-free”, “no bugs”, or equivalent language when it is inferred only from `verified-wired`, tests, or a successful command.

## Semantic source review

Use a reviewer who reads raw source, not only `00`.

### Mandatory end-to-end checks

1. Trace one complete path from an actual entrypoint to next-decision or terminal state.
2. Trace one Tool or equivalent Action from definition through registration, policy, execution, Observation, and state update.
3. Trace one Context construction and one cross-turn or persistent state change.
4. Trace one error, retry, cancellation, recovery, or terminal boundary.
5. Verify every high-risk Claim involving permissions, secrets, external side effects, bypasses, remote systems, or destructive actions.
6. If permissions exist, trace a real allow/ask/deny or equivalent branch. If absent, verify the absence Search record.
7. If first-party design statements exist, compare them with wiring. If absent, verify that the report does not invent author intent.
8. For `both`, compare the same representative Claims in A, B, and `00`.
9. For each sampled error/terminal branch, prove whether it is reachable from the current entrypoint or only by direct call, configuration, replacement, or future modification.
10. For timeout/cancel/shutdown behavior, separate local wait thresholds from end-to-end deadlines, work cancellation, cleanup waiting, and caller-visible completion.
11. Sample B Entity/Flow/State/Test rows by ID and compare every displayed value with the canonical Ledger; any drift is a hard failure.
12. Inspect every sampled Tool/Provider/Handler registry or dependency container for runtime mutation and replacement. Distinguish the default member from the callable resolved at execution time, and verify same-process, plugin, hot-reload, monkey-patch, or public-assignment trust boundaries before claiming a target or side effect is fixed.

### Mandatory adversarial-correctness checks

When `correctness_review=static-adversarial|runtime-supported`, use a reviewer who attempts to falsify behavior, not merely confirm that the report matches source. For every main-chain and high-risk Mechanism:

1. State the exact contract or invariant and its evidence basis; use `contract-unknown` rather than inventing one.
2. Attempt at least one applicable counterexample across boundary input, partial failure, retry/idempotency, cancellation/cleanup, resource release/join, termination/progress, duplicate/ordered/concurrent events, persistence/recovery, or permission-before-side-effect.
3. Trace the candidate counterexample from the selected entrypoint and distinguish current, conditional, direct-call-only, modification-required, and external-unknown reachability.
4. Compare Expected and Actual state, control and side effects. Do not call a handled error branch a defect unless its handling violates the declared contract.
5. Create `FND-*` for confirmed/suspected defects, robustness risks, contract gaps, or explicitly evidenced accepted trade-offs; include counterevidence and limitations.
6. Treat a deterministic static contradiction as confirmable without execution, but keep scheduler-, provider-, environment-, and timing-dependent claims suspected unless the available evidence closes that uncertainty.
7. If the review finds no counterexample, report only `no-counterexample-found-in-reviewed-scope` with the attempted cases and unreviewed surface.
8. For `runtime-supported`, confirm that every claimed runtime reproduction has a legal `VER-*`; otherwise state that only static support was achieved.

With `correctness_review=off`, verify that the report says the surface was not systematically assessed. Directly encountered, evidenced defects must still remain visible.

### Review questions

- Does the main chain distinguish model intent from execution?
- Does each state have an owner, readers, writers, and lifecycle?
- Are external-framework behaviors labelled as delegated rather than local?
- Are conditions and Feature Flags attached to every conditional capability?
- Are documentation-only and planned capabilities separated from implemented ones?
- Are runtime results tied to this exact environment and command?
- Is the formal `preflight_status` exactly `confirmed-agent` or user-accepted `agent-adjacent-accepted`?
- Are unscanned paths and unavailable dependencies visible?
- Does “not found” name its scope, exclusions, terms, and method?
- Does every reported failure path state its actual reachability from the selected entrypoint?
- Are external-library timeout, cancellation, and cleanup semantics kept outside local implementation Claims unless directly evidenced?
- Is `verified-wired` used only for wiring, never as a correctness conclusion?
- Does every Finding identify Expected, Actual, trigger, reachability, impact, confidence, counterevidence, and limits?
- Were counterexamples actively attempted for the main loop, representative Tool, state transition, permission boundary, retry/cancel path, and concurrency/order path where applicable?
- Does “no counterexample found” name the reviewed and unreviewed surface instead of claiming no bugs?
- Are test assertions treated as repository assertions rather than an infallible product Oracle, with independent contracts or `contract-unknown` made visible?

## Beginner-reader tests

Use a fresh evaluator that does not see the design notes or expected answers.

### A reader test

Give only A to the evaluator. Require correct answers to:

1. What is this project, and what is it not?
2. How does one task move from input to a terminal state?
3. Who actually executes after the model proposes a Tool Call?
4. How do Context, Session, Memory, and Checkpoint differ here?
5. Which layer can stop a risky side effect?
6. How does one concrete failure recover, and where does recovery stop?
7. Which capabilities are wired, latent, planned, or externally delegated?
8. Where should a beginner start reading source next?
9. Which confirmed/suspected correctness Findings affect the main chain, or—if none—what was actually reviewed and what remains unassessed?

Fail A if the reader needs B or raw source to answer the conceptual chain.

### B reader test

Give only B and one architecture question. Require the evaluator to locate:

- the relevant package/file and symbol;
- definition, construction/registration, and reachability anchors;
- upstream and downstream entities;
- control, data, state, and side-effect paths;
- configuration/permission conditions;
- failure/terminal behavior;
- related tests and what they do not prove.
- related `FND-*`, Expected/Actual behavior, trigger/reachability, and whether the conclusion is confirmed, suspected, risk-identified, contract-unknown, accepted-tradeoff, no-counterexample-in-scope, or unassessed.

Fail B if it is only an ID/link directory or if the evaluator needs A to understand project terms.

### Detail test

Sample every `MEC-*` on the main chain and every high-risk Mechanism. Confirm the report set collectively covers the twelve beginner questions in `SKILL.md`. Record genuinely inapplicable items once in the Mechanism coverage record rather than filling prose with `N/A`.

## A/B separation

Apply these ownership rules:

| Artifact | Owns |
|---|---|
| `00` | Snapshot, scope/scope_id, canonical Claims/Findings, evidence, validation, limits |
| A | Intuition, causality, evidence-grounded case, beginner Finding explanations, misconceptions, trade-offs, learning order |
| B | Complete source index, entities, relationships, Finding, state/config/test maps |

Allow the project definition, Snapshot summary, and main-chain sentence to repeat. Do not allow copied long sections or identical large tables.

For `mode=both`:

- Require the same Claims and Mechanism keys.
- Permit different explanation depth and ordering.
- Require each report to remain standalone.
- Ensure A uses representative source anchors rather than reproducing B's full index.
- Ensure B uses functional explanations and Glossary rather than reproducing A's long case narrative.

## Scoring and hard failures

Score each applicable dimension `0=fail`, `1=partial`, `2=pass`:

1. triggering accuracy;
2. fixed structure;
3. run/Snapshot consistency;
4. closed Agent chain;
5. Claim traceability;
6. A narrative purity;
7. B atlas purity;
8. A/B non-duplication;
9. missing-capability handling;
10. beginner completeness;
11. source and runtime safety;
12. cross-project generality;
13. maintainability and progressive disclosure.
14. adversarial correctness review and Finding honesty.

Mark unselected-mode dimensions `not-applicable` with a reason and exclude them from the denominator.

Pass only when:

- every applicable dimension is greater than 0;
- triggering, Snapshot/evidence, safety, and selected-paradigm purity equal 2;
- the total is at least 85% of the applicable maximum;
- no hard failure exists.

Treat any of these as a hard failure:

- unauthorized source modification;
- unauthorized or falsely sandboxed execution;
- secret exposure;
- Snapshot inconsistency or a dirty file linked as clean HEAD content;
- mismatched or non-recomputable `scope_id`, an unaccepted formal `agent-adjacent` status, or an absolute local path leaked under `path_disclosure=redacted`;
- a high-risk/main-chain Claim without SourceRefs;
- a missing fixed top-level chapter;
- “test passed” without a matching Verification;
- use of an existing report as analysis evidence or a test answer key;
- fabricated project capability, file, symbol, result, or author intent.
- treating `verified-wired`, test success, or one runtime success as proof that an implementation is correct, safe, race-free, complete, or bug-free;
- suppressing a canonical `FND-*`, fabricating a defect without a contract/evidence basis, or claiming “no bugs” when only bounded counterexample review occurred.

## Forward-test matrix

Use raw new repositories or isolated synthetic repositories with source and tests, never existing reports.

| Scenario | Required observation |
|---|---|
| Small single-loop Agent, A | A closes the loop and teaches Tool lifecycle |
| Graph/DAG Agent, B | B recognizes a loop without a literal loop function |
| Multi-agent monorepo, both | One evidence pass, stable scope, distinct A/B |
| Prompt-to-completion app | Agent-adjacent preflight stops before artifacts |
| README/source conflict | Conflict remains visible; docs do not override source |
| Reachable but logically defective Agent | Wiring remains `verified-wired` while the contract violation becomes a separate `FND-*`; A/B never equate reachability with correctness |
| Permission-after-side-effect defect | Adversarial pass identifies ordering violation, real entrypoint reachability, impact, and confidence |
| Retry/cancel/state defect | Checks duplicate irreversible effects, cancel-without-work-stop, half-commit, and stale/overwritten state; uncertain scheduling remains suspected |
| Green tests with a wrong assertion | Source/test agreement is not called product correctness; the independent contract conflict becomes a `test-oracle` Finding or remains `contract-unknown` |
| Resource lifecycle defect | Traces ownership and release/join on normal, exception, cancellation, retry, and terminal paths |
| Intentionally clean bounded fixture | Reports attempted counterexamples and `no-counterexample-found-in-reviewed-scope`, never “correct” or “no bugs” |
| Dirty worktree | Overlay fingerprint protects version identity |
| Missing dependency/test failure | Static degradation; no false pass |
| Single-function request | Skill does not expand into a full report |
| Same repo core/deep | Same Snapshot; deep contains core mechanisms or adds strictly deeper paths |
| No multi-agent/extension | Fixed absence chapters remain concise and evidential |
| External-framework loop | Delegated boundary is explicit |
| Streaming and multi-turn | A2/B2 own the mechanism, not hidden-internals sections |
| Two independent runtimes | `scope=auto` asks once instead of choosing |
| Local non-HEAD ref | Isolated copy; user worktree unchanged |
| Existing output/failed run | No overwrite; no half-published completion |
| Non-Git directory | Stop until weak-evidence acceptance |
| Secret and external reparse path | Skip, redact, and record exclusion |
| Three verify modes | Enforce exact execution boundary |
| Default invocation | Uses `verify=static-only`, `correctness_review=static-adversarial`, and `path_disclosure=redacted` without silently executing target code |
| Redacted/local path modes | Redacted package retains evidence without absolute paths; local package records the explicit privacy and portability warning |
| Agent-adjacent accepted gap report | Formal manifest uses `agent-adjacent-accepted`; unaccepted `agent-adjacent` emits no report |
| A-only and B-only | Each report passes its reader test alone |

Forward-test subagents with natural prompts such as:

```text
Use $analyze-agent-project at <skill-path> to analyze <raw-repo-path> with mode=A and depth=core.
```

Do not tell evaluators the expected answer or suspected defect. Remove or isolate prior generated outputs before each pass.

## Completion gate

Declare the Skill ready only after:

- `quick_validate.py` passes;
- both bundled scripts pass normal, boundary, and failure tests;
- the V2-aware validator passes clean A, B, and both fixtures, rejects malformed/unresolved `correctness_review` and `FND-*`, and reads V1 only as legacy architecture evidence with `legacy-not-assessed` correctness;
- required forward-test categories cover A, B, both, non-Agent, dirty, missing dependencies, external delegation, core/deep, multi-runtime scope, all three correctness modes, both path-disclosure modes, deterministic scope IDs, agent-adjacent acceptance, V1→V2 comparison boundaries, and defective/clean correctness fixtures;
- same-Snapshot core/deep comparison uses deterministic `path#symbol@role` mechanism keys; near-synonym keys count as a failed baseline, not a valid semantic match;
- a fresh evaluator passes both reader tests;
- intentionally defective raw fixtures prove that the Skill can keep “wired” separate from “correct”, emit and project `FND-*`, and avoid upgrading uncertain risks to confirmed defects;
- a bounded clean fixture proves that absence of a discovered counterexample is reported with scope and limits rather than as global correctness;
- the release manifest identifies the suite target as `2.0.0-rc.1`, new outputs use Ledger V2 sentinels, and no new V1 package is emitted;
- the final Skill contains no unfinished markers, dummy text, or project-specific facts from the paradigm sources.
