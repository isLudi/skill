"""Run the actual calendar, period slices, report builds and mocked delivery outlets."""
import json
import io
import sys
from contextlib import redirect_stdout
from types import SimpleNamespace
import qingcheng_schedule
import send_qingcheng_transformation as conversion_sender
from datetime import datetime
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

import fetch_qingcheng_process_source as source
import run_qingcheng_process as regular
import run_qingcheng_partner_process as partner
import run_qingcheng_special_process as special
import run_qingcheng_sec_process as sec
import run_qingcheng_transformation as conversion
import send_qingcheng_process as sender
from lark_delivery.common import base_snapshot, push_policy, resend, runtime, im
from lark_delivery.integrations import push_platform

ZONE = ZoneInfo("Asia/Shanghai")
PERIOD = "20261218期"
CHANNELS = [("公域", "公域学霸"), ("图书", "内部图书"), ("私域", "私域表单"), ("抖音私信", "抖音私信"),
            ("本地化", "河南APP"), ("付费", "江苏直播间"), ("公海", "顾问未加好友"),
            *(("公海", name) for name in sorted(source.SEC_REPORT_SECONDARY_CHANNELS))]


@pytest.fixture
def guarded(monkeypatch):
    checks = []
    for obj, name in [(push_platform, "tiangong_read"), (regular, "_operator_read"),
                      (regular, "_upstream_audit"), (regular, "tiangong_read"),
                      (regular, "latest_completed_process_audit"), (regular, "load_binding"),
                      (conversion, "_operator_read"), (conversion, "_conversion_upstream_ready"),
                      (conversion, "_probe_conversion_rev"), (source, "probe_revision")]:
        guard = Mock(side_effect=AssertionError("Tiangong must not be called"))
        monkeypatch.setattr(obj, name, guard)
        checks.append(guard)
    start = push_policy.counts()
    yield
    assert push_policy.counts()[0] == start[0]
    for guard in checks:
        guard.assert_not_called()


def rows(day, hour, *, result=False):
    for i, (primary, name) in enumerate(CHANNELS):
        if result and primary == "公海":
            continue
        yield {"期次": PERIOD, "分区日期": f"202612{day}", "分区小时": str(hour), "一级渠道": primary,
               "渠道": name, "部门": "SEC", "record_id": str(i), "记录键": f"{i}|conversion_fact|a|b|c|d",
               "年级": "高一", "经理": "经理甲", "主管": "主管甲", "顾问": "顾问甲", "顾问账号": "acct",
               "退前线索": 100, "退后线索": 100, "好友标记": 80, "首call等待时长小时": 1,
               "8min标记": 50, "15min标记": 55, "24h首call标记": 70, "沟通标记": 45,
               "总通时秒": 120, "外呼次数": 10, "首节到课标记": 8, "收款": 100, "净收款": 90, "退费": 10,
               "当期收款": 80, "当期退费": 0, "当期净收款": 80, "成交人头": 1, "报科数": 2,
               "成交周期天数分子": 3, "成交周期成交人数分母": 1}


def offline_sources_and_senders(monkeypatch, runner, day, hour, clock):
    calls = []
    def read(coords, identity, filters, fields):
        assert filters["conditions"] == [["期次", "==", PERIOD]]
        calls.append(coords["table_id"])
        result = calls[-1] == conversion.TABLE_ID
        data = list(rows(day, hour - int(result), result=result))
        return data, dict(rev=42+int(result), has_more=False, pages=2, records_count=len(data))
    monkeypatch.setattr(base_snapshot, "_read", read)
    sent = {}
    keys = set()
    def invoke(args, *unused):
        def arg(flag):
            return args[args.index(flag) + 1]
        sender_id = sec._config()["sender"]["open_id"]
        if args[1] == "+chat-members-list":
            data = dict(users=[], user_total=0, has_more=False, bots=[dict(member_id=sender_id)], bot_total=1)
        elif args[1] == "chats":
            data = dict(name=special._config()["target_chat_display_name"])
        elif args[1] == "+search-user":
            data = dict(users=[], queries=[])
        elif args[1] == "images":
            data = dict(image_key="img_offline")
        elif args[1] == "+messages-send":
            data = {}
            if "--dry-run" not in args:
                key = arg("--idempotency-key")
                assert key not in keys
                keys.add(key)
                mid = f"om_test{len(keys)}"
                sent[mid] = dict(message_id=mid, msg_type="post", content=arg("--markdown"),
                                 chat_id=arg("--chat-id"), sender=dict(open_bot_id=sender_id))
                data["message_id"] = mid
        elif args[1] == "+messages-mget":
            data = dict(messages=[sent[arg("--message-ids")]])
        else:
            pytest.fail("Unexpected offline operation " + args[1])
        return json.dumps(dict(ok=True, data=data))

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock()

    def child(command, **kwargs):
        output = io.StringIO()
        with monkeypatch.context() as child_patch, redirect_stdout(output):
            child_patch.setattr(sys, "argv", command[1:])
            child_patch.setenv("PUSH_SLOT_STATE", kwargs["env"]["PUSH_SLOT_STATE"])
            (conversion_sender if runner is conversion else sender).main()
        return SimpleNamespace(returncode=0, stdout=output.getvalue())

    for module in (sender, conversion_sender, push_policy, qingcheng_schedule):
        monkeypatch.setattr(module, "datetime", Clock)
    monkeypatch.setattr(runtime, "_invoke", invoke)
    monkeypatch.setattr(regular.subprocess, "run", child)
    return calls, sent


