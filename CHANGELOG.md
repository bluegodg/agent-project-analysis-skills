# Changelog

All notable changes to this project will be documented here.

## Unreleased

- Make Chinese the default GitHub README, retain a dedicated English README, and lead with the suite's practical value instead of licensing metadata.
- Improve GitHub SEO/GEO discoverability with explicit product definitions, search-oriented headings, output/use-case mapping, release navigation, and a clear Star call to action.
- Package `analyze-agent-project` and `compare-agent-projects` as one paired suite.
- Define the validated A/B report-package contract used by downstream comparison.
- Separate source wiring from implementation correctness.
- Add bounded `FND-*` correctness findings and legacy-package normalization.
- Add adversarial checks for permission ordering, retry idempotency, error propagation, loop bounds, cancellation, and test-oracle conflicts.
- Harden V2 SourceRef, scope, redaction, Finding evidence, and human-visible A/B projection validation.
- Enforce one deterministic 256-level Ledger JSON nesting limit in both Skills instead of relying on interpreter-specific recursion behavior.
- Require trusted source roots when revalidating redacted V2 packages for comparison.
- Add repository checks, installation helpers, CI, and public contribution/security documentation.
- Use one exact package manifest for repository checks, installers, and reproducible release archives.
- Pass a blind synthetic forward run that found all five planted defects plus an additional cancellation-order defect without executing the target.
- Create release-candidate tags as draft GitHub pre-releases before publishing their verified assets.
