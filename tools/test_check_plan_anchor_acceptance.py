#!/usr/bin/env python3
"""check_plan_anchor.py 三层验收契约校验的离线测试。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
