#!/usr/bin/env python3
"""Zero-dependency public-release checks for the paired Skill repository."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "skills"
EXPECTED_SKILLS = {
    "analyze-agent-project": {
        "allowed": (
            "SKILL.md",
            "VERSION",
            "agents/openai.yaml",
            "references/evidence-protocol.md",
            "references/paradigm-a-agent-learning-report.md",
            "references/paradigm-b-agent-source-atlas.md",
            "references/evaluation-rubric.md",
            "scripts/collect-repo-facts.py",
            "scripts/validate-reports.py",
        )
    },
    "compare-agent-projects": {
        "allowed": ("SKILL.md", "VERSION", "agents/openai.yaml", "scripts/validate-input-package.py")
    },
}
FORBIDDEN_SKILL_ROOT_FILES = {
    "README.md",
    "README.zh-CN.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "INSTALL.md",
    "LICENSE",
}
TEXT_SUFFIXES = {".md", ".py", ".yaml", ".yml", ".json", ".toml", ".ps1", ".sh"}
SECRET_PATTERNS = {
    "OpenAI-style secret": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "GitHub token": re.compile(r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "Windows user path": re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+", re.IGNORECASE),
    "Unix home path": re.compile("/" + r"home/[^/\s]+/"),
}


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"missing YAML frontmatter: {path}")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError(f"unterminated YAML frontmatter: {path}") from exc
    result: dict[str, str] = {}
    for raw in lines[1:end]:
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", raw)
        if match:
            result[match.group(1)] = match.group(2).strip().strip('"\'')
    return result


def iter_text_files() -> list[Path]:
    excluded = {".git", ".venv", "venv", "__pycache__"}
    return sorted(
        path
        for path in ROOT.rglob("*")
        if path.is_file()
        and path.suffix.lower() in TEXT_SUFFIXES
        and not any(part in excluded for part in path.parts)
    )


def check_repository(require_release_files: bool = False) -> list[str]:
    errors: list[str] = []

    version_path = ROOT / "VERSION"
    if not version_path.is_file():
        errors.append("missing VERSION")
    else:
        version = version_path.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", version):
            errors.append(f"VERSION is not SemVer-like: {version!r}")

    for path in ROOT.rglob("*"):
        if ".git" not in path.parts and path.is_symlink():
            errors.append(f"symlinks are not allowed in release inputs: {path.relative_to(ROOT)}")

    actual = {path.name for path in SKILLS_ROOT.iterdir() if path.is_dir()}
    if actual != set(EXPECTED_SKILLS):
        errors.append(f"expected exactly {sorted(EXPECTED_SKILLS)} under skills/, found {sorted(actual)}")

    for name, config in EXPECTED_SKILLS.items():
        package = SKILLS_ROOT / name
        allowed = set(config["allowed"])
        for relative in allowed:
            if not (package / relative).is_file():
                errors.append(f"{name}: missing {relative}")
        actual_files = {
            path.relative_to(package).as_posix()
            for path in package.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
        }
        unexpected = sorted(actual_files - allowed)
        if unexpected:
            errors.append(f"{name}: undeclared release input(s): {unexpected}")
        package_version = package / "VERSION"
        if package_version.is_file() and version_path.is_file():
            if package_version.read_text(encoding="utf-8").strip() != version_path.read_text(encoding="utf-8").strip():
                errors.append(f"{name}: VERSION differs from suite VERSION")
        skill_file = package / "SKILL.md"
        if skill_file.is_file():
            try:
                frontmatter = parse_frontmatter(skill_file)
            except (OSError, UnicodeError, ValueError) as exc:
                errors.append(str(exc))
            else:
                if frontmatter.get("name") != name:
                    errors.append(
                        f"{name}: frontmatter name is {frontmatter.get('name')!r}, expected {name!r}"
                    )
                if not frontmatter.get("description"):
                    errors.append(f"{name}: missing frontmatter description")
        metadata = package / "agents" / "openai.yaml"
        if metadata.is_file():
            metadata_text = metadata.read_text(encoding="utf-8")
            for field in ("display_name:", "short_description:", "default_prompt:"):
                if field not in metadata_text:
                    errors.append(f"{name}: agents/openai.yaml is missing {field}")
        present_forbidden = FORBIDDEN_SKILL_ROOT_FILES.intersection(
            path.name for path in package.iterdir() if path.is_file()
        )
        if present_forbidden:
            errors.append(f"{name}: repository docs belong outside the Skill folder: {sorted(present_forbidden)}")

    compare_path = SKILLS_ROOT / "compare-agent-projects" / "SKILL.md"
    if compare_path.is_file():
        compare_text = compare_path.read_text(encoding="utf-8")
        for required_phrase in (
            "analyze-agent-project",
            "00-源码取证索引.md",
            "A-认知架构报告.md",
            "B-源码系统地图.md",
            "legacy-not-assessed",
            "verified-wired",
        ):
            if required_phrase not in compare_text:
                errors.append(f"compare-agent-projects: missing paired-contract phrase {required_phrase!r}")

    readme = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").is_file() else ""
    if not all(name in readme for name in EXPECTED_SKILLS):
        errors.append("README.md must describe both Skills")

    for path in iter_text_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeError as exc:
            errors.append(f"not valid UTF-8: {path.relative_to(ROOT)}: {exc}")
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                errors.append(f"{label} detected in {path.relative_to(ROOT)}")

    if require_release_files:
        if not (ROOT / "LICENSE").is_file():
            errors.append("public release requires a root LICENSE file")
        if not (ROOT / "NOTICE.md").is_file():
            errors.append("public release requires NOTICE.md")
        issue_config = ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml"
        if issue_config.is_file() and "github.com/OWNER/" in issue_config.read_text(encoding="utf-8"):
            errors.append("replace the OWNER placeholder in the private vulnerability URL")
        authorization = ROOT / "docs" / "release-authorization.md"
        if not authorization.is_file():
            errors.append("public release requires docs/release-authorization.md")
        else:
            try:
                release_auth = parse_frontmatter(authorization)
            except (OSError, UnicodeError, ValueError) as exc:
                errors.append(str(exc))
            else:
                if release_auth.get("public_release_status") != "approved":
                    errors.append("release authorization must set public_release_status: approved")
                holder = release_auth.get("copyright_holder", "").strip()
                if not holder or holder.upper() in {"OWNER", "TBD", "TODO"}:
                    errors.append("release authorization requires the confirmed copyright holder")
                allowed_adaptation = {
                    "permission-recorded",
                    "independently-restructured",
                    "author-determined-no-permission-required",
                }
                if release_auth.get("adaptation_status") not in allowed_adaptation:
                    errors.append(
                        "release authorization adaptation_status must record permission, independent restructuring, "
                        "or the copyright holder's no-permission-required determination"
                    )
                record_reference = release_auth.get("record_reference", "").strip()
                if not record_reference or record_reference.upper() in {"TBD", "TODO"}:
                    errors.append("release authorization requires a non-sensitive record_reference")

    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release",
        action="store_true",
        help="also require release-only files such as LICENSE",
    )
    parser.add_argument(
        "--list-skill-files",
        choices=tuple(sorted(EXPECTED_SKILLS)),
        help="print the declared package files for one Skill, one path per line",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.list_skill_files:
        for relative in sorted(EXPECTED_SKILLS[args.list_skill_files]["allowed"]):
            print(relative)
        return 0
    errors = check_repository(require_release_files=args.release)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        print(f"repository check failed: {len(errors)} error(s)")
        return 1
    print("repository check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
