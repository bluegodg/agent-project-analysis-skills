# Compatibility and versioning

The suite version, report schema, and Ledger schema are related but distinct.

## Version axes

- **Suite version** identifies the distributed pair of Skills and scripts. It follows semantic versioning and is stored in the repository `VERSION` file.
- **Report schema version** identifies entry-report frontmatter and fixed projection requirements.
- **Ledger schema version** identifies the canonical JSON object and its sentinel pair.

New outputs from suite `2.x` use report/Ledger schema V2. The V2 Analyzer Validator can read V1 only to preserve architecture evidence and support migration/comparison; it never upgrades V1 into a correctness-reviewed package.

## Compatibility matrix

| Input package | Architecture comparison in Compare V2 | Correctness/risk comparison in Compare V2 |
|---|---|---|
| Valid V1 `both + deep` | Allowed as `legacy-not-assessed` | Rejected |
| Valid V2, review `off` | Allowed with explicit unassessed boundary | Rejected when `require-reviewed` |
| Valid V2, review partial/blocked | Allowed with limitation | Rejected when `require-reviewed` |
| Valid V2, completed static review | Allowed | Allowed, without runtime claims unless linked `VER-*` exists |
| Valid V2, completed runtime-supported review | Allowed | Allowed only for bounded findings and linked verifications |
| Unknown schema or Validator nonzero | Rejected | Rejected |

## Change policy

- Patch releases fix wording or implementation defects without changing required fields or status meaning.
- Minor releases add backward-compatible behavior, optional tooling, or checks that do not reinterpret existing facts.
- Major releases change mandatory Ledger fields, fixed A/B skeletons, status semantics, or the downstream input contract.

Both Skills are tagged and released in lockstep. `analyze-agent-project` can be used alone; `compare-agent-projects` has a peer/runtime dependency on a compatible Analyzer Validator and should normally be installed from the same suite release.

## Migration rule

Do not rewrite an existing V1 package in place. When correctness comparison is required, rerun the V2 Analyzer into a new output directory against the same source ref/scope when available. Report the new Snapshot explicitly; never merge V1 and V2 facts into one synthetic Snapshot.
