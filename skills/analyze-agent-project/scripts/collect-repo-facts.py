#!/usr/bin/env python3
"""Collect deterministic, secret-safe repository facts for analyze-agent-project.

This script never checks out revisions, installs dependencies, imports target code,
or decides whether a repository implements an Agent capability. It writes one JSON
seed outside the source tree for the reporting workflow.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable
from urllib.parse import urlsplit, urlunsplit


EXIT_SNAPSHOT = 3
EXIT_SAFETY = 4
EXIT_OTHER = 5
GIT_TIMEOUT_SECONDS = 30

EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    ".venv",
    "venv",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "coverage",
    ".coverage",
    ".cache",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "__pycache__",
    "target",
    "out",
}

SENSITIVE_EXACT = {
    ".env",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "credentials",
    "credentials.json",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}

SENSITIVE_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
}

BUILD_NAMES = {
    "package.json",
    "bun.lock",
    "bun.lockb",
    "pnpm-lock.yaml",
    "yarn.lock",
    "package-lock.json",
    "pyproject.toml",
    "requirements.txt",
    "poetry.lock",
    "uv.lock",
    "cargo.toml",
    "cargo.lock",
    "go.mod",
    "go.sum",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle",
    "settings.gradle.kts",
    "makefile",
    "cmakelists.txt",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
}

TEST_NAMES = {
    "pytest.ini",
    "tox.ini",
    "jest.config.js",
    "jest.config.ts",
    "vitest.config.js",
    "vitest.config.ts",
    "playwright.config.js",
    "playwright.config.ts",
    "cypress.config.js",
    "cypress.config.ts",
}

CI_NAMES = {
    ".gitlab-ci.yml",
    ".gitlab-ci.yaml",
    "azure-pipelines.yml",
    "azure-pipelines.yaml",
    "jenkinsfile",
    "circle.yml",
}

LANGUAGE_BY_SUFFIX = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".scala": "Scala",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".md": "Markdown",
    ".mdx": "MDX",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
}


class CollectError(RuntimeError):
    def __init__(self, message: str, exit_code: int) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def run_git(path: Path, *args: str, check: bool = True, text: bool = True) -> subprocess.CompletedProcess:
    cmd = [
        "git",
        "--no-optional-locks",
        "-c",
        "core.quotepath=false",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.untrackedCache=false",
        "-C",
        str(path),
        *args,
    ]
    git_env = os.environ.copy()
    git_env.update(
        {
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=text,
            encoding="utf-8" if text else None,
            errors="replace" if text else None,
            check=False,
            env=git_env,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except FileNotFoundError as exc:
        raise CollectError("git executable was not found", EXIT_SNAPSHOT) from exc
    except subprocess.TimeoutExpired as exc:
        raise CollectError(
            f"git {' '.join(args)} exceeded {GIT_TIMEOUT_SECONDS} seconds",
            EXIT_SNAPSHOT,
        ) from exc
    if check and result.returncode != 0:
        stderr = result.stderr.strip() if text else result.stderr.decode("utf-8", "replace").strip()
        raise CollectError(f"git {' '.join(args)} failed: {stderr}", EXIT_SNAPSHOT)
    return result


def nul_paths(result: subprocess.CompletedProcess) -> list[str]:
    raw = result.stdout if isinstance(result.stdout, bytes) else result.stdout.encode("utf-8")
    return [part.decode("utf-8", "surrogateescape") for part in raw.split(b"\0") if part]


def is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def has_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        stat_result = path.lstat()
    except OSError:
        return False
    attrs = getattr(stat_result, "st_file_attributes", 0)
    reparse_flag = getattr(__import__("stat"), "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attrs & reparse_flag)


def sensitive_reason(rel_path: str) -> str | None:
    pure = PurePosixPath(rel_path)
    lower_parts = [part.lower() for part in pure.parts]
    if any(part in EXCLUDED_DIRS for part in lower_parts[:-1]):
        return "excluded-directory"
    name = lower_parts[-1] if lower_parts else ""
    if name in SENSITIVE_EXACT:
        return "sensitive-file"
    if name.startswith(".env.") and not name.endswith((".example", ".sample", ".template")):
        return "sensitive-file"
    if any(name.endswith(suffix) for suffix in SENSITIVE_SUFFIXES):
        return "sensitive-file"
    if name.startswith("credentials.") or name.endswith("credentials.json"):
        return "sensitive-file"
    return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def redact_url(value: str) -> str:
    value = value.strip()
    if not value:
        return value
    if re.match(r"^[^/@\s]+@[^:]+:.+$", value):
        host, path = value.split(":", 1)
        host = host.split("@", 1)[-1]
        return f"ssh://{host}/{path}"
    try:
        parsed = urlsplit(value)
    except ValueError:
        return "<redacted-url>"
    if not parsed.scheme:
        return value.split("?", 1)[0]
    hostname = parsed.hostname or ""
    netloc = hostname
    if parsed.port:
        netloc += f":{parsed.port}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))


def github_blob_prefix(remote: str, commit: str) -> str | None:
    remote = redact_url(remote).rstrip("/")
    match = re.match(r"^(?:https?|ssh)://github\.com/(.+?)(?:\.git)?$", remote, flags=re.IGNORECASE)
    if not match:
        return None
    repo = match.group(1)
    if repo.endswith(".git"):
        repo = repo[:-4]
    return f"https://github.com/{repo}/blob/{commit}/"


def normalize_rel(path: str) -> str:
    normalized = PurePosixPath(path.replace("\\", "/"))
    if normalized.is_absolute() or ".." in normalized.parts:
        raise CollectError(f"unsafe repository-relative path: {path}", EXIT_SAFETY)
    return normalized.as_posix()


def parse_scopes(values: list[str] | None, root: Path, source: Path) -> list[str]:
    if not values or values == ["auto"]:
        default = source.relative_to(root).as_posix()
        return [default if default != "." else "."]
    scopes: list[str] = []
    for value in values:
        for piece in re.split(r"[,;]", value):
            piece = piece.strip()
            if not piece or piece == "auto":
                continue
            rel = normalize_rel(piece)
            candidate = (root / Path(*PurePosixPath(rel).parts)).resolve(strict=True)
            if not is_within(candidate, root):
                raise CollectError(f"scope escapes repository: {piece}", EXIT_SAFETY)
            if has_reparse_point(candidate):
                raise CollectError(f"scope is a symlink or reparse point: {piece}", EXIT_SAFETY)
            scopes.append(rel)
    if not scopes:
        return ["."]
    return sorted(set(scopes))


def path_in_scopes(rel_path: str, scopes: Iterable[str]) -> bool:
    rel = PurePosixPath(rel_path)
    for scope in scopes:
        if scope == ".":
            return True
        root = PurePosixPath(scope)
        if rel == root or root in rel.parents:
            return True
    return False


def inspect_path(root: Path, rel_path: str, max_file_bytes: int) -> tuple[str | None, Path | None]:
    reason = sensitive_reason(rel_path)
    if reason:
        return reason, None
    candidate = root.joinpath(*PurePosixPath(rel_path).parts)
    if not candidate.exists():
        return None, candidate
    if has_reparse_point(candidate):
        return "symlink-or-reparse-point", None
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return "unreadable", None
    if not is_within(resolved, root):
        return "outside-repository", None
    if not resolved.is_file():
        return "not-a-regular-file", None
    try:
        size = resolved.stat().st_size
    except OSError:
        return "unreadable", None
    if size > max_file_bytes:
        return "oversized-file", None
    return None, resolved


def classify_files(paths: list[str]) -> dict:
    languages: Counter[str] = Counter()
    build_files: list[str] = []
    test_files: list[str] = []
    ci_files: list[str] = []
    for path in paths:
        pure = PurePosixPath(path)
        suffix = pure.suffix.lower()
        languages[LANGUAGE_BY_SUFFIX.get(suffix, "Other")] += 1
        lower_name = pure.name.lower()
        lower_path = path.lower()
        if lower_name in BUILD_NAMES:
            build_files.append(path)
        if lower_name in TEST_NAMES or lower_name.startswith(("jest.config.", "vitest.config.", "playwright.config.")):
            test_files.append(path)
        if lower_name in CI_NAMES or lower_path.startswith(".github/workflows/") or "/.github/workflows/" in lower_path:
            ci_files.append(path)
    return {
        "language_file_counts": dict(sorted(languages.items())),
        "build_and_package_files": sorted(build_files),
        "test_configuration_files": sorted(test_files),
        "ci_files": sorted(ci_files),
    }


def top_level_entries(root: Path) -> list[dict]:
    entries: list[dict] = []
    try:
        children = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return entries
    for child in children:
        if child.name.lower() in EXCLUDED_DIRS:
            continue
        if has_reparse_point(child):
            entries.append({"name": child.name, "kind": "reparse-point", "excluded": True})
        elif child.is_dir():
            entries.append({"name": child.name, "kind": "directory", "excluded": False})
        elif child.is_file():
            entries.append({"name": child.name, "kind": "file", "excluded": bool(sensitive_reason(child.name))})
    return entries


def collect_git(source: Path, scopes_raw: list[str] | None, ref: str | None, max_file_bytes: int) -> dict:
    root_text = run_git(source, "rev-parse", "--show-toplevel").stdout.strip()
    root = Path(root_text).resolve(strict=True)
    if has_reparse_point(root):
        raise CollectError("repository root is a symlink or reparse point", EXIT_SAFETY)
    head = run_git(root, "rev-parse", "HEAD^{commit}").stdout.strip()
    if ref:
        requested = run_git(root, "rev-parse", f"{ref}^{{commit}}").stdout.strip()
        if requested != head:
            raise CollectError(
                f"resolved checkout is at {head}, but --ref {ref} resolves to {requested}; prepare an isolated checkout first",
                EXIT_SNAPSHOT,
            )
    branch_proc = run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    branch = branch_proc.stdout.strip() if branch_proc.returncode == 0 else None
    scopes = parse_scopes(scopes_raw, root, source.resolve(strict=True))

    tracked_all = [normalize_rel(p) for p in nul_paths(run_git(root, "ls-files", "-z", "--cached", text=False))]
    untracked_all = [
        normalize_rel(p)
        for p in nul_paths(run_git(root, "ls-files", "-z", "--others", "--exclude-standard", text=False))
    ]
    unstaged = set(
        normalize_rel(p) for p in nul_paths(run_git(root, "diff", "--name-only", "-z", text=False))
    )
    staged = set(
        normalize_rel(p) for p in nul_paths(run_git(root, "diff", "--cached", "--name-only", "-z", text=False))
    )
    untracked = set(untracked_all)
    status_proc = run_git(root, "status", "--porcelain=v1", "--untracked-files=all")
    worktree_dirty = bool(status_proc.stdout.strip())

    in_scope_candidates = sorted({p for p in tracked_all + untracked_all if path_in_scopes(p, scopes)})
    included_files: list[str] = []
    excluded_files: list[dict] = []
    for rel in in_scope_candidates:
        reason, resolved = inspect_path(root, rel, max_file_bytes)
        if reason:
            excluded_files.append({"path": rel, "reason": reason})
        elif resolved is not None and resolved.exists():
            included_files.append(rel)
        elif rel in tracked_all:
            included_files.append(rel)  # deleted tracked file remains a Snapshot fact

    dirty_records: list[dict] = []
    excluded_dirty: list[dict] = []
    for rel in sorted(unstaged | staged | untracked):
        states = []
        if rel in staged:
            states.append("staged")
        if rel in unstaged:
            states.append("unstaged")
        if rel in untracked:
            states.append("untracked")
        if not path_in_scopes(rel, scopes):
            excluded_dirty.append({"path": rel, "states": states, "reason": "outside-scope"})
            continue
        reason, resolved = inspect_path(root, rel, max_file_bytes)
        if reason:
            excluded_dirty.append({"path": rel, "states": states, "reason": reason})
            continue
        if resolved is None or not resolved.exists():
            dirty_records.append({"path": rel, "states": states + ["deleted"], "sha256": None, "size": None})
            continue
        dirty_records.append(
            {
                "path": rel,
                "states": states,
                "sha256": f"sha256:{sha256_file(resolved)}",
                "size": resolved.stat().st_size,
            }
        )

    overlay_manifest = {
        "included": dirty_records,
        "excluded": excluded_dirty,
        "scopes": scopes,
    }
    overlay_hash = hashlib.sha256(
        json.dumps(overlay_manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    snapshot_id = f"SNAP-{head}"
    if worktree_dirty:
        snapshot_id += f"-dirty-{overlay_hash}"

    remotes: dict[str, list[str]] = {}
    remote_names = run_git(root, "remote", check=False).stdout.splitlines()
    for name in sorted(set(n.strip() for n in remote_names if n.strip())):
        urls = run_git(root, "remote", "get-url", "--all", name, check=False).stdout.splitlines()
        remotes[name] = sorted(set(redact_url(url) for url in urls if url.strip()))
    origin = remotes.get("origin", [None])[0]

    shallow_proc = run_git(root, "rev-parse", "--is-shallow-repository", check=False)
    is_shallow = shallow_proc.stdout.strip().lower() == "true"
    submodule_proc = run_git(root, "submodule", "status", "--recursive", check=False)
    submodules = [line.strip() for line in submodule_proc.stdout.splitlines() if line.strip()]
    lfs_configured = any(path == ".gitattributes" for path in tracked_all)
    if lfs_configured:
        attrs = run_git(root, "show", "HEAD:.gitattributes", check=False).stdout
        lfs_configured = "filter=lfs" in attrs

    classification = classify_files(included_files)
    tracked_set = set(tracked_all)
    result = {
        "schema_version": 1,
        "collected_at": utc_now(),
        "source_kind": "local-git",
        "source_root": str(root),
        "requested_source": str(source),
        "scope": scopes,
        "snapshot": {
            "snapshot_id": snapshot_id,
            "baseline_commit": head,
            "branch": branch,
            "worktree_dirty": worktree_dirty,
            "scope_dirty": bool(dirty_records),
            "overlay_hash": f"sha256:{overlay_hash}" if worktree_dirty else None,
            "included_dirty_files": dirty_records,
            "excluded_dirty_files": excluded_dirty,
            "shallow_clone": is_shallow,
            "submodules": submodules,
            "lfs_configured": lfs_configured,
            "lfs_objects_verified": False,
        },
        "remotes": remotes,
        "github_blob_prefix": github_blob_prefix(origin, head) if origin else None,
        "top_level_entries": top_level_entries(root),
        "inventory": {
            "file_count": len(included_files),
            "tracked_file_count": len([p for p in included_files if p in tracked_set]),
            "untracked_file_count": len([p for p in included_files if p in untracked]),
            "files": included_files,
            "excluded_files": sorted(excluded_files, key=lambda item: item["path"]),
            **classification,
        },
        "safety": {
            "source_modified": False,
            "target_code_executed": False,
            "default_excluded_directories": sorted(EXCLUDED_DIRS),
            "max_file_bytes": max_file_bytes,
        },
    }
    return result


def walk_unversioned(root: Path, scopes: list[str], max_file_bytes: int) -> tuple[list[dict], list[dict]]:
    included: list[dict] = []
    excluded: list[dict] = []
    for scope in scopes:
        start = root if scope == "." else root.joinpath(*PurePosixPath(scope).parts)
        if start.is_file():
            candidates = [start]
        else:
            candidates = []
            for current, dirnames, filenames in os.walk(start, topdown=True, followlinks=False):
                current_path = Path(current)
                kept_dirs: list[str] = []
                for dirname in sorted(dirnames):
                    child = current_path / dirname
                    rel_dir = child.relative_to(root).as_posix()
                    if dirname.lower() in EXCLUDED_DIRS:
                        excluded.append({"path": rel_dir, "reason": "excluded-directory"})
                    elif has_reparse_point(child):
                        excluded.append({"path": rel_dir, "reason": "symlink-or-reparse-point"})
                    else:
                        kept_dirs.append(dirname)
                dirnames[:] = kept_dirs
                candidates.extend(current_path / filename for filename in sorted(filenames))
        for path in candidates:
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                continue
            if has_reparse_point(path):
                excluded.append({"path": rel, "reason": "symlink-or-reparse-point"})
                continue
            if path.is_dir():
                continue
            reason, resolved = inspect_path(root, rel, max_file_bytes)
            if reason:
                excluded.append({"path": rel, "reason": reason})
                continue
            if resolved is not None and resolved.exists():
                included.append(
                    {"path": rel, "sha256": f"sha256:{sha256_file(resolved)}", "size": resolved.stat().st_size}
                )
    dedup = {item["path"]: item for item in included}
    excluded_dedup = {(item["path"], item["reason"]): item for item in excluded}
    return sorted(dedup.values(), key=lambda item: item["path"]), sorted(
        excluded_dedup.values(), key=lambda item: (item["path"], item["reason"])
    )


def collect_unversioned(source: Path, scopes_raw: list[str] | None, max_file_bytes: int) -> dict:
    root = source.resolve(strict=True)
    if not root.is_dir():
        raise CollectError("unversioned source must be a directory", EXIT_SNAPSHOT)
    if has_reparse_point(root):
        raise CollectError("source is a symlink or reparse point", EXIT_SAFETY)
    scopes = parse_scopes(scopes_raw, root, root)
    included, excluded = walk_unversioned(root, scopes, max_file_bytes)
    payload = json.dumps(included, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    content_hash = hashlib.sha256(payload).hexdigest()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    files = [item["path"] for item in included]
    return {
        "schema_version": 1,
        "collected_at": utc_now(),
        "source_kind": "local-non-git",
        "source_root": str(root),
        "requested_source": str(source),
        "scope": scopes,
        "snapshot": {
            "snapshot_id": f"SNAP-unversioned-{stamp}-{content_hash}",
            "baseline_commit": None,
            "branch": None,
            "worktree_dirty": None,
            "scope_dirty": None,
            "content_hash": f"sha256:{content_hash}",
        },
        "remotes": {},
        "github_blob_prefix": None,
        "top_level_entries": top_level_entries(root),
        "inventory": {
            "file_count": len(files),
            "tracked_file_count": None,
            "untracked_file_count": None,
            "files": files,
            "excluded_files": excluded,
            **classify_files(files),
        },
        "safety": {
            "source_modified": False,
            "target_code_executed": False,
            "default_excluded_directories": sorted(EXCLUDED_DIRS),
            "max_file_bytes": max_file_bytes,
            "weak_evidence": True,
        },
    }


def write_json_safely(output: Path, source_root: Path, data: dict) -> None:
    output_abs = output.expanduser().resolve(strict=False)
    if is_within(output_abs, source_root):
        raise CollectError("--output-json must be outside the source tree", EXIT_SAFETY)
    if output_abs.exists():
        raise CollectError("refusing to overwrite an existing --output-json", EXIT_SAFETY)
    output_abs.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{output_abs.name}.", suffix=".tmp", dir=str(output_abs.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp_name, output_abs)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="Resolved local checkout or accepted unversioned directory")
    parser.add_argument("--ref", help="Expected revision; the script verifies but never checks it out")
    parser.add_argument(
        "--scope",
        action="append",
        help="Repository-relative path/package/entrypoint; repeat for multiple scopes (default: auto)",
    )
    parser.add_argument("--output-json", required=True, help="New JSON path outside the source tree")
    parser.add_argument("--allow-unversioned", action="store_true", help="Accept weak-evidence non-Git input")
    parser.add_argument("--max-file-bytes", type=int, default=5 * 1024 * 1024)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.max_file_bytes <= 0:
        parser.error("--max-file-bytes must be positive")
    try:
        source = Path(args.source).expanduser().resolve(strict=True)
        if has_reparse_point(source):
            raise CollectError("--source is a symlink or reparse point", EXIT_SAFETY)
        probe = run_git(source, "rev-parse", "--show-toplevel", check=False)
        if probe.returncode == 0:
            data = collect_git(source, args.scope, args.ref, args.max_file_bytes)
        elif args.allow_unversioned:
            data = collect_unversioned(source, args.scope, args.max_file_bytes)
        else:
            raise CollectError(
                "source is not a Git worktree; rerun only after explicit weak-evidence acceptance with --allow-unversioned",
                EXIT_SNAPSHOT,
            )
        write_json_safely(Path(args.output_json), Path(data["source_root"]), data)
        summary = {
            "snapshot_id": data["snapshot"]["snapshot_id"],
            "source_kind": data["source_kind"],
            "scope": data["scope"],
            "file_count": data["inventory"]["file_count"],
            "excluded_file_count": len(data["inventory"]["excluded_files"]),
            "output_json": str(Path(args.output_json).expanduser().resolve(strict=False)),
        }
        print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
        return 0
    except CollectError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return exc.exit_code
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_OTHER
    except Exception as exc:  # defensive boundary for a CLI used in automation
        print(f"ERROR: unexpected collector failure: {exc}", file=sys.stderr)
        return EXIT_OTHER


if __name__ == "__main__":
    raise SystemExit(main())
