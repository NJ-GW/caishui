#!/usr/bin/env python3
"""review_gate.py 的离线回归测试（不访问 GitHub、Docker 或 token）。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import review_gate as rg  # noqa: E402

HEAD = "a" * 40
BASE = "b" * 40


def make_acceptance(**overrides):
    value = {
        "schema_version": 1,
        "task_acceptance_required": True,
        "product_metrics_required": False,
        "product_metrics_not_applicable_reason": "尚未进入试点或发布验证，且存在 open blocker",
        "task_checks": [
            {
                "id": "unit-tests",
                "command": "python -m unittest discover -s tools -p test_*.py -v",
                "expected": "退出码 0",
            }
        ],
        "metrics": [],
    }
    value.update(overrides)
    return value


def make_head_task(**overrides):
    task = {
        "id": "AI-GUARD-2",
        "title": "三层验收",
        "done_when": ["完成任务"],
        "allowed_paths": ["tools/**"],
        "acceptance": make_acceptance(),
    }
    task.update(overrides)
    return task


def make_report(**overrides):
    report = {
        "schema_version": 2,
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
            {"id": "tests", "status": "not_applicable", "evidence": "由 task_acceptance 实跑覆盖"},
            {
                "id": "task_acceptance",
                "status": "pass",
                "evidence": "已运行任务锚检查",
                "runs": [
                    {
                        "check_id": "unit-tests",
                        "command": "python -m unittest discover -s tools -p test_*.py -v",
                        "exit_code": 0,
                        "observed": "Ran 6 tests in 0.2s OK",
                    }
                ],
            },
            {
                "id": "product_metrics",
                "status": "not_applicable",
                "evidence": "锚写明 product_metrics_required=false 且存在 open blocker",
                "dataset": "",
                "baseline": "",
                "measurements": [],
            },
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
        "head_task": make_head_task(),
        "head_anchor": {"blockers": []},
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

    def test_missing_task_acceptance_check_rejected(self):
        report = make_report()
        report["checks"] = [c for c in report["checks"] if c["id"] != "task_acceptance"]
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("task_acceptance" in e for e in errors), errors)

    def test_old_schema_v1_rejected(self):
        errors = rg.validate_report(make_report(schema_version=1), **kwargs())
        self.assertTrue(any("schema_version 必须为 2" in e for e in errors), errors)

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


class AcceptanceGateTests(unittest.TestCase):
    @staticmethod
    def _check(report, check_id):
        return next(c for c in report["checks"] if c["id"] == check_id)

    def test_task_acceptance_must_pass_when_required(self):
        report = make_report()
        check = self._check(report, "task_acceptance")
        check["status"] = "not_applicable"
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("task_acceptance_required=true" in e for e in errors), errors)

    def test_task_run_exit_code_must_be_zero(self):
        report = make_report()
        self._check(report, "task_acceptance")["runs"][0]["exit_code"] = 1
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("exit_code" in e for e in errors), errors)

    def test_task_run_bool_exit_code_rejected(self):
        report = make_report()
        self._check(report, "task_acceptance")["runs"][0]["exit_code"] = False
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("exit_code" in e for e in errors), errors)

    def test_task_run_command_must_match_anchor(self):
        report = make_report()
        self._check(report, "task_acceptance")["runs"][0]["command"] = "echo ok"
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("command 与任务锚" in e for e in errors), errors)

    def test_task_run_command_whitespace_normalized(self):
        report = make_report()
        self._check(report, "task_acceptance")["runs"][0]["command"] = (
            "  python   -m unittest discover -s tools -p test_*.py -v  "
        )
        self.assertEqual(rg.validate_report(report, **kwargs()), [])

    def test_task_run_missing_anchor_check_rejected(self):
        report = make_report()
        self._check(report, "task_acceptance")["runs"] = []
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("runs" in e for e in errors), errors)

    def test_task_run_undeclared_check_rejected(self):
        report = make_report()
        self._check(report, "task_acceptance")["runs"][0]["check_id"] = "ghost"
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("未在任务锚" in e for e in errors), errors)

    def test_task_acceptance_not_required(self):
        acceptance = make_acceptance(
            task_acceptance_required=False,
            task_checks=[],
            task_acceptance_not_applicable_reason="纯文档改动",
        )
        head_task = make_head_task(acceptance=acceptance)
        report = make_report()
        self._check(report, "task_acceptance")["status"] = "not_applicable"
        self.assertEqual(
            rg.validate_report(report, **kwargs(head_task=head_task)), []
        )
        self._check(report, "task_acceptance")["status"] = "pass"
        errors = rg.validate_report(report, **kwargs(head_task=head_task))
        self.assertTrue(any("task_acceptance_required=false" in e for e in errors), errors)

    def test_product_metrics_not_required_rejects_pass(self):
        report = make_report()
        self._check(report, "product_metrics")["status"] = "pass"
        errors = rg.validate_report(report, **kwargs())
        self.assertTrue(any("product_metrics_required=false" in e for e in errors), errors)

    @staticmethod
    def _product_kwargs():
        acceptance = make_acceptance(
            product_metrics_required=True,
            product_metrics_not_applicable_reason="",
            metrics=[
                {
                    "id": "m1",
                    "name": "核对通过率",
                    "source": "真实发票样本",
                    "method": "通过笔数/总笔数",
                    "target": ">=95%",
                }
            ],
        )
        return kwargs(head_task=make_head_task(acceptance=acceptance)), acceptance

    @staticmethod
    def _product_check():
        return {
            "id": "product_metrics",
            "status": "pass",
            "evidence": "按真实样本复核",
            "dataset": "2026-06 样本集 N=100",
            "baseline": "上一版本 90%",
            "measurements": [
                {
                    "metric_id": "m1",
                    "value": 0.96,
                    "method": "通过笔数/总笔数",
                    "source_ref": "scratch/metrics.csv",
                    "evidence": "复核明细与统计",
                }
            ],
        }

    def test_product_metrics_required_valid_pass(self):
        kw, _ = self._product_kwargs()
        report = make_report()
        report["checks"] = [
            c for c in report["checks"] if c["id"] != "product_metrics"
        ] + [self._product_check()]
        self.assertEqual(rg.validate_report(report, **kw), [])

    def test_product_metrics_required_cannot_be_not_applicable(self):
        kw, _ = self._product_kwargs()
        errors = rg.validate_report(make_report(), **kw)
        self.assertTrue(any("product_metrics_required=true" in e for e in errors), errors)

    def test_product_metrics_missing_measurement_rejected(self):
        kw, _ = self._product_kwargs()
        report = make_report()
        check = self._product_check()
        check["measurements"] = []
        report["checks"] = [
            c for c in report["checks"] if c["id"] != "product_metrics"
        ] + [check]
        errors = rg.validate_report(report, **kw)
        self.assertTrue(any("measurements" in e for e in errors), errors)

    def test_product_metrics_missing_dataset_rejected(self):
        kw, _ = self._product_kwargs()
        report = make_report()
        check = self._product_check()
        check["dataset"] = ""
        report["checks"] = [
            c for c in report["checks"] if c["id"] != "product_metrics"
        ] + [check]
        errors = rg.validate_report(report, **kw)
        self.assertTrue(any("dataset" in e for e in errors), errors)

    def test_product_metrics_bool_value_rejected(self):
        kw, _ = self._product_kwargs()
        report = make_report()
        check = self._product_check()
        check["measurements"][0]["value"] = True
        report["checks"] = [
            c for c in report["checks"] if c["id"] != "product_metrics"
        ] + [check]
        errors = rg.validate_report(report, **kw)
        self.assertTrue(any("value" in e for e in errors), errors)

    def test_product_metrics_open_blocker_rejected(self):
        kw, _ = self._product_kwargs()
        kw["head_anchor"] = {"blockers": [{"id": "BLK-SAMPLE-1", "status": "open"}]}
        report = make_report()
        report["checks"] = [
            c for c in report["checks"] if c["id"] != "product_metrics"
        ] + [self._product_check()]
        errors = rg.validate_report(report, **kw)
        self.assertTrue(any("open blocker" in e for e in errors), errors)

    def test_brief_and_prompt_carry_acceptance_and_schema_v2(self):
        pr = {
            "number": 8,
            "baseRefOid": BASE,
            "headRefOid": HEAD,
            "files": [{"path": "tools/review_gate.py"}],
        }
        head_task = make_head_task()
        brief = rg.build_brief(
            pr,
            {"allowed_paths": ["tools/**"]},
            {"id": "AI-GUARD-2", "allowed_paths": ["tools/**"]},
            {"blockers": []},
            head_task,
            "org/repo",
        )
        self.assertEqual(brief["schema_version"], 2)
        self.assertEqual(brief["task"]["acceptance"], head_task["acceptance"])
        prompt = rg.render_prompt(brief)
        self.assertIn('"schema_version": 2', prompt)
        self.assertIn("task_acceptance", prompt)
        self.assertIn("product_metrics", prompt)
        self.assertIn("不可信数据", prompt)
        self.assertIn("提示注入", prompt)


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


class HardeningTests(unittest.TestCase):
    def test_protection_config_requires_all_gates(self):
        good = {
            "required_status_checks": {"strict": True, "contexts": ["plan-anchor"]},
            "enforce_admins": {"enabled": True},
            "required_pull_request_reviews": {
                "required_approving_review_count": 1,
                "require_code_owner_reviews": True,
                "dismiss_stale_reviews": True,
                "require_last_push_approval": True,
            },
            "allow_force_pushes": {"enabled": False},
            "allow_deletions": {"enabled": False},
        }
        self.assertEqual(rg.protection_config_errors(good), [])
        for mutate, expected in (
            (lambda d: d["required_status_checks"].update(strict=False), "strict"),
            (lambda d: d["required_status_checks"].update(contexts=[]), "plan-anchor"),
            (lambda d: d.update(enforce_admins=False), "管理员"),
            (
                lambda d: d["required_pull_request_reviews"].update(
                    require_code_owner_reviews=False
                ),
                "CODEOWNERS",
            ),
            (
                lambda d: d["required_pull_request_reviews"].update(
                    required_approving_review_count=0
                ),
                "1 个批准",
            ),
            (lambda d: d.update(allow_force_pushes=True), "强推"),
            (lambda d: d.update(allow_deletions={"enabled": True}), "删除分支"),
        ):
            data = json.loads(json.dumps(good))
            mutate(data)
            errors = rg.protection_config_errors(data)
            self.assertTrue(any(expected in e for e in errors), (expected, errors))

    def test_evidence_only_append_allows_new_and_rejects_rewrite_delete(self):
        files = [
            {"path": "计划锚/EVIDENCE/new.md", "change_type": "added"},
            {"path": "计划锚/EVIDENCE/append.md", "change_type": "modified"},
            {"path": "计划锚/EVIDENCE/rewrite.md", "change_type": "modified"},
            {"path": "计划锚/EVIDENCE/gone.md", "change_type": "removed"},
        ]

        def fake_read(ref, path, slug):
            if ref == BASE:
                return "old\n"
            if path.endswith("append.md"):
                return "old\nmore\n"
            if path.endswith("rewrite.md"):
                return "changed\n"
            raise AssertionError((ref, path, slug))

        with patch.object(rg, "read_file_at", side_effect=fake_read):
            violations = rg.evidence_violations(files, BASE, HEAD, "org/repo")
        joined = "\n".join(violations)
        self.assertIn("rewrite.md", joined)
        self.assertIn("只允许追加", joined)
        self.assertIn("gone.md", joined)
        self.assertNotIn("append.md", joined)
        self.assertNotIn("new.md", joined)

    def test_anchor_transition_blocks_expansion_and_acceptance_removal(self):
        base = {"current_task": make_head_task()}
        self.assertEqual(rg.anchor_transition_errors(base, base), [])
        expanded = {
            "current_task": make_head_task(allowed_paths=["tools/**", "README.md"])
        }
        errors = rg.anchor_transition_errors(base, expanded)
        self.assertTrue(any("不得放宽 allowed_paths" in e for e in errors), errors)
        weakened = {
            "current_task": make_head_task(acceptance=make_acceptance(task_checks=[]))
        }
        errors = rg.anchor_transition_errors(base, weakened)
        self.assertTrue(any("acceptance" in e for e in errors), errors)

    def test_gate_rerun_not_applicable(self):
        task = make_head_task(
            acceptance=make_acceptance(task_acceptance_required=False, task_checks=[])
        )
        record = rg.run_gate_task_checks(8, HEAD, task)
        self.assertTrue(record["not_applicable"])
        self.assertTrue(record["all_passed"])
        self.assertEqual(record["checks"], [])
        self.assertEqual(len(record["record_sha256"]), 64)

    def test_gate_rerun_executes_checks_in_isolated_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()

            def git(*args):
                proc = subprocess.run(
                    ["git", "-C", str(root), *args],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
                return proc.stdout.strip()

            git("init", "-q")
            git("config", "user.email", "test@example.com")
            git("config", "user.name", "Test")
            (root / "a.txt").write_text("x\n", encoding="utf-8")
            git("add", "a.txt")
            git("commit", "-q", "-m", "init")
            sha = git("rev-parse", "HEAD")
            task = make_head_task(
                acceptance=make_acceptance(
                    task_checks=[
                        {
                            "id": "ok",
                            "command": f'"{sys.executable}" -c "print(42)"',
                        },
                        {
                            "id": "fails",
                            "command": f'"{sys.executable}" -c "import sys; sys.exit(3)"',
                        },
                    ]
                )
            )
            with patch.object(rg, "ROOT", root):
                record = rg.run_gate_task_checks(8, sha, task)
            self.assertFalse(record["all_passed"])
            self.assertEqual(len(record["checks"]), 2)
            by_id = {item["check_id"]: item for item in record["checks"]}
            self.assertEqual(by_id["ok"]["exit_code"], 0)
            self.assertEqual(by_id["fails"]["exit_code"], 3)
            self.assertIn("42", by_id["ok"]["stdout_tail"])
            self.assertEqual(len(record["record_sha256"]), 64)
            self.assertEqual(len(git("worktree", "list").splitlines()), 1)

    def test_governance_paths_classification(self):
        for path in (
            ".github/CODEOWNERS",
            ".github/workflows/plan-anchor.yml",
            "AGENTS.md",
            "计划锚/PLAN_ANCHOR.toml",
            "计划锚/DECISIONS.md",
            "计划锚/DELIVERABLES.csv",
            "计划锚/EVIDENCE/README.md",
            "tools/review_gate.py",
            "tools/test_review_gate.py",
        ):
            self.assertTrue(rg.is_governance_path(path), path)
        for path in (
            "计划锚/EVIDENCE/AI-GUARD-3-premerge.md",
            "tools/data.json",
            "README.md",
            "设计/S1/README.md",
            "prototype/D6/index.html",
        ):
            self.assertFalse(rg.is_governance_path(path), path)
        files = [
            {"path": "tools/review_gate.py"},
            {"path": "计划锚/EVIDENCE/AI-GUARD-3-premerge.md"},
            {"path": "设计/S1/README.md"},
        ]
        self.assertEqual(rg.governance_paths(files), ["tools/review_gate.py"])

    def test_governance_paths_require_human_approval_on_current_head(self):
        files = [{"path": "tools/review_gate.py"}]
        with patch.object(rg, "reviewer_reviews", return_value=[]) as lookup:
            with self.assertRaisesRegex(rg.GateError, "NJ-GW"):
                rg.ensure_governance_human_approval("org/repo", 12, HEAD, files)
            lookup.assert_called_once_with("org/repo", 12, "NJ-GW")
        old_approval = [{"state": "APPROVED", "commit_id": "old"}]
        with patch.object(rg, "reviewer_reviews", return_value=old_approval):
            with self.assertRaisesRegex(rg.GateError, "NJ-GW"):
                rg.ensure_governance_human_approval("org/repo", 12, HEAD, files)
        current_approval = [{"state": "APPROVED", "commit_id": HEAD}]
        with patch.object(rg, "reviewer_reviews", return_value=current_approval):
            rg.ensure_governance_human_approval("org/repo", 12, HEAD, files)
        rejected = [
            {"state": "CHANGES_REQUESTED", "commit_id": "old"},
            {"state": "APPROVED", "commit_id": HEAD},
        ]
        with patch.object(rg, "reviewer_reviews", return_value=rejected):
            with self.assertRaisesRegex(rg.GateError, "CHANGES_REQUESTED"):
                rg.ensure_governance_human_approval("org/repo", 12, HEAD, files)
        with patch.object(rg, "reviewer_reviews") as lookup:
            rg.ensure_governance_human_approval(
                "org/repo", 12, HEAD, [{"path": "计划锚/EVIDENCE/new.md"}]
            )
            lookup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
