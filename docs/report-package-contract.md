# Report package contract

This document defines the interface between `analyze-agent-project` and `compare-agent-projects`.

## Required files

A package used for full comparison contains exactly these entry reports:

```text
00-源码取证索引.md
A-认知架构报告.md
B-源码系统地图.md
```

The package may also contain linked A/B section directories when an entry report would otherwise exceed a practical rendering limit.

## Shared identity

All three entry-report frontmatters must agree on:

- `report_schema_version`
- `skill_version`
- `run_id`
- `snapshot_id`
- V2 `scope_id`
- V2 `path_disclosure` and `correctness_review`
- `mode=both`
- `depth=deep`

The `00` report and its Ledger are authoritative for source identity, baseline commit, and the complete structured scope. A and B bind to that authority through their shared `run_id`, `snapshot_id`, V2 `scope_id`, and `evidence_index`; they do not duplicate the whole source/scope record in frontmatter. V1 has no A/B `scope_id`, so `00.run_manifest.scope` remains its only scope authority.

The `00` report owns exactly one JSON Ledger between matching versioned sentinels. A and B are projections of that Ledger, not independent fact stores.

## Correctness-review compatibility

Ledger V2 packages use `BEGIN_ANALYZE_AGENT_LEDGER_V2` / `END_ANALYZE_AGENT_LEDGER_V2`, set `schema_version: 2`, declare `run_manifest.correctness_review`, and record review completion in `qa.correctness_review`:

- `off`: architecture and evidence mapping only;
- `static-adversarial`: static, counterexample-driven review of the selected Agent mechanisms;
- `runtime-supported`: the static review plus one or more explicitly recorded runtime verifications for selected findings.

`runtime-supported` is not a whole-project correctness proof. Each runtime claim still requires a linked `VER-*`.

A Ledger V1 package is normalized by the comparison Skill to `legacy-not-assessed`. It may participate in architecture comparison when `correctness=allow-legacy`, but the downstream report must disclose that its absence of `FND-*` is not evidence of absence. It is rejected when `correctness=require-reviewed`.

## Downstream rules

The comparison Skill:

1. reads `00`, then A, then B;
2. preserves every project's Snapshot and scope;
3. compares mechanisms and state semantics, not project blurbs;
4. does not silently repair upstream evidence;
5. requests a new upstream analysis when a required package is missing or incompatible;
6. never ranks projects by Finding count, severity total, test count, or verification count;
7. labels differences in review depth, available specifications, and runtime evidence before discussing correctness findings.

## Compatibility policy

The V2 Validator may read V1 for migration and downstream architecture comparison, but V1 is never treated as correctness-reviewed. Removing fields, changing identifier meaning, changing status semantics, or adding a mandatory evidence object requires a new Ledger sentinel/schema version and an explicit migration note.
