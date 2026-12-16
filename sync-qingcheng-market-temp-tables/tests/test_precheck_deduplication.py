from __future__ import annotations

import logging
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import governed_temp_table_sync as workflow
from governed_temp_table_event_service import EventProcessor, JobWorker, Ledger
from test_event_service import APPROVER, CHAT, MARKET_CHAT, SOURCE, FakeReplies, event, test_config


class PrecheckDeduplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger = Ledger(self.root / "jobs.sqlite3")
        self.registry = workflow.load_registry(SKILL / "references/workflow_registry.json")
        self.replies = FakeReplies()
        self.worker = mock.Mock()
        self.gateway = mock.Mock()
        self.logger = logging.getLogger("deduplication-test")
        self.file = event("om_sourcefile", SOURCE, '<file key="file_arch" name="1211期带班架构.xlsx"/>', "file")
        self.gateway.get_message.return_value = self.file
        self.processor = EventProcessor(test_config(self.root), self.registry, self.ledger, self.replies,
                                        self.worker, self.gateway, self.logger)

    def tearDown(self):
        self.temp.cleanup()

    def request(self, number):
        request = event(f"om_request{number}", APPROVER, "@管家 预检此表")
        request["reply_to"] = self.file["message_id"]
        return self.processor.process(request)

    def flush(self):
        with sqlite3.connect(self.ledger.path) as connection:
            connection.execute("UPDATE pending_attachments SET queued_epoch=1")
        return self.processor.flush_pending()

    def test_manual_precheck_covers_pending_attachment_without_second_plan(self):
        self.assertEqual(self.processor.process(self.file), "source_message_queued")
        self.assertEqual(self.request(1), "job_queued")
        self.assertIsNone(self.flush())
        self.assertEqual(len(self.ledger.recent_jobs()), 1)
        self.assertEqual(self.worker.submit.call_count, 1)

    def test_manual_request_adopts_an_inflight_automatic_plan_without_new_submission(self):
        self.processor.process(self.file)
        automatic = self.flush()
        self.ledger.update_job(automatic, status="planning", stage="plan")
        self.assertEqual(self.request(2), "job_reused")
        self.assertEqual(len(self.ledger.recent_jobs()), 1)
        job = self.ledger.get_job(automatic)
        self.assertEqual(job["source"], "chat_command")
        self.assertEqual(job["request_message_id"], "om_request2")
        self.assertEqual(job["requester_id"], APPROVER)
        self.assertIsNone(job["authorized_by"])
        self.assertEqual(self.worker.submit.call_count, 1)

    def test_repeated_manual_precheck_reuses_active_job_but_completed_plan_is_fresh(self):
        self.assertEqual(self.request(3), "job_queued")
        original = self.ledger.recent_jobs(1)[0]["job_id"]
        self.assertEqual(self.request(4), "job_reused")
        self.assertEqual(len(self.ledger.recent_jobs()), 1)
        self.assertIn(original, self.replies.items[-1][1])
        self.ledger.update_job(original, status="planned", stage="awaiting_approval")
        self.assertEqual(self.request(5), "job_queued")
        self.assertEqual(len(self.ledger.recent_jobs()), 2)

    def test_late_file_event_and_mixed_batch_keep_the_manual_binding(self):
        self.request(6)
        manual = self.ledger.recent_jobs(1)[0]["job_id"]
        self.processor.process(self.file)
        other = event("om_goalfile", SOURCE, '<file key="file_goal" name="个人期度目标表.xlsx"/>', "file")
        self.processor.process(other)
        batch = self.flush()
        self.assertEqual(self.ledger.get_job(batch)["family_ids"], ["personal_period_goal"])
        with sqlite3.connect(self.ledger.path) as connection:
            covered = connection.execute("SELECT batch_job_id FROM pending_attachments WHERE message_id=?", (self.file["message_id"],)).fetchone()[0]
        self.assertEqual(covered, manual)
        self.assertEqual(len(self.ledger.recent_jobs()), 2)

    def test_reuse_never_crosses_chat_or_expands_the_requested_scope(self):
        self.ledger.create_job(request_message_id="om_foreign", chat_id=MARKET_CHAT, requester_id=SOURCE,
                               source="source_message_batch", action="plan", family_ids=["period_architecture"],
                               message_bindings={"period_architecture": self.file["message_id"]})
        self.ledger.create_job(request_message_id="om_largerbatch", chat_id=CHAT, requester_id=SOURCE,
                               source="source_message_batch", action="plan", family_ids=["period_architecture", "personal_period_goal"],
                               message_bindings={"period_architecture": self.file["message_id"], "personal_period_goal": "om_other"})
        self.assertEqual(self.request(7), "job_queued")
        job = next(job for job in self.ledger.recent_jobs() if job["request_message_id"] == "om_request7")
        self.assertEqual(job["family_ids"], ["period_architecture"])


class ConfirmedUploadPriorityTests(unittest.TestCase):
    def test_confirmed_upload_precedes_queued_plans_and_preserves_fifo(self):
        jobs = {
            "auto": {"action": "plan", "source": "source_message_batch"},
            "plan1": {"action": "plan", "source": "chat_command"},
            "plan2": {"action": "plan", "source": "chat_command"},
            "upload": {"action": "upload", "source": "chat_command", "authorized_by": APPROVER},
        }
        order = []
        complete = threading.Event()

        def execute(job_id):
            order.append(job_id)
            if len(order) == len(jobs):
                complete.set()

        executor = SimpleNamespace(ledger=SimpleNamespace(get_job=jobs.get), execute=execute)
        worker = JobWorker(executor, logging.getLogger("priority-test"))
        for job_id in ["auto", "plan1", "upload", "plan2"]:
            worker.submit(job_id)
        worker.start()
        try:
            self.assertTrue(complete.wait(2))
        finally:
            worker.close()
        self.assertEqual(order, ["upload", "plan1", "plan2", "auto"])


if __name__ == "__main__":
    unittest.main()
