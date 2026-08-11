from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHECKER_PATH = (
    ROOT / "skills" / "compare-agent-projects" / "scripts" / "validate-input-package.py"
)


def load_checker():
    spec = importlib.util.spec_from_file_location("validate_input_package", CHECKER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not import input-package checker")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_package(root: Path, schema: int, mode: str = "both", depth: str = "deep") -> Path:
    package = root / f"report-v{schema}"
    package.mkdir()
    manifest = {
        "report_schema_version": schema,
        "skill_version": "1.0.0" if schema == 1 else "2.0.0-rc.1",
        "run_id": f"RUN-V{schema}",
        "snapshot_id": "SNAP-" + "a" * 40,
        "mode": mode,
        "depth": depth,
    }
    ledger = {"schema_version": schema, "run_manifest": manifest}
    if schema == 2:
        manifest.update(
            {
                "scope_id": "SCOPE-" + "b" * 64,
                "correctness_review": "static-adversarial",
                "path_disclosure": "redacted",
            }
        )
        ledger["qa"] = {
            "correctness_review": {
                "mode": "static-adversarial",
                "result": "completed-static",
            }
        }
        ledger["findings"] = []
    begin = f"<!-- BEGIN_ANALYZE_AGENT_LEDGER_V{schema} -->"
    end = f"<!-- END_ANALYZE_AGENT_LEDGER_V{schema} -->"
    index = f"{begin}\n```json\n{json.dumps(ledger)}\n```\n{end}\n"
    (package / "00-源码取证索引.md").write_text(index, encoding="utf-8")
    (package / "A-认知架构报告.md").write_text("# A\n", encoding="utf-8")
    (package / "B-源码系统地图.md").write_text("# B\n", encoding="utf-8")
    return package


def write_validator(root: Path, exit_code: int) -> Path:
    analyze_root = root / f"analyze-{exit_code}"
    scripts = analyze_root / "scripts"
    scripts.mkdir(parents=True)
    (analyze_root / "VERSION").write_text(
        (ROOT / "VERSION").read_text(encoding="utf-8"), encoding="utf-8"
    )
    path = scripts / "validate-reports.py"
    payload = (
        {"hard_failures": 0, "warnings": 0, "issues": []}
        if exit_code == 0
        else {"hard_failures": 0, "warnings": 1, "issues": [{"code": "fixture"}]}
    )
    path.write_text(
        "import json, sys\n"
        f"print(json.dumps({payload!r}))\n"
        f"sys.exit({exit_code})\n",
        encoding="utf-8",
    )
    return path


def ledger_text(payload: str, schema: int = 2) -> str:
    return (
        f"<!-- BEGIN_ANALYZE_AGENT_LEDGER_V{schema} -->\n"
        f"```json\n{payload}\n```\n"
        f"<!-- END_ANALYZE_AGENT_LEDGER_V{schema} -->\n"
    )


class CompareInputContractTests(unittest.TestCase):
    def test_excessive_json_nesting_is_rejected_before_parsing(self) -> None:
        checker = load_checker()
        allowed_arrays_inside_root = checker.MAX_JSON_DEPTH - 1
        allowed_payload = (
            '{"schema_version":2,"nested":'
            + "[" * allowed_arrays_inside_root
            + "0"
            + "]" * allowed_arrays_inside_root
            + "}"
        )
        version, _ledger = checker.extract_ledger(ledger_text(allowed_payload))
        self.assertEqual(2, version)

        arrays_inside_root = checker.MAX_JSON_DEPTH
        payload = (
            '{"schema_version":2,"nested":'
            + "[" * arrays_inside_root
            + "0"
            + "]" * arrays_inside_root
            + "}"
        )
        with self.assertRaisesRegex(checker.PackageError, "maximum nesting depth of 256"):
            checker.extract_ledger(ledger_text(payload))

    def test_json_brackets_inside_strings_do_not_count_as_nesting(self) -> None:
        checker = load_checker()
        string_value = ('[{]' * (checker.MAX_JSON_DEPTH * 4)) + '\"quoted\" \\ tail'
        payload = json.dumps(
            {"schema_version": 2, "string_value": string_value},
            ensure_ascii=False,
        )
        version, ledger = checker.extract_ledger(ledger_text(payload))
        self.assertEqual(2, version)
        self.assertEqual(string_value, ledger["string_value"])

    def test_v1_is_accepted_only_as_legacy_architecture_input(self) -> None:
        checker = load_checker()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = write_package(root, 1)
            validator = write_validator(root, 0)
            metadata = checker.validate_package(package, validator)
            self.assertEqual(1, metadata["schema_version"])
            self.assertEqual("legacy-not-assessed", metadata["correctness_status"])
            with self.assertRaisesRegex(checker.PackageError, "completed Ledger V2"):
                checker.validate_package(package, validator, require_reviewed=True)

    def test_completed_v2_is_accepted_for_correctness_comparison(self) -> None:
        checker = load_checker()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = write_package(root, 2)
            validator = write_validator(root, 0)
            metadata = checker.validate_package(
                package, validator, require_reviewed=True, source_root=root
            )
            self.assertEqual("completed-static", metadata["correctness_status"])
            self.assertEqual("static-adversarial", metadata["correctness_mode"])

    def test_validator_warning_rejects_package(self) -> None:
        checker = load_checker()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = write_package(root, 2)
            validator = write_validator(root, 1)
            with self.assertRaisesRegex(checker.PackageError, "exit 1"):
                checker.validate_package(package, validator, source_root=root)

    def test_mismatched_peer_skill_version_is_rejected(self) -> None:
        checker = load_checker()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = write_package(root, 2)
            validator = write_validator(root, 0)
            (validator.parents[1] / "VERSION").write_text("9.9.9\n", encoding="utf-8")
            with self.assertRaisesRegex(checker.PackageError, "paired Skill version mismatch"):
                checker.validate_package(package, validator, source_root=root)

    def test_core_package_is_rejected_before_validator(self) -> None:
        checker = load_checker()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = write_package(root, 2, depth="core")
            validator = write_validator(root, 0)
            with self.assertRaisesRegex(checker.PackageError, "mode=both and depth=deep"):
                checker.validate_package(package, validator)

    def test_redacted_v2_requires_source_root_for_fresh_revalidation(self) -> None:
        checker = load_checker()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = write_package(root, 2)
            validator = write_validator(root, 0)
            with self.assertRaisesRegex(checker.PackageError, "requires --source-root"):
                checker.validate_package(package, validator)


if __name__ == "__main__":
    unittest.main()
