from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / "skills" / "analyze-agent-project" / "scripts" / "validate-reports.py"
SNAPSHOT_ID = "SNAP-synthetic-full-package-v2"
RUN_ID = "RUN-synthetic-full-package-v2"
GENERATED_AT = "2026-08-11T00:00:00+08:00"


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_reports_full_package", VALIDATOR_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to import validate-reports.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = load_validator()


def frontmatter(fields: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        lines.append(
            f"{key}: {json.dumps(value, ensure_ascii=False, separators=(',', ':'))}"
        )
    lines.append("---")
    return "\n".join(lines) + "\n"


def claim_used_in(mode: str) -> list[str]:
    used_in: list[str] = []
    if mode in {"A", "both"}:
        used_in.append("A:2.1")
    if mode in {"B", "both"}:
        used_in.append("B:2")
    return used_in


def primary_case() -> dict[str, Any]:
    return {
        "case_id": "CASE-A-001",
        "snapshot_id": SNAPSHOT_ID,
        "goal": "用一个合成输入走完最小 Agent 闭环。",
        "evidence_kind": "source",
        "start_boundary": "接收输入",
        "end_boundary": "返回终态",
        "applicable_conditions": [],
        "steps": [
            {
                "step_id": "STEP-A-001",
                "stage": [
                    "input",
                    "model",
                    "action",
                    "observation",
                    "state-update",
                    "terminal",
                ],
                "input": "合成请求",
                "output": "合成观察与终态",
                "reads_state_ids": [],
                "writes_state_ids": [],
                "side_effect": "无外部副作用",
                "condition": "静态合成路径",
                "source_ref_ids": ["SRC-001"],
                "claim_ids": ["CLM-001"],
                "next_or_terminal": "terminal",
            }
        ],
        "claim_ids": ["CLM-001"],
    }


def build_ledger(mode: str, source_hash: str) -> dict[str, Any]:
    scope = {
        "requested": "agent.py",
        "resolved": ["agent.py"],
        "support_files": [],
        "excluded": [],
        "runtime_candidates": [{"entrypoint": "agent.py", "selected": True}],
    }
    scope_id = validator.compute_scope_id(scope)
    manifest = {
        "report_schema_version": 2,
        "skill_version": "2.0.0-rc.1",
        "run_id": RUN_ID,
        "source": "synthetic-full-package-fixture",
        "requested_ref": None,
        "snapshot_id": SNAPSHOT_ID,
        "scope_id": scope_id,
        "baseline_commit": None,
        "dirty": False,
        "scope": scope,
        "mode": mode,
        "depth": "deep",
        "language": "zh-CN",
        "verify": "static-only",
        "correctness_review": "static-adversarial",
        "path_disclosure": "redacted",
        "preflight_status": "confirmed-agent",
        "generated_at": GENERATED_AT,
        "limitations": ["该包仅验证报告协议，不代表任何真实项目。"],
    }
    snapshot = {
        "snapshot_id": SNAPSHOT_ID,
        "source_kind": "local-non-git",
        "source": manifest["source"],
        "source_root": None,
        "scope_id": scope_id,
        "path_disclosure": "redacted",
        "requested_ref": None,
        "resolved_ref": None,
        "baseline_commit": None,
        "branch": None,
        "repository_dirty": False,
        "overlay_hash": None,
        "content_hash": f"sha256:{source_hash}",
        "scope": scope,
        "included_paths": ["agent.py"],
        "excluded_paths": [],
        "worktree_changes": [],
        "submodules": [],
        "lfs": [],
        "shallow": False,
        "generated_vendor_boundary": [],
        "created_at": GENERATED_AT,
    }
    source_ref = {
        "source_ref_id": "SRC-001",
        "snapshot_id": SNAPSHOT_ID,
        "kind": "source",
        "path": "agent.py",
        "local_path": None,
        "symbol": "step",
        "line_start": 1,
        "line_end": 1,
        "commit": None,
        "url": None,
        "role": "implementation",
        "content_hash": f"sha256:{source_hash}",
        "conditions": [],
    }
    claim = {
        "claim_id": "CLM-001",
        "snapshot_id": SNAPSHOT_ID,
        "claim": "合成入口把输入变换为一个观察。",
        "type": "mechanism",
        "summary_status": "unknown",
        "implementation_state": "unknown",
        "evidence_basis": ["source"],
        "runtime_result": "not-run",
        "conflict": False,
        "conditions": [],
        "primary_source_refs": ["SRC-001"],
        "cross_source_refs": [],
        "entity_ids": [],
        "flow_ids": [],
        "state_ids": [],
        "test_ids": [],
        "verification_ids": [],
        "search_ids": [],
        "limitations": ["只检查最小合成实现。"],
        "used_in": claim_used_in(mode),
        "correctness_review": {
            "mode": "static-adversarial",
            "status": "no-counterexample-found-in-reviewed-scope",
            "contract": "一次调用最多产生一个观察。",
            "contract_basis": ["source-invariant"],
            "counterexample_attempts": ["检查重复返回与异常分支。"],
            "finding_ids": [],
            "limitations": ["未执行目标代码。"],
        },
        "finding_ids": [],
    }
    mechanism = {
        "mechanism_id": "MEC-001",
        "snapshot_id": SNAPSHOT_ID,
        "mechanism_key": "minimal-agent-step",
        "depth_coverage": "deep",
        "main_loop_position": "input-to-observation",
        "coverage_status": "reviewed",
        "used_in_a": mode in {"A", "both"},
        "used_in_b": mode in {"B", "both"},
        "a_sections": ["2.1"] if mode in {"A", "both"} else [],
        "b_sections": ["2"] if mode in {"B", "both"} else [],
        "claim_ids": ["CLM-001"],
        "deferred_or_na_reason": None,
    }
    capabilities = [
        {
            "capability_id": f"CAP-{index:03d}",
            "snapshot_id": SNAPSHOT_ID,
            "domain": domain,
            "summary_status": "unknown",
            "claim_ids": [],
            "search_ids": [],
            "impact": "该合成包不评估真实能力。",
            "report_sections": [],
        }
        for index, domain in enumerate(validator.CAPABILITY_DOMAINS, start=1)
    ]
    return {
        "schema_version": 2,
        "run_manifest": manifest,
        "snapshots": [snapshot],
        "source_refs": [source_ref],
        "claims": [claim],
        "findings": [],
        "entities": [],
        "flows": [],
        "states": [],
        "tests": [],
        "verifications": [],
        "searches": [],
        "terms": [],
        "cases": [primary_case()] if mode in {"A", "both"} else [],
        "mechanisms": [mechanism],
        "diagrams": [],
        "capabilities": capabilities,
        "coverage": [],
        "qa": {
            "correctness_review": {
                "mode": "static-adversarial",
                "reviewer_or_method": "synthetic full-package static review",
                "reviewed_mechanism_ids": ["MEC-001"],
                "counterexample_attempts": ["检查重复返回与异常分支。"],
                "finding_ids": [],
                "unassessed_surfaces": [],
                "result": "completed-static",
                "limitations": ["未执行目标代码。"],
            }
        },
    }


def shared_report_frontmatter(ledger: dict[str, Any]) -> dict[str, Any]:
    manifest = ledger["run_manifest"]
    return {
        "report_schema_version": 2,
        "skill_version": manifest["skill_version"],
        "run_id": manifest["run_id"],
        "snapshot_id": manifest["snapshot_id"],
        "scope_id": manifest["scope_id"],
        "mode": manifest["mode"],
        "depth": manifest["depth"],
        "language": manifest["language"],
        "correctness_review": manifest["correctness_review"],
        "path_disclosure": manifest["path_disclosure"],
        "evidence_index": "./00-源码取证索引.md",
    }


def render_index(ledger: dict[str, Any]) -> str:
    manifest = ledger["run_manifest"]
    fields = {
        "report_schema_version": 2,
        "skill_version": manifest["skill_version"],
        "run_id": manifest["run_id"],
        "source": manifest["source"],
        "snapshot_id": manifest["snapshot_id"],
        "scope_id": manifest["scope_id"],
        "baseline_commit": manifest["baseline_commit"],
        "dirty": manifest["dirty"],
        "scope": manifest["scope"],
        "mode": manifest["mode"],
        "depth": manifest["depth"],
        "language": manifest["language"],
        "verify": manifest["verify"],
        "correctness_review": manifest["correctness_review"],
        "path_disclosure": manifest["path_disclosure"],
        "generated_at": manifest["generated_at"],
    }
    payload = json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True)
    return (
        frontmatter(fields)
        + "# 合成源码取证索引\n\n"
        + "这是只包含虚构名称和最小协议对象的完整文件验证包。\n\n"
        + "<!-- BEGIN_ANALYZE_AGENT_LEDGER_V2 -->\n"
        + "```json\n"
        + payload
        + "\n```\n"
        + "<!-- END_ANALYZE_AGENT_LEDGER_V2 -->\n"
    )


