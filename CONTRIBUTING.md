# Contributing

Thank you for improving the Agent Project Analysis Skills suite.

## Principles

- Preserve the separation between evidence, inference, runtime verification, and correctness assessment.
- Preserve beginner readability without deleting source-level boundaries.
- Keep the two report paradigms distinct: A teaches causally; B navigates implementation.
- Treat `compare-agent-projects` as a downstream consumer of the upstream package contract.
- Never turn Finding counts into project rankings.
- Do not add project-specific facts, copied documentation, secrets, personal paths, or generated reports to an installable Skill folder.

## Making a change

1. Create a focused branch.
2. Edit the smallest relevant Skill or repository-level document.
3. Update the report-package contract when an upstream field or status changes.
4. Add or update a regression test for validator, packaging, compatibility, or safety behavior.
5. Run all local checks shown in the root README.
6. Describe whether the change is backward compatible and whether it affects generated reports.

## Skill package rules

Each installable folder under `skills/` must contain a `SKILL.md` whose frontmatter `name` exactly matches the directory. Keep repository-oriented files such as README, changelog, contributing, and CI configuration at repository level, not inside an installable Skill folder.

References should be loaded progressively from `SKILL.md`. Scripts should remain dependency-light, deterministic, and safe for read-only source analysis.

## Evidence protocol changes

A status semantic change is a protocol change, not a wording cleanup. Include:

- old and new meaning;
- migration or normalization rule;
- validator behavior;
- A and B projection behavior;
- downstream comparison behavior;
- a clean fixture and an intentionally invalid fixture.

## Pull request checklist

- [ ] No secrets, credentials, personal filesystem paths, or private repository identifiers were added.
- [ ] The two Skills still pass package validation.
- [ ] Python scripts compile and unit tests pass.
- [ ] Examples distinguish `verified-wired` from correctness.
- [ ] New Findings use bounded language and include counterevidence/limitations.
- [ ] Existing report packages remain compatible, or a migration is documented.
