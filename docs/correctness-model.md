# Correctness model

The suite treats implementation reachability and behavioral correctness as orthogonal axes.

## What wiring proves

`verified-wired` proves that a definition has fixed-snapshot evidence and a real construction, registration, callsite, or reachability path. It does not prove that parameters are correct, state transitions preserve invariants, failures propagate, retries are idempotent, resources are released, cancellation stops work, or behavior matches product requirements.

## What a Finding records

`FND-*` objects capture bounded correctness conclusions. A useful Finding records:

- status and category;
- severity and confidence;
- expected behavior and the independent basis for that expectation;
- actual behavior visible in source or controlled verification;
- violated invariant or contract;
- trigger conditions and entrypoint reachability;
- affected Entity, Flow, State, Claim, Test, and Verification IDs;
- counterevidence and mitigating controls;
- impact, limitations, and report projection locations.

Recommended statuses are:

- `confirmed-defect`
- `suspected-defect`
- `robustness-risk`
- `contract-gap`
- `accepted-tradeoff`

A concern must not be upgraded to `confirmed-defect` merely because a reviewer dislikes the design. Confirmation needs an independent contract, an internal invariant, a deterministic source-level counterexample, controlled runtime reproduction, or another contradiction that cannot be true simultaneously.

## No false assurance

The strongest honest negative conclusion from a bounded static review is:

> No counterexample was found for the reviewed invariants in the selected Snapshot and scope.

It must not be shortened to “correct,” “safe,” “bug-free,” or “production ready.” Missing requirements remain a `contract-gap`, even when code and tests agree.

## Comparison boundary

Finding counts are not comparable quality metrics. Two packages can differ because of review depth, scope, source accessibility, specification quality, dynamic verification, or project size. The paired comparison Skill therefore compares the mechanisms and the nature of findings, while explicitly refusing rankings or aggregate defect scores.
