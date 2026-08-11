# Agent Source Code Analysis & Comparison Skills for Codex

[![CI](https://github.com/bluegodg/agent-project-analysis-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/bluegodg/agent-project-analysis-skills/actions/workflows/ci.yml)

[简体中文](README.md)

> Turn an unfamiliar Agent codebase into an engineering map you can understand, trace back to source, and compare on equal terms.

`agent-project-analysis-skills` is a Codex Skill suite for Agent source-code analysis, architecture learning, implementation-risk review, and cross-project comparison. Give it a local repository or GitHub URL and it follows real entry points in a fixed source snapshot—through the model, Agent Loop, tools, observations, state updates, permission boundaries, and failure recovery—instead of merely paraphrasing the README.

Report A teaches the system, Report B makes every important mechanism navigable in source, and the `00` Canonical Ledger preserves the evidence needed to check both. When you study multiple projects, the companion Skill compares the same mechanisms under one evidence contract instead of concatenating project descriptions, listing features, or ranking from impressions.

[Download the latest release candidate](https://github.com/bluegodg/agent-project-analysis-skills/releases/tag/v2.0.0-rc.1) · [Install](#install) · [Start analyzing](#use) · [Understand the evidence boundary](#evidence-and-correctness-boundary)

Current release candidate: `2.0.0-rc.1`. Runtime requirements: Python 3.10+ and Git. The Python utilities use only the standard library.

The suite contains two independently installable but contractually connected Skills:

- `analyze-agent-project` freezes a source snapshot and produces a canonical evidence ledger, a beginner-oriented cognitive architecture report (A), and a source-level system atlas (B).
- `compare-agent-projects` consumes validated `both + deep` report packages from the first Skill and produces one mechanism-oriented cross-project comparison.

## What you get from one analysis

| What you need | Output | What it gives you |
|---|---|---|
| Understand an unfamiliar Agent project from scratch | Cognitive Architecture Report A | A beginner-friendly explanation of the Agent Loop, tools, context, state, permissions, multi-Agent behavior, and failures |
| Trace architecture concepts all the way into code | Source System Atlas B | File, symbol, call-chain, state-flow, and precise SourceRef navigation |
| Check whether each conclusion has evidence | `00-源码取证索引.md` | One canonical ledger for the source snapshot, scope, claims, findings, tests, and verifications |
| Examine code that is wired but may still be logically wrong | `FND-*` correctness findings | A separation of wiring, runtime evidence, expected behavior, actual behavior, impact, confidence, and limitations |
| Compare two or more Agent projects | Cross-project comparison report | Evidence-aligned comparison of control, state ownership, failure semantics, benefits, and trade-offs |

If this suite saves you hours of reconstructing an Agent codebase, consider giving the repository a **Star**. It makes the project easy to find again and shows which analysis and comparison capabilities are worth improving next.

```mermaid
flowchart LR
    S["Agent source repository"] --> AN["analyze-agent-project"]
    AN --> L["00 Canonical Ledger"]
    AN --> A["A Cognitive Architecture Report"]
    AN --> B["B Source System Atlas"]
    L --> C["compare-agent-projects"]
    A --> C
    B --> C
    C --> R["Cross-project mechanism comparison"]
```

## Why two reports?

Report A teaches from intuition to implementation. It follows an Agent-specialized learning path: introduction, conversation and Agent Loop, tools and observations, context, multi-Agent collaboration, extensibility, permissions and safety, internals, infrastructure, and a source-reading route. It explains every relevant concept for a reader with no prior Agent background.

Report B is a source atlas. It prioritizes fixed-snapshot SourceRefs, entities, control/data/state/side-effect flows, state ownership, tests, failure paths, configuration conditions, and precise navigation back to code.

The comparison Skill does not reopen repositories and invent a second fact base. It compares the same mechanisms across projects from compatible upstream packages and preserves each package's snapshot, scope, evidence status, and unknowns.

Within a package, `00`/the Canonical Ledger is authoritative for source identity, baseline commit, and the complete scope. A and B bind back to it through shared run/snapshot identity, V2 `scope_id`, and `evidence_index`; they do not duplicate the full scope record in their frontmatter.

## Evidence and correctness boundary

The suite separates four questions that are often conflated:

1. Does code exist?
2. Is it connected to a real entry point?
3. Was it executed in this analysis run?
4. Is its behavior correct for the intended contract?

`verified-wired` means only **wiring verified**. It does not mean correct, secure, complete, race-free, or runtime-tested. Correctness review uses explicit `FND-*` findings with expected behavior, evidence basis, actual behavior, trigger, reachability, impact, confidence, counterevidence, and limitations. “No counterexample found in the reviewed scope” is never rewritten as “no bugs.”

This project is a source-analysis and learning tool. It is not a substitute for a security audit, formal verification, production testing, or an independent product specification.

Generated reports can expose source structure and may quote small code fragments. Keep private-source reports private, record the target repository's license, prefer fixed-commit links over long excerpts, and review attribution/NOTICE obligations before sharing. If no redistribution license is found, do not assume that a public repository grants permission to republish its code or documentation.

## Install

Clone this repository and install both Skill directories together:

```powershell
.\scripts\install.ps1
```

or:

```bash
./scripts/install.sh
```

The scripts first validate the repository and then copy exactly the declared Skill-package manifest into `${CODEX_HOME}/skills` when `CODEX_HOME` is set, otherwise into `~/.codex/skills`. They refuse to overwrite an existing installation unless `--force` or `-Force` is supplied.

The V2 Analyzer defaults to `verify=static-only` and `path_disclosure=redacted`. Local absolute paths are kept only in ephemeral validation state. A user who selects `path_disclosure=local` receives a non-portable report and must inspect it before sharing.

For manual installation, prefer the verified release ZIPs and preserve their top-level Skill folder names. Do not copy an arbitrary working-tree `skills/` directory into a live Agent installation, because it may contain undeclared local files that the installers and release builder intentionally reject.

## Use

Analyze one repository, generating both reports by default:

```text
Use $analyze-agent-project on <local path or GitHub URL>.
Generate mode=both, depth=deep, verify=static-only.
```

Compare two or more validated report packages:

```text
Use $compare-agent-projects to compare <report package 1>, <report package 2>, ...
Organize the result by mechanism, not by project.
```

The comparison Skill accepts legacy upstream packages for architecture comparison, but marks them `legacy-not-assessed` when they do not carry the correctness-review contract. It never treats a missing Finding as evidence that a project has no defect.

## Repository layout

```text
skills/
  analyze-agent-project/
    SKILL.md
    agents/
    references/
    scripts/
  compare-agent-projects/
    SKILL.md
    agents/
docs/
tests/
scripts/
.github/workflows/
```

Repository documentation intentionally lives outside the two installable Skill folders so each Skill package remains minimal and progressively discloses only the references it needs.

## Development

Run the zero-dependency checks:

```bash
python scripts/check_repository.py
python -m unittest discover -s tests -v
python -m py_compile skills/analyze-agent-project/scripts/*.py scripts/*.py tests/*.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [the report-package contract](docs/report-package-contract.md), and [the correctness model](docs/correctness-model.md).
Version and migration rules are in [docs/compatibility.md](docs/compatibility.md).
The current publication blockers and release gates are tracked in [docs/release-checklist.md](docs/release-checklist.md).

## Origins and independence

The two-report design was informed by studying two complementary ways of documenting an Agent project: a curated, beginner-oriented architecture course and an automatically generated source wiki. This repository independently implements a reusable, project-independent analysis protocol and adds its own evidence, correctness, validation, and comparison layers. See [NOTICE.md](NOTICE.md) for the design-study context and non-affiliation statement.

Inspiration links:

- <https://ccb.agent-aura.top/docs/introduction/what-is-claude-code>
- <https://deepwiki.com/claude-code-best/claude-code>

## License

Copyright 2026 bluegodg. Licensed under the [Apache License 2.0](LICENSE). The license covers this repository's original Skills, protocols, scripts, and documentation; it does not relicense target repositories, generated third-party source excerpts, or linked external material. The machine-checked publication decision is recorded in [docs/release-authorization.md](docs/release-authorization.md).
