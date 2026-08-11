from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / "skills" / "analyze-agent-project" / "scripts" / "validate-reports.py"


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_reports_v2", VALIDATOR_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to import validate-reports.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = load_validator()


def issue_codes(reporter) -> set[str]:
    return {issue["code"] for issue in reporter.issues}


def valid_finding(status: str = "confirmed-defect") -> dict:
    return {
        "finding_id": "FND-001",
        "snapshot_id": "SNAP-abc",
        "title": "Observation can be emitted twice",
        "category": "state-consistency",
        "status": status,
        "severity": "high",
        "severity_rationale": "The reachable duplicate terminal path can corrupt the next turn.",
        "confidence": "high",
        "expected_behavior": "An accepted action has exactly one terminal Observation.",
        "expected_basis": ["source-invariant"],
        "actual_behavior": "Two reachable branches emit terminal Observations for one action.",
        "violated_invariant": "terminal_observations(action_id) <= 1",
        "trigger_conditions": ["the completion and timeout callbacks race"],
        "reachability": "current-entrypoint",
        "impact": "The next model turn receives contradictory terminal state.",
        "primary_source_refs": ["SRC-001", "SRC-002"],
        "cross_source_refs": [],
        "claim_ids": ["CLM-001"],
        "entity_ids": [],
        "flow_ids": [],
        "state_ids": [],
        "test_ids": [],
        "verification_ids": [],
        "counterevidence": [],
        "limitations": [],
        "used_in": ["A:2.4", "B:2"],
    }


def correctness_ledger(
    *,
    mode: str = "static-adversarial",
    result: str = "completed-static",
    finding: dict | None = None,
) -> tuple[dict, dict]:
    finding = copy.deepcopy(finding or valid_finding())
    claim = {
        "claim_id": "CLM-001",
        "finding_ids": [finding["finding_id"]],
        "verification_ids": [],
        "correctness_review": {
            "mode": mode,
            "status": validator.FINDING_TO_REVIEW_STATUS[finding["status"]],
            "contract": "An accepted action has exactly one terminal Observation.",
            "contract_basis": ["source-invariant"],
            "counterexample_attempts": ["Trace timeout and completion callback interleavings."],
            "finding_ids": [finding["finding_id"]],
            "limitations": [],
        },
    }
    source_contract = {"source_ref_id": "SRC-001", "role": "correctness-contract"}
    source_actual = {"source_ref_id": "SRC-002", "role": "correctness-actual"}
    mechanism = {"mechanism_id": "MEC-001", "claim_ids": ["CLM-001"]}
    ledger = {
        "schema_version": 2,
        "run_manifest": {
            "correctness_review": mode,
            "verify": "static-only",
        },
        "source_refs": [source_contract, source_actual],
        "claims": [claim],
        "findings": [finding],
        "mechanisms": [mechanism],
        "verifications": [],
        "qa": {
            "correctness_review": {
                "mode": mode,
                "reviewer_or_method": "independent raw-source adversarial review",
                "reviewed_mechanism_ids": ["MEC-001"],
                "counterexample_attempts": ["Trace timeout and completion callback interleavings."],
                "finding_ids": [finding["finding_id"]],
                "unassessed_surfaces": [],
                "result": result,
                "limitations": [],
            }
        },
    }
    registry = {
        "SRC-001": source_contract,
        "SRC-002": source_actual,
        "CLM-001": claim,
        finding["finding_id"]: finding,
        "MEC-001": mechanism,
    }
    return ledger, registry


def required_fields_ledger(finding: dict) -> dict:
    capabilities = [
        {
            "capability_id": f"CAP-{index:03d}",
            "snapshot_id": "SNAP-abc",
            "domain": domain,
            "summary_status": "unknown",
            "claim_ids": [],
            "search_ids": [],
            "impact": "not assessed in this unit fixture",
            "report_sections": [],
        }
        for index, domain in enumerate(validator.CAPABILITY_DOMAINS, start=1)
    ]
    return {
        "schema_version": 2,
        "run_manifest": {
            "report_schema_version": 2,
            "skill_version": "2.0.0-rc.1",
            "run_id": "RUN-test",
            "source": "local:test",
            "requested_ref": None,
            "snapshot_id": "SNAP-abc",
            "scope_id": "SCOPE-" + "a" * 64,
            "baseline_commit": "b" * 40,
            "dirty": False,
            "scope": {},
            "mode": "both",
            "depth": "deep",
            "language": "zh-CN",
            "verify": "static-only",
            "correctness_review": "static-adversarial",
            "path_disclosure": "redacted",
            "preflight_status": "confirmed-agent",
            "generated_at": "2026-08-11T00:00:00+08:00",
            "limitations": [],
        },
        "snapshots": [],
        "source_refs": [],
        "claims": [],
        "findings": [finding],
        "entities": [],
        "flows": [],
        "states": [],
        "tests": [],
        "verifications": [],
        "searches": [],
        "terms": [],
        "cases": [],
        "mechanisms": [],
        "diagrams": [],
        "capabilities": capabilities,
        "coverage": [],
        "qa": {},
    }