@pytest.mark.parametrize("runner,day,hour,minute,audience", [
    (regular, 16, 13, 50, ""), (partner, 16, 13, 50, ""), (special, 16, 13, 50, ""),
    (sec, 16, 16, 0, ""), (conversion, 18, 13, 52, "standard"), (conversion, 18, 13, 50, "dept")])
def test_daily_batches(guarded, runner, day, hour, minute, audience, monkeypatch, tmp_path):
    options = dict(now=datetime(2026, 12, day, hour, minute, tzinfo=ZONE), output=tmp_path)
    calls, sent = offline_sources_and_senders(monkeypatch, runner, day, hour, lambda: options["now"])
    if runner in (regular, conversion):
        options.update(confirm_send=True)
    if audience:
        options.update(audience=audience)
    result = runner.run(**options)
    summaries = result.get("reports", result.get("channels"))
    outcomes = [item for key, value in summaries.items() for item in value.get("groups", {key: value}).values()]
    assert all(item["status"] in ("sent_verified", "skipped_schedule_disabled") for item in outcomes), outcomes
    assert len(sent) == sum(item["status"] == "sent_verified" for item in outcomes) > 0
    if runner is sec:
        assert len(sent) == 8
    if audience:
        assert not summaries["public_pool"]["conversion_has_output"]
        assert summaries["public_pool"]["conversion_rev"] == 43
    expected = [source.TABLE_ID] + ([conversion.TABLE_ID] if audience else [])
    assert calls == expected
    runner.run(**options)
    assert calls == expected and len(sent) == sum(item["status"] == "sent_verified" for item in outcomes)


def test_mget_and_explicit_compatibility(monkeypatch):
    message = dict(chat_id="chat", message_id="om_x", sender={"open_bot_id": "bot"}, msg_type="post",
                   content="img_x " + PERIOD, mentions=[{"id": "ou_x"}])
    def verify():
        return sender._verify_message("chat", "om_x", "img_x", PERIOD, {"ou_x"}, "bot")
    api = Mock(return_value={"messages": [message]})
    monkeypatch.setattr(sender, "_data", api)
    assert verify()["verified"]
    assert api.call_count == 1 and api.call_args.args[0][1:4] == ["+messages-mget", "--message-ids", "om_x"]
    api.side_effect = [RuntimeError("unknown command"), {"messages": [message]}]
    assert verify()["verified"] and api.call_args.args[0][1] == "+chat-messages-list"
    api.side_effect = runtime.LarkTransportError("network")
    with pytest.raises(runtime.LarkTransportError):
        verify()
    assert api.call_count == 4
    assert resend.decide("sent", "om_x", readback_available=False) == resend.UNVERIFIABLE
    assert resend.decide("sent", "om_x") == resend.REVERIFY


def test_member_reads_scoped_by_chat(monkeypatch):
    cli = Mock(return_value=json.dumps(dict(users=[dict(member_id="id")], user_total=1, has_more=False)))
    monkeypatch.setattr(runtime, "_invoke", cli)
    with push_policy.batch():
        assert not im.mention_nonmembers("chat", {}, "bot", 60)
        cli.assert_not_called()
        for chat in ("chat", "chat", "other"):
            assert im.mention_nonmembers(chat, {"A": "id", "B": "another"}, "bot", 60) == ["B"]
        assert cli.call_count == 2


def test_no_eligible_conversion_terminal_without_reread(monkeypatch, tmp_path, guarded):
    def read(coords, identity, filters, fields):
        data = list(rows(18, 13, result=coords["table_id"] == conversion.TABLE_ID))
        for row in data:
            row["退后线索"] = 0
        return data, dict(rev=42, has_more=False, pages=1, records_count=len(data))
    monkeypatch.setattr(base_snapshot, "_read", read)
    options = dict(now=datetime(2026, 12, 18, 13, 50, tzinfo=ZONE), output=tmp_path,
                   confirm_send=True, audience="dept")
    for minute in (50, 52):
        options["now"] = options["now"].replace(minute=minute)
        result = conversion.run(**options)
        assert result["channels"]["public_pool"]["groups"]["dept"]["status"] == "skipped_no_eligible_rows"
        monkeypatch.setattr(conversion, "shared_fetch", lambda *a, **kw: pytest.fail("terminal report reloaded"))


def test_missing_required_field_is_terminal(monkeypatch, tmp_path, guarded):
    data = list(rows(16, 13))
    for row in data:
        del row["15min标记"]
    fake = Mock(return_value=(data, dict(rev=7, has_more=False, pages=1, records_count=len(data))))
    monkeypatch.setattr(base_snapshot, "_read", fake)
    for minute in (50, 52):
        result = special.run(now=datetime(2026, 12, 16, 13, minute, tzinfo=ZONE), output=tmp_path)
        statuses = {entry["status"] for entry in result["channels"].values()}
        assert statuses == ({"blocked_prepare"} if minute == 50 else {"blocked_terminal"})
        monkeypatch.setattr(special.sources, "process_audit", lambda *a: pytest.fail("terminal report reloaded"))
    fake.assert_called_once()
