#!/usr/bin/env python3
"""review_gate.py 的离线回归测试（不访问 GitHub、Docker 或 token）。"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import review_gate as rg  # noqa: E402

HEAD = "a" * 40
BASE = "b" * 40


def make_report(**overrides):
    report = {
        "schema_version": 1,
        "verdict": "pass",
        "pr_number": 8,
        "head_sha": HEAD,
        "base_sha": BASE,
        "task_id": "AI-GUARD-2",
        "reviewed_at": "2027-01-01T22:00:00+08:00",
        "summary": "全部通过",
        "checks": [
            {"id": "scope_boundary", "status": "pass", "evidence": "ing"},
            {"id": "plan_anchor_validation", "status": "pass", "evidence": "ing"},
            {"id": "business_alignment", "status": "pass", "evidence": "ing"},
            {"id": "tests", "status": "not_applicable", "evidence": "无自动化测试框架"},
        ],
        "blocking_findings": [],
        "non_blocking_findings": [],
        "not_reviewed": [],
    }
    report.update(overrides)
    return report


def kwargs(**overrides):
    value = {
        "pr_number": 8,
        "head_sha": HEAD,
        "base_sha": BASE,
        "task_id": "AI-GUARD-2",
        "files": [{"path": "tools/review_gate.py"}],
        "base_task": {"allowed_paths": ["tools/**"]},
    }
    value.update(overrides)
    return value


def completed(stdout: str, returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout, "")


class ValidateReportTests(unittest.TestCase):
    def test_valid_pass_report_accepted(self):
        self.assertEqual(rg.validate_report(make_report(), **kwargs()), [])

    def test_needs_changes_always_rejected(self):
        report = make_report(
            verdict="needs_changes",
            blocking_findings=[{"file": "tools/review_gate.py", "detail": "x"}],
        )
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("不是 pass" in e for e in errors), errors)

    def test_missing_business_alignment_rejected(self):
        report = make_report()
        report["checks"] = [
            c for c in report["checks"] if c["id"] != "business_alignment"
        ]
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("business_alignment" in e for e in errors), errors)

    def test_missing_tests_check_rejected(self):
        report = make_report()
        report["checks"] = [c for c in report["checks"] if c["id"] != "tests"]
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("tests" in e for e in errors), errors)

    def test_blocker_on_pass_rejected(self):
        report = make_report(
            blocking_findings=[{"file": "-", "detail": "仍有阻断项"}]
        )
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("blocking_findings" in e for e in errors), errors)

    def test_failed_check_on_pass_rejected(self):
        report = make_report()
        report["checks"][2]["status"] = "fail"
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("business_alignment" in e for e in errors), errors)

    def test_business_alignment_not_applicable_on_pass_rejected(self):
        report = make_report()
        report["checks"][2]["status"] = "not_applicable"
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("business_alignment" in e for e in errors), errors)

    def test_bool_schema_version_rejected(self):
        errors = rg.validate_report(make_report(schema_version=True), **kwargs())
        self.assertTrue(any("schema_version" in e for e in errors), errors)

    def test_non_string_values_fail_closed_without_typeerror(self):
        report = make_report(verdict=["pass"])
        report["checks"][0]["status"] = {"bad": True}
        errors = rg.validate_report(report, **kwargs())
        self.assertGreaterEqual(len(errors), 2)

    def test_scope_violation_rejected(self):
        errors = rg.validate_report(
            make_report(), **kwargs(files=[{"path": "设计/S1/03_schema.dbml"}])
        )
        self.assertTrue(any("allowed_paths" in e for e in errors), errors)

    def test_mismatched_head_rejected(self):
        errors = rg.validate_report(make_report(head_sha="c" * 40), **kwargs())
        self.assertTrue(any("head_sha" in e for e in errors), errors)


class ReportExtractionTests(unittest.TestCase):
    def test_single_report_block_found(self):
        text = "说明\n```json\n" + json.dumps(make_report(), ensure_ascii=False) + "\n```\n"
        self.assertEqual(rg.find_report_in_text(text)["verdict"], "pass")

    def test_multiple_report_blocks_not_accepted(self):
        one = "```json\n" + json.dumps(make_report(), ensure_ascii=False) + "\n```"
        text = one + "\n后来改判：\n" + one
        self.assertIsNone(rg.find_report_in_text(text))
        self.assertEqual(len(rg.report_blocks_in_text(text)), 2)

    def _entries(self, assistant_texts):
        return [
            {"kind": "message", "role": "assistant", "text": text}
            for text in assistant_texts
        ]

    def test_only_final_assistant_message_counts(self):
        old_pass = "```json\n" + json.dumps(make_report(), ensure_ascii=False) + "\n```"
        fake = completed(
            json.dumps(
                {"ok": True, "result": {"entries": self._entries([old_pass, "我后来改判为 needs_changes"])}},
                ensure_ascii=False,
            )
        )
        with patch.object(rg, "run", return_value=fake):
            with self.assertRaises(rg.GateError):
                rg.extract_orca_report("session")

    def test_multiple_blocks_in_final_message_rejected(self):
        one = "```json\n" + json.dumps(make_report(), ensure_ascii=False) + "\n```"
        fake = completed(
            json.dumps(
                {"ok": True, "result": {"entries": self._entries([one + "\n" + one])}},
                ensure_ascii=False,
            )
        )
        with patch.object(rg, "run", return_value=fake):
            with self.assertRaises(rg.GateError):
                rg.extract_orca_report("session")


class ReviewStateTests(unittest.TestCase):
    def test_old_head_changes_requested_blocks_forever(self):
        reviews = [
            {"state": "CHANGES_REQUESTED", "commit_id": "old"},
            {"state": "APPROVED", "commit_id": HEAD},
        ]
        with patch.object(rg, "hereviewer_reviews", return_value=reviews):
            with self.assertRaises(rg.GateError):
                rg.ensure_no_hereviewer_rejection("org/repo", 8, HEAD)

    def test_current_head_approved_returned(self):
        approved = {"state": "APPROVED", "commit_id": HEAD}
        with patch.object(rg, "hereviewer_reviews", return_value=[approved]):
            self.assertEqual(
                rg.ensure_no_hereviewer_rejection("org/repo", 8, HEAD), [approved]
            )

    def test_reviews_pagination_reads_later_pages(self):
        page1 = [{"state": "COMMENTED", "commit_id": "x"} for _ in range(100)]
        page2 = [{"user": {"login": "hereviewer"}, "state": "APPROVED", "commit_id": HEAD}]
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            page = 1 if "&page=1" in " ".join(cmd) else 2
            return completed(json.dumps(page1 if page == 1 else page2))

        with patch.object(rg, "run", side_effect=fake_run):
            reviews = rg.hereviewer_reviews("org/repo", 8)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0]["state"], "APPROVED")

    def test_session_worktree_requires_pi_agent(self):
        fake = completed(
            json.dumps(
                {
                    "ok": True,
                    "result": {
                        "places": [
                            {
                                "state": "done",
                                "agent": "dsh",
                                "worktreeId": "x::" + str(rg.ROOT.parent),
                            }
                        ]
                    },
                }
            )
        )
        with patch.object(rg, "run", return_value=fake):
            with self.assertRaises(rg.GateError):
                rg.session_worktree("fake-session", HEAD)

    def test_pr_files_pagination_reads_later_pages(self):
        page1 = [{"filename": f"tools/f{i}.py", "status": "modified"} for i in range(100)]
        page2 = [{"filename": "outside/path.txt", "status": "added"}]
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            page = 1 if "&page=1" in " ".join(cmd) else 2
            return completed(json.dumps(page1 if page == 1 else page2))

        with patch.object(rg, "run", side_effect=fake_run):
            files = rg.list_pr_files("org/repo", 8)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(files), 101)
        self.assertEqual(files[-1]["path"], "outside/path.txt")


if __name__ == "__main__":
    unittest.main()
