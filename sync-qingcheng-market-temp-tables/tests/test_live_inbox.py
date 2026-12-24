import json
import logging
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from test_event_service import APPROVER, CHAT, MARKET_CHAT, event, test_config as config_for
import governed_temp_table_event_service as svc
from event_inbox import HistoryAudit, Inbox


class LiveInboxTests(unittest.TestCase):
    def setUp(self):
        path = tempfile.TemporaryDirectory()
        self.addCleanup(path.cleanup)
        self.root = Path(path.name)
        self.ledger = svc.Ledger(self.root / "test.db")
        self.config = config_for(self.root,config_path=str(self.root/"fake.json"))
        self.processor = Mock()
        self.processor.process.return_value = "handled"
        self.logger = Mock()
        self.inbox = Inbox(self.ledger,[CHAT, MARKET_CHAT],self.processor,self.logger)
        self.fetch = Mock()
        self.audit = HistoryAudit(self.inbox, self.fetch, self.logger)

    def sample(self, mid="om_case", chat=CHAT):
        return dict(event(mid,APPROVER,"@管家 状态"),chat_id=chat)

    def page(self, mid, more=False, chat=CHAT):
        return {"ok":True,"identity":"bot","data":{"messages":[
            {"message_id":mid,"chat_id":chat,"msg_type":"text","sender":{"sender_type":"user"}}],
            "has_more":more,"page_token":"next" if more else ""}}

    def test_slow_lookup_does_not_block_ingress_or_other_chat(self):
        gate, begun, other = threading.Event(), threading.Event(), threading.Event()
        seen=[]
        def handle(item):
            seen.append(item["message_id"])
            if item["message_id"]=="om_one":
                begun.set()
                gate.wait(6)
            elif item["chat_id"]==MARKET_CHAT:
                other.set()
            return "queued"
        self.processor.process.side_effect=handle
        self.inbox.start()
        try:
            self.assertTrue(self.inbox.enqueue(self.sample("om_one")))
            self.assertTrue(begun.wait(3))
            self.assertTrue(self.inbox.enqueue(self.sample("om_two")))
            self.assertFalse(self.inbox.enqueue(self.sample("om_two")))
            self.assertTrue(self.inbox.enqueue(self.sample("om_three",MARKET_CHAT)))
            self.assertTrue(other.wait(3))
            self.assertEqual(self.inbox.summary()["pending"],1)
            self.assertNotIn("om_two",seen)
        finally:
            gate.set()
            self.inbox.close()
        self.assertEqual(seen,["om_one","om_three","om_two"])
        self.assertFalse(self.inbox.enqueue(self.sample("om_one")))
        with self.ledger.connect() as db:
            self.assertEqual(db.execute("select count(*) from live_inbox where payload is not null").fetchone()[0],0)

    def test_previous_crash_recover_only_unclaimed(self):
        self.inbox.enqueue(self.sample("om_before"))
        self.inbox.enqueue(self.sample("om_uncertain"))
        self.ledger.claim_event(self.sample("om_uncertain"))
        with self.ledger.connect() as db:
            db.execute("update live_inbox set state='processing'")
        recovered=Inbox(self.ledger,[CHAT,MARKET_CHAT],self.processor,self.logger)
        recovered.start()
        recovered.close()
        self.assertEqual(recovered.summary()["review"],1)
        self.processor.process.assert_called_once()
        self.assertEqual(self.processor.process.call_args.args[0]["message_id"],"om_before")

    def test_history_missing_reconciles_without_triggering_operations(self):
        self.inbox.enqueue(self.sample("om_live"))
        self.fetch.side_effect=[self.page("om_live",True),self.page("om_lost"),self.page("om_lost")]
        self.audit.check(CHAT,10000)
        self.audit.check(CHAT,10200)
        self.assertEqual(self.inbox.summary()["history_gaps"],1)
        self.processor.process.assert_not_called()
        self.assertTrue(self.inbox.enqueue(self.sample("om_lost")))
        self.assertFalse(self.inbox.enqueue(self.sample("om_lost")))
        self.assertEqual(self.inbox.summary()["history_gaps"],0)
        self.assertEqual(self.fetch.call_args_list[1].args[-1],"next")

    def test_history_partial_page_retry_no_advance(self):
        self.fetch.side_effect=[self.page("om_pending",True),TimeoutError(),self.page("om_ok")]
        with self.assertRaises(TimeoutError):
            self.audit.check(CHAT,10000)
        self.assertEqual(self.inbox.summary()["last_checks"],[0])
        self.assertEqual(self.inbox.summary()["history_gaps"],0)
        self.audit.check(CHAT,10100)
        self.assertEqual(self.fetch.call_args_list[0].args[1],self.fetch.call_args_list[2].args[1])
        self.assertEqual(self.inbox.summary()["last_checks"],[10100])

    def test_unregistered_cross_group_bot_and_edited_body_never_executed(self):
        self.assertFalse(self.inbox.enqueue(self.sample(chat="oc_unknown")))
        self.assertFalse(self.inbox.enqueue(dict(self.sample(),sender_type="app")))
        self.fetch.return_value=self.page("om_foreign",chat=MARKET_CHAT)
        with self.assertRaises(ValueError):
            self.audit.check(CHAT,10000)
        self.assertFalse(self.inbox.summary()["history_gaps"])
        self.processor.process.assert_not_called()

    def test_stream_loss_recovery_signals(self):
        c=svc.LarkEventConsumer(self.config,self.logger,"fake")
        c.process=Mock()
        c.process.poll.return_value=None
        c.stderr_queue.put("[source] feishu-websocket: disconnected")
        c.get(timeout=.001)
        self.assertTrue(c.stream_down)
        c.stderr_queue.put("[source] feishu-websocket: connected")
        c.get(timeout=.001)
        self.assertTrue(c.stream_restored)
        self.assertFalse(c.stream_down)

    def test_deferred_heartbeat_does_not_hide_other_write_failures(self):
        with patch.object(svc,"configure_logging",return_value=self.logger):
            service=svc.GovernedTempTableEventService(self.config)
        for code in (5,32,33):
            err=PermissionError("simulated")
            err.winerror=code
            with patch.object(svc,"atomic_write_json",side_effect=err) as write:
                service.write_status("running",periodic=True)
                self.assertEqual(write.call_count,3)
                with self.assertRaises(PermissionError):
                    service.write_status("starting")
        service.write_status("running",periodic=True)
        self.assertEqual(json.loads(service.status_path.read_text("utf8"))["status"],"running")
        with patch.object(service.ledger,"summary",side_effect=err),self.assertRaises(PermissionError):
            service.write_status("running",periodic=True)

    def test_bot_history_request_is_read_only(self):
        with patch.object(svc.workflow,"resolve_lark_cli",return_value="fixture"),patch.object(
                svc.workflow,"run_json_command",return_value=self.page("om_ok")) as run:
            gateway=svc.LarkGateway(self.config)
            gateway.history_page(CHAT,"start","end","next")
            args=run.call_args.args[1]
            self.assertEqual(args[:4],["im","+chat-messages-list","--as","bot"])
            self.assertEqual(args[args.index("--chat-id")+1],CHAT)
            self.assertNotIn("--download-resources",args)
            with self.assertRaises(svc.ServiceError):
                gateway.history_page("oc_unknown","start","end",None)
            run.assert_called_once()
