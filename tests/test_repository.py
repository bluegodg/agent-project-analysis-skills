from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_repository.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("check_repository", CHECKER)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not import repository checker")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RepositoryTests(unittest.TestCase):
    def test_repository_contract(self) -> None:
        checker = load_checker()
        self.assertEqual([], checker.check_repository())

    def test_checker_cli(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CHECKER)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("repository check passed", result.stdout)

    def test_release_gate_rejects_missing_license(self) -> None:
        if (ROOT / "LICENSE").exists():
            self.skipTest("a license has already been selected")
        checker = load_checker()
        errors = checker.check_repository(require_release_files=True)
        self.assertIn("public release requires a root LICENSE file", errors)

    def test_release_gate_rejects_owner_placeholder_and_pending_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            copied_root = Path(temp) / "repository"
            shutil.copytree(
                ROOT,
                copied_root,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "dist"),
            )
            # Keep this negative test stable after the real repository is authorized.
            (copied_root / "LICENSE").write_text("Synthetic test license.\n", encoding="utf-8")
            issue_config = copied_root / ".github" / "ISSUE_TEMPLATE" / "config.yml"
            issue_text = issue_config.read_text(encoding="utf-8")
            if "OWNER" not in issue_text:
                issue_text = issue_text.replace(
                    "https://github.com/",
                    "https://github.com/OWNER/placeholder/",
                    1,
                )
            issue_config.write_text(issue_text, encoding="utf-8")
            authorization = copied_root / "docs" / "release-authorization.md"
            authorization.write_text(
                "---\n"
                "public_release_status: pending\n"
                "copyright_holder: \"\"\n"
                "adaptation_status: pending\n"
                "record_reference: TBD\n"
                "---\n\n# Synthetic pending authorization\n",
                encoding="utf-8",
            )
            checker = load_checker()
            checker.ROOT = copied_root
            checker.SKILLS_ROOT = copied_root / "skills"
            errors = checker.check_repository(require_release_files=True)
        self.assertIn("replace the OWNER placeholder in the private vulnerability URL", errors)
        self.assertIn("release authorization must set public_release_status: approved", errors)
        self.assertIn(
            "release authorization adaptation_status must record permission, independent restructuring, "
            "or the copyright holder's no-permission-required determination",
            errors,
        )

    def test_undeclared_skill_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            copied_root = Path(temp) / "repository"
            shutil.copytree(
                ROOT,
                copied_root,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "dist"),
            )
            extra = copied_root / "skills" / "analyze-agent-project" / "third-party-report.md"
            extra.write_text("must never enter a release archive\n", encoding="utf-8")
            checker = load_checker()
            checker.ROOT = copied_root
            checker.SKILLS_ROOT = copied_root / "skills"
            errors = checker.check_repository()
        self.assertTrue(any("undeclared release input" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
