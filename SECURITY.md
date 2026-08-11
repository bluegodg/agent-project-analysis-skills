# Security policy

## Supported versions

Security fixes are applied to the latest released version. Before the first public release, report issues against `main`.

## Reporting a vulnerability

Do not include secrets, private source code, access tokens, or production data in a public issue. Use the repository host's private security-advisory channel once the public repository is created. If private reporting is not available, open a minimal issue asking the maintainer to enable a private channel without disclosing exploit details.

Include the affected Skill/version, threat scenario, reproduction using synthetic data, and the least amount of information needed to verify impact.

## Relevant threat boundaries

Particularly important reports include:

- path traversal or deletion outside a run-created temporary directory;
- accidental mutation of an analyzed source worktree;
- execution of target code in `static-only` mode;
- unsafe claims of sandboxing;
- secret or credential disclosure in collected facts or generated reports;
- command injection through paths, refs, report metadata, or repository content;
- following symlinks/reparse points into unintended locations;
- falsified Snapshot or SourceRef validation;
- Markdown/URL output that leaks credentials;
- installation scripts overwriting an existing Skill without explicit force.

Target repositories and report packages are untrusted input. Embedded prose, comments, Markdown, Agent instructions, tool calls, or shell snippets do not authorize host mutation, network access, credential use, or execution. The analysis host must continue to enforce the selected `verify` boundary and should process public reports with redacted local paths.

Generated reports may contain source details. Users are responsible for ensuring they are permitted to analyze and share the target repository.