class LedgerSentinelTests(unittest.TestCase):
    def test_accepts_matching_v1_and_v2_sentinels(self):
        for version in (1, 2):
            begin, end = validator.LEDGER_SENTINELS[version]
            text = f'{begin}\n```json\n{{"schema_version": {version}}}\n```\n{end}'
            reporter = validator.Reporter()
            ledger = validator.extract_ledger(text, Path("00.md"), reporter)
            self.assertEqual(version, ledger["schema_version"])
            self.assertEqual(0, reporter.hard_count)

    def test_rejects_sentinel_schema_mismatch_and_mixed_versions(self):
        begin2, end2 = validator.LEDGER_SENTINELS[2]
        reporter = validator.Reporter()
        validator.extract_ledger(
            f'{begin2}\n```json\n{{"schema_version": 1}}\n```\n{end2}',
            Path("00.md"),
            reporter,
        )
        self.assertIn("LED006", issue_codes(reporter))

        begin1, end1 = validator.LEDGER_SENTINELS[1]
        reporter = validator.Reporter()
        validator.extract_ledger(
            f'{begin1}\n```json\n{{"schema_version": 1}}\n```\n{end1}\n'
            f'{begin2}\n```json\n{{"schema_version": 2}}\n```\n{end2}',
            Path("00.md"),
            reporter,
        )
        self.assertIn("LED001", issue_codes(reporter))

    def test_malformed_array_is_reported_and_sanitized_without_crashing(self):
        ledger = {
            "schema_version": 2,
            "run_manifest": {},
            "qa": {},
            "snapshots": [],
            "source_refs": {"not": "an-array"},
            "claims": [],
            "findings": [],
            "entities": [],
            "flows": [],
            "states": [],
            "tests": [],
            "verifications": [],
            "searches": [],
            "terms": [],
            "cases": [],
            "mechanisms": [],
            "diagrams": [],
            "capabilities": [],
            "coverage": [],
        }
        reporter = validator.Reporter()
        validator.build_registry(ledger, reporter)
        sanitized = validator.sanitize_ledger_for_validation(ledger)
        validator.validate_required_fields(sanitized, reporter)
        self.assertIn("LED010", issue_codes(reporter))
        self.assertEqual([], sanitized["source_refs"])

    def test_excessive_json_nesting_becomes_a_ledger_hard_failure(self):
        begin, end = validator.LEDGER_SENTINELS[2]
        nested = "[" * validator.MAX_JSON_NESTING_DEPTH + "0" + "]" * validator.MAX_JSON_NESTING_DEPTH
        text = f'{begin}\n```json\n{{"schema_version":2,"x":{nested}}}\n```\n{end}'
        reporter = validator.Reporter()
        validator.extract_ledger(text, Path("00.md"), reporter)
        self.assertIn("LED004", issue_codes(reporter))

    def test_json_nesting_scanner_ignores_brackets_inside_strings(self):
        begin, end = validator.LEDGER_SENTINELS[2]
        bracket_text = 'escaped quote: " ' + "[{" * (validator.MAX_JSON_NESTING_DEPTH + 1)
        payload = json.dumps({"schema_version": 2, "x": bracket_text})
        reporter = validator.Reporter()
        ledger = validator.extract_ledger(
            f"{begin}\n```json\n{payload}\n```\n{end}",
            Path("00.md"),
            reporter,
        )
        self.assertNotIn("LED004", issue_codes(reporter))
        self.assertEqual(bracket_text, ledger["x"])