def render_a(ledger: dict[str, Any]) -> str:
    parts = [frontmatter(shared_report_frontmatter(ledger)), "# A 类合成认知架构报告\n"]
    detail = "本段只验证章节、证据和解释约束，使用虚构输入说明决策、行动、观察与状态边界。"
    for heading in validator.A_HEADINGS:
        parts.append(f"## {heading}\n\n{detail}\n")
        for subheading in validator.A_REQUIRED_H3.get(heading, []):
            parts.append(f"### {subheading}\n\n{detail}\n")
    return "\n".join(parts)


def render_b(ledger: dict[str, Any]) -> str:
    parts = [frontmatter(shared_report_frontmatter(ledger)), "# B 类合成源码系统地图\n"]
    detail = "本段只验证完整章节协议，并以虚构对象说明责任边界、控制关系、状态归属和证据限制。"
    for index, heading in enumerate(validator.B_HEADINGS):
        projection = " 可见证据对象为 SRC-001，可见主张对象为 CLM-001。" if index == 0 else ""
        parts.append(f"## {heading}\n\n{detail}{projection}\n")
    return "\n".join(parts)


def write_full_package(root: Path, mode: str) -> tuple[Path, Path]:
    source_root = root / "source"
    source_root.mkdir()
    source_path = source_root / "agent.py"
    source_path.write_text("def step(value):\n    return value\n", encoding="utf-8")
    source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    ledger = build_ledger(mode, source_hash)

    report_dir = root / "reports"
    report_dir.mkdir()
    (report_dir / "00-源码取证索引.md").write_text(
        render_index(ledger), encoding="utf-8"
    )
    if mode in {"A", "both"}:
        (report_dir / "A-认知架构报告.md").write_text(render_a(ledger), encoding="utf-8")
    if mode in {"B", "both"}:
        (report_dir / "B-源码系统地图.md").write_text(render_b(ledger), encoding="utf-8")
    return report_dir, source_root


