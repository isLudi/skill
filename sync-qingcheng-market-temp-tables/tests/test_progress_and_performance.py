from __future__ import annotations

import logging
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import governed_temp_table_sync as workflow
import governed_temp_table_event_service as service
from failure_messages import classify_failure
from progress_state import read_progress, write_progress
from test_event_service import CHAT, MARKET_CHAT, APPROVER, FakeReplies, test_config, event


class RebuildPerformanceTests(unittest.TestCase):
    def test_rebuild_does_not_scan_max_row_for_each_append(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["rule_name", "channel"])
            sheet.append(["old", "old"])
            sheet["A2"].font = Font(bold=True)
            sheet.row_dimensions[2].height = 25
            sheet.auto_filter.ref = "A1:B2"
            workbook.create_sheet("other")["A1"] = "preserve"
            workbook.save(path / "before.xlsx")
            workbook.close()
            records = [{"rule_name": f"rule{i}", "channel": "test"} for i in range(1000)]
            original = Worksheet.max_row.fget
            counter = mock.Mock(side_effect=original)
            with mock.patch.object(Worksheet, "max_row", property(counter)):
                workflow.rebuild_workbook(path / "before.xlsx", path / "after.xlsx",
                    {"target_sheet": "Sheet", "target_columns": ["rule_name", "channel"]}, records)
            self.assertLess(counter.call_count, 20)
            actual = load_workbook(path / "after.xlsx")
            try:
                self.assertEqual(list(actual["Sheet"].values)[1:], [(r["rule_name"], r["channel"]) for r in records])
                self.assertEqual(actual["Sheet"]["A1001"].font.bold, True)
                self.assertEqual(actual["Sheet"].row_dimensions[1001].height, 25)
                self.assertEqual(actual["Sheet"].auto_filter.ref, "A1:B1001")
                self.assertEqual(actual["other"]["A1"].value, "preserve")
            finally:
                actual.close()


class AuthenticationRetryTests(unittest.TestCase):
    def test_dpop_transient_read_retries_and_reports_safe_category(self):
        for message in ("failed to synchronize DPoP clock: context deadline exceeded",
                        "failed to persist DPoP key reference: context deadline exceeded"):
            with self.subTest(message=message), mock.patch.object(workflow, "run_json_command",
                    side_effect=[workflow.WorkflowError(message), {"ok": True}]) as run, mock.patch.object(workflow.time, "sleep"):
                self.assertTrue(workflow.run_lark_read_command("lark-cli", ["im", "+messages-mget"])["ok"])
                self.assertEqual(run.call_count, 2)
                self.assertEqual(classify_failure(message, "plan"), [{"kind": "feishu_auth_timeout"}])
        self.assertEqual(classify_failure("failed to synchronize DPoP clock: context deadline exceeded", "upload"),
                         [{"kind": "upload_unverified"}])

    def test_dpop_permission_failure_does_not_retry(self):
        with mock.patch.object(workflow, "run_json_command", side_effect=workflow.WorkflowError(
                "failed to persist DPoP key reference: permission denied")) as run:
            with self.assertRaises(workflow.WorkflowError):
                workflow.run_lark_read_command("lark-cli", ["im", "+messages-mget"])
            self.assertEqual(run.call_count, 1)


class ProcessingProgressTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.config = test_config(self.root, mode="production", send_replies=True, reply_progress_updates=True,
            allow_local_apply=True, allow_production_upload=True, production_source_policy="registered_sources",
            production_source_message_ids={})
        self.ledger = service.Ledger(self.root / "jobs.sqlite3")
        self.registry = workflow.load_registry(Path(self.config["workflow_registry"]))
        self.logger = logging.getLogger("processing-progress-test")

    def tearDown(self):
        self.temporary.cleanup()

    def test_two_chat_processing_then_final_and_no_queue_notice(self):
        for index, (chat, family) in enumerate(((CHAT, "qing_channel"), (MARKET_CHAT, "market_cost"))):
            with self.subTest(chat=chat):
                replies = FakeReplies()
                processor = service.EventProcessor(self.config, self.registry, self.ledger, replies, None, None, self.logger)
                request = event(f"om_processing{index}", APPROVER, f"@管家 预检 {family}")
                request["chat_id"] = chat
                self.assertEqual(processor.process(request), "job_queued")
                self.assertEqual(replies.items, [])
                job = self.ledger.recent_jobs(1, chat_id=chat)[0]
                sent = threading.Event()
                real_send = replies.send
                def signal_send(*args, **kwargs):
                    result = real_send(*args, **kwargs)
                    if kwargs.get("phase") == "progress":
                        sent.set()
                    return result
                replies.send = signal_send
                def simulate_child(executable, arguments, **kwargs):
                    file = Path(arguments[arguments.index("--progress-file") + 1])
                    write_progress(file, "rebuild", family)
                    self.assertTrue(sent.wait(3))
                    return {"ok": True, "plan_path": "candidate.json", "plan_sha256": "hash", "tables": []}
                executor = service.SyncExecutor(self.config, self.ledger, replies, self.logger)
                with mock.patch.object(service, "SLOW_STEP_SECONDS", 0.02), \
                     mock.patch.object(workflow, "run_json_command", side_effect=simulate_child):
                    executor.execute(job["job_id"])
                self.assertEqual([item[4] for item in replies.items], ["progress", "final"])
                self.assertIn("处理中", replies.items[0][1])
                self.assertIn("预检完成", replies.items[1][1])
                self.assertEqual(read_progress(service.job_progress_path(self.config, job["job_id"]))["stage"], "rebuild")

    def test_progress_delivery_failure_does_not_fail_precheck(self):
        job_id = self.ledger.create_job(request_message_id="om_failed_progress", chat_id=CHAT, requester_id=APPROVER,
            source="chat_command", action="plan", family_ids=["qing_channel"])
        replies = FakeReplies()
        attempted = threading.Event()
        real_send = replies.send
        def failing_send(*args, **kwargs):
            if kwargs.get("phase") == "progress":
                attempted.set()
                raise RuntimeError("temporary notification failure")
            return real_send(*args, **kwargs)
        replies.send = failing_send
        def simulate_child(*args, **kwargs):
            self.assertTrue(attempted.wait(3))
            return {"ok": True, "plan_path": "candidate.json", "plan_sha256": "hash"}
        executor = service.SyncExecutor(self.config, self.ledger, replies, self.logger)
        with self.assertLogs(self.logger, level="WARNING"), \
             mock.patch.object(service, "SLOW_STEP_SECONDS", 0.02), \
             mock.patch.object(workflow, "run_json_command", side_effect=simulate_child):
            executor.execute(job_id)
        self.assertEqual(self.ledger.get_job(job_id)["status"], "planned")
        self.assertEqual([item[4] for item in replies.items], ["final"])

    def test_quick_precheck_has_no_processing_message(self):
        replies = FakeReplies()
        job_id = self.ledger.create_job(request_message_id="om_fast", chat_id=CHAT, requester_id=APPROVER,
            source="chat_command", action="plan", family_ids=["result_architecture"])
        executor = service.SyncExecutor(self.config, self.ledger, replies, self.logger)
        result = {"ok": True, "plan_path": "candidate.json", "plan_sha256": "hash",
                  "tables": [{"family_id": "result_architecture", "diff": {"target_rows_after": 4281}}]}
        with mock.patch.object(workflow, "run_json_command", return_value=result):
            executor.execute(job_id)
        self.assertEqual([x[4] for x in replies.items], ["final"])
        self.assertIn("4,281", replies.items[0][1])
        self.assertEqual(replies.items[0][1].count(job_id), 1)

    def test_one_notice_survives_reopens_and_confirmation(self):
        job_id = self.ledger.create_job(request_message_id="om_slow", chat_id=CHAT, requester_id=APPROVER,
            source="chat_command", action="plan", family_ids=["result_architecture"])
        path = service.job_progress_path(self.config, job_id)
        replies = FakeReplies()
        for status, stage in (("planning", "rebuild"), ("applying_local", "apply_write"),
                              ("uploading", "platform_import"), ("uploading", "platform_import")):
            self.ledger.update_job(job_id, status=status)
            write_progress(path, stage, "result_architecture")
            reopened = service.Ledger(self.ledger.path)
            service.SyncExecutor(self.config, reopened, replies, self.logger)._notify_slow_step(job_id, path)
        self.assertEqual(len(replies.items), 1)
        self.assertIn("全员结果数据架构", replies.items[0][1])
        self.assertIn("大航海", service.active_progress_text(self.config, self.ledger.get_job(job_id)))

    def test_confirmed_upload_only_reports_processing_and_terminal_success(self):
        for index, (chat, family) in enumerate(((CHAT, "qing_channel"), (MARKET_CHAT, "market_cost"))):
            with self.subTest(chat=chat):
                replies = FakeReplies()
                job_id = self.ledger.create_job(request_message_id=f"om_plan{index}", chat_id=chat,
                    requester_id=APPROVER, source="chat_command", action="plan", family_ids=[family])
                plan_path = self.root / f"plan-{index}.json"
                plan_hash = workflow.write_artifact(plan_path, {"status": "ready", "selected_message_ids": {family: "om_source"},
                    "tables": [{"family_id": family}]}, "plan_sha256")
                self.ledger.update_job(job_id, status="planned", stage="awaiting_approval", plan_path=str(plan_path), plan_sha256=plan_hash)
                processor = service.EventProcessor(self.config, self.registry, self.ledger, replies, None, None, self.logger)
                request = event(f"om_confirm{index}", APPROVER, f"@管家 确认上传 {job_id}")
                request["chat_id"] = chat
                self.assertEqual(processor.process(request), "approved")
                self.assertEqual(replies.items, [])
                sent = threading.Event()
                real_send = replies.send
                def signal_send(*args, **kwargs):
                    result = real_send(*args, **kwargs)
                    if kwargs.get("phase") == "progress":
                        sent.set()
                    return result
                replies.send = signal_send
                def simulate_child(executable, arguments, **kwargs):
                    if arguments[1] == "apply-local":
                        self.assertTrue(sent.wait(3))
                        return {"ok": True, "status": "success", "receipt_path": "local.json", "receipt_sha256": "local"}
                    executor._notify_slow_step(job_id, service.job_progress_path(self.config, job_id))
                    return {"ok": True, "status": "success", "receipt_path": "upload.json", "receipt_sha256": "upload",
                            "uploads": [{"family_id": family, "status": "Success", "import_history_row": {"临时表名": "lvshuai01_test", "数据量": "42"}}]}
                executor = service.SyncExecutor(self.config, self.ledger, replies, self.logger)
                with mock.patch.object(service, "SLOW_STEP_SECONDS", 0.02), \
                     mock.patch.object(workflow, "run_json_command", side_effect=simulate_child) as run:
                    executor.execute(job_id)
                self.assertEqual(run.call_count, 2)
                self.assertEqual([item[4] for item in replies.items], ["progress", "final"])
                self.assertIn("核对来源及待写入工作簿", replies.items[0][1])
                self.assertIn("上传成功 · 42 行", replies.items[1][1])
                self.assertNotIn("success", replies.items[1][1])
                self.assertEqual(self.ledger.get_job(job_id)["status"], "success")


if __name__ == "__main__":
    unittest.main()