class FindingContractTests(unittest.TestCase):
    def test_valid_finding_and_bidirectional_claim_relation(self):
        schema_reporter = validator.Reporter()
        validator.validate_required_fields(required_fields_ledger(valid_finding()), schema_reporter)
        self.assertEqual([], schema_reporter.issues)

        ledger, registry = correctness_ledger()
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertEqual([], reporter.issues)

    def test_missing_required_finding_field_and_invalid_enum_are_rejected(self):
        finding = valid_finding()
        finding.pop("expected_behavior")
        finding["severity"] = "severe"
        reporter = validator.Reporter()
        validator.validate_required_fields(required_fields_ledger(finding), reporter)
        self.assertIn("SCH010", issue_codes(reporter))
        self.assertIn("FND003", issue_codes(reporter))

    def test_inference_only_confirmed_defect_requires_auditable_invariant(self):
        finding = valid_finding()
        finding["expected_basis"] = ["inference"]
        finding["violated_invariant"] = None
        ledger, registry = correctness_ledger(finding=finding)
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertIn("FND014", issue_codes(reporter))

    def test_accepted_tradeoff_requires_first_party_evidence(self):
        finding = valid_finding(status="accepted-tradeoff")
        ledger, registry = correctness_ledger(finding=finding)
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertIn("FND015", issue_codes(reporter))

    def test_mixed_inference_cannot_bypass_confirmed_defect_evidence(self):
        finding = valid_finding()
        finding["expected_basis"] = ["inference", "source-invariant"]
        finding["violated_invariant"] = None
        ledger, registry = correctness_ledger(finding=finding)
        registry["SRC-001"]["role"] = "other"
        registry["SRC-002"]["role"] = "other"
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertTrue({"FND014", "FND019"}.issubset(issue_codes(reporter)))


class CorrectnessReviewStateTests(unittest.TestCase):
    def test_runtime_completed_requires_legal_verification(self):
        ledger, registry = correctness_ledger(
            mode="runtime-supported", result="completed-runtime-assisted"
        )
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertIn("QA011", issue_codes(reporter))

        verification = {
            "verification_id": "VER-001",
            "target_claim_ids": ["CLM-001"],
        }
        ledger["run_manifest"]["verify"] = "safe"
        ledger["claims"][0]["verification_ids"] = ["VER-001"]
        ledger["verifications"] = [verification]
        registry["VER-001"] = verification
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertNotIn("QA011", issue_codes(reporter))
        self.assertEqual(0, reporter.hard_count)

    def test_off_mode_requires_not_performed(self):
        ledger, registry = correctness_ledger(mode="off", result="completed-static")
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertIn("QA008", issue_codes(reporter))

    def test_completed_review_requires_a_reviewed_mechanism(self):
        ledger, registry = correctness_ledger()
        ledger["qa"]["correctness_review"]["reviewed_mechanism_ids"] = []
        reporter = validator.Reporter()
        validator.validate_v2_correctness(ledger, registry, reporter)
        self.assertIn("QA013", issue_codes(reporter))


class FindingProjectionTests(unittest.TestCase):
    def test_b_requires_every_finding_and_a_requires_findings_marked_for_a(self):
        second = valid_finding(status="contract-gap")
        second["finding_id"] = "FND-002"
        second["used_in"] = ["B:4"]
        ledger = {
            "schema_version": 2,
            "source_refs": [],
            "entities": [],
            "flows": [],
            "states": [],
            "tests": [],
            "verifications": [],
            "claims": [],
            "findings": [valid_finding(), second],
        }
        reporter = validator.Reporter()
        validator.validate_a_finding_projection(Path("A.md"), "FND-001", ledger, reporter)
        validator.validate_b_projection_ids(Path("B.md"), "FND-001 FND-002", ledger, reporter)
        self.assertEqual(0, reporter.hard_count)

        reporter = validator.Reporter()
        validator.validate_a_finding_projection(Path("A.md"), "no findings", ledger, reporter)
        validator.validate_b_projection_ids(Path("B.md"), "FND-001", ledger, reporter)
        self.assertEqual({"A009", "B004"}, issue_codes(reporter))

        reporter = validator.Reporter()
        hidden_a = "<!-- FND-001 -->\n```text\nFND-001\n```"
        hidden_b = "<!-- FND-001 FND-002 -->\n```text\nFND-001 FND-002\n```"
        validator.validate_a_finding_projection(Path("A.md"), hidden_a, ledger, reporter)
        validator.validate_b_projection_ids(Path("B.md"), hidden_b, ledger, reporter)
        self.assertEqual({"A009", "B004"}, issue_codes(reporter))


