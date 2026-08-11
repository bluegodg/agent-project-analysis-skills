#!/usr/bin/env python3
"""Mechanically validate analyze-agent-project report artifacts.

Exit codes:
  0: no hard failures or warnings
  1: warnings only
  2: hard validation failure
  3: validator/internal usage failure
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Iterable
from urllib.parse import unquote


LEDGER_SENTINELS = {
    1: (
        "<!-- BEGIN_ANALYZE_AGENT_LEDGER_V1 -->",
        "<!-- END_ANALYZE_AGENT_LEDGER_V1 -->",
    ),
    2: (
        "<!-- BEGIN_ANALYZE_AGENT_LEDGER_V2 -->",
        "<!-- END_ANALYZE_AGENT_LEDGER_V2 -->",
    ),
}
GIT_TIMEOUT_SECONDS = 30
MAX_REPORT_BYTES = 25 * 1024 * 1024
MAX_LEDGER_OBJECTS_PER_KIND = 50_000
MAX_GIT_BLOB_BYTES = 20 * 1024 * 1024
MAX_JSON_NESTING_DEPTH = 256

V1_REQUIRED_LEDGER_ARRAYS = (
    "snapshots",
    "source_refs",
    "claims",
    "entities",
    "flows",
    "states",
    "tests",
    "verifications",
    "searches",
    "terms",
    "cases",
    "mechanisms",
    "diagrams",
    "capabilities",
    "coverage",
)

V2_REQUIRED_LEDGER_ARRAYS = (
    "snapshots",
    "source_refs",
    "claims",
    "findings",
    "entities",
    "flows",
    "states",
    "tests",
    "verifications",
    "searches",
    "terms",
    "cases",
    "mechanisms",
    "diagrams",
    "capabilities",
    "coverage",
)

OBJECT_SPECS = {
    "snapshots": ("snapshot_id", "SNAP-"),
    "source_refs": ("source_ref_id", "SRC-"),
    "claims": ("claim_id", "CLM-"),
    "findings": ("finding_id", "FND-"),
    "entities": ("entity_id", "ENT-"),
    "flows": ("flow_id", "FLOW-"),
    "states": ("state_id", "STATE-"),
    "tests": ("test_id", "TST-"),
    "verifications": ("verification_id", "VER-"),
    "searches": ("search_id", "SEARCH-"),
    "terms": ("term_id", "TERM-"),
    "cases": ("case_id", "CASE-"),
    "mechanisms": ("mechanism_id", "MEC-"),
    "diagrams": ("diagram_id", "DGM-"),
    "capabilities": ("capability_id", "CAP-"),
    "coverage": ("coverage_id", "COV-"),
}

CAPABILITY_DOMAINS = (
    "Agent Loop",
    "Tool / Action",
    "Context",
    "Session / Memory",
    "Permission / Safety",
    "Multi-agent",
    "Extensibility",
    "Model / Provider",
    "Persistence",
    "Reliability",
    "Interfaces",
    "Observability",
    "Testing / Deployment",
)

V1_RUN_MANIFEST_FIELDS = (
    "report_schema_version",
    "skill_version",
    "run_id",
    "source",
    "requested_ref",
    "snapshot_id",
    "baseline_commit",
    "dirty",
    "scope",
    "mode",
    "depth",
    "language",
    "verify",
    "preflight_status",
    "generated_at",
    "limitations",
)

V2_RUN_MANIFEST_FIELDS = (
    "report_schema_version",
    "skill_version",
    "run_id",
    "source",
    "requested_ref",
    "snapshot_id",
    "scope_id",
    "baseline_commit",
    "dirty",
    "scope",
    "mode",
    "depth",
    "language",
    "verify",
    "correctness_review",
    "path_disclosure",
    "preflight_status",
    "generated_at",
    "limitations",
)

V1_SNAPSHOT_FIELDS = (
    "source_kind",
    "source",
    "source_root",
    "requested_ref",
    "resolved_ref",
    "baseline_commit",
    "branch",
    "repository_dirty",
    "overlay_hash",
    "content_hash",
    "scope",
    "included_paths",
    "excluded_paths",
    "worktree_changes",
    "submodules",
    "lfs",
    "shallow",
    "generated_vendor_boundary",
    "created_at",
)

V2_SNAPSHOT_FIELDS = (
    "source_kind",
    "source",
    "source_root",
    "scope_id",
    "path_disclosure",
    "requested_ref",
    "resolved_ref",
    "baseline_commit",
    "branch",
    "repository_dirty",
    "overlay_hash",
    "content_hash",
    "scope",
    "included_paths",
    "excluded_paths",
    "worktree_changes",
    "submodules",
    "lfs",
    "shallow",
    "generated_vendor_boundary",
    "created_at",
)

V1_OBJECT_REQUIRED_FIELDS = {
    "source_refs": (
        "snapshot_id", "kind", "path", "local_path", "symbol", "line_start", "line_end",
        "commit", "url", "role", "content_hash", "conditions",
    ),
    "claims": (
        "snapshot_id", "claim", "type", "summary_status", "implementation_state",
        "evidence_basis", "runtime_result", "conflict", "conditions", "primary_source_refs",
        "cross_source_refs", "entity_ids", "flow_ids", "state_ids", "test_ids",
        "verification_ids", "search_ids", "limitations", "used_in",
    ),
    "entities": (
        "snapshot_id", "symbol", "kind", "definition_source_ref_ids", "export_source_ref_ids",
        "registration_source_ref_ids", "construction_source_ref_ids", "reachability_source_ref_ids",
        "responsibility", "owner_entity_ids", "called_by_entity_ids", "calls_entity_ids", "inputs",
        "outputs", "reads_state_ids", "writes_state_ids", "side_effects", "lifecycle", "conditions",
        "boundary", "failure_terminal_behavior", "claim_ids", "test_ids",
    ),
    "flows": (
        "snapshot_id", "type", "from_entity_id", "to_entity_id", "lane_process", "trigger",
        "payload", "reads_state_ids", "writes_state_ids", "conditions", "side_effects",
        "error_terminal", "source_ref_ids", "claim_ids",
    ),
    "states": (
        "snapshot_id", "owner_entity_ids", "representation", "initial_state", "storage",
        "reader_entity_ids", "writer_entity_ids", "transition_flow_ids", "persistence",
        "concurrency_consistency", "recovery_expiry_compaction", "source_ref_ids", "claim_ids",
    ),
    "tests": (
        "snapshot_id", "name", "definition_source_ref_id", "level", "subject_entity_ids",
        "subject_flow_ids", "fixtures_mocks", "claim_ids", "proves", "does_not_prove",
    ),
    "verifications": (
        "snapshot_id", "command", "cwd", "sandbox_controls", "started_at", "duration_ms",
        "exit_code", "result", "target_test_ids", "target_claim_ids", "limitations", "output_ref",
        "before_state", "after_state",
    ),
    "searches": (
        "snapshot_id", "capability_domain", "scope", "excluded_paths", "terms", "symbols",
        "methods", "result", "limitations",
    ),
    "terms": (
        "snapshot_id", "zh_name", "en_name", "project_definition", "first_occurrence_by_artifact",
        "similar_concepts", "common_misconceptions", "claim_ids",
    ),
    "cases": (
        "snapshot_id", "goal", "evidence_kind", "start_boundary", "end_boundary",
        "applicable_conditions", "steps", "claim_ids",
    ),
    "mechanisms": (
        "snapshot_id", "mechanism_key", "depth_coverage", "main_loop_position", "coverage_status",
        "used_in_a", "used_in_b", "a_sections", "b_sections", "claim_ids", "deferred_or_na_reason",
    ),
    "diagrams": (
        "snapshot_id", "artifact", "section", "kind", "node_mappings", "edge_mappings", "claim_ids",
    ),
    "capabilities": (
        "snapshot_id", "domain", "summary_status", "claim_ids", "search_ids", "impact", "report_sections",
    ),
    "coverage": (
        "snapshot_id", "kind", "subject_ids", "risk", "core_status", "deep_status", "deferred_reason",
    ),
}

V2_FINDING_FIELDS = (
    "snapshot_id", "title", "category", "status", "severity", "severity_rationale",
    "confidence", "expected_behavior", "expected_basis", "actual_behavior",
    "violated_invariant", "trigger_conditions", "reachability", "impact",
    "primary_source_refs", "cross_source_refs", "claim_ids", "entity_ids", "flow_ids",
    "state_ids", "test_ids", "verification_ids", "counterevidence", "limitations", "used_in",
)

V2_CLAIM_CORRECTNESS_FIELDS = (
    "mode",
    "status",
    "contract",
    "contract_basis",
    "counterexample_attempts",
    "finding_ids",
    "limitations",
)

V2_QA_CORRECTNESS_FIELDS = (
    "mode",
    "reviewed_mechanism_ids",
    "counterexample_attempts",
    "finding_ids",
    "unassessed_surfaces",
    "result",
    "limitations",
)

V2_OBJECT_REQUIRED_FIELDS = {
    **V1_OBJECT_REQUIRED_FIELDS,
    "claims": (*V1_OBJECT_REQUIRED_FIELDS["claims"], "correctness_review", "finding_ids"),
    "findings": V2_FINDING_FIELDS,
}

CORRECTNESS_MODES = {"off", "static-adversarial", "runtime-supported"}
CORRECTNESS_REVIEW_STATUSES = {
    "not-assessed",
    "no-counterexample-found-in-reviewed-scope",
    "suspected-defect",
    "confirmed-defect",
    "risk-identified",
    "contract-unknown",
    "accepted-tradeoff",
}
CONTRACT_BASES = {
    "first-party-contract",
    "source-invariant",
    "schema-type",
    "test-assertion",
    "runtime-observation",
    "inference",
}
FINDING_STATUSES = {
    "confirmed-defect",
    "suspected-defect",
    "robustness-risk",
    "contract-gap",
    "accepted-tradeoff",
}
FINDING_CATEGORIES = {
    "logic",
    "state-consistency",
    "concurrency-ordering",
    "error-propagation",
    "retry-idempotency",
    "cancellation-cleanup",
    "termination-liveness",
    "permission-ordering",
    "persistence-recovery",
    "external-contract",
    "test-oracle",
    "other",
}
FINDING_SEVERITIES = {"critical", "high", "medium", "low", "informational", "unknown"}
FINDING_CONFIDENCES = {"high", "medium", "low"}
FINDING_REACHABILITY = {
    "current-entrypoint",
    "conditional-entrypoint",
    "direct-call-only",
    "requires-replacement-or-modification",
    "external-unknown",
}
FINDING_TO_REVIEW_STATUS = {
    "confirmed-defect": "confirmed-defect",
    "suspected-defect": "suspected-defect",
    "robustness-risk": "risk-identified",
    "contract-gap": "contract-unknown",
    "accepted-tradeoff": "accepted-tradeoff",
}
FINDING_STATUS_PRIORITY = (
    "confirmed-defect",
    "suspected-defect",
    "risk-identified",
    "contract-unknown",
    "accepted-tradeoff",
)
QA_CORRECTNESS_RESULTS = {
    "not-performed",
    "partial",
    "completed-static",
    "completed-runtime-assisted",
    "blocked",
}
SOURCE_REF_ROLES_V2 = {
    "definition", "export", "registration", "construction", "entrypoint", "callsite",
    "reachability", "implementation", "configuration", "schema-contract", "test-assertion",
    "runtime-observation", "author-intent", "planning", "external-boundary",
    "correctness-contract", "correctness-actual", "counterevidence", "other",
}

A_HEADINGS = [
    "0. 报告范围与阅读方法",
    "1. 开始：这是什么 Agent 项目",
    "2. 对话是如何运转的：Agent Loop",
    "3. 工具：Agent 的双手",
    "4. 上下文工程",
    "5. 多 Agent 协作",
    "6. 可扩展性",
    "7. 安全与权限",
    "8. 内部机制与能力门控",
    "9. 项目特有能力",
    "10. 基础设施与依赖",
    "11. 学习路线与最终理解",
]

A_REQUIRED_H3 = {
    "1. 开始：这是什么 Agent 项目": [
        "1.1 一句话定义",
        "1.2 定位关键词拆解",
        "1.3 架构类别对比",
        "1.4 端到端案例预览",
        "1.5 它不是什么",
        "1.6 启动入口",
        "1.7 为什么选择这种产品/运行形态",
    ],
    "2. 对话是如何运转的：Agent Loop": [
        "2.1 一轮 Agent 闭环",
        "2.2 Streaming 或事件处理",
        "2.3 Multi-turn / Session",
        "2.4 Continue / Stop / Cancel / Recovery 矩阵",
    ],
    "3. 工具：Agent 的双手": [
        "3.1 为什么需要工具",
        "3.2 工具全景与行动族分类",
        "3.3 公共契约",
        "3.4 注册与发现",
        "3.5 完整调用链",
        "3.6 代表工具深挖",
        "3.7 结果预算、渲染与错误",
    ],
    "4. 上下文工程": [
        "4.1 上下文组成",
        "4.2 Prompt 与项目指令",
        "4.3 历史与会话",
        "4.4 Session 与 Memory",
        "4.5 Token Budget",
        "4.6 裁剪、压缩与缓存",
        "4.7 敏感信息边界",
    ],
}

B_HEADINGS = [
    "0. 源码快照（Source Snapshot）",
    "1. 基础与项目定位（Fundamentals）",
    "2. 核心架构（Core Architecture）",
    "3. 工具、Skill 与 Workflow 系统（Tool System）",
    "4. 权限、安全与自主模式（Permission & Safety）",
    "5. 模型与 Provider API 层（API & Model Layer）",
    "6. 外部协议（External Protocols / MCP）",
    "7. 环境交互（Computer Use / Environment Interaction）",
    "8. 认证与配置（Authentication & Configuration）",
    "9. 扩展、桥接、远程与 IPC（Extensibility / Bridge / Remote / IPC）",
    "10. 用户界面与接口（UI & Interfaces）",
    "11. 遥测与可观测性（Telemetry & Observability）",
    "12. 平台与原生层（Platform / Native Layer）",
    "13. 记忆、会话与知识系统（Memory & Knowledge Systems）",
    "14. 测试基础设施（Testing Infrastructure）",
    "15. 开发者指南（Developer Guide）",
    "16. 术语表（Glossary）",
]

FORBIDDEN_OMISSIONS = (
    "显然",
    "不再赘述",
    "同上",
    "自行理解",
    "实现很简单",
)


class ValidationFailure(RuntimeError):
    pass


class Reporter:
    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []

    def add(self, severity: str, code: str, message: str, file: str | None = None) -> None:
        issue = {"severity": severity, "code": code, "message": message}
        if file:
            issue["file"] = file
        self.issues.append(issue)

    def hard(self, code: str, message: str, file: str | None = None) -> None:
        self.add("hard", code, message, file)

    def warn(self, code: str, message: str, file: str | None = None) -> None:
        self.add("warning", code, message, file)

    @property
    def hard_count(self) -> int:
        return sum(issue["severity"] == "hard" for issue in self.issues)

    @property
    def warning_count(self) -> int:
        return sum(issue["severity"] == "warning" for issue in self.issues)


def parse_scalar(value: str) -> Any:
    value = value.strip()
    if not value:
        return ""
    if value[0:1] in {'"', "'"} and value[-1:] == value[0:1]:
        try:
            if value[0] == '"':
                return json.loads(value)
            return value[1:-1].replace("''", "'")
        except (ValueError, json.JSONDecodeError):
            return value[1:-1]
    if value[0:1] in {"[", "{"}:
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "none", "~"}:
        return None
    if re.fullmatch(r"-?\d+", value):
        try:
            return int(value)
        except ValueError:
            pass
    return value


def parse_frontmatter(text: str, path: Path, reporter: Reporter) -> dict[str, Any]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        reporter.hard("FM001", "missing YAML frontmatter", str(path))
        return {}
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        reporter.hard("FM002", "unterminated YAML frontmatter", str(path))
        return {}
    data: dict[str, Any] = {}
    for line_number, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line)
        if not match:
            reporter.hard("FM003", f"unsupported frontmatter syntax at line {line_number}", str(path))
            continue
        key, value = match.groups()
        if key in data:
            reporter.hard("FM004", f"duplicate frontmatter key: {key}", str(path))
        data[key] = parse_scalar(value)
    return data


def required_ledger_arrays(schema_version: int) -> tuple[str, ...]:
    return V2_REQUIRED_LEDGER_ARRAYS if schema_version == 2 else V1_REQUIRED_LEDGER_ARRAYS


def strict_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def reject_json_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number is not allowed: {value}")


def enforce_json_nesting_limit(value: str) -> None:
    """Reject excessive container nesting without relying on CPython internals.

    ``json.loads`` has used different recursion limits and parsing strategies
    across Python versions.  Count object/array delimiters before decoding so
    the report contract has one deterministic limit everywhere.  Delimiters in
    JSON strings do not affect structure, including after an escaped quote.
    """

    depth = 0
    in_string = False
    escaped = False
    for character in value:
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
            if depth > MAX_JSON_NESTING_DEPTH:
                raise ValueError(
                    "JSON container nesting exceeds the safety limit of "
                    f"{MAX_JSON_NESTING_DEPTH}"
                )
        elif character in "]}":
            depth -= 1


def extract_ledger(text: str, path: Path, reporter: Reporter) -> dict[str, Any]:
    detected: list[tuple[int, str, str]] = []
    malformed_versions: list[int] = []
    for version, (begin, end) in LEDGER_SENTINELS.items():
        begin_count = text.count(begin)
        end_count = text.count(end)
        if begin_count or end_count:
            if begin_count != 1 or end_count != 1:
                malformed_versions.append(version)
            else:
                detected.append((version, begin, end))
    if malformed_versions:
        reporter.hard(
            "LED001",
            f"Ledger sentinel pairs must be unique and matching; malformed versions={malformed_versions}",
            str(path),
        )
        return {}
    if len(detected) != 1:
        reporter.hard(
            "LED001",
            "00 must contain exactly one supported canonical Ledger V1 or V2 sentinel pair",
            str(path),
        )
        return {}
    sentinel_version, begin_ledger, end_ledger = detected[0]
    start = text.find(begin_ledger) + len(begin_ledger)
    end = text.find(end_ledger, start)
    if end < start:
        reporter.hard("LED002", "Ledger sentinels are out of order", str(path))
        return {}
    segment = text[start:end]
    matches = re.findall(r"```json\s*\r?\n(.*?)\r?\n```", segment, flags=re.DOTALL | re.IGNORECASE)
    if len(matches) != 1:
        reporter.hard("LED003", "Ledger sentinel block must contain exactly one json fence", str(path))
        return {}
    try:
        enforce_json_nesting_limit(matches[0])
        ledger = json.loads(
            matches[0],
            object_pairs_hook=strict_json_object,
            parse_constant=reject_json_constant,
        )
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        reporter.hard("LED004", f"invalid canonical Ledger JSON: {exc}", str(path))
        return {}
    if not isinstance(ledger, dict):
        reporter.hard("LED005", "canonical Ledger must be a JSON object", str(path))
        return {}
    ledger_schema = ledger.get("schema_version")
    if type(ledger_schema) is not int or ledger_schema != sentinel_version:
        reporter.hard(
            "LED006",
            f"canonical Ledger sentinel V{sentinel_version} does not match schema_version",
            str(path),
        )
    return ledger


def as_id_list(value: Any, field: str, owner: str, reporter: Reporter) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    reporter.hard("REL001", f"{owner}.{field} must be a string list")
    return []


def build_registry(ledger: dict[str, Any], reporter: Reporter) -> tuple[dict[str, dict], dict[str, str]]:
    registry: dict[str, dict] = {}
    kind_by_id: dict[str, str] = {}
    schema_version = ledger.get("schema_version")
    arrays = required_ledger_arrays(schema_version if type(schema_version) is int and schema_version in {1, 2} else 1)
    for array_name in arrays:
        values = ledger.get(array_name)
        if not isinstance(values, list):
            reporter.hard("LED010", f"Ledger.{array_name} must be an array")
            continue
        if len(values) > MAX_LEDGER_OBJECTS_PER_KIND:
            reporter.hard(
                "LED017",
                f"Ledger.{array_name} exceeds the safety limit of {MAX_LEDGER_OBJECTS_PER_KIND} objects",
            )
            continue
        id_field, prefix = OBJECT_SPECS[array_name]
        for index, item in enumerate(values):
            if not isinstance(item, dict):
                reporter.hard("LED011", f"Ledger.{array_name}[{index}] must be an object")
                continue
            object_id = item.get(id_field)
            if not isinstance(object_id, str) or not object_id.startswith(prefix):
                reporter.hard("LED012", f"Ledger.{array_name}[{index}].{id_field} must start with {prefix}")
                continue
            if object_id in registry:
                reporter.hard("LED013", f"duplicate object ID: {object_id}")
                continue
            registry[object_id] = item
            kind_by_id[object_id] = array_name
    for essential in ("snapshots", "source_refs", "claims", "mechanisms"):
        if isinstance(ledger.get(essential), list) and not ledger[essential]:
            reporter.hard("LED014", f"Ledger.{essential} must not be empty")
    if not isinstance(ledger.get("run_manifest"), dict):
        reporter.hard("LED015", "Ledger.run_manifest must be an object")
    if not isinstance(ledger.get("qa"), dict):
        reporter.hard("LED016", "Ledger.qa must be an object")
    return registry, kind_by_id


def sanitize_ledger_for_validation(ledger: dict[str, Any]) -> dict[str, Any]:
    """Keep downstream validators total after build_registry reports malformed container types."""
    sanitized = dict(ledger)
    for array_name in OBJECT_SPECS:
        values = ledger.get(array_name)
        sanitized[array_name] = (
            [item for item in values if isinstance(item, dict)]
            if isinstance(values, list)
            else []
        )
    if not isinstance(sanitized.get("run_manifest"), dict):
        sanitized["run_manifest"] = {}
    if not isinstance(sanitized.get("qa"), dict):
        sanitized["qa"] = {}
    return sanitized


def validate_required_fields(ledger: dict[str, Any], reporter: Reporter) -> None:
    schema_version = ledger.get("schema_version")
    if type(schema_version) is not int or schema_version not in {1, 2}:
        reporter.hard("SCH000", "Ledger.schema_version must be 1 or 2")
        schema_version = 1
    manifest = ledger.get("run_manifest")
    if isinstance(manifest, dict):
        manifest_fields = V2_RUN_MANIFEST_FIELDS if schema_version == 2 else V1_RUN_MANIFEST_FIELDS
        for field in manifest_fields:
            if field not in manifest:
                reporter.hard("SCH001", f"run_manifest is missing required field: {field}")
        valid_preflight = (
            {"confirmed-agent", "agent-adjacent-accepted"}
            if schema_version == 2
            else {"confirmed-agent", "agent-adjacent", "indeterminate", "blocked"}
        )
        if manifest.get("preflight_status") not in valid_preflight:
            reporter.hard("SCH002", "run_manifest.preflight_status has an invalid value")
        if manifest.get("language") != "zh-CN":
            reporter.hard("SCH003", f"run_manifest.language must be zh-CN in schema v{schema_version}")
        if manifest.get("verify") not in {"static-only", "safe", "runtime-approved"}:
            reporter.hard("SCH004", "run_manifest.verify has an invalid value")
        if not isinstance(manifest.get("limitations"), list):
            reporter.hard("SCH005", "run_manifest.limitations must be an array")
        if schema_version == 2:
            if manifest.get("report_schema_version") != 2:
                reporter.hard("SCH006", "V2 run_manifest.report_schema_version must be 2")
            if manifest.get("correctness_review") not in CORRECTNESS_MODES:
                reporter.hard("SCH007", "run_manifest.correctness_review has an invalid value")
            if manifest.get("path_disclosure") not in {"redacted", "local"}:
                reporter.hard("SCH008", "run_manifest.path_disclosure has an invalid value")
            scope_id = manifest.get("scope_id")
            if not isinstance(scope_id, str) or not re.fullmatch(r"SCOPE-[0-9a-f]{64}", scope_id):
                reporter.hard("SCH009", "run_manifest.scope_id must be SCOPE-<64 lowercase hex>")

    required_fields = V2_OBJECT_REQUIRED_FIELDS if schema_version == 2 else V1_OBJECT_REQUIRED_FIELDS
    for array_name, fields in required_fields.items():
        id_field = OBJECT_SPECS[array_name][0]
        for index, item in enumerate(ledger.get(array_name, [])):
            if not isinstance(item, dict):
                continue
            owner = item.get(id_field, f"{array_name}[{index}]")
            for field in fields:
                if field not in item:
                    reporter.hard("SCH010", f"{owner} is missing required field: {field}")

    for source_ref in ledger.get("source_refs", []):
        owner = source_ref.get("source_ref_id", "<source-ref>")
        if source_ref.get("kind") not in {
            "source", "test", "config", "schema", "migration", "docs", "runtime", "generated", "vendor"
        }:
            reporter.hard("SCH011", f"{owner}.kind has an invalid value")
        if not isinstance(source_ref.get("conditions"), list):
            reporter.hard("SCH012", f"{owner}.conditions must be an array")
        if schema_version == 2 and source_ref.get("role") not in SOURCE_REF_ROLES_V2:
            reporter.hard("SCH022", f"{owner}.role has an invalid V2 value")

    valid_summary = {
        "verified-wired", "implemented-latent", "delegated-external", "docs-only",
        "planned", "inferred", "not-found-in-scope", "unknown",
    }
    valid_implementation = {"wired-local", "latent-local", "wired-external", "planned", "not-found", "unknown"}
    valid_basis = {"source", "config", "test", "docs", "runtime", "inference"}
    for claim in ledger.get("claims", []):
        owner = claim.get("claim_id", "<claim>")
        if claim.get("summary_status") not in valid_summary:
            reporter.hard("SCH013", f"{owner}.summary_status has an invalid value")
        if claim.get("implementation_state") not in valid_implementation:
            reporter.hard("SCH014", f"{owner}.implementation_state has an invalid value")
        basis = claim.get("evidence_basis")
        if not isinstance(basis, list) or any(item not in valid_basis for item in basis):
            reporter.hard("SCH015", f"{owner}.evidence_basis has an invalid value")
        if schema_version == 2:
            review = claim.get("correctness_review")
            if not isinstance(review, dict):
                reporter.hard("COR001", f"{owner}.correctness_review must be an object")
            else:
                for field in V2_CLAIM_CORRECTNESS_FIELDS:
                    if field not in review:
                        reporter.hard("COR002", f"{owner}.correctness_review is missing required field: {field}")
                if review.get("mode") not in CORRECTNESS_MODES:
                    reporter.hard("COR003", f"{owner}.correctness_review.mode has an invalid value")
                if review.get("status") not in CORRECTNESS_REVIEW_STATUSES:
                    reporter.hard("COR004", f"{owner}.correctness_review.status has an invalid value")
                contract_basis = review.get("contract_basis")
                if not isinstance(contract_basis, list) or any(
                    value not in CONTRACT_BASES for value in contract_basis
                ):
                    reporter.hard("COR005", f"{owner}.correctness_review.contract_basis has an invalid value")
                for field in ("counterexample_attempts", "finding_ids", "limitations"):
                    if not isinstance(review.get(field), list) or any(
                        not isinstance(value, str) for value in review.get(field, [])
                    ):
                        reporter.hard("COR006", f"{owner}.correctness_review.{field} must be a string array")
            if not isinstance(claim.get("finding_ids"), list) or any(
                not isinstance(value, str) for value in claim.get("finding_ids", [])
            ):
                reporter.hard("COR007", f"{owner}.finding_ids must be a string array")

    if schema_version == 2:
        for finding in ledger.get("findings", []):
            if not isinstance(finding, dict):
                continue
            owner = finding.get("finding_id", "<finding>")
            if finding.get("status") not in FINDING_STATUSES:
                reporter.hard("FND001", f"{owner}.status has an invalid value")
            if finding.get("category") not in FINDING_CATEGORIES:
                reporter.hard("FND002", f"{owner}.category has an invalid value")
            if finding.get("severity") not in FINDING_SEVERITIES:
                reporter.hard("FND003", f"{owner}.severity has an invalid value")
            if finding.get("confidence") not in FINDING_CONFIDENCES:
                reporter.hard("FND004", f"{owner}.confidence has an invalid value")
            if finding.get("reachability") not in FINDING_REACHABILITY:
                reporter.hard("FND005", f"{owner}.reachability has an invalid value")
            expected_basis = finding.get("expected_basis")
            if not isinstance(expected_basis, list) or not expected_basis or any(
                value not in CONTRACT_BASES for value in expected_basis
            ):
                reporter.hard("FND006", f"{owner}.expected_basis must be a non-empty contract-basis array")
            for field in (
                "trigger_conditions", "primary_source_refs", "cross_source_refs", "claim_ids",
                "entity_ids", "flow_ids", "state_ids", "test_ids", "verification_ids",
                "counterevidence", "limitations", "used_in",
            ):
                if not isinstance(finding.get(field), list) or any(
                    not isinstance(value, str) for value in finding.get(field, [])
                ):
                    reporter.hard("FND007", f"{owner}.{field} must be a string array")
            for field in (
                "title", "severity_rationale", "expected_behavior", "actual_behavior", "impact",
            ):
                if not isinstance(finding.get(field), str) or not finding.get(field).strip():
                    reporter.hard("FND008", f"{owner}.{field} must be a non-empty string")
            if not finding.get("primary_source_refs"):
                reporter.hard("FND009", f"{owner} requires at least one primary SourceRef")
            if not finding.get("claim_ids"):
                reporter.hard("FND010", f"{owner} requires at least one Claim relation")

    for flow in ledger.get("flows", []):
        if flow.get("type") not in {"control", "data", "state", "side-effect"}:
            reporter.hard("SCH016", f"{flow.get('flow_id', '<flow>')}.type has an invalid value")

    for term in ledger.get("terms", []):
        owner = term.get("term_id", "<term>")
        first = term.get("first_occurrence_by_artifact")
        if not isinstance(first, dict) or not any(
            key in {"A", "B"} and isinstance(value, str) and value
            for key, value in first.items()
        ):
            reporter.hard("SCH021", f"{owner}.first_occurrence_by_artifact needs an A or B marker")

    allowed_stages = {"input", "model", "action", "observation", "state-update", "terminal"}
    for case in ledger.get("cases", []):
        owner = case.get("case_id", "<case>")
        for index, step in enumerate(case.get("steps", [])):
            if not isinstance(step, dict):
                continue
            for field in (
                "step_id", "stage", "input", "output", "reads_state_ids", "writes_state_ids",
                "side_effect", "condition", "source_ref_ids", "claim_ids", "next_or_terminal",
            ):
                if field not in step:
                    reporter.hard("SCH017", f"{owner}.steps[{index}] is missing required field: {field}")
            stage_values = step.get("stage")
            if isinstance(stage_values, str):
                stage_values = [stage_values]
            if not isinstance(stage_values, list) or not stage_values or any(
                not isinstance(stage, str) or stage not in allowed_stages for stage in stage_values
            ):
                reporter.hard("SCH018", f"{owner}.steps[{index}].stage has an invalid value")

    domains = [item.get("domain") for item in ledger.get("capabilities", []) if isinstance(item, dict)]
    comparable_domains = [item for item in domains if isinstance(item, str)]
    if len(domains) != len(CAPABILITY_DOMAINS) or set(comparable_domains) != set(CAPABILITY_DOMAINS):
        missing = sorted(set(CAPABILITY_DOMAINS) - set(comparable_domains))
        extra = sorted(str(item) for item in domains if item not in CAPABILITY_DOMAINS)
        reporter.hard(
            "SCH019",
            f"capabilities must contain each fixed domain exactly once; missing={missing}, extra={extra}",
        )
    elif len(domains) != len(set(domains)):
        reporter.hard("SCH020", "capability domains must be unique")


def require_refs(
    owner: str,
    value: Any,
    expected_prefix: str,
    registry: dict[str, dict],
    reporter: Reporter,
    field: str,
    allow_external: bool = False,
) -> None:
    for ref_id in as_id_list(value, field, owner, reporter):
        if allow_external and ref_id.startswith("EXT-"):
            continue
        if not ref_id.startswith(expected_prefix):
            reporter.hard("REL002", f"{owner}.{field} has wrong namespace: {ref_id}")
        elif ref_id not in registry:
            reporter.hard("REL003", f"{owner}.{field} references undefined ID: {ref_id}")


def validate_relations(ledger: dict[str, Any], registry: dict[str, dict], reporter: Reporter) -> None:
    schema_version = ledger.get("schema_version")
    for claim in ledger.get("claims", []):
        owner = claim.get("claim_id", "<claim>")
        for field in ("primary_source_refs", "cross_source_refs"):
            require_refs(owner, claim.get(field), "SRC-", registry, reporter, field)
        for field, prefix in (
            ("entity_ids", "ENT-"),
            ("flow_ids", "FLOW-"),
            ("state_ids", "STATE-"),
            ("test_ids", "TST-"),
            ("verification_ids", "VER-"),
            ("search_ids", "SEARCH-"),
        ):
            require_refs(owner, claim.get(field), prefix, registry, reporter, field)
        if schema_version == 2:
            require_refs(owner, claim.get("finding_ids"), "FND-", registry, reporter, "finding_ids")
            review = claim.get("correctness_review")
            if isinstance(review, dict):
                require_refs(
                    owner,
                    review.get("finding_ids"),
                    "FND-",
                    registry,
                    reporter,
                    "correctness_review.finding_ids",
                )

    if schema_version == 2:
        for finding in ledger.get("findings", []):
            owner = finding.get("finding_id", "<finding>")
            for field in ("primary_source_refs", "cross_source_refs"):
                require_refs(owner, finding.get(field), "SRC-", registry, reporter, field)
            for field, prefix in (
                ("claim_ids", "CLM-"),
                ("entity_ids", "ENT-"),
                ("flow_ids", "FLOW-"),
                ("state_ids", "STATE-"),
                ("test_ids", "TST-"),
                ("verification_ids", "VER-"),
            ):
                require_refs(owner, finding.get(field), prefix, registry, reporter, field)

    for entity in ledger.get("entities", []):
        owner = entity.get("entity_id", "<entity>")
        for field in (
            "definition_source_ref_ids",
            "export_source_ref_ids",
            "registration_source_ref_ids",
            "construction_source_ref_ids",
            "reachability_source_ref_ids",
        ):
            require_refs(owner, entity.get(field), "SRC-", registry, reporter, field)
        for field in ("owner_entity_ids", "called_by_entity_ids", "calls_entity_ids"):
            require_refs(owner, entity.get(field), "ENT-", registry, reporter, field)
        for field, prefix in (
            ("claim_ids", "CLM-"),
            ("flow_ids", "FLOW-"),
            ("state_ids", "STATE-"),
            ("test_ids", "TST-"),
            ("reads_state_ids", "STATE-"),
            ("writes_state_ids", "STATE-"),
        ):
            require_refs(owner, entity.get(field), prefix, registry, reporter, field)

    for flow in ledger.get("flows", []):
        owner = flow.get("flow_id", "<flow>")
        for field in ("from_entity_id", "to_entity_id"):
            require_refs(owner, flow.get(field), "ENT-", registry, reporter, field)
        require_refs(owner, flow.get("source_ref_ids"), "SRC-", registry, reporter, "source_ref_ids")
        require_refs(owner, flow.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")
        require_refs(owner, flow.get("reads_state_ids"), "STATE-", registry, reporter, "reads_state_ids")
        require_refs(owner, flow.get("writes_state_ids"), "STATE-", registry, reporter, "writes_state_ids")

    for state in ledger.get("states", []):
        owner = state.get("state_id", "<state>")
        for field in ("owner_entity_ids", "reader_entity_ids", "writer_entity_ids"):
            require_refs(owner, state.get(field), "ENT-", registry, reporter, field)
        require_refs(owner, state.get("transition_flow_ids"), "FLOW-", registry, reporter, "transition_flow_ids")
        require_refs(owner, state.get("source_ref_ids"), "SRC-", registry, reporter, "source_ref_ids")
        require_refs(owner, state.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")

    for test in ledger.get("tests", []):
        owner = test.get("test_id", "<test>")
        require_refs(owner, test.get("definition_source_ref_id"), "SRC-", registry, reporter, "definition_source_ref_id")
        require_refs(owner, test.get("subject_entity_ids"), "ENT-", registry, reporter, "subject_entity_ids")
        require_refs(owner, test.get("subject_flow_ids"), "FLOW-", registry, reporter, "subject_flow_ids")
        require_refs(owner, test.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")

    for verification in ledger.get("verifications", []):
        owner = verification.get("verification_id", "<verification>")
        require_refs(owner, verification.get("target_test_ids"), "TST-", registry, reporter, "target_test_ids")
        require_refs(owner, verification.get("target_claim_ids"), "CLM-", registry, reporter, "target_claim_ids")
        target_tests = as_id_list(verification.get("target_test_ids"), "target_test_ids", owner, reporter)
        target_claims = as_id_list(verification.get("target_claim_ids"), "target_claim_ids", owner, reporter)
        if not target_tests and not target_claims:
            reporter.hard("REL004", f"{owner} must target at least one Test or Claim")

    for term in ledger.get("terms", []):
        owner = term.get("term_id", "<term>")
        require_refs(owner, term.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")

    for case in ledger.get("cases", []):
        owner = case.get("case_id", "<case>")
        require_refs(owner, case.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")
        steps = case.get("steps", [])
        if not isinstance(steps, list):
            reporter.hard("REL010", f"{owner}.steps must be an array")
            continue
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                reporter.hard("REL011", f"{owner}.steps[{index}] must be an object")
                continue
            step_owner = f"{owner}.steps[{index}]"
            require_refs(step_owner, step.get("source_ref_ids"), "SRC-", registry, reporter, "source_ref_ids")
            require_refs(step_owner, step.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")
            require_refs(step_owner, step.get("reads_state_ids"), "STATE-", registry, reporter, "reads_state_ids")
            require_refs(step_owner, step.get("writes_state_ids"), "STATE-", registry, reporter, "writes_state_ids")

    for mechanism in ledger.get("mechanisms", []):
        owner = mechanism.get("mechanism_id", "<mechanism>")
        require_refs(owner, mechanism.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")

    for diagram in ledger.get("diagrams", []):
        owner = diagram.get("diagram_id", "<diagram>")
        node_mappings = diagram.get("node_mappings", [])
        edge_mappings = diagram.get("edge_mappings", [])
        if not isinstance(node_mappings, list) or not isinstance(edge_mappings, list):
            reporter.hard("REL020", f"{owner}.node_mappings and edge_mappings must be arrays")
            continue
        for index, mapping in enumerate(node_mappings):
            if not isinstance(mapping, dict):
                reporter.hard("REL021", f"{owner}.node_mappings[{index}] must be an object")
                continue
            target = mapping.get("entity_id") or mapping.get("state_id") or mapping.get("claim_id")
            if target and target not in registry:
                reporter.hard("REL022", f"{owner} mapping references undefined target: {target}")
            require_refs(owner, mapping.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")
        for index, mapping in enumerate(edge_mappings):
            if not isinstance(mapping, dict):
                reporter.hard("REL023", f"{owner}.edge_mappings[{index}] must be an object")
                continue
            require_refs(owner, mapping.get("flow_id"), "FLOW-", registry, reporter, "flow_id")
            require_refs(owner, mapping.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")
        require_refs(owner, diagram.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")

    for capability in ledger.get("capabilities", []):
        owner = capability.get("capability_id", "<capability>")
        require_refs(owner, capability.get("claim_ids"), "CLM-", registry, reporter, "claim_ids")
        require_refs(owner, capability.get("search_ids"), "SEARCH-", registry, reporter, "search_ids")

    for coverage in ledger.get("coverage", []):
        owner = coverage.get("coverage_id", "<coverage>")
        for target in as_id_list(coverage.get("subject_ids"), "subject_ids", owner, reporter):
            if target not in registry:
                reporter.hard("REL030", f"{owner}.subject_ids references undefined ID: {target}")

    for array_name, items in ledger.items():
        if array_name not in OBJECT_SPECS or not isinstance(items, list):
            continue
        id_field, _prefix = OBJECT_SPECS[array_name]
        for item in items:
            if isinstance(item, dict) and array_name != "snapshots":
                object_id = item.get(id_field, f"<{array_name}>")
                if item.get("snapshot_id") is None:
                    reporter.hard("REL031", f"{object_id}.snapshot_id is required")


def string_id_set(value: Any) -> set[str]:
    if not isinstance(value, list):
        return set()
    return {item for item in value if isinstance(item, str)}


def validate_v2_correctness(
    ledger: dict[str, Any], registry: dict[str, dict], reporter: Reporter
) -> None:
    if ledger.get("schema_version") != 2:
        return
    manifest = ledger.get("run_manifest") if isinstance(ledger.get("run_manifest"), dict) else {}
    manifest_mode = manifest.get("correctness_review")

    findings_by_id = {
        finding.get("finding_id"): finding
        for finding in ledger.get("findings", [])
        if isinstance(finding, dict) and isinstance(finding.get("finding_id"), str)
    }
    claims_by_id = {
        claim.get("claim_id"): claim
        for claim in ledger.get("claims", [])
        if isinstance(claim, dict) and isinstance(claim.get("claim_id"), str)
    }

    for claim_id, claim in claims_by_id.items():
        top_ids = claim.get("finding_ids")
        review = claim.get("correctness_review")
        review_ids = review.get("finding_ids") if isinstance(review, dict) else None
        top_string_ids = [item for item in top_ids if isinstance(item, str)] if isinstance(top_ids, list) else []
        review_string_ids = (
            [item for item in review_ids if isinstance(item, str)] if isinstance(review_ids, list) else []
        )
        if isinstance(top_ids, list) and len(top_string_ids) != len(set(top_string_ids)):
            reporter.hard("COR010", f"{claim_id}.finding_ids contains duplicates")
        if isinstance(review_ids, list) and len(review_string_ids) != len(set(review_string_ids)):
            reporter.hard("COR011", f"{claim_id}.correctness_review.finding_ids contains duplicates")
        top_set = string_id_set(top_ids)
        review_set = string_id_set(review_ids)
        if top_set != review_set:
            reporter.hard(
                "COR012",
                f"{claim_id}: top-level and correctness_review finding_ids must be the same set",
            )
        if not isinstance(review, dict):
            continue
        if review.get("mode") != manifest_mode:
            reporter.hard(
                "COR013",
                f"{claim_id}.correctness_review.mode differs from run_manifest.correctness_review",
            )
        review_status = review.get("status")
        if manifest_mode == "off" and review_status == "no-counterexample-found-in-reviewed-scope":
            reporter.hard(
                "COR020",
                f"{claim_id}: correctness_review=off cannot claim a counterexample review was completed",
            )
        if review_status == "no-counterexample-found-in-reviewed-scope" and not review.get(
            "counterexample_attempts"
        ):
            reporter.hard(
                "COR014",
                f"{claim_id}: no-counterexample status requires recorded counterexample attempts",
            )
        if review_status == "not-assessed" and not review.get("limitations"):
            reporter.hard("COR015", f"{claim_id}: not-assessed requires an explanatory limitation")
        if top_set:
            mapped = {
                FINDING_TO_REVIEW_STATUS[findings_by_id[finding_id].get("status")]
                for finding_id in top_set
                if finding_id in findings_by_id
                and findings_by_id[finding_id].get("status") in FINDING_TO_REVIEW_STATUS
            }
            expected_status = next((status for status in FINDING_STATUS_PRIORITY if status in mapped), None)
            if expected_status is not None and review_status != expected_status:
                reporter.hard(
                    "COR016",
                    f"{claim_id}: correctness_review.status={review_status!r} must be {expected_status!r} "
                    "for its Findings",
                )
            if review_status in {"not-assessed", "no-counterexample-found-in-reviewed-scope"}:
                reporter.hard("COR017", f"{claim_id}: {review_status} cannot carry Findings")
        elif review_status in {
            "confirmed-defect", "suspected-defect", "risk-identified", "accepted-tradeoff"
        }:
            reporter.hard("COR018", f"{claim_id}: correctness defect/risk status requires an FND-* relation")

        contract_basis = review.get("contract_basis")
        if isinstance(contract_basis, list) and "runtime-observation" in contract_basis:
            if not string_id_set(claim.get("verification_ids")):
                reporter.hard(
                    "COR019",
                    f"{claim_id}: runtime-observation contract basis requires a linked VER-*",
                )

    for finding_id, finding in findings_by_id.items():
        claim_ids = finding.get("claim_ids")
        claim_string_ids = [item for item in claim_ids if isinstance(item, str)] if isinstance(claim_ids, list) else []
        if isinstance(claim_ids, list) and len(claim_string_ids) != len(set(claim_string_ids)):
            reporter.hard("FND011", f"{finding_id}.claim_ids contains duplicates")
        finding_claims = string_id_set(claim_ids)
        for claim_id in finding_claims:
            claim = claims_by_id.get(claim_id)
            if claim is not None and finding_id not in string_id_set(claim.get("finding_ids")):
                reporter.hard(
                    "FND012",
                    f"{finding_id}.claim_ids includes {claim_id}, but the Claim does not link back",
                )
        for claim_id, claim in claims_by_id.items():
            if finding_id in string_id_set(claim.get("finding_ids")) and claim_id not in finding_claims:
                reporter.hard(
                    "FND013",
                    f"{claim_id}.finding_ids includes {finding_id}, but the Finding does not link back",
                )

        status = finding.get("status")
        expected_basis = finding.get("expected_basis")
        basis_set = (
            {value for value in expected_basis if isinstance(value, str)}
            if isinstance(expected_basis, list)
            else set()
        )
        primary_refs = string_id_set(finding.get("primary_source_refs"))
        cross_refs = string_id_set(finding.get("cross_source_refs"))
        all_source_refs = primary_refs | cross_refs
        source_roles = {
            registry[source_ref_id].get("role")
            for source_ref_id in all_source_refs
            if source_ref_id in registry
        }
        primary_roles = {
            registry[source_ref_id].get("role")
            for source_ref_id in primary_refs
            if source_ref_id in registry
        }
        if status == "confirmed-defect":
            invariant = finding.get("violated_invariant")
            actual_roles = {"implementation", "correctness-actual", "runtime-observation"}
            if not isinstance(invariant, str) or not invariant.strip() or not (primary_roles & actual_roles):
                reporter.hard(
                    "FND014",
                    f"{finding_id}: confirmed-defect requires an explicit auditable invariant and a "
                    "primary implementation/correctness-actual/runtime-observation anchor",
                )
            expected_role_requirements = {
                "first-party-contract": {"author-intent", "correctness-contract"},
                "source-invariant": {"correctness-contract", "schema-contract", "implementation"},
                "schema-type": {"schema-contract"},
                "test-assertion": {"test-assertion"},
                "runtime-observation": {"runtime-observation"},
            }
            non_inference_bases = basis_set - {"inference"}
            if non_inference_bases and not any(
                source_roles & expected_role_requirements.get(basis, set())
                for basis in non_inference_bases
            ):
                reporter.hard(
                    "FND019",
                    f"{finding_id}: confirmed-defect expected_basis lacks a matching contract/schema/test/runtime "
                    "SourceRef role",
                )
        if status == "accepted-tradeoff":
            if "first-party-contract" not in basis_set or not (
                primary_roles & {"author-intent", "correctness-contract"}
            ):
                reporter.hard(
                    "FND015",
                    f"{finding_id}: accepted-tradeoff requires first-party-contract basis and an "
                    "author-intent/correctness-contract SourceRef",
                )
        if status == "suspected-defect" and not finding.get("limitations"):
            reporter.hard(
                "FND016",
                f"{finding_id}: suspected-defect must state uncertainty and a confirmation limitation",
            )

        verification_ids = string_id_set(finding.get("verification_ids"))
        if "runtime-observation" in basis_set and not verification_ids:
            reporter.hard(
                "FND017",
                f"{finding_id}: runtime-observation expected basis requires a linked VER-*",
            )
        for verification_id in verification_ids:
            verification = registry.get(verification_id)
            if not isinstance(verification, dict):
                continue
            targets = string_id_set(verification.get("target_claim_ids"))
            if not (targets & finding_claims):
                reporter.hard(
                    "FND018",
                    f"{finding_id}: {verification_id} must target at least one Claim linked to the Finding",
                )

    qa = ledger.get("qa")
    profile = qa.get("correctness_review") if isinstance(qa, dict) else None
    if not isinstance(profile, dict):
        reporter.hard("QA001", "V2 Ledger.qa.correctness_review must be an object")
        return
    for field in V2_QA_CORRECTNESS_FIELDS:
        if field not in profile:
            reporter.hard("QA002", f"qa.correctness_review is missing required field: {field}")
    reviewer_value = next(
        (
            profile.get(field)
            for field in ("reviewer_or_method", "reviewer", "method")
            if isinstance(profile.get(field), str) and profile.get(field).strip()
        ),
        None,
    )
    if reviewer_value is None:
        reporter.hard(
            "QA003",
            "qa.correctness_review requires a non-empty reviewer_or_method, reviewer, or method",
        )
    if profile.get("mode") != manifest_mode:
        reporter.hard("QA004", "qa.correctness_review.mode differs from run_manifest.correctness_review")
    result = profile.get("result")
    if result not in QA_CORRECTNESS_RESULTS:
        reporter.hard("QA005", "qa.correctness_review.result has an invalid value")
    for field in (
        "reviewed_mechanism_ids", "counterexample_attempts", "finding_ids",
        "unassessed_surfaces", "limitations",
    ):
        value = profile.get(field)
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            reporter.hard("QA006", f"qa.correctness_review.{field} must be a string array")
    require_refs(
        "qa.correctness_review",
        profile.get("reviewed_mechanism_ids"),
        "MEC-",
        registry,
        reporter,
        "reviewed_mechanism_ids",
    )
    require_refs(
        "qa.correctness_review",
        profile.get("finding_ids"),
        "FND-",
        registry,
        reporter,
        "finding_ids",
    )
    if string_id_set(profile.get("finding_ids")) != set(findings_by_id):
        reporter.hard("QA007", "qa.correctness_review.finding_ids must enumerate every canonical Finding")

    allowed_results = {
        "off": {"not-performed"},
        "static-adversarial": {"partial", "completed-static", "blocked"},
        "runtime-supported": {
            "partial", "completed-static", "completed-runtime-assisted", "blocked"
        },
    }
    if manifest_mode in allowed_results and result not in allowed_results[manifest_mode]:
        reporter.hard(
            "QA008",
            f"qa.correctness_review result={result!r} is invalid for mode={manifest_mode!r}",
        )
    if result in {"partial", "blocked"} and not profile.get("unassessed_surfaces"):
        reporter.hard("QA009", f"qa.correctness_review result={result} requires unassessed_surfaces")
    if result in {"completed-static", "completed-runtime-assisted"} and manifest_mode != "off":
        if not profile.get("counterexample_attempts"):
            reporter.hard("QA010", f"qa.correctness_review result={result} requires counterexample attempts")
        if not profile.get("reviewed_mechanism_ids"):
            reporter.hard(
                "QA013",
                f"qa.correctness_review result={result} requires at least one reviewed Mechanism",
            )

    if result == "completed-runtime-assisted":
        linked_verifications: set[str] = set()
        for claim in claims_by_id.values():
            linked_verifications.update(string_id_set(claim.get("verification_ids")))
        for finding in findings_by_id.values():
            linked_verifications.update(string_id_set(finding.get("verification_ids")))
        legal_linked = False
        for verification_id in linked_verifications:
            verification = registry.get(verification_id)
            if not isinstance(verification, dict):
                continue
            targets = string_id_set(verification.get("target_claim_ids"))
            if targets & set(claims_by_id):
                legal_linked = True
                break
        if manifest.get("verify") == "static-only" or not legal_linked:
            reporter.hard(
                "QA011",
                "completed-runtime-assisted requires a non-static verify mode and a legally linked VER-*",
            )
    if manifest_mode == "runtime-supported" and result == "completed-static":
        limitations = (
            " ".join(value for value in profile.get("limitations", []) if isinstance(value, str))
            if isinstance(profile.get("limitations"), list)
            else ""
        )
        if not re.search(r"runtime support unavailable|运行支持不可用|无法获得运行", limitations, re.IGNORECASE):
            reporter.hard(
                "QA012",
                "runtime-supported completed-static must explain that runtime support was unavailable",
            )


def validate_statuses(ledger: dict[str, Any], registry: dict[str, dict], reporter: Reporter) -> None:
    expected = {
        "verified-wired": "wired-local",
        "delegated-external": "wired-external",
        "implemented-latent": "latent-local",
        "planned": "planned",
        "not-found-in-scope": "not-found",
        "unknown": "unknown",
    }
    for claim in ledger.get("claims", []):
        owner = claim.get("claim_id", "<claim>")
        summary = claim.get("summary_status")
        implementation = claim.get("implementation_state")
        evidence = set(as_id_list(claim.get("evidence_basis"), "evidence_basis", owner, reporter))
        runtime = claim.get("runtime_result", "not-run")
        verification_ids = as_id_list(claim.get("verification_ids"), "verification_ids", owner, reporter)
        if summary in expected and implementation != expected[summary]:
            reporter.hard("STS001", f"{owner}: {summary} requires implementation_state={expected[summary]}")
        if summary == "docs-only" and "docs" not in evidence:
            reporter.hard("STS002", f"{owner}: docs-only requires docs evidence_basis")
        if summary == "docs-only" and evidence and evidence.issubset({"source", "config", "runtime"}):
            reporter.hard("STS003", f"{owner}: docs-only cannot be based only on source/config/runtime")
        if summary == "not-found-in-scope" and not as_id_list(claim.get("search_ids"), "search_ids", owner, reporter):
            reporter.hard("STS004", f"{owner}: not-found-in-scope requires SEARCH-* evidence")
        if summary == "inferred" and "inference" not in evidence:
            reporter.hard("STS005", f"{owner}: inferred requires inference evidence_basis")
        if runtime in {"passed", "failed"} and not verification_ids:
            reporter.hard("STS006", f"{owner}: runtime_result={runtime} requires VER-*")
        if runtime not in {"passed", "failed", "not-run", "not-applicable"}:
            reporter.hard("STS007", f"{owner}: invalid runtime_result={runtime}")
        for verification_id in verification_ids:
            verification = registry.get(verification_id, {})
            targets = as_id_list(
                verification.get("target_claim_ids"), "target_claim_ids", verification_id, reporter
            )
            if owner not in targets:
                reporter.hard("STS009", f"{owner}: {verification_id} does not target this Claim")
            if runtime in {"passed", "failed"} and verification.get("result") != runtime:
                reporter.hard(
                    "STS010",
                    f"{owner}: runtime_result={runtime} disagrees with {verification_id}.result={verification.get('result')}",
                )
        if summary == "verified-wired":
            entity_ids = as_id_list(claim.get("entity_ids"), "entity_ids", owner, reporter)
            wired = False
            for entity_id in entity_ids:
                entity = registry.get(entity_id, {})
                has_definition = bool(entity.get("definition_source_ref_ids"))
                has_wiring = any(
                    entity.get(field)
                    for field in (
                        "registration_source_ref_ids",
                        "construction_source_ref_ids",
                        "reachability_source_ref_ids",
                    )
                )
                if has_definition and has_wiring:
                    wired = True
                    break
            if not wired:
                reporter.hard("STS008", f"{owner}: verified-wired lacks an Entity with definition and wiring anchors")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_rel_path(value: str) -> bool:
    normalized = value.strip().replace("\\", "/")
    if not normalized or normalized in {".", "/"} or normalized.endswith("/"):
        return False
    pure = PurePosixPath(normalized)
    return not pure.is_absolute() and ".." not in pure.parts and bool(pure.parts)


def git_object_exists(root: Path, commit: str, rel_path: str) -> bool:
    try:
        git_env = os.environ.copy()
        git_env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
        result = subprocess.run(
            [
                "git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                "-C", str(root), "cat-file", "-t", f"{commit}:{rel_path}",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            env=git_env,
            timeout=GIT_TIMEOUT_SECONDS,
        )
        return result.returncode == 0 and result.stdout.strip() == "blob"
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def git_blob_line_count(root: Path, commit: str, rel_path: str) -> int | None:
    try:
        git_env = os.environ.copy()
        git_env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
        size_result = subprocess.run(
            [
                "git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                "-C", str(root), "cat-file", "-s", f"{commit}:{rel_path}",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            env=git_env,
            timeout=GIT_TIMEOUT_SECONDS,
        )
        if size_result.returncode != 0:
            return None
        try:
            blob_size = int(size_result.stdout.strip())
        except ValueError:
            return None
        if blob_size > MAX_GIT_BLOB_BYTES:
            return None
        result = subprocess.run(
            [
                "git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                "-C", str(root), "cat-file", "blob", f"{commit}:{rel_path}",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            env=git_env,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    data = result.stdout
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def validate_source_refs(
    ledger: dict[str, Any],
    snapshot_id: str,
    registry: dict[str, dict],
    reporter: Reporter,
    trusted_source_root: Path | None = None,
) -> None:
    schema_version = ledger.get("schema_version")
    snapshot = registry.get(snapshot_id, {})
    source_root_value = snapshot.get("source_root")
    path_disclosure = snapshot.get("path_disclosure") if schema_version == 2 else "local"
    embedded_source_root = None
    if (
        isinstance(source_root_value, str)
        and source_root_value
        and not source_root_value.startswith(("\\\\", "//"))
    ):
        try:
            embedded_source_root = Path(source_root_value).resolve(strict=False)
        except OSError:
            embedded_source_root = None
    source_root = embedded_source_root
    if schema_version == 2 and path_disclosure == "redacted":
        source_root = trusted_source_root
        if trusted_source_root is None and ledger.get("source_refs"):
            reporter.warn(
                "SRC018",
                "redacted V2 SourceRefs were checked structurally but not reverified against source; "
                "pass --source-root for a completion-grade validation",
            )
    baseline = snapshot.get("baseline_commit")
    for source_ref in ledger.get("source_refs", []):
        owner = source_ref.get("source_ref_id", "<source-ref>")
        if source_ref.get("snapshot_id") != snapshot_id:
            reporter.hard("SRC001", f"{owner}: snapshot_id mismatch")
        rel_path = source_ref.get("path")
        if not isinstance(rel_path, str) or not safe_rel_path(rel_path):
            reporter.hard("SRC002", f"{owner}: invalid repository-relative path")
            continue
        local_path_value = source_ref.get("local_path")
        content_hash = source_ref.get("content_hash")
        dirty = bool(content_hash) if schema_version == 2 else bool(local_path_value) or bool(content_hash)
        commit = source_ref.get("commit")
        url = source_ref.get("url")
        if schema_version == 2 and path_disclosure == "redacted" and local_path_value is not None:
            reporter.hard("SRC017", f"{owner}: redacted SourceRef.local_path must be null")
        if dirty:
            if schema_version == 1 or path_disclosure == "local":
                if not isinstance(local_path_value, str) or not local_path_value:
                    reporter.hard("SRC015", f"{owner}: local overlay SourceRef requires local_path")
            if url:
                reporter.hard("SRC003", f"{owner}: dirty/untracked SourceRef must not have a HEAD permalink")
            if not isinstance(content_hash, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", content_hash):
                reporter.hard("SRC004", f"{owner}: dirty SourceRef requires a SHA-256 content_hash")
            if isinstance(local_path_value, str) and local_path_value:
                path = Path(local_path_value).resolve(strict=False)
            elif source_root is not None:
                path = source_root.joinpath(*PurePosixPath(rel_path).parts).resolve(strict=False)
            else:
                path = None
            if path is not None and source_root and not path.is_relative_to(source_root):
                reporter.hard("SRC014", f"{owner}: dirty local_path escapes source_root")
            if path is not None:
                expected_hash = content_hash.split(":", 1)[1] if isinstance(content_hash, str) and ":" in content_hash else ""
                if not path.is_file():
                    reporter.hard("SRC006", f"{owner}: dirty SourceRef must resolve to an existing regular file")
                elif sha256_file(path) != expected_hash:
                    reporter.hard("SRC005", f"{owner}: dirty content_hash mismatch")
        else:
            if baseline and commit != baseline:
                reporter.hard("SRC007", f"{owner}: clean SourceRef commit does not match Snapshot baseline")
            if source_root and baseline:
                if not (source_root / ".git").exists():
                    reporter.hard("SRC019", f"{owner}: trusted source root is not a Git checkout")
                elif not git_object_exists(source_root, str(baseline), rel_path):
                    reporter.hard("SRC008", f"{owner}: Git object does not contain a file blob at {rel_path}")
            elif source_root:
                clean_path = source_root.joinpath(*PurePosixPath(rel_path).parts)
                if not clean_path.is_file():
                    reporter.hard("SRC020", f"{owner}: SourceRef must resolve to an existing regular file")
            if url:
                decoded = unquote(str(url))
                if baseline and str(baseline) not in decoded:
                    reporter.hard("SRC009", f"{owner}: permalink does not contain baseline SHA")
                if rel_path.replace("\\", "/") not in decoded:
                    reporter.hard("SRC010", f"{owner}: permalink path does not match SourceRef path")

        start = source_ref.get("line_start")
        end = source_ref.get("line_end")
        if schema_version == 2 and (start is None or end is None):
            reporter.hard("SRC021", f"{owner}: V2 SourceRef requires a compact 1-based closed line range")
            continue
        if start is not None or end is not None:
            if not isinstance(start, int) or not isinstance(end, int) or start < 1 or end < start:
                reporter.hard("SRC011", f"{owner}: invalid line range")
                continue
            if url:
                fragment = f"#L{start}" if start == end else f"#L{start}-L{end}"
                if fragment not in str(url):
                    reporter.hard("SRC016", f"{owner}: permalink lacks exact line fragment {fragment}")
            if source_root:
                path = (
                    Path(local_path_value).resolve(strict=False)
                    if dirty and isinstance(local_path_value, str) and local_path_value
                    else source_root.joinpath(*PurePosixPath(rel_path).parts)
                )
                line_count = None
                if not dirty and baseline and (source_root / ".git").exists():
                    line_count = git_blob_line_count(source_root, str(baseline), rel_path)
                elif path.is_file():
                    try:
                        with path.open("r", encoding="utf-8", errors="replace") as handle:
                            line_count = sum(1 for _ in handle)
                    except OSError:
                        reporter.warn("SRC013", f"{owner}: could not verify line range")
                if line_count is not None and end > line_count:
                    reporter.hard("SRC012", f"{owner}: line range exceeds file length {line_count}")


SCOPE_PATH_KEYS = {
    "path",
    "paths",
    "requested",
    "resolved",
    "support_files",
    "excluded",
    "excluded_paths",
    "included_paths",
    "entrypoint",
    "entrypoints",
    "entry",
    "package",
    "packages",
    "file",
    "files",
    "root",
    "cwd",
}


def _canonicalize_scope_value(value: Any, parent_key: str | None = None) -> Any:
    """Canonicalize scope: sorted keys, normalized path strings, and byte-sorted arrays."""
    if isinstance(value, dict):
        return {
            key: _canonicalize_scope_value(value[key], key)
            for key in sorted(value, key=lambda item: str(item).encode("utf-8"))
        }
    if isinstance(value, list):
        normalized = [_canonicalize_scope_value(item, parent_key) for item in value]
        return sorted(
            normalized,
            key=lambda item: json.dumps(
                item, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8"),
        )
    if isinstance(value, str) and parent_key in SCOPE_PATH_KEYS:
        normalized = value.replace("\\", "/")
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", normalized):
            return normalized
        return str(PurePosixPath(normalized))
    return value


def canonical_scope_json(scope: dict[str, Any]) -> bytes:
    """Return UTF-8 canonical JSON used by scope_id (no whitespace; arrays byte-sorted)."""
    if not isinstance(scope, dict):
        raise TypeError("scope must be an object")
    canonical = _canonicalize_scope_value(scope)
    return json.dumps(
        canonical,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def compute_scope_id(scope: dict[str, Any]) -> str:
    """Compute SCOPE-<sha256> over canonical_scope_json(scope)."""
    return f"SCOPE-{hashlib.sha256(canonical_scope_json(scope)).hexdigest()}"


def validate_manifest_and_snapshot(
    ledger: dict[str, Any],
    registry: dict[str, dict],
    artifacts: dict[str, tuple[Path, str, dict[str, Any]]],
    mode: str,
    depth: str,
    snapshot_id: str,
    reporter: Reporter,
) -> None:
    schema_version = ledger.get("schema_version")
    manifest = ledger.get("run_manifest", {})
    if not isinstance(manifest, dict):
        return
    expected = {"snapshot_id": snapshot_id, "mode": mode, "depth": depth}
    for key, value in expected.items():
        if manifest.get(key) != value:
            reporter.hard("MAN001", f"run_manifest.{key} must equal {value!r}")
    run_id = manifest.get("run_id")
    if not isinstance(run_id, str) or not run_id:
        reporter.hard("MAN002", "run_manifest.run_id is required")
    shared_frontmatter_keys = ["run_id", "snapshot_id", "mode", "depth"]
    if schema_version == 2:
        shared_frontmatter_keys.extend(("scope_id", "correctness_review", "path_disclosure"))
    for label, (path, _text, frontmatter) in artifacts.items():
        for key in shared_frontmatter_keys:
            if frontmatter.get(key) != manifest.get(key):
                reporter.hard("MAN003", f"{label} frontmatter.{key} differs from run_manifest", str(path))
    if "00" in artifacts:
        zero_path, _zero_text, zero_frontmatter = artifacts["00"]
        manifest_mapping = {
            "report_schema_version": "report_schema_version",
            "skill_version": "skill_version",
            "source": "source",
            ("baseline_commit" if schema_version == 2 else "commit"): "baseline_commit",
            "dirty": "dirty",
            "scope": "scope",
            "language": "language",
            "verify": "verify",
            "generated_at": "generated_at",
        }
        for frontmatter_key, manifest_key in manifest_mapping.items():
            if zero_frontmatter.get(frontmatter_key) != manifest.get(manifest_key):
                reporter.hard(
                    "MAN004",
                    f"00 frontmatter.{frontmatter_key} differs from run_manifest.{manifest_key}",
                    str(zero_path),
                )
    snapshot = registry.get(snapshot_id)
    if not isinstance(snapshot, dict):
        return
    snapshot_fields = V2_SNAPSHOT_FIELDS if schema_version == 2 else V1_SNAPSHOT_FIELDS
    for field in snapshot_fields:
        if field not in snapshot:
            reporter.hard("SNAP002", f"Snapshot is missing required field: {field}")
    source_kind = snapshot.get("source_kind")
    if source_kind not in {"github", "local-git", "local-non-git"}:
        reporter.hard("SNAP004", "Snapshot.source_kind has an invalid value")
    path_disclosure = manifest.get("path_disclosure") if schema_version == 2 else "local"
    source_root_value = snapshot.get("source_root")
    if schema_version == 2 and path_disclosure == "redacted":
        if source_root_value is not None:
            reporter.hard("SNAP005", "redacted Snapshot.source_root must be null")
    else:
        if not isinstance(source_root_value, str) or not source_root_value:
            reporter.hard("SNAP005", "Snapshot.source_root must be a non-empty absolute local path")
        elif str(source_root_value).startswith(("\\\\", "//")):
            reporter.hard("SNAP017", "Snapshot.source_root must not be a UNC/network path")
        elif not Path(source_root_value).is_absolute():
            reporter.hard("SNAP006", "Snapshot.source_root must be absolute")
    if not isinstance(snapshot.get("scope"), dict):
        reporter.hard("SNAP007", "Snapshot.scope must be the structured scope record")
    elif any(field not in snapshot["scope"] for field in ("requested", "resolved", "support_files", "excluded", "runtime_candidates")):
        reporter.hard("SNAP008", "Snapshot.scope is missing one or more required scope fields")
    if not isinstance(snapshot.get("repository_dirty"), bool):
        reporter.hard("SNAP009", "Snapshot.repository_dirty must be Boolean")
    if source_kind in {"github", "local-git"}:
        baseline = snapshot.get("baseline_commit")
        if not isinstance(baseline, str) or not re.fullmatch(r"[0-9a-f]{40,64}", baseline):
            reporter.hard("SNAP010", "Git Snapshot.baseline_commit must be a full lowercase SHA")
        if snapshot.get("repository_dirty"):
            if not isinstance(snapshot.get("overlay_hash"), str) or not re.fullmatch(
                r"sha256:[0-9a-f]{64}", snapshot.get("overlay_hash", "")
            ):
                reporter.hard("SNAP011", "dirty Git Snapshot requires overlay_hash=sha256:<hex>")
        elif snapshot.get("overlay_hash") is not None:
            reporter.hard("SNAP012", "clean Git Snapshot.overlay_hash must be null")
    if source_kind == "local-non-git":
        if not isinstance(snapshot.get("content_hash"), str) or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", snapshot.get("content_hash", "")
        ):
            reporter.hard("SNAP013", "non-Git Snapshot requires content_hash=sha256:<hex>")
    if manifest.get("baseline_commit") != snapshot.get("baseline_commit"):
        reporter.hard("SNAP014", "run_manifest.baseline_commit differs from Snapshot")
    if manifest.get("dirty") != snapshot.get("repository_dirty"):
        reporter.hard("SNAP015", "run_manifest.dirty differs from Snapshot.repository_dirty")
    if manifest.get("scope") != snapshot.get("scope"):
        reporter.hard("SNAP016", "run_manifest.scope differs from Snapshot.scope")
    if schema_version == 2:
        if snapshot.get("path_disclosure") != path_disclosure:
            reporter.hard("SNAP018", "Snapshot.path_disclosure differs from run_manifest")
        scope = manifest.get("scope")
        manifest_scope_id = manifest.get("scope_id")
        if isinstance(scope, dict):
            try:
                expected_scope_id = compute_scope_id(scope)
            except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
                reporter.hard("SCOPE001", f"scope cannot be canonicalized: {exc}")
            else:
                if manifest_scope_id != expected_scope_id:
                    reporter.hard(
                        "SCOPE002",
                        f"run_manifest.scope_id does not match canonical scope JSON: expected {expected_scope_id}",
                    )
        else:
            reporter.hard("SCOPE003", "run_manifest.scope must be an object for scope_id recomputation")
        if snapshot.get("scope_id") != manifest_scope_id:
            reporter.hard("SCOPE004", "Snapshot.scope_id differs from run_manifest.scope_id")
        if isinstance(scope, dict):
            for field in ("resolved", "support_files", "excluded", "runtime_candidates"):
                if not isinstance(scope.get(field), list):
                    reporter.hard("SCOPE005", f"scope.{field} must be an array")
            for field in ("resolved", "support_files"):
                values = scope.get(field)
                if isinstance(values, list) and any(not isinstance(value, str) for value in values):
                    reporter.hard("SCOPE006", f"scope.{field} must contain repository-relative strings")
            candidates = scope.get("runtime_candidates")
            if isinstance(candidates, list) and any(not isinstance(value, dict) for value in candidates):
                reporter.hard("SCOPE007", "scope.runtime_candidates must contain objects")
    for array_name, (id_field, _prefix) in OBJECT_SPECS.items():
        if array_name == "snapshots":
            continue
        for item in ledger.get(array_name, []):
            if isinstance(item, dict) and item.get("snapshot_id") != snapshot_id:
                reporter.hard(
                    "SNAP003",
                    f"{item.get(id_field, '<object>')}.snapshot_id differs from the run Snapshot",
                )


def strip_fenced_and_quotes(text: str) -> str:
    lines = text.splitlines()
    output: list[str] = []
    fence_len = 0
    for line in lines:
        match = re.match(r"^\s*(`{3,})", line)
        if match:
            length = len(match.group(1))
            if fence_len == 0:
                fence_len = length
            elif length >= fence_len:
                fence_len = 0
            continue
        if fence_len or line.lstrip().startswith(">"):
            continue
        output.append(line)
    return "\n".join(output)


def fenced_blocks_balanced(text: str) -> bool:
    fence_len = 0
    for line in text.splitlines():
        match = re.match(r"^\s*(`{3,})", line)
        if not match:
            continue
        length = len(match.group(1))
        if fence_len == 0:
            fence_len = length
        elif length >= fence_len:
            fence_len = 0
    return fence_len == 0


def h2_sections(text: str) -> tuple[list[str], dict[str, str]]:
    cleaned = strip_fenced_and_quotes(text)
    matches = list(re.finditer(r"(?m)^##\s+(.+?)\s*$", cleaned))
    headings = [match.group(1).strip() for match in matches]
    bodies: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(cleaned)
        bodies[match.group(1).strip()] = cleaned[match.end() : end].strip()
    return headings, bodies


def validate_headings(path: Path, text: str, expected: list[str], reporter: Reporter) -> None:
    headings, bodies = h2_sections(text)
    if headings != expected:
        reporter.hard("DOC001", f"H2 headings/order mismatch. expected={expected!r}, actual={headings!r}", str(path))
    for heading in expected:
        body = bodies.get(heading, "")
        if len(re.sub(r"\s+", "", body)) < 20:
            reporter.hard("DOC002", f"empty or unexplained chapter: {heading}", str(path))


def validate_a_subheadings(path: Path, text: str, reporter: Reporter) -> None:
    _headings, bodies = h2_sections(text)
    for chapter, expected in A_REQUIRED_H3.items():
        body = bodies.get(chapter, "")
        actual = [
            match.group(1).strip()
            for match in re.finditer(r"(?m)^###\s+((?:1|2|3|4)\.\d+\s+.+?)\s*$", body)
        ]
        if actual != expected:
            reporter.hard(
                "DOC003",
                f"A fixed H3 headings/order mismatch in {chapter}. expected={expected!r}, actual={actual!r}",
                str(path),
            )


def validate_a_term_cards(path: Path, text: str, ledger: dict[str, Any], mode: str, reporter: Reporter) -> None:
    required_labels = (
        "通俗解释",
        "英文原词",
        "项目定义",
        "最小例子",
        "常见误解",
        "相近概念",
    )
    for term in ledger.get("terms", []):
        term_id = term.get("term_id", "<term>")
        first = term.get("first_occurrence_by_artifact", {})
        marker = first.get("A") if isinstance(first, dict) else None
        term_is_for_a = mode == "A" or (isinstance(marker, str) and bool(marker))
        if not term_is_for_a:
            continue
        expected_marker = f"<!-- TERM-CARD: {term_id} -->"
        end_marker = "<!-- /TERM-CARD -->"
        if marker != expected_marker:
            reporter.hard("A005", f"{term_id}: A marker must be {expected_marker!r}", str(path))
            continue
        starts = [match.start() for match in re.finditer(re.escape(expected_marker), text)]
        if len(starts) != 1:
            reporter.hard("A006", f"{term_id}: A requires exactly one complete term card", str(path))
            continue
        end = text.find(end_marker, starts[0])
        if end < 0:
            reporter.hard("A007", f"{term_id}: term card has no closing marker", str(path))
            continue
        block = text[starts[0] : end]
        missing = [
            label
            for label in required_labels
            if not re.search(rf"\*\*{re.escape(label)}\*\*\s*：\s*\S+", block)
        ]
        if missing:
            reporter.hard("A008", f"{term_id}: term card is missing fields: {missing}", str(path))


def validate_b_projection_ids(path: Path, text: str, ledger: dict[str, Any], reporter: Reporter) -> None:
    text = visible_projection_text(text)
    required_ids: set[str] = set()
    projection_arrays = ["source_refs", "entities", "flows", "states", "tests", "verifications"]
    if ledger.get("schema_version") == 2:
        projection_arrays.append("findings")
    for array_name in projection_arrays:
        id_field = OBJECT_SPECS[array_name][0]
        for item in ledger.get(array_name, []):
            if isinstance(item, dict) and isinstance(item.get(id_field), str):
                required_ids.add(item[id_field])
    for claim in ledger.get("claims", []):
        used_in = claim.get("used_in", []) if isinstance(claim, dict) else []
        if isinstance(used_in, list) and any(isinstance(value, str) and value.startswith("B") for value in used_in):
            required_ids.add(claim["claim_id"])
    missing = sorted(object_id for object_id in required_ids if object_id not in text)
    if missing:
        preview = missing[:20]
        suffix = f" (+{len(missing) - len(preview)} more)" if len(missing) > len(preview) else ""
        reporter.hard("B004", f"B projection omits canonical IDs: {preview}{suffix}", str(path))


def validate_a_finding_projection(path: Path, text: str, ledger: dict[str, Any], reporter: Reporter) -> None:
    if ledger.get("schema_version") != 2:
        return
    required_ids: set[str] = set()
    for finding in ledger.get("findings", []):
        if not isinstance(finding, dict):
            continue
        used_in = finding.get("used_in")
        if isinstance(used_in, list) and any(
            isinstance(value, str) and value.startswith("A") for value in used_in
        ):
            finding_id = finding.get("finding_id")
            if isinstance(finding_id, str):
                required_ids.add(finding_id)
    visible_text = visible_projection_text(text)
    missing = sorted(finding_id for finding_id in required_ids if finding_id not in visible_text)
    if missing:
        reporter.hard("A009", f"A projection omits Findings marked used_in A: {missing}", str(path))


def visible_projection_text(text: str) -> str:
    """Return reader-visible prose for ID projection checks, excluding metadata and hidden payloads."""
    without_frontmatter = re.sub(r"\A---\s*\r?\n.*?\r?\n---\s*\r?\n", "", text, count=1, flags=re.DOTALL)
    without_comments = re.sub(r"<!--.*?-->", "", without_frontmatter, flags=re.DOTALL)
    without_fences = re.sub(r"```.*?```", "", without_comments, flags=re.DOTALL)
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", without_fences)


def validate_links(path: Path, text: str, reporter: Reporter) -> None:
    cleaned = strip_fenced_and_quotes(text)
    for match in re.finditer(r"(?<!!)\[[^\]]+\]\(([^)]+)\)", cleaned):
        target = match.group(1).strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1]
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = target.split("#", 1)[0]
        if not target:
            continue
        candidate = Path(target)
        if not candidate.is_absolute():
            candidate = (path.parent / candidate).resolve(strict=False)
        if not candidate.exists():
            reporter.hard("DOC010", f"broken local Markdown link: {match.group(1)}", str(path))


def validate_prose(path: Path, text: str, reporter: Reporter) -> None:
    if not fenced_blocks_balanced(text):
        reporter.hard("DOC020", "unbalanced Markdown code fences", str(path))
    cleaned = strip_fenced_and_quotes(text)
    for phrase in FORBIDDEN_OMISSIONS:
        if phrase in cleaned:
            reporter.warn("DOC021", f"forbidden omission wording found: {phrase}", str(path))
    if re.search(r"(?m)^\s*略\s*[。.!！]?$", cleaned):
        reporter.warn("DOC022", "standalone omission wording found: 略", str(path))
    for match in re.finditer(r"```mermaid\s*\r?\n.*?\r?\n```", text, flags=re.DOTALL | re.IGNORECASE):
        following = text[match.end() : match.end() + 2500]
        if "Diagram Mapping" not in following:
            reporter.hard("DOC023", "Mermaid diagram lacks a following Diagram Mapping table", str(path))
    success_pattern = re.compile(
        r"(?:测试|test|build|typecheck|检查)[^。\n]{0,50}(?:通过|passed|成功)", flags=re.IGNORECASE
    )
    for match in success_pattern.finditer(cleaned):
        nearby = cleaned[max(0, match.start() - 250) : match.end() + 250]
        if not re.search(r"\bVER-[A-Za-z0-9-]+\b", nearby):
            reporter.warn("DOC024", f"success wording lacks nearby VER-* reference: {match.group(0)!r}", str(path))
    validate_links(path, text, reporter)


def find_absolute_path_leaks(text: str, trusted_source_root: Path | None = None) -> list[str]:
    """Find persisted absolute filesystem paths while ignoring URLs and approved symbolic roots."""
    scrubbed = re.sub(r"\b(?:https?|ssh|git)://[^\s<>\"]+", "<URL>", text, flags=re.IGNORECASE)
    scrubbed = re.sub(
        r"<(?:SOURCE_ROOT|OUTPUT_ROOT|REPO_ROOT|WORKSPACE_ROOT|TEMP_ROOT)>"
        r"(?:[\\/][^\s<>\"'`|]*)?",
        "<SYMBOLIC_ROOT>",
        scrubbed,
        flags=re.IGNORECASE,
    )
    patterns = (
        re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/][^\s<>\"'`|]+)"),
        re.compile(r"(?<![:A-Za-z0-9])(?:\\\\|//)[^\\/\s<>\"'`|]+[\\/][^\s<>\"'`|]+"),
        re.compile(
            r"(?<![\\A-Za-z0-9])\\(?:Windows|Users|Program Files|ProgramData|Temp)"
            r"(?:\\[^\s<>\"'`|]+)*",
            flags=re.IGNORECASE,
        ),
        re.compile(
            r"(?<![A-Za-z0-9:._>])/(?:home|root|tmp|Users|mnt|opt|srv|private|Volumes|"
            r"workspace|workspaces|repo|repos|var|usr|etc|data|code|project|projects)\b"
            r"(?:/[^\s<>\"'`|]+)*",
            flags=re.IGNORECASE,
        ),
    )
    leaks: list[str] = []
    if trusted_source_root is not None:
        for candidate in {str(trusted_source_root), trusted_source_root.as_posix()}:
            if candidate and re.search(re.escape(candidate), scrubbed, flags=re.IGNORECASE):
                leaks.append(candidate)
    for pattern in patterns:
        for match in pattern.finditer(scrubbed):
            value = match.group(0)
            if value not in leaks:
                leaks.append(value)
    return leaks


def validate_path_disclosure(
    ledger: dict[str, Any],
    artifacts: dict[str, tuple[Path, str, dict[str, Any]]],
    reporter: Reporter,
    trusted_source_root: Path | None = None,
) -> None:
    if ledger.get("schema_version") != 2:
        return
    manifest = ledger.get("run_manifest") if isinstance(ledger.get("run_manifest"), dict) else {}
    path_disclosure = manifest.get("path_disclosure")
    if path_disclosure == "local":
        reporter.warn(
            "PATH001",
            "path_disclosure=local may persist private absolute paths; the report package is non-portable",
        )
        return
    if path_disclosure != "redacted":
        return
    for label, (path, text, _frontmatter) in artifacts.items():
        leaks = find_absolute_path_leaks(text, trusted_source_root=trusted_source_root)
        if leaks:
            preview = leaks[:5]
            suffix = f" (+{len(leaks) - len(preview)} more)" if len(leaks) > len(preview) else ""
            reporter.hard(
                "PATH002",
                f"{label} leaks absolute filesystem paths under path_disclosure=redacted: {preview}{suffix}",
                str(path),
            )


def validate_frontmatter_consistency(
    artifacts: dict[str, tuple[Path, str, dict[str, Any]]],
    mode: str,
    depth: str,
    snapshot_id: str,
    schema_version: int,
    reporter: Reporter,
) -> None:
    run_ids = set()
    skill_versions = set()
    if schema_version == 2:
        required_by_label = {
            "00": (
                "report_schema_version", "skill_version", "run_id", "source", "snapshot_id",
                "scope_id", "baseline_commit", "dirty", "scope", "mode", "depth", "language",
                "verify", "correctness_review", "path_disclosure", "generated_at",
            ),
            "A": (
                "report_schema_version", "skill_version", "run_id", "snapshot_id", "scope_id",
                "mode", "depth", "language", "correctness_review", "path_disclosure",
                "evidence_index",
            ),
            "B": (
                "report_schema_version", "skill_version", "run_id", "snapshot_id", "scope_id",
                "mode", "depth", "language", "correctness_review", "path_disclosure",
                "evidence_index",
            ),
        }
    else:
        required_by_label = {
            "00": (
                "report_schema_version", "skill_version", "run_id", "source", "snapshot_id", "commit",
                "dirty", "scope", "mode", "depth", "language", "verify", "generated_at",
            ),
            "A": (
                "report_schema_version", "skill_version", "run_id", "snapshot_id", "mode", "depth",
                "language", "evidence_index",
            ),
            "B": (
                "report_schema_version", "skill_version", "run_id", "snapshot_id", "mode", "depth",
                "language", "evidence_index",
            ),
        }
    for label, (path, _text, frontmatter) in artifacts.items():
        for key in required_by_label[label]:
            if key not in frontmatter:
                reporter.hard("FM010", f"missing frontmatter key: {key}", str(path))
        if frontmatter.get("snapshot_id") != snapshot_id:
            reporter.hard("FM011", f"{label} snapshot_id mismatch", str(path))
        if str(frontmatter.get("mode")) != mode:
            reporter.hard("FM012", f"{label} mode mismatch", str(path))
        if str(frontmatter.get("depth")) != depth:
            reporter.hard("FM013", f"{label} depth mismatch", str(path))
        if frontmatter.get("language") != "zh-CN":
            reporter.hard("FM015", f"{label} language must be zh-CN in schema v{schema_version}", str(path))
        if frontmatter.get("report_schema_version") != schema_version:
            reporter.hard(
                "FM017",
                f"{label} report_schema_version must match Ledger schema V{schema_version}",
                str(path),
            )
        if label in {"A", "B"} and frontmatter.get("evidence_index") != "./00-源码取证索引.md":
            reporter.hard("FM016", f"{label} evidence_index must point to ./00-源码取证索引.md", str(path))
        if frontmatter.get("run_id"):
            run_ids.add(str(frontmatter["run_id"]))
        if frontmatter.get("skill_version"):
            skill_versions.add(str(frontmatter["skill_version"]))
    if len(run_ids) != 1:
        reporter.hard("FM014", f"artifacts must share exactly one run_id; found {sorted(run_ids)}")
    if len(skill_versions) != 1:
        reporter.hard(
            "FM018",
            f"artifacts must share exactly one skill_version; found {sorted(skill_versions)}",
        )


def validate_mode_files(report_dir: Path, mode: str, reporter: Reporter) -> dict[str, Path]:
    paths = {
        "00": report_dir / "00-源码取证索引.md",
        "A": report_dir / "A-认知架构报告.md",
        "B": report_dir / "B-源码系统地图.md",
    }
    expected = {"00"}
    if mode in {"A", "both"}:
        expected.add("A")
    if mode in {"B", "both"}:
        expected.add("B")
    for label, path in paths.items():
        if label in expected and not path.is_file():
            reporter.hard("FILE001", f"missing required report file: {path.name}", str(path))
        if label not in expected and path.exists():
            reporter.hard("FILE002", f"unselected report file must not exist: {path.name}", str(path))
    return {label: path for label, path in paths.items() if label in expected and path.is_file()}


def validate_mode_specific(
    mode: str, depth: str, ledger: dict[str, Any], artifacts: dict[str, tuple[Path, str, dict]], reporter: Reporter
) -> None:
    if mode in {"A", "both"}:
        cases = ledger.get("cases", [])
        primary = [case for case in cases if case.get("case_id") == "CASE-A-001"]
        if len(primary) != 1:
            reporter.hard("A001", "A requires exactly one primary CASE-A-001")
        else:
            stages: set[str] = set()
            for step in primary[0].get("steps", []):
                value = step.get("stage") if isinstance(step, dict) else None
                if isinstance(value, str):
                    stages.add(value)
                elif isinstance(value, list):
                    stages.update(item for item in value if isinstance(item, str))
            required = {"input", "model", "action", "observation", "state-update", "terminal"}
            missing = sorted(required - stages)
            if missing:
                reporter.hard("A002", f"primary CASE-* lacks required stages: {missing}")
        a_text = artifacts.get("A", (None, "", {}))[1]
        for term in ledger.get("terms", []):
            first = term.get("first_occurrence_by_artifact", {})
            marker = first.get("A") if isinstance(first, dict) else None
            term_is_for_a = mode == "A" or (isinstance(marker, str) and bool(marker))
            if term_is_for_a and (not isinstance(marker, str) or marker not in a_text):
                reporter.hard("A003", f"{term.get('term_id')}: A first-occurrence marker is missing from A")
        if depth == "core" and "未展开机制清单" not in a_text:
            reporter.hard("A004", "A core report must contain 未展开机制清单")

    if mode in {"B", "both"}:
        b_text = artifacts.get("B", (None, "", {}))[1]
        for term in ledger.get("terms", []):
            first = term.get("first_occurrence_by_artifact", {})
            marker = first.get("B") if isinstance(first, dict) else None
            term_is_for_b = mode == "B" or (isinstance(marker, str) and bool(marker))
            if term_is_for_b and (not isinstance(marker, str) or marker not in b_text):
                reporter.hard("B001", f"{term.get('term_id')}: B first-occurrence marker is missing from B")
        if ledger.get("terms") and "术语表" not in b_text:
            reporter.hard("B002", "B must contain its complete Glossary")
        if depth == "core" and "未覆盖清单" not in b_text:
            reporter.hard("B003", "B core report must contain 未覆盖清单")

    for mechanism in ledger.get("mechanisms", []):
        owner = mechanism.get("mechanism_id", "<mechanism>")
        if mode in {"A", "both"} and mechanism.get("used_in_a"):
            if not mechanism.get("a_sections"):
                reporter.hard("MEC001", f"{owner}: used_in_a requires a_sections")
        if mode in {"B", "both"} and mechanism.get("used_in_b"):
            if not mechanism.get("b_sections"):
                reporter.hard("MEC002", f"{owner}: used_in_b requires b_sections")
        if not mechanism.get("mechanism_key"):
            reporter.hard("MEC003", f"{owner}: mechanism_key is required")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-dir", required=True)
    parser.add_argument("--mode", choices=("A", "B", "both"), required=True)
    parser.add_argument("--depth", choices=("core", "deep"), required=True)
    parser.add_argument("--snapshot-id", required=True)
    parser.add_argument(
        "--require-v2",
        action="store_true",
        help="reject legacy V1 packages; use for every newly generated analysis run",
    )
    parser.add_argument(
        "--source-root",
        help="trusted absolute local source root used to verify redacted V2 SourceRefs",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args()


def render_result(reporter: Reporter, output_format: str) -> None:
    result = {
        "hard_failures": reporter.hard_count,
        "warnings": reporter.warning_count,
        "issues": reporter.issues,
    }
    if output_format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        return
    print(f"hard_failures={reporter.hard_count} warnings={reporter.warning_count}")
    for issue in reporter.issues:
        location = f" [{issue['file']}]" if issue.get("file") else ""
        print(f"{issue['severity'].upper()} {issue['code']}{location}: {issue['message']}")


def main() -> int:
    try:
        args = parse_args()
        report_dir = Path(args.report_dir).expanduser().resolve(strict=True)
        if not report_dir.is_dir():
            raise ValidationFailure("--report-dir must be a directory")
        trusted_source_root: Path | None = None
        if args.source_root:
            source_root_input = Path(args.source_root).expanduser()
            if not source_root_input.is_absolute():
                raise ValidationFailure("--source-root must be an absolute path")
            if str(source_root_input).startswith(("\\\\", "//")):
                raise ValidationFailure("--source-root must not be a UNC/network path")
            trusted_source_root = source_root_input.resolve(strict=True)
            if not trusted_source_root.is_dir():
                raise ValidationFailure("--source-root must be a directory")
        reporter = Reporter()
        selected = validate_mode_files(report_dir, args.mode, reporter)
        artifacts: dict[str, tuple[Path, str, dict[str, Any]]] = {}
        for label, path in selected.items():
            if path.stat().st_size > MAX_REPORT_BYTES:
                raise ValidationFailure(
                    f"report exceeds the {MAX_REPORT_BYTES}-byte safety limit: {path.name}"
                )
            text = path.read_text(encoding="utf-8")
            frontmatter = parse_frontmatter(text, path, reporter)
            artifacts[label] = (path, text, frontmatter)
            validate_prose(path, text, reporter)

        ledger = extract_ledger(
            artifacts.get("00", (report_dir, "", {}))[1], selected.get("00", report_dir), reporter
        )
        ledger_schema = ledger.get("schema_version")
        schema_version = ledger_schema if type(ledger_schema) is int and ledger_schema in {1, 2} else 1
        if args.require_v2 and schema_version != 2:
            reporter.hard("LED007", "this validation run requires a Ledger V2 package")
        validate_frontmatter_consistency(
            artifacts, args.mode, args.depth, args.snapshot_id, schema_version, reporter
        )
        if "A" in artifacts:
            validate_headings(artifacts["A"][0], artifacts["A"][1], A_HEADINGS, reporter)
            validate_a_subheadings(artifacts["A"][0], artifacts["A"][1], reporter)
        if "B" in artifacts:
            validate_headings(artifacts["B"][0], artifacts["B"][1], B_HEADINGS, reporter)

        registry, _kind_by_id = build_registry(ledger, reporter)
        ledger = sanitize_ledger_for_validation(ledger)
        validate_required_fields(ledger, reporter)
        if args.snapshot_id not in registry:
            reporter.hard("SNAP001", f"requested Snapshot is not defined in Ledger: {args.snapshot_id}")
        validate_manifest_and_snapshot(
            ledger, registry, artifacts, args.mode, args.depth, args.snapshot_id, reporter
        )
        validate_relations(ledger, registry, reporter)
        validate_v2_correctness(ledger, registry, reporter)
        validate_statuses(ledger, registry, reporter)
        validate_source_refs(
            ledger,
            args.snapshot_id,
            registry,
            reporter,
            trusted_source_root=trusted_source_root,
        )
        validate_path_disclosure(
            ledger,
            artifacts,
            reporter,
            trusted_source_root=trusted_source_root,
        )
        if "A" in artifacts:
            validate_a_term_cards(artifacts["A"][0], artifacts["A"][1], ledger, args.mode, reporter)
            validate_a_finding_projection(artifacts["A"][0], artifacts["A"][1], ledger, reporter)
        if "B" in artifacts:
            validate_b_projection_ids(artifacts["B"][0], artifacts["B"][1], ledger, reporter)
        validate_mode_specific(args.mode, args.depth, ledger, artifacts, reporter)

        render_result(reporter, args.format)
        if reporter.hard_count:
            return 2
        if reporter.warning_count:
            return 1
        return 0
    except (OSError, UnicodeError, ValidationFailure) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # preserve the documented validator failure boundary
        print(f"ERROR: unexpected validator failure: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
