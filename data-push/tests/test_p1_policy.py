"""Real cache, pagination, CLI and retry policies with synthetic data."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from lark_delivery.common import base, base_snapshot as shared, push_log, runtime, retry
from lark_delivery.common.push_policy import batch, RetryBudget, SourcePending, RevisionDrift

NOW = datetime(2026, 12, 16, 14, tzinfo=timezone(timedelta(hours=8)))
PERIOD = "20261218期"
COORDS = {"base_token": "fixture", "table_id": "data"}
MARKER = {"base_token": "fixture", "table_id": "meta", "source_key": "sample"}


def read(**kwargs):
    return shared.snapshot("qingcheng", COORDS, "user", PERIOD, at=NOW, **kwargs)


def complete(rows):
    return rows, dict(rev=1, records_count=len(rows), has_more=False, pages=1)


@pytest.mark.parametrize("error,delays", [
    (runtime.LarkTransportError("reset"), [3, 10]), (TimeoutError(), [3, 10]),
    (SourcePending("writing"), [60, 180, 300]), (RevisionDrift(), [0, 0]),
    (KeyError("required"), []), (ValueError("wrong bot"), [])])
def test_nested_retries_share_one_budget(error, delays):
    waits = []
    fn = Mock(side_effect=error)
    with batch(RetryBudget(sleeper=waits.append)) as budget, pytest.raises(type(error)):
        budget.run(lambda: retry.retry_transport(lambda: budget.run(fn)))
    assert waits == [d for d in delays if d]
    assert fn.call_count == len(delays) + 1


def test_slot_deadline_and_restart(tmp_path):
    now = NOW
    def sleep(delay):
        nonlocal now
        now += timedelta(seconds=delay)
    first = RetryBudget(clock=lambda: now, sleeper=sleep)
    first.bind(NOW, NOW + timedelta(minutes=4), tmp_path)
    request = Mock(side_effect=SourcePending())
    with pytest.raises(SourcePending):
        first.run(request, key="one")
    assert request.call_count == 2 and now == NOW + timedelta(minutes=1)
    again = RetryBudget(clock=lambda: now, sleeper=sleep)
    again.bind(NOW, first.deadline, tmp_path)
    with pytest.raises(ValueError, match="Terminal"):
        again.run(request, key="one")
    assert request.call_count == 2 and again.used == first.used


@pytest.mark.parametrize("status", ["WRITING", "FAILED", "READY", "count", "period", "empty"])
def test_completion_marker(monkeypatch, status):
    def loader(coords, identity, filters, fields):
        if coords["table_id"] == "meta":
            return complete([dict(source_key="sample", row_count=2 if status == "count" else 1,
                                  period="20261225期" if status == "period" else PERIOD,
                                  status=status if status in ("WRITING", "FAILED") else "READY")])
        return complete([] if status == "empty" else [{"期次": PERIOD}])
    mocked = Mock(side_effect=loader)
    monkeypatch.setattr(shared, "_read", mocked)
    waits = []
    with batch(RetryBudget(sleeper=waits.append)):
        if status == "READY":
            assert read(marker=MARKER)[1]["rev"] == 1
        else:
            with pytest.raises(ValueError if status == "FAILED" else SourcePending):
                read(marker=MARKER if status != "empty" else None)
    assert waits == ([] if status in ("FAILED", "READY") else [60, 180, 300])
    assert mocked.call_count == {"FAILED": 1, "WRITING": 4, "READY": 2, "count": 8}.get(status, 4)


@pytest.mark.parametrize("bad", ["drift", "offset", "has_more", "duplicate", "ok"])
def test_torn_pages_never_cached(monkeypatch, bad):
    from lark_delivery.integrations.push_platform import coordinator_root
    offsets = []
    def fake(args, cwd, timeout):
        offset = int(args[args.index("--offset")+1])
        offsets.append(offset)
        path = Path(cwd) / args[args.index("--output")+1]
        path.write_text(json.dumps({"record_id": str(offset if bad != "duplicate" else 0),
                                    "期次": PERIOD}), encoding="utf8")
        return json.dumps(dict(rev=10+offset if bad == "drift" else 10, records_count=1,
                               has_more=None if bad == "has_more" else offset == 0,
                               next_offset=0 if bad == "offset" else 1))
    monkeypatch.setattr(base, "run_lark", fake)
    if bad == "ok":
        assert len(read()[0]) == len(read()[0]) == 2
    else:
        with pytest.raises(RevisionDrift if bad == "drift" else RuntimeError):
            read()
        assert not list(coordinator_root().rglob("*.json"))
    assert offsets == ([0, 1]*3 if bad == "drift" else [0] if bad in ("offset", "has_more") else [0, 1])


def test_cache_scope_and_lifetime(monkeypatch):
    from lark_delivery.integrations import push_platform
    clock = [10]
    monkeypatch.setattr(push_platform.time, "time", lambda: clock[0])
    def request(coords, identity, filters, fields):
        return complete([{"期次": filters["conditions"][0][2]}])
    fake = Mock(side_effect=request)
    monkeypatch.setattr(shared, "_read", fake)
    read()
    clock[0] += 999
    read()
    assert fake.call_count == 1
    for dept, who, period in [("market_consultant", "user", PERIOD), ("qingcheng", "bot", PERIOD),
                              ("qingcheng", "user", "20261225期")]:
        shared.snapshot(dept, COORDS, who, period, at=NOW)
    read(fields=["期次"])
    clock[0] += 202
    read()
    assert fake.call_count == 6


def test_logged_budget(monkeypatch, tmp_path):
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path)
    monkeypatch.setattr(runtime, "resolve_lark_cli", lambda: "fake")
    monkeypatch.setattr(runtime.subprocess, "run", Mock(return_value=SimpleNamespace(returncode=0, stdout="{}")))
    with push_log.run_scope("qingcheng", "channel", "test", NOW) as log, batch(RetryBudget(sleeper=lambda _: None)) as b:
        b.run(Mock(side_effect=[SourcePending(), True]))
        runtime.run_lark(["base", "+record-list"])
    result = json.loads(log.log.result_path.read_text(encoding="utf-8"))
    assert (result["tiangong_read_calls"], result["base_read_calls"], result["source_wait_attempts"]) == (0, 1, 1)


def test_ready_after_writer_then_network_then_revision(monkeypatch):
    writer = complete([dict(source_key="sample", status="WRITING")])
    ready = complete([dict(source_key="sample", status="READY", period=PERIOD, row_count=1)])
    fake = Mock(side_effect=[writer, ready, TimeoutError(), ready, RevisionDrift(), ready, complete([{"期次": PERIOD}])])
    monkeypatch.setattr(shared, "_read", fake)
    delays = []
    with batch(RetryBudget(sleeper=delays.append)) as budget:
        assert read(marker=MARKER)[0] == [{"期次": PERIOD}]
        assert budget.used == dict(network=1, source=1, drift=1)
    assert delays == [60, 3] and fake.call_count == 7


def test_idempotent_transport_retry_cannot_cross_deadline(monkeypatch):
    clock = [NOW]
    def sleep(delay):
        clock[0] += timedelta(seconds=delay)
    cli = Mock(side_effect=runtime.LarkTransportError("reset"))
    monkeypatch.setattr(runtime, "_invoke", cli)
    args = ["im", "+messages-send", "--idempotency-key", "original"]
    with batch(RetryBudget(NOW + timedelta(seconds=13), sleeper=sleep, clock=lambda: clock[0])):
        with pytest.raises(runtime.LarkTransportError):
            runtime.run_lark(args)
    assert cli.call_count == 2 and all(call.args[0] == args for call in cli.call_args_list)
    assert clock[0] == NOW + timedelta(seconds=3)


@pytest.mark.parametrize("day,hour", [("20261215", "05"), ("20261216", "15")])
def test_stale_and_future_partitions_never_enter_cache(monkeypatch, day, hour):
    rows = [{"期次": PERIOD, "分区日期": day, "分区小时": hour}]
    fake = Mock(return_value=complete(rows))
    monkeypatch.setattr(shared, "_read", fake)
    with batch(RetryBudget(sleeper=lambda _: None)), pytest.raises(SourcePending):
        read(max_age=timedelta(hours=4))
    assert fake.call_count == 4
    rows[0].update({"分区日期": "20261216", "分区小时": "13"})
    assert read(max_age=timedelta(hours=4))[1]["snapshot"] == ["20261216", "13"]
    assert fake.call_count == 5


def test_source_wait_stops_after_slow_initial_scan():
    now = [NOW]
    budget = RetryBudget(clock=lambda: now[0], sleeper=lambda _: pytest.fail("wait beyond 15 minutes"))
    budget.bind(NOW, NOW + timedelta(minutes=51))
    now[0] += timedelta(minutes=14, seconds=1)
    assert not budget.wait(SourcePending("writing"))


def test_slot_credits_cross_serial_child_boundary(tmp_path, monkeypatch):
    from lark_delivery.common import push_policy
    waits = []
    with batch(RetryBudget(clock=lambda: NOW, sleeper=waits.append)) as parent:
        parent.bind(NOW, NOW + timedelta(minutes=50), tmp_path)
        assert parent.wait(TimeoutError())

        @push_policy.sender_scope
        def sender():
            child = push_policy.current()
            child.clock = lambda: NOW
            child.sleep = waits.append
            assert child.wait(TimeoutError())

        def run(command, env):
            with monkeypatch.context() as patch:
                patch.setenv("PUSH_SLOT_STATE", env["PUSH_SLOT_STATE"])
                sender()

        push_policy.run_sender(run, ["fake"])
        assert not parent.wait(TimeoutError())
    assert waits == [3, 10]
