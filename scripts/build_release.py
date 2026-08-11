#!/usr/bin/env python3
"""Build deterministic Skill ZIP assets and SHA256SUMS for a tagged release."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

import check_repository


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAMES = ("analyze-agent-project", "compare-agent-projects")
VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?")
FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def iter_package_files(skill_name: str) -> list[tuple[Path, PurePosixPath]]:
    package = ROOT / "skills" / skill_name
    result: list[tuple[Path, PurePosixPath]] = []
    declared = check_repository.EXPECTED_SKILLS[skill_name]["allowed"]
    for relative_name in sorted(declared):
        path = package / relative_name
        if path.is_symlink():
            raise ValueError(f"release package must not contain symlinks: {path}")
        if not path.is_file():
            raise ValueError(f"declared release file is missing: {path}")
        relative = path.relative_to(package)
        result.append((path, PurePosixPath(skill_name, *relative.parts)))
    return result


def write_zip(destination: Path, members: list[tuple[Path, PurePosixPath]]) -> None:
    seen: set[str] = set()
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for source, archive_path in sorted(members, key=lambda item: item[1].as_posix()):
            name = archive_path.as_posix()
            if name in seen:
                raise ValueError(f"duplicate archive member: {name}")
            seen.add(name)
            info = zipfile.ZipInfo(name, FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if source.suffix == ".sh" else 0o644) << 16
            archive.writestr(info, source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def build(version: str, output: Path) -> list[Path]:
    if not VERSION_PATTERN.fullmatch(version):
        raise ValueError(f"invalid SemVer-like version: {version}")
    declared = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if declared != version:
        raise ValueError(f"VERSION contains {declared!r}, requested {version!r}")
    errors = check_repository.check_repository(require_release_files=True)
    if errors:
        raise ValueError("release gate failed:\n- " + "\n- ".join(errors))

    output = output.resolve()
    allowed_in_repo_output = (ROOT / "dist").resolve()
    if output == ROOT or (ROOT in output.parents and output != allowed_in_repo_output):
        raise ValueError("output must be outside the repository or exactly the repository dist directory")
    output.mkdir(parents=True, exist_ok=True)
    owned_asset_names = {
        *(f"{skill_name}-v{version}.zip" for skill_name in SKILL_NAMES),
        f"agent-project-analysis-skills-v{version}.zip",
    }
    for owned_name in owned_asset_names:
        owned_asset = output / owned_name
        if owned_asset.exists():
            owned_asset.unlink()
    sums = output / "SHA256SUMS.txt"
    if sums.exists():
        sums.unlink()

    legal = [(ROOT / "LICENSE", PurePosixPath("LICENSE")), (ROOT / "NOTICE.md", PurePosixPath("NOTICE.md"))]
    assets: list[Path] = []
    all_skill_members: list[tuple[Path, PurePosixPath]] = []
    for skill_name in SKILL_NAMES:
        members = legal + iter_package_files(skill_name)
        asset = output / f"{skill_name}-v{version}.zip"
        write_zip(asset, members)
        assets.append(asset)
        all_skill_members.extend(iter_package_files(skill_name))

    suite = output / f"agent-project-analysis-skills-v{version}.zip"
    write_zip(suite, legal + all_skill_members)
    assets.append(suite)

    lines = [f"{file_sha256(path)}  {path.name}" for path in sorted(assets)]
    sums.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    assets.append(sums)
    return assets


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=(ROOT / "VERSION").read_text(encoding="utf-8").strip())
    parser.add_argument("--output", default=str(ROOT / "dist"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        assets = build(args.version, Path(args.output))
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for asset in assets:
        print(asset)
    return 0


if __name__ == "__main__":
    sys.exit(main())
