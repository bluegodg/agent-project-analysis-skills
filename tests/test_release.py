from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_release.py"
RELEASE_WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"


class ReleaseTests(unittest.TestCase):
    def test_tag_release_is_created_as_draft_prerelease(self) -> None:
        workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
        release_command = next(
            line.strip()
            for line in workflow.splitlines()
            if "gh release create" in line
        )
        self.assertIn("--draft", release_command)
        self.assertIn("--prerelease", release_command)

    def test_release_gate_requires_license(self) -> None:
        if (ROOT / "LICENSE").exists():
            self.skipTest("license selected; full archive tests run in release CI")
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(
                [sys.executable, str(BUILDER), "--output", temp],
                cwd=ROOT,
                text=True,
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
        self.assertEqual(1, result.returncode)
        self.assertIn("public release requires a root LICENSE file", result.stderr)

    def test_release_archives_are_allowlisted_and_reproducible(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            copied_root = Path(temp) / "repository"
            shutil.copytree(
                ROOT,
                copied_root,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "dist"),
            )
            (copied_root / "LICENSE").write_text("Synthetic license used only by the test fixture.\n", encoding="utf-8")
            issue_config = copied_root / ".github" / "ISSUE_TEMPLATE" / "config.yml"
            issue_config.write_text(
                issue_config.read_text(encoding="utf-8").replace("OWNER", "example-owner"),
                encoding="utf-8",
            )
            authorization = copied_root / "docs" / "release-authorization.md"
            authorization.write_text(
                "---\n"
                "public_release_status: approved\n"
                "copyright_holder: Synthetic Test Holder\n"
                "adaptation_status: independently-restructured\n"
                "record_reference: synthetic-release-test\n"
                "---\n\n# Synthetic authorization\n",
                encoding="utf-8",
            )
            first = Path(temp) / "build-one"
            second = Path(temp) / "build-two"
            first.mkdir()
            unrelated = first / "unrelated.zip"
            unrelated.write_bytes(b"not owned by this release builder\n")
            command = [sys.executable, str(copied_root / "scripts" / "build_release.py")]
            for destination in (first, second):
                result = subprocess.run(
                    command + ["--output", str(destination)],
                    cwd=copied_root,
                    text=True,
                    capture_output=True,
                    encoding="utf-8",
                    check=False,
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)

            self.assertEqual(b"not owned by this release builder\n", unrelated.read_bytes())
            first_assets = {
                path.name: path for path in first.iterdir() if path.is_file() and path.name != unrelated.name
            }
            second_assets = {path.name: path for path in second.iterdir() if path.is_file()}
            self.assertEqual(first_assets.keys(), second_assets.keys())
            self.assertEqual(4, len(first_assets))
            for name, path in first_assets.items():
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    hashlib.sha256(second_assets[name].read_bytes()).hexdigest(),
                    name,
                )

            zip_paths = sorted(path for path in first_assets.values() if path.suffix == ".zip")
            self.assertEqual(3, len(zip_paths))
            for archive_path in zip_paths:
                with zipfile.ZipFile(archive_path) as archive:
                    names = set(archive.namelist())
                expected_names = {"LICENSE", "NOTICE.md"}
                included_skills: tuple[str, ...]
                if archive_path.name.startswith("analyze-agent-project-"):
                    included_skills = ("analyze-agent-project",)
                elif archive_path.name.startswith("compare-agent-projects-"):
                    included_skills = ("compare-agent-projects",)
                else:
                    included_skills = ("analyze-agent-project", "compare-agent-projects")
                for skill_name in included_skills:
                    declared = subprocess.run(
                        [
                            sys.executable,
                            str(copied_root / "scripts" / "check_repository.py"),
                            "--list-skill-files",
                            skill_name,
                        ],
                        cwd=copied_root,
                        text=True,
                        capture_output=True,
                        encoding="utf-8",
                        check=True,
                    ).stdout.splitlines()
                    expected_names.update(f"{skill_name}/{relative}" for relative in declared if relative)
                self.assertEqual(expected_names, names, archive_path.name)

            sums = (first / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
            self.assertEqual(3, len(sums))
            parsed_sums = {}
            for line in sums:
                digest, name = line.split("  ", 1)
                parsed_sums[name] = digest
            self.assertEqual({path.name for path in zip_paths}, set(parsed_sums))
            for path in zip_paths:
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), parsed_sums[path.name])

            inside_source = subprocess.run(
                command + ["--output", str(copied_root / "skills" / "release-assets")],
                cwd=copied_root,
                text=True,
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertNotEqual(0, inside_source.returncode)
            self.assertIn("outside the repository", inside_source.stderr)

            extra = copied_root / "skills" / "analyze-agent-project" / "third-party-report.md"
            extra.write_text("must never be packaged\n", encoding="utf-8")
            rejected = subprocess.run(
                command + ["--output", str(Path(temp) / "rejected-build")],
                cwd=copied_root,
                text=True,
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertNotEqual(0, rejected.returncode)
            self.assertIn("undeclared release input", rejected.stderr)


if __name__ == "__main__":
    unittest.main()
