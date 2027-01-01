#!/usr/bin/env python3
"""check_plan_anchor.py 三层验收契约校验的离线测试。"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import check_plan_anchor as cpa  # noqa: E402


def make_acceptance(**overrides):
    value = {
        "schema_version": 1,
        "task_acceptance_required": True,
        "product_metrics_required": False,
        "product_metrics_not_applicable_reason": "不适用原因",
        "task_checks": [
            {"id": "unit-tests", "command": "python -m unittest", "expected": "通过"}
        ],
        "metrics": [],
    }
    value.update(overrides)
    return value


def make_task(**overrides):
    task = {"acceptance": make_acceptance()}
    task.update(overrides)
    return task


class ValidateAcceptanceTests(unittest.TestCase):
    def test_valid_current_style(self):
        self.assertEqual(cpa.validate_acceptance(make_task(), []), [])

    def test_missing_acceptance_rejected(self):
        errors = cpa.validate_acceptance({}, [])
        self.assertTrue(any("acceptance" in e for e in errors), errors)

    def test_bool_or_wrong_schema_version_rejected(self):
        errors = cpa.validate_acceptance(make_task(acceptance=make_acceptance(schema_version=True)), [])
        self.assertTrue(any("schema_version" in e for e in errors), errors)
        errors = cpa.validate_acceptance(make_task(acceptance=make_acceptance(schema_version=2)), [])
        self.assertTrue(any("schema_version" in e for e in errors), errors)

    def test_required_flags_must_be_bool(self):
        errors = cpa.validate_acceptance(
            make_task(acceptance=make_acceptance(task_acceptance_required="true")), []
        )
        self.assertTrue(any("task_acceptance_required" in e for e in errors), errors)
        errors = cpa.validate_acceptance(
            make_task(acceptance=make_acceptance(product_metrics_required=0)), []
        )
        self.assertTrue(any("product_metrics_required" in e for e in errors), errors)

    def test_task_required_true_needs_checks(self):
        errors = cpa.validate_acceptance(make_task(acceptance=make_acceptance(task_checks=[])), [])
        self.assertTrue(any("task_checks 不能为空" in e for e in errors), errors)

    def test_task_check_fields_and_unique_ids(self):
        checks = [
            {"id": "a", "command": "cmd", "expected": "ok"},
            {"id": "a", "command": "", "expected": ""},
            "bad",
        ]
        errors = cpa.validate_acceptance(
            make_task(acceptance=make_acceptance(task_checks=checks)), []
        )
        self.assertTrue(any("id 重复" in e for e in errors), errors)
        self.assertTrue(any(".command 必须" in e for e in errors), errors)
        self.assertTrue(any(".expected 必须" in e for e in errors), errors)
        self.assertTrue(any("必须是对象" in e for e in errors), errors)

    def test_task_not_required(self):
        valid = make_acceptance(
            task_acceptance_required=False,
            task_checks=[],
            task_acceptance_not_applicable_reason="纯文案任务",
        )
        self.assertEqual(cpa.validate_acceptance(make_task(acceptance=valid), []), [])
        errors = cpa.validate_acceptance(make_task(acceptance=make_acceptance(task_acceptance_required=False, task_checks=[])), [])
        self.assertTrue(any("task_acceptance_not_applicable_reason" in e for e in errors), errors)
        with_checks = make_acceptance(task_acceptance_required=False, task_acceptance_not_applicable_reason="x")
        errors = cpa.validate_acceptance(make_task(acceptance=with_checks), [])
        self.assertTrue(any("task_checks 必须为空" in e for e in errors), errors)

    def test_product_required_with_metrics_and_no_open_blockers(self):
        acceptance = make_acceptance(
            product_metrics_required=True,
            product_metrics_not_applicable_reason="",
            metrics=[
                {
                    "id": "m1",
                    "name": "核对通过率",
                    "source": "真实样本",
                    "method": "通过/总数",
                    "target": ">=95%",
                }
            ],
        )
        self.assertEqual(
            cpa.validate_acceptance(make_task(acceptance=acceptance), [{"id": "BLK", "status": "closed"}]), []
        )

    def test_product_required_rejects_open_blocker(self):
        acceptance = make_acceptance(
            product_metrics_required=True,
            product_metrics_not_applicable_reason="",
            metrics=[
                {
                    "id": "m1",
                    "name": "n",
                    "source": "s",
                    "method": "m",
                    "target": "t",
                }
            ],
        )
        errors = cpa.validate_acceptance(
            make_task(acceptance=acceptance), [{"id": "BLK-SAMPLE-1", "status": "open"}]
        )
        self.assertTrue(any("open blocker" in e for e in errors), errors)
        self.assertTrue(any("BLK-SAMPLE-1" in e for e in errors), errors)

    def test_product_required_needs_valid_metrics(self):
        acceptance = make_acceptance(
            product_metrics_required=True,
            product_metrics_not_applicable_reason="",
            metrics=[{"id": "m1", "name": "n"}],
        )
        errors = cpa.validate_acceptance(make_task(acceptance=acceptance), [])
        for field in ("source", "method", "target"):
            self.assertTrue(any(field in e for e in errors), (field, errors))
        acceptance = make_acceptance(
            product_metrics_required=True, product_metrics_not_applicable_reason="", metrics=[]
        )
        errors = cpa.validate_acceptance(make_task(acceptance=acceptance), [])
        self.assertTrue(any("metrics 不能为空" in e for e in errors), errors)

    def test_product_not_required(self):
        self.assertEqual(cpa.validate_acceptance(make_task(), []), [])
        acceptance = make_acceptance(product_metrics_required=False, metrics=[{"id": "m1"}])
        errors = cpa.validate_acceptance(make_task(acceptance=acceptance), [])
        self.assertTrue(any("metrics 必须为空" in e for e in errors), errors)
        acceptance = make_acceptance(
            product_metrics_required=False, product_metrics_not_applicable_reason=""
        )
        errors = cpa.validate_acceptance(make_task(acceptance=acceptance), [])
        self.assertTrue(any("product_metrics_not_applicable_reason" in e for e in errors), errors)


class AnchorTransitionTests(unittest.TestCase):
    def make_anchor(self, **task_overrides):
        task = {
            "id": "T-1",
            "allowed_paths": ["tools/**", "计划锚/**"],
            "done_when": ["a", "b"],
            "acceptance": make_acceptance(),
        }
        task.update(task_overrides)
        return {
            "current_task": task,
            "gates": {"x": 1},
            "forbidden": {"y": 1},
            "authority": {"z": 1},
            "blockers": [{"id": "BLK-1", "status": "open"}],
        }

    def test_same_task_narrowing_and_unchanged_passes(self):
        base = self.make_anchor()
        head = self.make_anchor(allowed_paths=["tools/**", "计划锚/**"])
        report = cpa.CheckReport()
        cpa.check_anchor_transition(base, head, report)
        self.assertEqual(report.errors, [])

    def test_same_task_path_expansion_rejected(self):
        for pattern in ("设计/S1/**", "README.md", "tools2/**"):
            head = self.make_anchor(allowed_paths=["tools/**", "计划锚/**", pattern])
            report = cpa.CheckReport()
            cpa.check_anchor_transition(self.make_anchor(), head, report)
            self.assertTrue(any("不得放宽 allowed_paths" in e for e in report.errors), (pattern, report.errors))

    def test_same_task_removing_done_when_or_acceptance_rejected(self):
        head = self.make_anchor(done_when=["a"])
        report = cpa.CheckReport()
        cpa.check_anchor_transition(self.make_anchor(), head, report)
        self.assertTrue(any("done_when" in e for e in report.errors), report.errors)
        head = self.make_anchor(acceptance=make_acceptance(task_checks=[]))
        report = cpa.CheckReport()
        cpa.check_anchor_transition(self.make_anchor(), head, report)
        self.assertTrue(any("acceptance" in e for e in report.errors), report.errors)

    def test_same_task_closing_open_blocker_rejected(self):
        base = self.make_anchor()
        head = self.make_anchor()
        head["blockers"] = [{"id": "BLK-1", "status": "resolved"}]
        report = cpa.CheckReport()
        cpa.check_anchor_transition(base, head, report)
        self.assertTrue(any("BLK-1" in e for e in report.errors), report.errors)

    def test_task_switch_is_warning_not_silent_pass(self):
        base = self.make_anchor()
        head = self.make_anchor(id="T-2", allowed_paths=["tools/**", "设计/**"])
        report = cpa.CheckReport()
        cpa.check_anchor_transition(base, head, report)
        self.assertEqual(report.errors, [])
        self.assertTrue(any("切换" in w for w in report.warnings), report.warnings)


class EvidenceAppendOnlyTests(unittest.TestCase):
    def make_git_result(self, stdout=b"", returncode=0):
        return cpa.subprocess.CompletedProcess(args=["git"], returncode=returncode, stdout=stdout, stderr=b"")

    def test_append_only_and_new_file_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "计划锚" / "EVIDENCE" / "old.md"
            old.parent.mkdir(parents=True)
            old.write_bytes(b"first\n")
            statuses = b"M\x00\xe8\xae\xa1\xe5\x88\x92\xe9\x94\x9a/EVIDENCE/old.md\x00A\x00\xe8\xae\xa1\xe5\x88\x92\xe9\x94\x9a/EVIDENCE/new.md\x00"
            def fake_git(args):
                if args[0] == "show" and args[-1] == "BASE:计划锚/EVIDENCE/old.md":
                    return self.make_git_result(b"first\n")
                if args[0] == "diff":
                    return self.make_git_result(statuses)
                raise AssertionError(args)
            with mock.patch.object(cpa, "ROOT", root), mock.patch.object(cpa, "git_output", side_effect=fake_git):
                report = cpa.CheckReport()
                cpa.check_evidence_append_only("BASE", report)
                self.assertEqual(report.errors, [])

    def test_rewrite_and_delete_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "计划锚" / "EVIDENCE" / "old.md"
            old.parent.mkdir(parents=True)
            old.write_bytes(b"changed\n")
            statuses = b"M\x00\xe8\xae\xa1\xe5\x88\x92\xe9\x94\x9a/EVIDENCE/old.md\x00D\x00\xe8\xae\xa1\xe5\x88\x92\xe9\x94\x9a/EVIDENCE/gone.md\x00"
            def fake_git(args):
                if args[0] == "show":
                    return self.make_git_result(b"first\n")
                if args[0] == "diff":
                    return self.make_git_result(statuses)
                raise AssertionError(args)
            with mock.patch.object(cpa, "ROOT", root), mock.patch.object(cpa, "git_output", side_effect=fake_git):
                report = cpa.CheckReport()
                cpa.check_evidence_append_only("BASE", report)
                self.assertTrue(any("只允许追加" in e for e in report.errors), report.errors)
                self.assertTrue(any("禁止 D 操作" in e for e in report.errors), report.errors)


if __name__ == "__main__":
    unittest.main()
