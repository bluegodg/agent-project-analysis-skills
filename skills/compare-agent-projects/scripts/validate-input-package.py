#!/usr/bin/env python3
"""Revalidate an analyze-agent-project package before cross-project comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


SENTINELS = {
    1: (
        "<!-- BEGIN_ANALYZE_AGENT_LEDGER_V1 -->",
        "<!-- END_ANALYZE_AGENT_LEDGER_V1 -->",
    ),
    2: (
        "<!-- BEGIN_ANALYZE_AGENT_LEDGER_V2 -->",
        "<!-- END_ANALYZE_AGENT_LEDGER_V2 -->",
    ),
}
MAX_INDEX_BYTES = 25 * 1024 * 1024
MAX_JSON_DEPTH = 256
VALIDATOR_TIMEOUT_SECONDS = 180
COMPLETED_REVIEW_STATUSES = {"completed-static", "completed-runtime-assisted"}


class PackageError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def reject_excessive_json_depth(payload: str, max_depth: int = MAX_JSON_DEPTH) -> None:
    """Reject structural JSON nesting above max_depth without counting string contents."""
    depth = 0
    in_string = False
    escaped = False
    for character in payload:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > max_depth:
                raise PackageError(
                    f"Ledger JSON exceeds the maximum nesting depth of {max_depth}"
                )
        elif character in "]}":
            depth -= 1


def extract_ledger(text: str) -> tuple[int, dict[str, Any]]:
    detected: list[tuple[int, str, str]] = []
    for version, (begin, end) in SENTINELS.items():
        if begin in text or end in text:
            if text.count(begin) != 1 or text.count(end) != 1:
                raise PackageError(f"Ledger V{version} must contain exactly one matching sentinel pair")
            detected.append((version, begin, end))
    if len(detected) != 1:
        raise PackageError("expected exactly one supported Ledger V1 or V2 sentinel pair")
    version, begin, end = detected[0]
    start = text.index(begin) + len(begin)
    stop = text.index(end, start)
    segment = text[start:stop]
    fence_start = segment.find("```json")
    if fence_start < 0:
        raise PackageError("Ledger sentinel block is missing its JSON fence")
    payload_start = segment.find("\n", fence_start)
    payload_end = segment.find("\n```", payload_start + 1)
    if payload_start < 0 or payload_end < 0 or segment.find("```json", fence_start + 1) >= 0:
        raise PackageError("Ledger sentinel block must contain exactly one JSON fence")
    payload = segment[payload_start + 1 : payload_end]
    reject_excessive_json_depth(payload)
    try:
        ledger = json.loads(payload)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise PackageError(f"invalid Ledger JSON: {exc}") from exc
    if not isinstance(ledger, dict) or ledger.get("schema_version") != version:
        raise PackageError(f"Ledger sentinel V{version} does not match schema_version")
    return version, ledger


def validate_package(
    report_dir: Path,
    validator: Path,
    require_reviewed: bool = False,
    source_root: Path | None = None,
) -> dict[str, Any]:
    report_dir = report_dir.resolve(strict=True)
    if not report_dir.is_dir():
        raise PackageError("report-dir must be a directory")
    required = {
        "00": report_dir / "00-源码取证索引.md",
        "A": report_dir / "A-认知架构报告.md",
        "B": report_dir / "B-源码系统地图.md",
    }
    missing = [path.name for path in required.values() if not path.is_file()]
    if missing:
        raise PackageError(f"missing required both+deep report files: {missing}")

    index_path = required["00"]
    if index_path.stat().st_size > MAX_INDEX_BYTES:
        raise PackageError("00 evidence index exceeds the safety size limit")
    schema_version, ledger = extract_ledger(index_path.read_text(encoding="utf-8"))
    manifest = ledger.get("run_manifest")
    if not isinstance(manifest, dict):
        raise PackageError("Ledger.run_manifest must be an object")
    if manifest.get("mode") != "both" or manifest.get("depth") != "deep":
        raise PackageError("comparison input must be mode=both and depth=deep")
    snapshot_id = manifest.get("snapshot_id")
    if not isinstance(snapshot_id, str) or not snapshot_id.startswith("SNAP-"):
        raise PackageError("run_manifest.snapshot_id is invalid")

    if schema_version == 1:
        correctness_mode = "legacy-not-assessed"
        correctness_status = "legacy-not-assessed"
    else:
        correctness_mode = manifest.get("correctness_review")
        path_disclosure = manifest.get("path_disclosure")
        if path_disclosure not in {"redacted", "local"}:
            raise PackageError("Ledger V2 run_manifest.path_disclosure is invalid")
        if path_disclosure == "redacted" and source_root is None:
            raise PackageError(
                "redacted Ledger V2 requires --source-root so SourceRefs are reverified in this comparison run"
            )
        qa = ledger.get("qa")
        profile = qa.get("correctness_review") if isinstance(qa, dict) else None
        if not isinstance(profile, dict):
            raise PackageError("Ledger V2 requires qa.correctness_review object")
        correctness_status = profile.get("result")

    if require_reviewed and (
        schema_version != 2 or correctness_status not in COMPLETED_REVIEW_STATUSES
    ):
        raise PackageError("correctness comparison requires completed Ledger V2 review for every package")

    validator = validator.resolve(strict=True)
    if not validator.is_file():
        raise PackageError("analyze-agent-project validator was not found")
    compare_version_path = Path(__file__).resolve().parents[1] / "VERSION"
    analyzer_version_path = validator.parents[1] / "VERSION"
    if not compare_version_path.is_file() or not analyzer_version_path.is_file():
        raise PackageError("both installed Skills must provide VERSION metadata")
    compare_version = compare_version_path.read_text(encoding="utf-8").strip()
    analyzer_version = analyzer_version_path.read_text(encoding="utf-8").strip()
    if analyzer_version != compare_version:
        raise PackageError(
            f"paired Skill version mismatch: compare={compare_version}, analyze={analyzer_version}"
        )
    command = [
        sys.executable,
        str(validator),
        "--report-dir",
        str(report_dir),
        "--mode",
        "both",
        "--depth",
        "deep",
        "--snapshot-id",
        snapshot_id,
        "--format",
        "json",
    ]
    if source_root is not None:
        command.extend(["--source-root", str(source_root.resolve(strict=True))])
    try:
        result = subprocess.run(
            command,
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=VALIDATOR_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise PackageError(f"validator exceeded {VALIDATOR_TIMEOUT_SECONDS} seconds") from exc
    if result.returncode != 0:
        raise PackageError(
            f"validator rejected package with exit {result.returncode}: "
            f"{(result.stdout + result.stderr).strip()}"
        )
    try:
        validator_result = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise PackageError("validator did not return valid JSON") from exc
    if validator_result.get("hard_failures") != 0 or validator_result.get("warnings") != 0:
        raise PackageError("validator JSON contains hard failures or warnings despite exit 0")

    return {
        "accepted": True,
        "report_dir": str(report_dir),
        "schema_version": schema_version,
        "report_schema_version": manifest.get("report_schema_version"),
        "skill_version": manifest.get("skill_version"),
        "run_id": manifest.get("run_id"),
        "snapshot_id": snapshot_id,
        "scope_id": manifest.get("scope_id") if schema_version == 2 else None,
        "path_disclosure": manifest.get("path_disclosure") if schema_version == 2 else "legacy-local",
        "correctness_mode": correctness_mode,
        "correctness_status": correctness_status,
        "validator": str(validator),
        "validator_skill_version": analyzer_version,
        "validator_sha256": f"sha256:{sha256_file(validator)}",
        "validator_exit_code": result.returncode,
    }


def parse_args() -> argparse.Namespace:
    default_analyze = Path(__file__).resolve().parents[2] / "analyze-agent-project"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-dir", required=True)
    parser.add_argument(
        "--validator",
        default=str(default_analyze / "scripts" / "validate-reports.py"),
        help="matching analyze-agent-project validator",
    )
    parser.add_argument("--source-root", help="trusted local source root for redacted V2 packages")
    parser.add_argument("--require-reviewed", action="store_true")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        metadata = validate_package(
            Path(args.report_dir),
            Path(args.validator),
            require_reviewed=args.require_reviewed,
            source_root=Path(args.source_root) if args.source_root else None,
        )
    except (OSError, UnicodeError, PackageError) as exc:
        if args.format == "json":
            print(json.dumps({"accepted": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        else:
            print(f"REJECTED: {exc}")
        return 2
    if args.format == "json":
        print(json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"ACCEPTED schema=V{metadata['schema_version']} "
            f"snapshot={metadata['snapshot_id']} correctness={metadata['correctness_status']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