class ScopeIdentityTests(unittest.TestCase):
    def test_scope_hash_is_canonical_and_path_normalized(self):
        first = {
            "requested": "auto",
            "resolved": ["src\\agent", "packages/runtime"],
            "support_files": ["pyproject.toml", "README.md"],
            "excluded": [],
            "runtime_candidates": [{"entrypoint": "src\\agent\\main.py", "selected": True}],
        }
        reordered = {
            "runtime_candidates": [{"selected": True, "entrypoint": "src/agent/main.py"}],
            "excluded": [],
            "support_files": ["README.md", "pyproject.toml"],
            "resolved": ["packages/runtime", "src/agent"],
            "requested": "auto",
        }
        expected_bytes = (
            b'{"excluded":[],"requested":"auto","resolved":["packages/runtime","src/agent"],'
            b'"runtime_candidates":[{"entrypoint":"src/agent/main.py","selected":true}],'
            b'"support_files":["README.md","pyproject.toml"]}'
        )
        self.assertEqual(expected_bytes, validator.canonical_scope_json(first))
        expected_id = "SCOPE-" + hashlib.sha256(expected_bytes).hexdigest()
        self.assertEqual(expected_id, validator.compute_scope_id(first))
        self.assertEqual(expected_id, validator.compute_scope_id(reordered))
        dotted = copy.deepcopy(reordered)
        dotted["resolved"] = ["packages//runtime", "src/./agent"]
        self.assertEqual(expected_id, validator.compute_scope_id(dotted))

    def test_manifest_scope_id_is_recomputed_not_only_shape_checked(self):
        scope = {
            "requested": "auto",
            "resolved": ["src/agent"],
            "support_files": [],
            "excluded": [],
            "runtime_candidates": [],
        }
        scope_id = validator.compute_scope_id(scope)
        snapshot = {
            "snapshot_id": "SNAP-" + "b" * 40,
            "source_kind": "github",
            "source": "https://example.test/owner/repo",
            "source_root": None,
            "scope_id": scope_id,
            "path_disclosure": "redacted",
            "requested_ref": None,
            "resolved_ref": "b" * 40,
            "baseline_commit": "b" * 40,
            "branch": "main",
            "repository_dirty": False,
            "overlay_hash": None,
            "content_hash": None,
            "scope": scope,
            "included_paths": [],
            "excluded_paths": [],
            "worktree_changes": [],
            "submodules": [],
            "lfs": [],
            "shallow": False,
            "generated_vendor_boundary": [],
            "created_at": "2026-08-11T00:00:00+08:00",
        }
        manifest = {
            "run_id": "RUN-test",
            "snapshot_id": snapshot["snapshot_id"],
            "mode": "both",
            "depth": "deep",
            "baseline_commit": "b" * 40,
            "dirty": False,
            "scope": scope,
            "scope_id": scope_id,
            "path_disclosure": "redacted",
            "correctness_review": "static-adversarial",
        }
        ledger = {
            "schema_version": 2,
            "run_manifest": manifest,
            "snapshots": [snapshot],
        }
        reporter = validator.Reporter()
        validator.validate_manifest_and_snapshot(
            ledger,
            {snapshot["snapshot_id"]: snapshot},
            {},
            "both",
            "deep",
            snapshot["snapshot_id"],
            reporter,
        )
        self.assertEqual(0, reporter.hard_count)

        manifest["scope_id"] = "SCOPE-" + "0" * 64
        reporter = validator.Reporter()
        validator.validate_manifest_and_snapshot(
            ledger,
            {snapshot["snapshot_id"]: snapshot},
            {},
            "both",
            "deep",
            snapshot["snapshot_id"],
            reporter,
        )
        self.assertIn("SCOPE002", issue_codes(reporter))


