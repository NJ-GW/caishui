#!/usr/bin/env python3
"""计划锚门禁检查（S1）。

用法：
    python tools/check_plan_anchor.py            # 检查当前工作区
    python tools/check_plan_anchor.py --staged   # pre-commit 调用，额外检查暂存路径范围
    python tools/check_plan_anchor.py --diff-base <ref>
        # 服务端 CI 调用：额外按 base 提交中的锚检查 <ref>...HEAD 的变更范围

设计目标：用代码把《开工计划_v0.3.md》的门禁、字段来源与范围红线固定下来。
不依赖第三方包，Python 3.11+（tomllib）。
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ANCHOR_REL = "计划锚/PLAN_ANCHOR.toml"
DELIVERABLES_REL = "计划锚/DELIVERABLES.csv"
TRACE_REL = "计划锚/TRACEABILITY.csv"
EVIDENCE_REL = "计划锚/EVIDENCE"

DELIVERABLES_FIELDS = [
    "id", "kind", "title", "plan_ref", "artifact", "status",
    "approver", "approved_at", "evidence", "notes",
]
TRACE_FIELDS = [
    "trace_id", "page_id", "page_name", "object_key", "table_name", "field_name",
    "ui_element", "action_or_input", "role", "state", "validation_or_guard",
    "source_ref", "acceptance_ref", "status", "notes",
]

VALID_NOT_STARTED = {"not_started", "blocked"}
VALID_TRACE_STATUSES = {"pending", "draft", "bound", "verified"}
VALID_BLOCKER_STATUSES = {"open", "resolved", "closed"}
AI_APPROVERS = {
    "ai", "agent", "assistant", "bot", "lead", "automation", "llm",
    "ai agent", "claude", "codex", "deepseek", "模型", "助手", "机器人",
    "workbuddy", "raccoon", "gpt", "gemini", "copilot", "cursor", "aider",
    "openai", "anthropic",
}
APPROVAL_DIR_ENV = "CAISHUI_APPROVAL_DIR"
APPROVAL_LEDGER_NAME = "approvals.json"
VALID_APPROVAL_STATUSES = {"passed", "revoked"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ACCEPTANCE_SCHEMA_VERSION = 1
BANNED_MANIFEST_NAMES = {
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
}


class CheckReport:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def as_rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def safe_rel(value: str) -> bool:
    """只接受仓库内相对 POSIX 路径，拒绝绝对路径与 ..。"""
    if not value or value.startswith(("/", "\\")):
        return False
    if re.match(r"^[A-Za-z]:", value):
        return False
    parts = value.replace("\\", "/").split("/")
    return ".." not in parts and all(part not in ("", ".") for part in parts)


def split_refs(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def path_allowed(path: str, patterns: list[str]) -> bool:
    path = path.replace("\\", "/")
    for raw in patterns:
        pattern = str(raw).replace("\\", "/")
        if pattern.endswith("/**"):
            prefix = pattern[:-3].rstrip("/")
            if path == prefix or path.startswith(prefix + "/"):
                return True
        elif fnmatch.fnmatchcase(path, pattern):
            return True
    return False


def pattern_covers(base_pattern: str, head_pattern: str) -> bool:
    """保守判断 head_pattern 是否完全落在 base_pattern 内（用于防 allowed_paths 扩张）。"""
    base = str(base_pattern).replace("\\", "/")
    head = str(head_pattern).replace("\\", "/")
    if base == head:
        return True
    if base.endswith("/**"):
        prefix = base[:-3].rstrip("/")
        if head == prefix or head.startswith(prefix + "/"):
            return True
    if not any(char in head for char in "*?["):
        return path_allowed(head, [base])
    return False


def approval_dir_path() -> Path:
    """人工批准记录目录默认在仓库外：D:\\caishui-approval。"""
    override = os.environ.get(APPROVAL_DIR_ENV, "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return (ROOT.parent.parent / "caishui-approval").resolve()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def parse_dbml_tables(text: str) -> dict[str, set[str]]:
    """从 DBML 提取表名与顶层列名，不做完整 DBML 解析。"""
    tables: dict[str, set[str]] = {}
    current: str | None = None
    depth = 0
    for raw in text.splitlines():
        line = raw.strip()
        if current is None:
            match = re.match(
                r"^Table\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\[[^\]]*\])?\s*\{", line
            )
            if match:
                current = match.group(1)
                tables[current] = set()
                depth = 1
            continue

        opens = line.count("{")
        closes = line.count("}")
        if depth == 1 and line and not line.startswith("}") and not line.startswith("//"):
            if not line.endswith("{"):
                match = re.match(r"^`?([A-Za-z_][A-Za-z0-9_]*)`?\s+\S", line)
                if match:
                    word = match.group(1)
                    if word.lower() not in {
                        "indexes", "index", "note", "ref", "unique",
                        "pk", "increment",
                    }:
                        tables[current].add(word)
        depth += opens - closes
        if depth <= 0:
            current = None
            depth = 0
    return tables


def read_csv_rows(
    rel: str, expected_fields: list[str], report: CheckReport
) -> list[dict[str, str]]:
    path = ROOT / rel
    if not path.is_file():
        report.error(f"缺少 CSV：{rel}")
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = list(reader.fieldnames or [])
            if fields != expected_fields:
                report.error(
                    f"{rel} 表头不符：期望 {','.join(expected_fields)}；实际 {','.join(fields)}"
                )
                return []
            rows: list[dict[str, str]] = []
            for raw in reader:
                if None in raw:
                    report.error(f"{rel}:{reader.line_num} 列数多于表头")
                    continue
                if any(value is None for value in raw.values()):
                    report.error(f"{rel}:{reader.line_num} 列数少于表头")
                    continue
                rows.append({key: (value or "").strip() for key, value in raw.items()})
            return rows
    except (OSError, csv.Error, UnicodeError) as exc:
        report.error(f"读取 {rel} 失败：{exc}")
        return []


def load_anchor(report: CheckReport) -> dict[str, Any] | None:
    path = ROOT / ANCHOR_REL
    if not path.is_file():
        report.error(f"缺少计划锚：{ANCHOR_REL}")
        return None
    try:
        anchor = tomllib.loads(read_text(path))
    except (OSError, tomllib.TOMLDecodeError, UnicodeError) as exc:
        report.error(f"{ANCHOR_REL} 无法解析：{exc}")
        return None
    if anchor.get("schema_version") != 1:
        report.error(f"{ANCHOR_REL} schema_version 必须为 1")
    for section in ("authority", "current_task", "gates", "forbidden"):
        if not isinstance(anchor.get(section), dict):
            report.error(f"{ANCHOR_REL} 缺少 [{section}] 段")
    return anchor


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_acceptance(task: dict[str, Any], blockers: list[Any]) -> list[str]:
    """校验三层验收契约（ADR-0006），返回错误信息列表。"""
    errors: list[str] = []
    acceptance = task.get("acceptance")
    if not isinstance(acceptance, dict):
        return ["current_task.acceptance 未配置（需要 schema_version=1 的三层验收契约）"]
    schema_version = acceptance.get("schema_version")
    if type(schema_version) is not int or schema_version != ACCEPTANCE_SCHEMA_VERSION:
        errors.append(f"current_task.acceptance.schema_version 必须为 {ACCEPTANCE_SCHEMA_VERSION}")

    task_required = acceptance.get("task_acceptance_required")
    product_required = acceptance.get("product_metrics_required")
    if type(task_required) is not bool:
        errors.append("current_task.acceptance.task_acceptance_required 必须是布尔值")
        task_required = None
    if type(product_required) is not bool:
        errors.append("current_task.acceptance.product_metrics_required 必须是布尔值")
        product_required = None

    task_checks = acceptance.get("task_checks")
    if not isinstance(task_checks, list):
        errors.append("current_task.acceptance.task_checks 必须是数组")
        task_checks = []
    if task_required is True and not task_checks:
        errors.append("task_acceptance_required=true 时 task_checks 不能为空")
    if task_required is False:
        if task_checks:
            errors.append("task_acceptance_required=false 时 task_checks 必须为空")
        if not _nonempty_str(acceptance.get("task_acceptance_not_applicable_reason")):
            errors.append(
                "task_acceptance_required=false 时 task_acceptance_not_applicable_reason 必须是非空字符串"
            )
    seen_checks: set[str] = set()
    for index, item in enumerate(task_checks, start=1):
        prefix = f"current_task.acceptance.task_checks[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} 必须是对象")
            continue
        check_id = item.get("id")
        if not _nonempty_str(check_id):
            errors.append(f"{prefix}.id 必须是非空字符串")
        else:
            normalized = check_id.strip()
            if normalized in seen_checks:
                errors.append(f"{prefix}.id 重复：{normalized}")
            seen_checks.add(normalized)
        for key in ("command", "expected"):
            if not _nonempty_str(item.get(key)):
                errors.append(f"{prefix}.{key} 必须是非空字符串")

    metrics = acceptance.get("metrics", [])
    if not isinstance(metrics, list):
        errors.append("current_task.acceptance.metrics 必须是数组")
        metrics = []
    seen_metrics: set[str] = set()
    for index, item in enumerate(metrics, start=1):
        prefix = f"current_task.acceptance.metrics[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} 必须是对象")
            continue
        metric_id = item.get("id")
        if not _nonempty_str(metric_id):
            errors.append(f"{prefix}.id 必须是非空字符串")
        else:
            normalized = metric_id.strip()
            if normalized in seen_metrics:
                errors.append(f"{prefix}.id 重复：{normalized}")
            seen_metrics.add(normalized)
        for key in ("name", "source", "method", "target"):
            if not _nonempty_str(item.get(key)):
                errors.append(f"{prefix}.{key} 必须是非空字符串")

    if product_required is True:
        if not metrics:
            errors.append("product_metrics_required=true 时 metrics 不能为空")
        open_blockers: list[str] = []
        if isinstance(blockers, list):
            for blocker in blockers:
                if isinstance(blocker, dict) and blocker.get("status") == "open":
                    open_blockers.append(str(blocker.get("id") or "?").strip())
        if open_blockers:
            errors.append(
                "存在 open blocker（" + ", ".join(open_blockers)
                + "）时 product_metrics_required 不能为 true"
            )
    elif product_required is False:
        if metrics:
            errors.append("product_metrics_required=false 时 metrics 必须为空")
        if not _nonempty_str(acceptance.get("product_metrics_not_applicable_reason")):
            errors.append(
                "product_metrics_required=false 时 product_metrics_not_applicable_reason 必须是非空字符串"
            )
    return errors


def validate_anchor(anchor: dict[str, Any], report: CheckReport) -> None:
    authority = anchor.get("authority", {})
    for key in ("plan", "design_package", "schema", "dictionary", "decision_log"):
        rel = authority.get(key, "")
        if not isinstance(rel, str) or not rel:
            report.error(f"authority.{key} 未配置")
            continue
        if not safe_rel(rel) or not (ROOT / rel).is_file():
            report.error(f"authority.{key} 指向的文件不存在：{rel}")

    task = anchor.get("current_task", {})
    for key in ("id", "title", "kind"):
        if not isinstance(task.get(key), str) or not task.get(key, "").strip():
            report.error(f"current_task.{key} 未配置")
    patterns = task.get("allowed_paths")
    if not isinstance(patterns, list) or not patterns:
        report.error("current_task.allowed_paths 必须是非空列表")
    else:
        for pattern in patterns:
            if not isinstance(pattern, str) or not pattern.strip():
                report.error("current_task.allowed_paths 含空值")
                continue
            pattern = pattern.replace("\\", "/")
            if pattern in {"*", "**", "/*", "/**", "*/*", "**/*", "**/**"}:
                report.error(f"current_task.allowed_paths 不允许全开放模式：{pattern}")
            if pattern.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", pattern) or ".." in pattern.split("/"):
                report.error(f"current_task.allowed_paths 必须是仓库内相对路径：{pattern}")
    if isinstance(task, dict):
        for message in validate_acceptance(task, anchor.get("blockers", [])):
            report.error(message)

    gates = anchor.get("gates", {})
    for key in (
        "order", "work_items", "d2_table_count", "d2_expected_tables",
        "trace_pages", "d6_index", "d6_requires_start_passed",
        "d6_requires_pass_passed", "d7_requires_pass_passed",
        "w_requires_pass_passed", "active_statuses", "approved_status",
    ):
        if key not in gates:
            report.error(f"gates.{key} 未配置")
    for key in ("d6_index",):
        rel = gates.get(key, "")
        if isinstance(rel, str) and rel and not safe_rel(rel):
            report.error(f"gates.{key} 必须是仓库内相对路径")

    blockers = anchor.get("blockers", [])
    if not isinstance(blockers, list):
        report.error("blockers 必须是 [[blockers]] 数组")
        return
    valid_targets = set(gates.get("order", [])) | set(gates.get("work_items", []))
    seen_ids: set[str] = set()
    for index, blocker in enumerate(blockers, start=1):
        if not isinstance(blocker, dict):
            report.error(f"blockers[{index}] 结构错误")
            continue
        blocker_id = str(blocker.get("id", "")).strip()
        if not blocker_id:
            report.error(f"blockers[{index}] 缺少 id")
        elif blocker_id in seen_ids:
            report.error(f"blockers 重复 id：{blocker_id}")
        seen_ids.add(blocker_id)
        status = blocker.get("status")
        if status not in VALID_BLOCKER_STATUSES:
            report.error(f"blocker {blocker_id} 状态非法：{status}")
        blocks = blocker.get("blocks", [])
        if not isinstance(blocks, list) or not blocks:
            report.error(f"blocker {blocker_id} 必须列出 blocks")
        else:
            for target in blocks:
                if target not in valid_targets:
                    report.error(f"blocker {blocker_id} 指向未知交付物：{target}")


def validate_schema(anchor: dict[str, Any], report: CheckReport) -> dict[str, set[str]]:
    authority = anchor.get("authority", {})
    schema_rel = authority.get("schema", "")
    schema_path = ROOT / schema_rel if isinstance(schema_rel, str) and schema_rel else None
    if schema_path is None or not schema_path.is_file():
        report.error(f"缺少 DBML：{schema_rel}")
        return {}
    tables = parse_dbml_tables(read_text(schema_path))
    gates = anchor.get("gates", {})
    expected = set(gates.get("d2_expected_tables", []))
    expected_count = gates.get("d2_table_count")
    if len(tables) != expected_count:
        report.error(f"DBML 表数量 {len(tables)} 与门禁要求 {expected_count} 不一致")
    missing = sorted(expected - set(tables))
    unexpected = sorted(set(tables) - expected)
    if missing:
        report.error(f"DBML 缺少表：{', '.join(missing)}")
    if unexpected:
        report.error(f"DBML 出现未登记表：{', '.join(unexpected)}")
    for table, columns in sorted(tables.items()):
        if not columns:
            report.error(f"DBML 表 {table} 没有解析到任何列")
    return tables


def validate_deliverables(
    rows: list[dict[str, str]], anchor: dict[str, Any], report: CheckReport
) -> dict[str, dict[str, str]]:
    if not rows:
        return {}
    gates = anchor.get("gates", {})
    required_ids = list(gates.get("order", [])) + list(gates.get("work_items", []))
    allowed_statuses = VALID_NOT_STARTED | set(gates.get("active_statuses", []))
    active = set(gates.get("active_statuses", []))
    by_id: dict[str, dict[str, str]] = {}

    for line_no, row in enumerate(rows, start=2):
        item_id = row["id"]
        if not item_id:
            report.error(f"DELIVERABLES.csv:{line_no} 缺少 id")
            continue
        if item_id in by_id:
            report.error(f"DELIVERABLES.csv:{line_no} 重复 id：{item_id}")
            continue
        by_id[item_id] = row
        if item_id not in required_ids:
            report.error(f"DELIVERABLES.csv:{line_no} 未登记交付物：{item_id}")
        if row["kind"] not in {"design", "delivery"}:
            report.error(f"{item_id} kind 非法：{row['kind']}")
        status = row["status"]
        if status not in allowed_statuses:
            report.error(f"{item_id} 状态非法：{status}")
            continue
        if not row["title"]:
            report.error(f"{item_id} 缺少 title")

        artifacts = split_refs(row["artifact"])
        if status in active:
            if not artifacts:
                report.error(f"{item_id} 状态为 {status}，但未登记产物 artifact")
            for artifact in artifacts:
                if not safe_rel(artifact):
                    report.error(f"{item_id} 产物路径必须是仓库内相对路径：{artifact}")
                elif not (ROOT / artifact).is_file():
                    report.error(f"{item_id} 状态为 {status}，但产物不存在：{artifact}")

        if status == gates.get("approved_status", "passed"):
            approver = row["approver"].strip()
            if not approver:
                report.error(f"{item_id} 标 passed 但缺少 approver")
            elif approver.lower() in AI_APPROVERS:
                report.error(f"{item_id} 标 passed 但 approver 是 AI/代理（{approver}），必须由用户或指定评审人批准")
            if not row["approved_at"]:
                report.error(f"{item_id} 标 passed 但缺少 approved_at（YYYY-MM-DD）")
            else:
                try:
                    date.fromisoformat(row["approved_at"])
                except ValueError:
                    report.error(f"{item_id} approved_at 不是 YYYY-MM-DD：{row['approved_at']}")
            evidence_refs = split_refs(row["evidence"])
            if not evidence_refs:
                report.error(f"{item_id} 标 passed 但缺少 evidence")
            for evidence in evidence_refs:
                if not safe_rel(evidence):
                    report.error(f"{item_id} evidence 路径必须是仓库内相对路径：{evidence}")
                elif not (ROOT / evidence).is_file():
                    report.error(f"{item_id} 标 passed 但证据文件不存在：{evidence}")

    for item_id in required_ids:
        if item_id not in by_id:
            report.error(f"DELIVERABLES.csv 缺少必需交付物行：{item_id}")
    return by_id


def validate_approval_ledger(
    ledger: Any, ledger_path: Path, report: CheckReport
) -> dict[str, dict[str, Any]]:
    if not isinstance(ledger, dict):
        report.error(f"外部批准记录必须是 JSON 对象：{ledger_path}")
        return {}
    if ledger.get("schema_version") != 1:
        report.error(f"外部批准记录 schema_version 必须为 1：{ledger_path}")
    records = ledger.get("approvals")
    if not isinstance(records, list):
        report.error(f"外部批准记录 approvals 必须是数组：{ledger_path}")
        return {}
    latest: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            report.error(f"外部批准记录 approvals[{index}] 结构错误")
            continue
        approval_id = str(record.get("approval_id", "")).strip()
        item_id = str(record.get("item_id", "")).strip()
        status = str(record.get("status", "")).strip()
        approver = str(record.get("approver", "")).strip()
        approved_at = str(record.get("approved_at", "")).strip()
        if not approval_id:
            report.error(f"外部批准记录 approvals[{index}] 缺少 approval_id")
        elif approval_id in seen_ids:
            report.error(f"外部批准记录重复 approval_id：{approval_id}")
        seen_ids.add(approval_id)
        if not item_id:
            report.error(f"外部批准记录 approvals[{index}] 缺少 item_id")
        if status not in VALID_APPROVAL_STATUSES:
            report.error(f"外部批准记录 {approval_id or index} 状态非法：{status}")
        if not approver:
            report.error(f"外部批准记录 {approval_id or index} 缺少 approver")
        elif approver.lower() in AI_APPROVERS:
            report.error(
                f"外部批准记录 {approval_id or index} 的 approver 是 AI/代理（{approver}），拒绝"
            )
        if not approved_at:
            report.error(f"外部批准记录 {approval_id or index} 缺少 approved_at")
        else:
            try:
                date.fromisoformat(approved_at)
            except ValueError:
                report.error(
                    f"外部批准记录 {approval_id or index} approved_at 不是 YYYY-MM-DD：{approved_at}"
                )
        for field in ("artifact_hashes", "evidence_hashes"):
            mapping = record.get(field)
            if not isinstance(mapping, dict) or not mapping:
                report.error(f"外部批准记录 {approval_id or index} 缺少非空 {field}")
                continue
            for rel, digest in mapping.items():
                if not isinstance(rel, str) or not safe_rel(rel):
                    report.error(
                        f"外部批准记录 {approval_id or index} 的 {field} 路径非法：{rel!r}"
                    )
                if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest.lower()):
                    report.error(
                        f"外部批准记录 {approval_id or index} 的 {field}[{rel}] 不是 SHA-256"
                    )
        # 同一 item_id 允许多条历史记录；按文件顺序以最后一条为准（追加新批准，不覆盖历史）。
        if item_id and status in VALID_APPROVAL_STATUSES:
            latest[item_id] = record
    return latest


def validate_external_approvals(
    by_id: dict[str, dict[str, str]],
    anchor: dict[str, Any],
    report: CheckReport,
    skip_external_approval: bool,
) -> None:
    approved = anchor.get("gates", {}).get("approved_status", "passed")
    passed_ids = sorted(
        item_id for item_id, row in by_id.items() if row.get("status") == approved
    )
    if not passed_ids:
        return
    if skip_external_approval:
        report.warn(
            "已显式跳过工作区外人工批准记录校验（仅限 CI；必须由远端人工 PR 审阅兜底）"
        )
        return

    ledger_path = approval_dir_path() / APPROVAL_LEDGER_NAME
    if not ledger_path.is_file():
        report.error(
            f"存在 passed 交付物但找不到工作区外批准记录：{ledger_path}；"
            "请由人类运行 tools/record_approval.py 写入"
        )
        return
    try:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        report.error(f"读取工作区外批准记录失败：{ledger_path}：{exc}")
        return
    latest = validate_approval_ledger(ledger, ledger_path, report)

    for item_id in passed_ids:
        row = by_id[item_id]
        record = latest.get(item_id)
        if record is None:
            report.error(f"{item_id} 标 {approved} 但工作区外批准记录中没有该交付物：{ledger_path}")
            continue
        if str(record.get("status", "")).strip() != approved:
            report.error(
                f"{item_id} 最新外部批准记录状态为 {record.get('status')!r}，不是 {approved}"
            )
            continue
        if str(record.get("approver", "")).strip() != row["approver"]:
            report.error(
                f"{item_id} 的 DELIVERABLES.csv approver（{row['approver']}）"
                f"与外部批准记录（{record.get('approver')}）不一致"
            )
        if str(record.get("approved_at", "")).strip() != row["approved_at"]:
            report.error(
                f"{item_id} 的 DELIVERABLES.csv approved_at（{row['approved_at']}）"
                f"与外部批准记录（{record.get('approved_at')}）不一致"
            )

        def compare_hashes(
            label: str, paths: list[str], mapping: Any
        ) -> None:
            if not isinstance(mapping, dict):
                report.error(f"{item_id} 外部批准记录缺少 {label}哈希映射")
                return
            recorded = {
                str(path).replace("\\", "/"): str(digest).lower()
                for path, digest in mapping.items()
                if isinstance(path, str) and isinstance(digest, str)
            }
            expected = set(paths)
            present = set(recorded)
            for path in sorted(expected - present):
                report.error(f"{item_id} 外部批准记录缺少{label}哈希：{path}")
            for path in sorted(present - expected):
                report.error(f"{item_id} 外部批准记录包含未登记的{label}：{path}")
            for path in sorted(expected & present):
                target = ROOT / path
                if not target.is_file():
                    report.error(f"{item_id} 外部批准记录中的{label}不存在：{path}")
                    continue
                actual = sha256_file(target)
                if actual != recorded[path]:
                    report.error(
                        f"{item_id} 的{label}哈希与外部批准记录不一致（批准后被修改）：{path}"
                    )

        compare_hashes("产物", split_refs(row["artifact"]), record.get("artifact_hashes"))
        compare_hashes("证据", split_refs(row["evidence"]), record.get("evidence_hashes"))


def validate_gate_dependencies(
    by_id: dict[str, dict[str, str]], anchor: dict[str, Any], report: CheckReport
) -> None:
    gates = anchor.get("gates", {})
    active = set(gates.get("active_statuses", []))
    approved = gates.get("approved_status", "passed")

    def status(item_id: str) -> str:
        return by_id.get(item_id, {}).get("status", "")

    def require(item_id: str, deps: list[str], when: set[str]) -> None:
        current = status(item_id)
        if current in when:
            missing = [dep for dep in deps if status(dep) != approved]
            if missing:
                report.error(
                    f"门禁依赖不满足：{item_id} 当前 {current}，但上游未 passed：{', '.join(missing)}"
                )

    require("D-6", gates.get("d6_requires_start_passed", []), active)
    require("D-6", gates.get("d6_requires_pass_passed", []), {approved})
    require("D-7", gates.get("d7_requires_pass_passed", []), active)
    not_started = VALID_NOT_STARTED
    for item_id in gates.get("work_items", []):
        if status(item_id) not in not_started:
            require(item_id, gates.get("w_requires_pass_passed", []), active)

    for blocker in anchor.get("blockers", []):
        if not isinstance(blocker, dict) or blocker.get("status") != "open":
            continue
        blocker_id = blocker.get("id", "?")
        for target in blocker.get("blocks", []):
            current = status(target)
            if target.startswith("W-"):
                if current not in VALID_NOT_STARTED:
                    report.error(
                        f"open blocker {blocker_id} 阻止 {target} 开始，但 {target} 当前状态为 {current}"
                    )
            elif current == approved:
                report.error(
                    f"open blocker {blocker_id} 阻止 {target} 通过，但 {target} 已标 passed"
                )


def validate_trace(
    rows: list[dict[str, str]],
    anchor: dict[str, Any],
    tables: dict[str, set[str]],
    by_id: dict[str, dict[str, str]],
    report: CheckReport,
) -> None:
    if not rows:
        return
    gates = anchor.get("gates", {})
    allowed_pages = set(gates.get("trace_pages", []))
    seen_ids: set[str] = set()
    for line_no, row in enumerate(rows, start=2):
        trace_id = row["trace_id"]
        if not trace_id:
            report.error(f"TRACEABILITY.csv:{line_no} 缺少 trace_id")
        elif trace_id in seen_ids:
            report.error(f"TRACEABILITY.csv:{line_no} 重复 trace_id：{trace_id}")
        seen_ids.add(trace_id)
        page_id = row["page_id"]
        if page_id not in allowed_pages:
            report.error(f"TRACEABILITY.csv:{line_no} page_id 未登记：{page_id}")
        status = row["status"]
        if status not in VALID_TRACE_STATUSES:
            report.error(f"TRACEABILITY.csv:{line_no} 状态非法：{status}")
        table = row["table_name"]
        field = row["field_name"]
        if bool(table) != bool(field):
            report.error(f"TRACEABILITY.csv:{line_no} table_name 与 field_name 必须同时填写或同时为空")
        elif table:
            if table not in tables:
                report.error(f"TRACEABILITY.csv:{line_no} 表不存在于 DBML：{table}")
            elif field not in tables[table]:
                report.error(f"TRACEABILITY.csv:{line_no} 字段不存在于 DBML：{table}.{field}")
        if status in {"bound", "verified"} and not (table and field):
            report.error(f"TRACEABILITY.csv:{line_no} 状态 {status} 必须绑定 DBML 的 表.字段")

    if by_id.get("D-2", {}).get("status") == "passed":
        dictionary_rel = anchor.get("authority", {}).get("dictionary", "")
        dictionary_path = ROOT / dictionary_rel
        if not dictionary_path.is_file():
            report.error(f"D-2 已 passed，但数据字典不存在：{dictionary_rel}")
        else:
            dictionary_text = read_text(dictionary_path)
            missing = [table for table in sorted(tables) if table not in dictionary_text]
            if missing:
                report.error(f"D-2 已 passed，但数据字典缺少表名：{', '.join(missing)}")

    if by_id.get("D-6", {}).get("status") != "passed":
        return

    for page in gates.get("trace_pages", []):
        page_rows = [row for row in rows if row["page_id"] == page]
        if not page_rows:
            report.error(f"D-6 已 passed，但追溯表没有页面 {page} 的行")
            continue
        not_verified = [row["trace_id"] for row in page_rows if row["status"] != "verified"]
        if not_verified:
            report.error(
                f"D-6 已 passed，但页面 {page} 仍有未 verified 行：{', '.join(not_verified[:5])}"
            )
        if not any(row["status"] == "verified" for row in page_rows):
            report.error(f"D-6 已 passed，但页面 {page} 没有 verified 绑定")

    index_rel = gates.get("d6_index", "")
    index_path = ROOT / index_rel
    if not index_path.is_file():
        report.error(f"D-6 已 passed，但原型入口不存在：{index_rel}")
    markers = anchor.get("forbidden", {}).get("d6_runtime_markers", [])
    d6_dir = index_path.parent
    if d6_dir.is_dir():
        for path in sorted(d6_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".html", ".htm", ".css", ".js"}:
                continue
            content = read_text(path).lower()
            for marker in markers:
                if str(marker).lower() in content:
                    report.error(f"D-6 必须为纯静态原型，但 {as_rel(path)} 含禁用运行时标记：{marker}")

def scan_forbidden(
    anchor: dict[str, Any], staged_paths: list[str], report: CheckReport
) -> None:
    forbidden = anchor.get("forbidden", {})
    banned_deps = {
        str(dep).strip().lower()
        for dep in forbidden.get("python_dependencies", [])
        if str(dep).strip()
    }
    for dirpath, dirnames, filenames in os.walk(ROOT):
        current = Path(dirpath)
        dirnames[:] = [
            name for name in dirnames
            if name not in {".git", "scratch", ".obsidian", ".venv", "venv"}
        ]
        if "node_modules" in dirnames:
            report.error(f"发现禁止的 Node 依赖目录：{as_rel(current / 'node_modules')}")
            dirnames.remove("node_modules")
        for filename in filenames:
            path = current / filename
            rel = as_rel(path)
            if filename in BANNED_MANIFEST_NAMES:
                report.error(f"发现禁止的前端/Node 构建文件：{rel}")
            elif filename.endswith(".txt") and filename.startswith("requirements"):
                for line in read_text(path).splitlines():
                    stripped = line.strip()
                    if not stripped or stripped.startswith(("#", "-", "--")):
                        continue
                    match = re.match(r"^([A-Za-z0-9_.-]+)", stripped)
                    if match and match.group(1).lower() in banned_deps:
                        report.error(f"{rel} 含 S1 禁止依赖：{match.group(1)}")
            elif filename == "pyproject.toml":
                content = read_text(path).lower()
                for dep in sorted(banned_deps):
                    if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(dep)}(?![A-Za-z0-9_-])", content):
                        report.error(f"{rel} 含 S1 禁止依赖：{dep}")

    for rel in staged_paths:
        if Path(rel).name in BANNED_MANIFEST_NAMES:
            report.error(f"暂存区含禁止的 Node 构建文件：{rel}")
        if "node_modules" in rel.replace("\\", "/").split("/"):
            report.error(f"暂存区含禁止的 node_modules：{rel}")


def git_output(args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def staged_paths(report: CheckReport) -> list[str]:
    result = git_output(["diff", "--cached", "--name-only", "-z"])
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        report.error(f"无法读取 git 暂存区：{message}")
        return []
    return [p for p in result.stdout.decode("utf-8", errors="replace").split("\0") if p]


def check_staged_scope(anchor: dict[str, Any], paths: list[str], report: CheckReport) -> None:
    if not paths:
        report.warn("暂存区为空：没有可提交的变更")
        return
    head = git_output(["rev-parse", "--verify", "--quiet", "HEAD"])
    if head.returncode != 0:
        report.warn("没有 HEAD：本次视为首次基线提交，仅做结构/禁止项检查，不做当前任务路径范围检查")
        return
    raw = git_output(["show", "HEAD:" + ANCHOR_REL])
    if raw.returncode != 0:
        report.error(f"HEAD 中找不到 {ANCHOR_REL}，无法判定当前任务范围")
        return
    try:
        head_anchor = tomllib.loads(raw.stdout.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeError) as exc:
        report.error(f"HEAD 中的 {ANCHOR_REL} 无法解析：{exc}")
        return
    task = head_anchor.get("current_task", {})
    allowed = task.get("allowed_paths", [])
    task_id = task.get("id", "?")
    for path in paths:
        normalized = path.replace("\\", "/")
        if normalized.startswith("计划锚/"):
            continue
        if not path_allowed(normalized, allowed):
            report.error(
                f"暂存路径越出当前任务 {task_id} 的 allowed_paths：{normalized}"
                f"（允许：{', '.join(map(str, allowed))}）"
            )


def check_diff_scope(diff_base: str, report: CheckReport) -> None:
    """服务端范围检查：按 base 提交里的锚校验 base...HEAD 的变更路径。

    使用 base 而不是 HEAD 的锚，防止同一个 PR 先扩大 allowed_paths、再夹带越界文件。
    与本地 pre-commit 一致：计划锚目录本身不在此项范围检查内（改锚仍须按协议再审）。
    """
    if not diff_base or diff_base.startswith("-"):
        report.error(f"--diff-base 非法：{diff_base!r}")
        return
    resolved = git_output(
        ["rev-parse", "--verify", "--quiet", "--end-of-options", f"{diff_base}^{{commit}}"]
    )
    if resolved.returncode != 0:
        message = resolved.stderr.decode("utf-8", errors="replace").strip()
        report.error(f"无法解析 --diff-base 提交 {diff_base}：{message or '未知错误'}")
        return
    base_commit = resolved.stdout.decode("utf-8", errors="replace").strip()

    changed = git_output(
        ["diff", "--name-only", "--no-renames", "-z", f"{base_commit}...HEAD"]
    )
    if changed.returncode != 0:
        message = changed.stderr.decode("utf-8", errors="replace").strip()
        report.error(f"无法读取相对 {diff_base} 的变更：{message}")
        return
    paths = [
        path
        for path in changed.stdout.decode("utf-8", errors="replace").split("\0")
        if path
    ]
    if not paths:
        report.warn(f"相对 {diff_base} 没有变更")
        return

    raw_anchor = git_output(["show", f"{base_commit}:{ANCHOR_REL}"])
    if raw_anchor.returncode != 0:
        message = raw_anchor.stderr.decode("utf-8", errors="replace").strip()
        report.error(f"base 提交 {diff_base} 中找不到或无法读取 {ANCHOR_REL}：{message}")
        return
    try:
        base_anchor = tomllib.loads(raw_anchor.stdout.decode("utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeError) as exc:
        report.error(f"base 提交 {diff_base} 中的 {ANCHOR_REL} 无法解析：{exc}")
        return
    task = base_anchor.get("current_task", {})
    allowed = task.get("allowed_paths", [])
    if not isinstance(allowed, list) or not allowed:
        report.error(f"base 提交 {diff_base} 中的 current_task.allowed_paths 缺失或为空")
        return
    task_id = task.get("id", "?")
    for path in paths:
        normalized = path.replace("\\", "/")
        if normalized.startswith("计划锚/"):
            continue
        if not path_allowed(normalized, allowed):
            report.error(
                f"服务端范围检查失败：{normalized} 越出 base 提交当前任务 {task_id} 的 allowed_paths"
                f"（允许：{', '.join(map(str, allowed))}）"
            )

    try:
        head_anchor = tomllib.loads((ROOT / ANCHOR_REL).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeError) as exc:
        report.error(f"HEAD 中的 {ANCHOR_REL} 无法解析：{exc}")
    else:
        check_anchor_transition(base_anchor, head_anchor, report)
    check_evidence_append_only(base_commit, report)


def check_anchor_transition(
    base_anchor: dict[str, Any],
    head_anchor: dict[str, Any],
    report: CheckReport,
) -> None:
    """base→head 反削弱：同一任务不得放宽路径、删除完成条件或弱化门禁。

    跨任务切换本身是合法流程，但必须由人类评审锚变更；这里发出 warning 提醒，
    不把“切换任务”误当成“意图已获批准”。
    """
    base_task = base_anchor.get("current_task", {})
    head_task = head_anchor.get("current_task", {})
    if not isinstance(base_task, dict) or not isinstance(head_task, dict):
        report.error("base/head current_task 结构错误")
        return
    base_id = str(base_task.get("id", "")).strip()
    head_id = str(head_task.get("id", "")).strip()
    if base_id != head_id:
        report.warn(
            f"任务锚从 {base_id or '?'} 切换为 {head_id or '?'}："
            "任务切换与范围变化必须由人类按锚变更协议评审，CI 不视为已批准"
        )
        return

    for key, label in (
        ("done_when", "完成条件 done_when"),
        ("acceptance", "三层验收契约 acceptance"),
    ):
        if base_task.get(key) != head_task.get(key):
            report.error(
                f"同一任务 {base_id} 不得在 PR 中修改{label}；如需变更请切换任务并走人工锚变更"
            )

    for key, label in (
        ("gates", "门禁配置 gates"),
        ("forbidden", "禁止项 forbidden"),
        ("authority", "唯一权威 authority"),
    ):
        if base_anchor.get(key) != head_anchor.get(key):
            report.error(
                f"同一任务 {base_id} 不得在 PR 中修改{label}；如需变更请切换任务并走人工锚变更"
            )

    base_patterns = base_task.get("allowed_paths", [])
    head_patterns = head_task.get("allowed_paths", [])
    if not isinstance(base_patterns, list) or not isinstance(head_patterns, list):
        report.error("current_task.allowed_paths 必须是列表")
    else:
        for pattern in head_patterns:
            if not isinstance(pattern, str) or not any(
                pattern_covers(base_pattern, pattern) for base_pattern in base_patterns
            ):
                report.error(
                    f"同一任务 {base_id} 不得放宽 allowed_paths：新增/扩大模式 {pattern!r}"
                    " 未被 base 的 allowed_paths 覆盖"
                )

    base_blockers = base_anchor.get("blockers", [])
    head_blockers = head_anchor.get("blockers", [])
    if isinstance(base_blockers, list) and isinstance(head_blockers, list):
        head_by_id = {
            str(item.get("id", "")).strip(): item
            for item in head_blockers
            if isinstance(item, dict)
        }
        for blocker in base_blockers:
            if not isinstance(blocker, dict) or blocker.get("status") != "open":
                continue
            blocker_id = str(blocker.get("id", "")).strip()
            head_blocker = head_by_id.get(blocker_id)
            if head_blocker is None or head_blocker.get("status") != "open":
                report.error(
                    f"同一任务 {base_id} 不得移除或关闭 base 中 open 的 blocker：{blocker_id}"
                )


def check_evidence_append_only(base_commit: str, report: CheckReport) -> None:
    """既有证据文件只允许追加，禁止删除、改写或重命名。"""
    changed = git_output(
        [
            "diff",
            "--name-status",
            "--no-renames",
            "-z",
            f"{base_commit}...HEAD",
            "--",
            EVIDENCE_REL,
        ]
    )
    if changed.returncode != 0:
        message = changed.stderr.decode("utf-8", errors="replace").strip()
        report.error(f"无法读取证据文件变更：{message}")
        return
    parts = [
        part
        for part in changed.stdout.decode("utf-8", errors="replace").split("\0")
        if part
    ]
    for index in range(0, len(parts) - 1, 2):
        status = parts[index]
        rel = parts[index + 1].replace("\\", "/")
        if not rel.startswith(EVIDENCE_REL + "/"):
            continue
        if status.startswith("A"):
            continue
        if status.startswith("M"):
            base_raw = git_output(["show", f"{base_commit}:{rel}"])
            if base_raw.returncode != 0:
                report.error(f"无法读取 base 中的既有证据：{rel}")
                continue
            head_path = ROOT / rel
            if not head_path.is_file():
                report.error(f"既有证据被删除或不是普通文件：{rel}")
                continue
            if not head_path.read_bytes().startswith(base_raw.stdout):
                report.error(
                    f"既有证据只允许追加，禁止改写已有内容：{rel}"
                )
            continue
        report.error(f"既有证据只允许新增或追加，禁止 {status} 操作：{rel}")


def run_checks(
    staged: bool,
    diff_base: str | None = None,
    skip_external_approval: bool = False,
) -> CheckReport:
    report = CheckReport()
    anchor = load_anchor(report)
    if anchor is None:
        return report

    validate_anchor(anchor, report)
    tables = validate_schema(anchor, report)
    deliverable_rows = read_csv_rows(DELIVERABLES_REL, DELIVERABLES_FIELDS, report)
    trace_rows = read_csv_rows(TRACE_REL, TRACE_FIELDS, report)
    by_id = validate_deliverables(deliverable_rows, anchor, report)
    validate_external_approvals(by_id, anchor, report, skip_external_approval)
    validate_gate_dependencies(by_id, anchor, report)
    validate_trace(trace_rows, anchor, tables, by_id, report)

    paths: list[str] = []
    if staged:
        paths = staged_paths(report)
        check_staged_scope(anchor, paths, report)
    if diff_base is not None:
        check_diff_scope(diff_base, report)
    scan_forbidden(anchor, paths, report)
    return report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="S1 计划锚门禁检查")
    parser.add_argument("--staged", action="store_true", help="按 pre-commit 语义检查暂存区与当前任务路径范围")
    parser.add_argument(
        "--diff-base",
        metavar="REF",
        help="服务端 CI 语义：额外按 REF 提交中的锚检查 REF...HEAD 的变更路径范围",
    )
    parser.add_argument(
        "--skip-external-approval",
        action="store_true",
        help="仅限 CI：跳过工作区外人工批准记录校验（由远端人工 PR 审阅兜底）",
    )
    args = parser.parse_args(argv)
    try:
        report = run_checks(args.staged, args.diff_base, args.skip_external_approval)
    except Exception as exc:  # 兜底：脚本自身崩溃也必须阻断提交
        print(f"计划锚检查异常（已阻断）：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    for warning in report.warnings:
        print(f"[WARN] {warning}")
    if report.errors:
        print(f"计划锚检查失败：{len(report.errors)} 项")
        for error in report.errors:
            print(f"  [ERROR] {error}")
        return 1

    task = ""
    try:
        anchor = tomllib.loads(read_text(ROOT / ANCHOR_REL))
        current = anchor.get("current_task", {})
        task = f"当前任务 {current.get('id', '?')}（{current.get('title', '')}）"
    except Exception:
        pass
    mode = ""
    if args.staged:
        mode = "（staged）"
    if args.diff_base:
        mode = f"（diff-base {args.diff_base}）"
    if args.skip_external_approval:
        mode += "（已跳过工作区外批准记录，CI 模式）"
    print(f"计划锚检查通过{mode}。{task}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
