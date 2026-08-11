from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / "skills" / "analyze-agent-project" / "scripts" / "collect-repo-facts.py"


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


class CollectorTests(unittest.TestCase):
    def init_repo(self, parent: Path) -> Path:
        repo = parent / "repo"
        repo.mkdir()
        self.assertEqual(0, run(["git", "init", "--initial-branch=main"], repo).returncode)
        self.assertEqual(0, run(["git", "config", "user.name", "Fixture"], repo).returncode)
        self.assertEqual(0, run(["git", "config", "user.email", "fixture@example.invalid"], repo).returncode)
        return repo

    def collect(self, repo: Path, output: Path, *extra: str) -> subprocess.CompletedProcess[str]:
        return run(
            [
                sys.executable,
                str(COLLECTOR),
                "--source",
                str(repo),
                "--output-json",
                str(output),
                *extra,
            ],
            ROOT,
        )

    def test_clean_git_snapshot_and_scope(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            repo = self.init_repo(temp_path)
            (repo / "src").mkdir()
            (repo / "src" / "agent.py").write_text("def step():\n    return 'ok'\n", encoding="utf-8")
            (repo / "ignored.txt").write_text("outside scope\n", encoding="utf-8")
            self.assertEqual(0, run(["git", "add", "."], repo).returncode)
            commit = run(["git", "commit", "-m", "fixture"], repo)
            self.assertEqual(0, commit.returncode, commit.stdout + commit.stderr)
            index_path = repo / ".git" / "index"
            index_mtime_before = index_path.stat().st_mtime_ns

            output = temp_path / "facts.json"
            result = self.collect(repo, output, "--scope", "src")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            facts = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(1, facts["schema_version"])
            self.assertEqual("local-git", facts["source_kind"])
            self.assertFalse(facts["snapshot"]["worktree_dirty"])
            self.assertEqual(["src"], facts["scope"])
            paths = set(facts["inventory"]["files"])
            self.assertIn("src/agent.py", paths)
            self.assertNotIn("ignored.txt", paths)
            self.assertEqual(index_mtime_before, index_path.stat().st_mtime_ns)
            self.assertEqual("", run(["git", "status", "--porcelain"], repo).stdout)

    def test_dirty_overlay_sensitive_exclusion_and_remote_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            repo = self.init_repo(temp_path)
            (repo / "agent.py").write_text("value = 1\n", encoding="utf-8")
            (repo / ".env").write_text("SECRET=fixture-only\n", encoding="utf-8")
            self.assertEqual(0, run(["git", "add", "."], repo).returncode)
            self.assertEqual(0, run(["git", "commit", "-m", "fixture"], repo).returncode)
            self.assertEqual(
                0,
                run(
                    [
                        "git",
                        "remote",
                        "add",
                        "origin",
                        "https://user:token@example.invalid/private/repo.git?access_token=secret",
                    ],
                    repo,
                ).returncode,
            )
            (repo / "agent.py").write_text("value = 2\n", encoding="utf-8")

            output = temp_path / "facts.json"
            result = self.collect(repo, output)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            facts = json.loads(output.read_text(encoding="utf-8"))
            self.assertTrue(facts["snapshot"]["worktree_dirty"])
            self.assertRegex(facts["snapshot"]["snapshot_id"], r"-dirty-[0-9a-f]{64}$")
            dirty_paths = {item["path"] for item in facts["snapshot"]["included_dirty_files"]}
            self.assertIn("agent.py", dirty_paths)
            excluded = {item["path"]: item["reason"] for item in facts["inventory"]["excluded_files"]}
            self.assertEqual("sensitive-file", excluded[".env"])
            remote = facts["remotes"]["origin"][0]
            self.assertNotIn("user", remote)
            self.assertNotIn("token", remote)
            self.assertNotIn("secret", remote)
            self.assertEqual("https://example.invalid/private/repo.git", remote)

    def test_scope_escape_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            repo = self.init_repo(temp_path)
            (repo / "agent.py").write_text("value = 1\n", encoding="utf-8")
            self.assertEqual(0, run(["git", "add", "."], repo).returncode)
            self.assertEqual(0, run(["git", "commit", "-m", "fixture"], repo).returncode)
            result = self.collect(repo, temp_path / "facts.json", "--scope", "../outside")
            self.assertEqual(4, result.returncode)
            self.assertIn("unsafe repository-relative path", result.stderr)

    def test_configured_fsmonitor_is_not_executed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            repo = self.init_repo(temp_path)
            (repo / "agent.py").write_text("value = 1\n", encoding="utf-8")
            self.assertEqual(0, run(["git", "add", "."], repo).returncode)
            self.assertEqual(0, run(["git", "commit", "-m", "fixture"], repo).returncode)

            marker = temp_path / "fsmonitor-executed"
            hook = temp_path / "fsmonitor.py"
            hook.write_text(
                "from pathlib import Path\n"
                f"Path({str(marker)!r}).write_text('executed', encoding='utf-8')\n",
                encoding="utf-8",
            )
            command = subprocess.list2cmdline([sys.executable, str(hook)])
            self.assertEqual(0, run(["git", "config", "core.fsmonitor", command], repo).returncode)

            output = temp_path / "facts.json"
            result = self.collect(repo, output)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertFalse(marker.exists(), "collector executed the repository-configured fsmonitor hook")


if __name__ == "__main__":
    unittest.main()
