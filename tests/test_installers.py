from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAMES = ("analyze-agent-project", "compare-agent-projects")


class InstallerTests(unittest.TestCase):
    def assert_installed(self, skill_root: Path) -> None:
        for name in SKILL_NAMES:
            self.assertTrue((skill_root / name / "SKILL.md").is_file(), name)
            manifest = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_repository.py"),
                    "--list-skill-files",
                    name,
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.splitlines()
            expected = {Path(relative).as_posix() for relative in manifest if relative}
            actual = {
                path.relative_to(skill_root / name).as_posix()
                for path in (skill_root / name).rglob("*")
                if path.is_file()
            }
            self.assertEqual(expected, actual, name)

    @unittest.skipIf(os.name == "nt", "POSIX installer test")
    def test_posix_installer_refuses_overwrite_and_force_backs_up(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            codex_home = Path(temp) / "codex"
            environment = os.environ.copy()
            environment["CODEX_HOME"] = str(codex_home)
            command = ["sh", str(ROOT / "scripts" / "install.sh")]
            first = subprocess.run(command, cwd=ROOT, env=environment, check=False, capture_output=True, text=True)
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)
            skill_root = codex_home / "skills"
            self.assert_installed(skill_root)
            second = subprocess.run(command, cwd=ROOT, env=environment, check=False, capture_output=True, text=True)
            self.assertNotEqual(0, second.returncode)
            forced = subprocess.run(
                command + ["--force"], cwd=ROOT, env=environment, check=False, capture_output=True, text=True
            )
            self.assertEqual(0, forced.returncode, forced.stdout + forced.stderr)
            self.assert_installed(skill_root)
            self.assertTrue(list(skill_root.glob("analyze-agent-project.backup-*")))

    @unittest.skipUnless(os.name == "nt" and shutil.which("pwsh"), "PowerShell 7 installer test")
    def test_powershell_installer_refuses_overwrite_and_force_backs_up(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            skill_root = Path(temp) / "skills"
            base = [
                "pwsh",
                "-NoProfile",
                "-File",
                str(ROOT / "scripts" / "install.ps1"),
                "-Destination",
                str(skill_root),
            ]
            first = subprocess.run(base, cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)
            self.assert_installed(skill_root)
            second = subprocess.run(base, cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(0, second.returncode)
            forced = subprocess.run(
                base + ["-Force"], cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8"
            )
            self.assertEqual(0, forced.returncode, forced.stdout + forced.stderr)
            self.assert_installed(skill_root)
            self.assertTrue(list(skill_root.glob("analyze-agent-project.backup-*")))

    def test_installer_rejects_undeclared_source_before_replacing_target(self) -> None:
        if os.name == "nt" and not shutil.which("pwsh"):
            self.skipTest("PowerShell 7 is required on Windows")
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            copied_root = temp_root / "repository"
            shutil.copytree(
                ROOT,
                copied_root,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "dist"),
            )
            extra = copied_root / "skills" / "analyze-agent-project" / "third-party-report.md"
            extra.write_text("must not be installed\n", encoding="utf-8")
            if os.name == "nt":
                skill_root = temp_root / "installed-skills"
                existing = skill_root / "analyze-agent-project"
                existing.mkdir(parents=True)
                sentinel = existing / "keep.txt"
                sentinel.write_text("existing installation\n", encoding="utf-8")
                command = [
                    "pwsh", "-NoProfile", "-File", str(copied_root / "scripts" / "install.ps1"),
                    "-Destination", str(skill_root), "-Force",
                ]
                environment = None
            else:
                codex_home = temp_root / "codex"
                skill_root = codex_home / "skills"
                existing = skill_root / "analyze-agent-project"
                existing.mkdir(parents=True)
                sentinel = existing / "keep.txt"
                sentinel.write_text("existing installation\n", encoding="utf-8")
                command = ["sh", str(copied_root / "scripts" / "install.sh"), "--force"]
                environment = os.environ.copy()
                environment["CODEX_HOME"] = str(codex_home)
                environment["PYTHON"] = sys.executable
            result = subprocess.run(
                command,
                cwd=copied_root,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertTrue(sentinel.is_file())
            self.assertFalse(list(skill_root.glob("analyze-agent-project.backup-*")))


if __name__ == "__main__":
    unittest.main()