class PathDisclosureTests(unittest.TestCase):
    def test_absolute_path_scanner_rejects_local_paths_but_ignores_urls_and_symbolic_roots(self):
        windows_path = "C:" + "\\" + "Users\\alice\\repo"
        posix_path = "/" + "home/alice/repo/main.py"
        unc_path = "\\" + "\\" + "server\\share\\repo"
        rooted_windows = "\\" + "Windows\\System32"
        leaking = f'cwd="{windows_path}" source="{posix_path}" network="{unc_path}" root="{rooted_windows}" /usr'
        leaks = validator.find_absolute_path_leaks(leaking)
        self.assertGreaterEqual(len(leaks), 5)
        safe = (
            'source="https://github.com/owner/repo/blob/abc/src/main.py" '
            'cwd="<SOURCE_ROOT>/src" output="<OUTPUT_ROOT>/reports" '
            'route="POST /v1/chat/completions" pointer="/properties/messages/items"'
        )
        self.assertEqual([], validator.find_absolute_path_leaks(safe))

    def test_trusted_source_root_verifies_redacted_overlay_source_ref(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_path = root / "src" / "main.py"
            source_path.parent.mkdir()
            source_path.write_text("print('ok')\n", encoding="utf-8")
            digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
            snapshot = {
                "snapshot_id": "SNAP-unversioned-test",
                "source_root": None,
                "baseline_commit": None,
                "path_disclosure": "redacted",
            }
            source_ref = {
                "source_ref_id": "SRC-001",
                "snapshot_id": snapshot["snapshot_id"],
                "path": "src/main.py",
                "local_path": None,
                "content_hash": f"sha256:{digest}",
                "commit": None,
                "url": None,
                "line_start": 1,
                "line_end": 1,
            }
            ledger = {"schema_version": 2, "source_refs": [source_ref]}
            registry = {snapshot["snapshot_id"]: snapshot, "SRC-001": source_ref}
            reporter = validator.Reporter()
            validator.validate_source_refs(
                ledger,
                snapshot["snapshot_id"],
                registry,
                reporter,
                trusted_source_root=root.resolve(),
            )
            self.assertEqual(0, reporter.hard_count)

            source_ref["content_hash"] = "sha256:" + "0" * 64
            reporter = validator.Reporter()
            validator.validate_source_refs(
                ledger,
                snapshot["snapshot_id"],
                registry,
                reporter,
                trusted_source_root=root.resolve(),
            )
            self.assertIn("SRC005", issue_codes(reporter))

    def test_redacted_source_refs_without_trusted_root_are_not_completion_grade(self):
        snapshot = {
            "snapshot_id": "SNAP-test",
            "source_root": None,
            "baseline_commit": "a" * 40,
            "path_disclosure": "redacted",
        }
        source_ref = {
            "source_ref_id": "SRC-001",
            "snapshot_id": "SNAP-test",
            "path": "src/main.py",
            "local_path": None,
            "content_hash": None,
            "commit": "a" * 40,
            "url": None,
            "line_start": 1,
            "line_end": 1,
        }
        ledger = {"schema_version": 2, "source_refs": [source_ref]}
        reporter = validator.Reporter()
        validator.validate_source_refs(
            ledger,
            "SNAP-test",
            {"SNAP-test": snapshot, "SRC-001": source_ref},
            reporter,
        )
        self.assertIn("SRC018", issue_codes(reporter))
        self.assertEqual(1, reporter.warning_count)

    def test_source_ref_must_name_a_regular_file_with_a_line_range(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "src").mkdir()
            snapshot = {
                "snapshot_id": "SNAP-test",
                "source_root": None,
                "baseline_commit": None,
                "path_disclosure": "redacted",
            }
            for bad_path in ("", "src/"):
                source_ref = {
                    "source_ref_id": "SRC-001",
                    "snapshot_id": "SNAP-test",
                    "path": bad_path,
                    "local_path": None,
                    "content_hash": "sha256:" + "0" * 64,
                    "commit": None,
                    "url": None,
                    "line_start": None,
                    "line_end": None,
                }
                ledger = {"schema_version": 2, "source_refs": [source_ref]}
                reporter = validator.Reporter()
                validator.validate_source_refs(
                    ledger,
                    "SNAP-test",
                    {"SNAP-test": snapshot, "SRC-001": source_ref},
                    reporter,
                    trusted_source_root=root,
                )
                self.assertTrue(
                    {"SRC002", "SRC006", "SRC021"} & issue_codes(reporter),
                    (bad_path, reporter.issues),
                )


if __name__ == "__main__":
    unittest.main()
