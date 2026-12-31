#!/usr/bin/env python3
"""由人类写入工作区外的人工批准记录（approvals.json）。

这不是 AI 的批准工具：记录目录默认在仓库外（D:\\caishui-approval），
DSH workspace-write 会话没有写它的权限；只有人类在正常终端运行本脚本。

使用步骤：
1. 人类先在 计划锚/DELIVERABLES.csv 中把目标交付物改到 passed，并填写
   approver、approved_at、evidence（产物与证据路径）。
2. 在仓库根目录运行：
       python tools/record_approval.py --item D-2 --approver "指定评审人" --approved-at 2027-01-01
3. 运行 python tools/check_plan_anchor.py，确认通过后再提交。
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import secrets
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from check_plan_anchor import (  # noqa: E402
    AI_APPROVERS,
    APPROVAL_DIR_ENV,
    APPROVAL_LEDGER_NAME,
    CheckReport,
    approval_dir_path,
    safe_rel,
    sha256_file,
    split_refs,
    validate_approval_ledger,
)

DELIVERABLES_PATH = ROOT / "计划锚" / "DELIVERABLES.csv"


def read_row(item_id: str) -> dict[str, str] | None:
    with DELIVERABLES_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        for raw in csv.DictReader(handle):
            if (raw.get("id") or "").strip() == item_id:
                return {key: (value or "").strip() for key, value in raw.items()}
    return None


def fail(message: str) -> int:
    print(f"拒绝写入批准记录：{message}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="写入工作区外人工批准记录（仅限人类运行）")
    parser.add_argument("--item", required=True, help="DELIVERABLES.csv 中的交付物 id，例如 D-2")
    parser.add_argument("--approver", required=True, help="人类批准人姓名或指定评审人")
    parser.add_argument("--approved-at", required=True, help="批准日期 YYYY-MM-DD")
    parser.add_argument("--approval-dir", help=f"覆盖默认目录（也可设环境变量 {APPROVAL_DIR_ENV}）")
    parser.add_argument("--notes", default="", help="可选备注")
    args = parser.parse_args(argv)

    if args.approver.strip().lower() in AI_APPROVERS:
        return fail(f"approver 是 AI/代理名称：{args.approver}；必须由人类批准")
    try:
        date.fromisoformat(args.approved_at)
    except ValueError:
        return fail(f"--approved-at 必须是 YYYY-MM-DD：{args.approved_at}")

    row = read_row(args.item)
    if row is None:
        return fail(f"DELIVERABLES.csv 没有 {args.item}")
    if row["status"] != "passed":
        return fail(
            f"{args.item} 当前状态是 {row['status']}，不是 passed；"
            "请先由人类在 DELIVERABLES.csv 中改到 passed 并填写 approver/approved_at/evidence"
        )
    if row["approver"] != args.approver:
        return fail(
            f"DELIVERABLES.csv 的 approver（{row['approver']}）与 --approver（{args.approver}）不一致"
        )
    if row["approved_at"] != args.approved_at:
        return fail(
            f"DELIVERABLES.csv 的 approved_at（{row['approved_at']}）"
            f"与 --approved-at（{args.approved_at}）不一致"
        )

    artifacts = split_refs(row["artifact"])
    evidence = split_refs(row["evidence"])
    if not artifacts:
        return fail(f"{args.item} 没有登记 artifact")
    if not evidence:
        return fail(f"{args.item} 没有登记 evidence")
    for label, paths in (("产物", artifacts), ("证据", evidence)):
        for rel in paths:
            if not safe_rel(rel):
                return fail(f"{label}路径必须是仓库内相对路径：{rel}")
            if not (ROOT / rel).is_file():
                return fail(f"{label}文件不存在：{rel}")

    ledger_dir = (
        Path(args.approval_dir).expanduser().resolve()
        if args.approval_dir
        else approval_dir_path()
    )
    ledger_path = ledger_dir / APPROVAL_LEDGER_NAME
    if ledger_path.is_file():
        try:
            ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            return fail(f"读取现有批准记录失败：{ledger_path}：{exc}")
        if not isinstance(ledger, dict) or not isinstance(ledger.get("approvals"), list):
            return fail(f"现有批准记录结构错误：{ledger_path}")
    else:
        ledger = {"schema_version": 1, "approvals": []}

    report = CheckReport()
    validate_approval_ledger(ledger, ledger_path, report)
    if report.errors:
        return fail("现有批准记录未通过结构校验：\n  - " + "\n  - ".join(report.errors))

    existing_ids = {
        str(record.get("approval_id", "")).strip()
        for record in ledger["approvals"]
        if isinstance(record, dict)
    }
    approval_id = f"{args.item}-{datetime.now().strftime('%Y%m%dT%H%M%S')}-{secrets.token_hex(3)}"
    while approval_id in existing_ids:
        approval_id = f"{args.item}-{datetime.now().strftime('%Y%m%dT%H%M%S')}-{secrets.token_hex(3)}"

    record = {
        "approval_id": approval_id,
        "item_id": args.item,
        "status": "passed",
        "approver": args.approver,
        "approved_at": args.approved_at,
        "artifact_hashes": {
            path.replace("\\", "/"): sha256_file(ROOT / path) for path in artifacts
        },
        "evidence_hashes": {
            path.replace("\\", "/"): sha256_file(ROOT / path) for path in evidence
        },
        "notes": args.notes,
    }
    ledger["approvals"].append(record)

    ledger_dir.mkdir(parents=True, exist_ok=True)
    try:
        fd, temp_name = tempfile.mkstemp(prefix=".approvals-", suffix=".tmp", dir=ledger_dir)
        os.close(fd)
        temp_path = Path(temp_name)
        temp_path.write_text(
            json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(temp_path, ledger_path)
    except OSError as exc:
        return fail(f"写入批准记录失败：{ledger_path}：{exc}")

    print(f"已写入工作区外批准记录：{ledger_path}")
    print(f"approval_id={approval_id}")
    print(f"item_id={args.item} approver={args.approver} approved_at={args.approved_at}")
    print("下一步：在仓库根目录运行 python tools/check_plan_anchor.py，确认通过后再提交。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
