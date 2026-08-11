# Public release checklist

## Local package

- [x] Two installable Skill folders live under `skills/`.
- [x] Compare revalidates Analyzer report packages with a matching Validator.
- [x] `verified-wired` is separate from behavioral correctness.
- [x] Ledger V2 correctness review and `FND-*` are specified.
- [x] V1 packages are normalized to `legacy-not-assessed`.
- [x] Default target execution boundary is `static-only`.
- [x] Default report path disclosure is `redacted`.
- [x] Git fact collection disables optional locks and repository fsmonitor.
- [x] UTF-8 package checks and Windows/Linux CI are defined.
- [x] Installation and draft-release workflows are present.
- [x] Skill release inputs use an exact allowlist; undeclared files and cache artifacts cannot enter ZIPs.
- [x] Release authorization is a machine-checked gate, not only a prose checklist.
- [x] V2 Validator implementation and unit-level valid/corrupt fixtures pass all gates.
- [x] Full-file clean/corrupt V2 `A`, `B`, and `both` report fixtures pass their expected exit-code gates.
- [x] A fresh forward run finds every planted defect in the synthetic Agent without reading the answer key; the 2026-08-11 static-adversarial run found all five answer-key defects plus one independently identified cancellation-order defect, and the latest V2 Validator returned `hard_failures=0 warnings=0` without executing target code or tests.
- [x] Release ZIPs build reproducibly and pass layout/hash checks in a synthetic approved-release fixture.

## Legal and provenance

- [x] No secrets, personal paths, project-specific implementation facts, or long-form source text were found in the Skill packages.
- [x] The structural adaptation is disclosed accurately in `NOTICE.md`.
- [x] Copyright holder is confirmed as `bluegodg`.
- [x] Apache License 2.0 is selected and copied to root `LICENSE`.
- [x] The copyright holder explicitly reviewed and authorized publication of the Skill suite in its current form, determining that no third-party permission is required.
- [x] `docs/release-authorization.md` records the confirmed holder, publication determination, and a non-sensitive record reference.

## GitHub

- [x] GitHub CLI is authenticated to `bluegodg`.
- [x] Replace `OWNER` in `.github/ISSUE_TEMPLATE/config.yml`.
- [x] Create the public repository with default branch `main`.
- [x] Push the reviewed initial commit.
- [x] Require CI on `main`; disallow force-push and branch deletion.
- [x] Keep default Actions token permissions read-only.
- [x] Enable Issues and Private Vulnerability Reporting.
- [x] Enable secret scanning/push protection when available.
- [x] Publish `v2.0.0-rc.1` as a draft pre-release first, then publish it after the uploaded checksums and package layouts are independently revalidated.
- [x] Download the published suite asset on Windows, verify `SHA256SUMS.txt`, reject unsafe ZIP paths, and run `quick_validate.py` on both extracted Skill directories.
- [ ] Install and validate the published assets on Linux before promoting a stable release.

Do not publish the five third-party project reports as release fixtures. They may contain local provenance, third-party source structure, and licensing/confidentiality obligations. Use only synthetic fixtures in this repository.
