"""Offline qualification for the Windows scheduled delivery transport."""
from datetime import datetime, timedelta, timezone
import json
from unittest.mock import Mock

import pytest
from lark_delivery.common import runtime
from lark_delivery.common.push_policy import RetryBudget, batch


NOW = datetime(2026, 12, 18, 19, tzinfo=timezone(timedelta(hours=8)))
IMAGE = ["im", "images", "create", "--file", "./report.png"]
RECEIPT = ["im", "+messages-mget", "--message-ids", "om_fixture"]
SEND = ["im", "+messages-send", "--idempotency-key", "original"]


def setup_case(monkeypatch, tmp_path, duration=120, ready=True):
    times = [NOW]
    def sleep(delay):
        times.append(times[-1] + timedelta(seconds=delay))
    budget = RetryBudget(clock=lambda:times[-1], sleeper=sleep)
    budget.bind(NOW, NOW + timedelta(seconds=duration), tmp_path)
    budget.used["network"] = 2
    probe = Mock(return_value=ready)
    monkeypatch.setattr(runtime, "_api_available", probe)
    runner = Mock()
    monkeypatch.setattr(runtime, "_invoke", runner)
    return budget, probe, runner, times


@pytest.mark.parametrize("cmd,phase", [(IMAGE,"image"), (RECEIPT,"receipt"),
                         (["base","+record-list"],"read"), (["im","+chat-members-list"],"read")])
def test_recovery_after_normal_budget_exhausted(monkeypatch,tmp_path,cmd,phase):
    b,p,r,t = setup_case(monkeypatch,tmp_path)
    p.side_effect = [False,True]
    r.side_effect = [runtime.LarkTransportError("timeout"),'{"ok":true}']
    with batch(b):
        assert runtime.run_lark(cmd) == '{"ok":true}'
    assert b.used["recovery_"+phase] == 2
    assert p.call_count == 2 and r.call_count == 2
    assert all(call.args[0]==cmd for call in r.call_args_list)
    assert r.call_args.args[-1] <= 20
    new = RetryBudget(clock=lambda: NOW)
    new.bind(NOW, b.deadline, tmp_path)
    assert new.used["recovery_"+phase] == 2


def test_existing_receipt_rechecks_never_send(monkeypatch,tmp_path):
    b,p,r,t = setup_case(monkeypatch,tmp_path)
    r.side_effect = [json.dumps({"ok":True,"data":{"messages":[]}}),"verified-by-caller"]
    with batch(b):
        assert runtime.run_lark(RECEIPT) == "verified-by-caller"
    assert [call.args[0] for call in r.call_args_list] == [RECEIPT,RECEIPT]


@pytest.mark.parametrize("cmd", [SEND, SEND[:2], ["im","members","create"], ["im","+messages-reply"]])
def test_no_additional_dispatch(monkeypatch,tmp_path,cmd):
    b,p,r,t = setup_case(monkeypatch,tmp_path)
    r.side_effect = runtime.LarkTransportError("lost response")
    with batch(b),pytest.raises(runtime.LarkTransportError):
        runtime.run_lark(cmd)
    assert r.call_count == 1 and not p.called


def test_offline_probe_no_repeat_of_upload(monkeypatch,tmp_path):
    b,p,r,t = setup_case(monkeypatch,tmp_path,ready=False)
    r.side_effect = TimeoutError()
    with batch(b),pytest.raises(TimeoutError):
        runtime.run_lark(IMAGE)
    assert r.call_count == 1 and p.call_count == 2


def test_cutoff_and_clock_jump(monkeypatch,tmp_path):
    b,p,r,t = setup_case(monkeypatch,tmp_path)
    r.side_effect = TimeoutError()
    def probe(timeout):
        t.append(b.deadline)
        return True
    p.side_effect=probe
    with batch(b),pytest.raises(TimeoutError):
        runtime.run_lark(IMAGE)
    assert r.call_count == 1
    assert b.used["recovery_image"] == 1


def test_wrong_permissions_never_retried(monkeypatch,tmp_path):
    b,p,r,t = setup_case(monkeypatch,tmp_path)
    r.side_effect = RuntimeError("wrong identity")
    with batch(b),pytest.raises(RuntimeError):
        runtime.run_lark(IMAGE)
    assert not p.called and r.call_count==1


def test_late_receipt_and_short_read_deadline(monkeypatch,tmp_path):
    b,p,r,t = setup_case(monkeypatch,tmp_path,duration=8)
    r.side_effect=TimeoutError()
    with batch(b),pytest.raises(TimeoutError):
        runtime.run_lark(RECEIPT)
    assert not p.called and r.call_args.args[-1]<=8