def run_validator(report_dir: Path, source_root: Path, mode: str) -> tuple[int, dict[str, Any]]:
    result = subprocess.run(
        [
            sys.executable,
            str(VALIDATOR_PATH),
            "--report-dir",
            str(report_dir),
            "--mode",
            mode,
            "--depth",
            "deep",
            "--snapshot-id",
            SNAPSHOT_ID,
            "--require-v2",
            "--source-root",
            str(source_root.resolve()),
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"validator did not emit JSON; stdout={result.stdout!r} stderr={result.stderr!r}"
        ) from exc
    return result.returncode, payload


def add_warning(report_dir: Path, mode: str) -> None:
    selected = "A-认知架构报告.md" if mode in {"A", "both"} else "B-源码系统地图.md"
    path = report_dir / selected
    path.write_text(path.read_text(encoding="utf-8") + "\n显然\n", encoding="utf-8")


def add_hard_corruption(report_dir: Path, mode: str) -> None:
    if mode == "A":
        path = report_dir / "A-认知架构报告.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("## 2. 对话是如何运转的：Agent Loop", "## 2. 损坏章节", 1), encoding="utf-8")
        return
    if mode == "B":
        path = report_dir / "B-源码系统地图.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("## 2. 核心架构（Core Architecture）", "## 2. 损坏章节", 1), encoding="utf-8")
        return
    path = report_dir / "B-源码系统地图.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('mode: "both"', 'mode: "B"', 1), encoding="utf-8")


class FullPackageValidatorTests(unittest.TestCase):
    def assert_package_result(
        self,
        mode: str,
        mutate: Callable[[Path, str], None] | None,
        expected_exit: int,
        expected_code: str | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report_dir, source_root = write_full_package(Path(temporary), mode)
            if mutate is not None:
                mutate(report_dir, mode)
            exit_code, payload = run_validator(report_dir, source_root, mode)
        self.assertEqual(expected_exit, exit_code, payload)
        if expected_exit == 0:
            self.assertEqual(0, payload["hard_failures"], payload)
            self.assertEqual(0, payload["warnings"], payload)
        elif expected_exit == 1:
            self.assertEqual(0, payload["hard_failures"], payload)
            self.assertGreater(payload["warnings"], 0, payload)
        elif expected_exit == 2:
            self.assertGreater(payload["hard_failures"], 0, payload)
        if expected_code is not None:
            self.assertIn(expected_code, {issue["code"] for issue in payload["issues"]}, payload)

    def test_clean_complete_v2_packages_exit_zero_for_all_modes(self) -> None:
        for mode in ("A", "B", "both"):
            with self.subTest(mode=mode):
                self.assert_package_result(mode, None, 0)

    def test_warning_only_complete_v2_packages_exit_one_for_all_modes(self) -> None:
        for mode in ("A", "B", "both"):
            with self.subTest(mode=mode):
                self.assert_package_result(mode, add_warning, 1, "DOC021")

    def test_hard_corrupt_complete_v2_packages_exit_two_for_all_modes(self) -> None:
        expected_codes = {"A": "DOC001", "B": "DOC001", "both": "FM012"}
        for mode in ("A", "B", "both"):
            with self.subTest(mode=mode):
                self.assert_package_result(
                    mode, add_hard_corruption, 2, expected_codes[mode]
                )


if __name__ == "__main__":
    unittest.main()
