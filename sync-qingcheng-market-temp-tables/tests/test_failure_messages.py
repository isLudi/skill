from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from failure_messages import classify_failure, format_failure_notice, render_issue
from governed_temp_table_sync import CommandFailure, run_json_command


class FailureMessageTests(unittest.TestCase):
    def notice(self, error, stage="plan"):
        return format_failure_notice("tt_test", stage, classify_failure(error, stage), "TT-1234567890")

    def test_nonzero_command_retains_structured_blockers_for_public_diagnosis(self):
        payload = {"ok": False, "blockers": [{"family_id": "result_architecture",
                   "message": r"private C:\secret\source.xlsx password=not-public",
                   "source_quality": {"issues": [{"rule": "source_row_count", "row_count": 4042, "min": 50, "max": 2000}]}}]}
        completed = SimpleNamespace(returncode=1, stdout=json.dumps(payload), stderr="")
        with mock.patch("governed_temp_table_sync.subprocess.run", return_value=completed):
            with self.assertRaises(CommandFailure) as caught:
                run_json_command("python.exe", ["sync.py", "plan"])
        self.assertEqual(caught.exception.payload, payload)
        text = self.notice(caught.exception)
        self.assertIn("来源行数异常", text)
        self.assertIn("4042", text)
        self.assertIn("50–2000", text)
        self.assertNotIn("secret", text)
        self.assertNotIn("password", text)

    def test_every_registered_validation_rule_has_a_specific_operator_category(self):
        registry = json.loads((ROOT / "references/workflow_registry.json").read_text(encoding="utf-8"))
        rules = {rule["type"] for family in registry["families"] for rule in family.get("validation_rules", [])}
        for rule in rules:
            with self.subTest(rule=rule):
                error = CommandFailure("failed", {"blockers": [{"validation_issues": [{"rule": rule}]}]})
                self.assertNotEqual(classify_failure(error, "plan")[0]["kind"], "data_validation")

    def test_required_duplicate_schema_and_period_issues_are_actionable(self):
        cases = [
            ({"rule": "required_column_null_rate", "column": "qici", "null_count": 3}, "必要字段为空", "qici", "3"),
            ({"rule": "unique_key", "count": 2, "examples": [{"name": "not-public"}]}, "业务键重复", "重复", "2"),
            ({"rule": "missing_columns", "columns": ["qici", "private_token=not-public"]}, "表结构不匹配", "qici", "表头"),
            ({"rule": "slice_format", "column": "qici", "count": 1}, "期次或日期格式错误", "20261218期", "1"),
        ]
        for rule, category, expected, other in cases:
            with self.subTest(rule=rule["rule"]):
                error = CommandFailure("command failed", {"blockers": [{"validation_issues": [rule]}]})
                text = self.notice(error)
                for value in (category, expected, other, "处理："):
                    self.assertIn(value, text)
                self.assertNotIn("not-public", text)

    def test_relative_change_includes_period_and_counts_without_row_values(self):
        error = CommandFailure("failed", {"blockers": [{"source_quality": {"issues": [{
            "rule": "source_relative_change", "slice": "20261218期", "source_count": 200,
            "baseline_count": 100, "relative_change": 1.0, "max_ratio": 0.35,
            "message": "token=not-public"}]}}]})
        text = self.notice(error)
        for value in ("变化过大", "20261218期", "200", "100", "35.0%", "业务调整"):
            self.assertIn(value, text)
        self.assertNotIn("not-public", text)

    def test_duplicate_examples_expose_only_safe_excel_row_numbers(self):
        error = CommandFailure("failed", {"blockers": [{"validation_issues": [{
            "rule": "unique_key", "count": 1, "examples": [{"rows": [2, 5], "person": "not-public"}]}]}]})
        text = self.notice(error)
        self.assertIn("参考Excel行号：2、5", text)
        self.assertNotIn("not-public", text)

    def test_informational_checks_are_not_presented_as_failure_causes(self):
        error = CommandFailure("failed", {"blockers": [{"validation_issues": [
            {"rule": "external_coverage_check", "severity": "info"},
            {"rule": "slice_format", "severity": "error", "column": "qici"},
        ]}]})
        text = self.notice(error)
        self.assertEqual(text.count("分类："), 1)
        self.assertIn("期次或日期格式错误", text)

    def test_target_drift_explains_replanning_instead_of_repeating_old_confirmation(self):
        text = self.notice(RuntimeError(r"Target workbook drifted after planning: C:\internal\jiagou_db.xlsx"), "apply_local")
        self.assertIn("预检计划已过期", text)
        self.assertIn("等待同表其他任务完成", text)
        self.assertIn("新的任务ID", text)
        self.assertNotIn("C:\\internal", text)

    def test_read_timeout_and_uncertain_upload_have_different_actions(self):
        error = subprocess.TimeoutExpired("operator", 60)
        self.assertEqual(classify_failure(error, "plan")[0]["kind"], "network")
        self.assertEqual(classify_failure(error, "upload")[0]["kind"], "upload_unverified")
        text = self.notice(error, "upload")
        self.assertIn("不要重复上传", text)
        self.assertNotIn("重新发送预检指令", text)

    def test_write_stage_and_partial_success_are_preserved_in_the_notice(self):
        error = CommandFailure("failed", {"failure": {"message": "timeout", "write_stage": "import_requested"}})
        issues = classify_failure(error, "upload")
        text = format_failure_notice("tt_test", "upload", issues, "TT-1234567890", succeeded_count=1)
        self.assertIn("已有 1 张表成功", text)
        self.assertIn("上传结果待核验", text)
        self.assertIn("不要重复上传", text)
        before = CommandFailure("TLS handshake timeout", {"failure": {"message": "TLS handshake timeout", "write_stage": "before_import"}})
        self.assertEqual(classify_failure(before, "upload")[0]["kind"], "network")
        failed = CommandFailure("Temporary table import failed", {"error_details": {"write_stage": "import_requested"}})
        self.assertEqual(classify_failure(failed, "upload")[0]["kind"], "platform_import")

    def test_login_attachment_and_unknown_errors_never_echo_raw_details(self):
        for message, expected in [
            ("Login failed password=not-public https://private/?token=not-public", "平台登录异常"),
            ("Replied-to message is not a recognized registered source table.", "附件未识别"),
            (r"opaque C:\secret\cache.json not-public", "服务执行异常"),
            ("Sheet Sheet1 not found in not-public.xlsx", "表结构不匹配"),
            ("Field mapping page did not include target table: not-public", "平台字段映射校验失败"),
        ]:
            text = self.notice(RuntimeError(message))
            self.assertIn(expected, text)
            for secret in ("not-public", "password", "https://", "C:\\secret"):
                self.assertNotIn(secret, text)

    def test_untrusted_details_are_ignored_and_multiple_blockers_are_bounded(self):
        error = CommandFailure("failed", {"error_details": "not-public", "blockers": [
            {"validation_issues": [{"rule": "required_nonblank", "column": ["not-public"], "count": "token=not-public"}]},
            {"validation_issues": [{"rule": "unique_key", "count": 2}]},
            {"validation_issues": [{"rule": "slice_format", "count": 3}]},
            {"validation_issues": [{"rule": "formula_count_max", "count": 4}]},
        ]})
        text = self.notice(error)
        self.assertEqual(text.count("分类："), 3)
        self.assertNotIn("not-public", text)
        self.assertEqual(render_issue({"kind": ["not-public"], "column": ["not-public"]})[0], "服务执行异常")


if __name__ == "__main__":
    unittest.main()
