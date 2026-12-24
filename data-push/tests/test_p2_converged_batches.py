"""Exercise real registered runners, calendars, locks, logs and persisted delivery state offline."""
from dataclasses import replace
from datetime import datetime, timedelta
import json
from unittest.mock import Mock

import pytest

import run_batch_market_channel_reports as reports
import run_batch_market_koc_volume as koc
import run_batch_qingcheng_process as process
import run_batch_qingcheng_sec as sec
import run_batch_qingcheng_transformation as transformation
from tests import test_p1_base_first_market as market
from tests import test_p1_base_first_qingcheng as qing
from lark_delivery.common import base_snapshot, batch_runner as runner, push_log, push_policy
from lark_delivery.core.locks import runner_lock
from lark_delivery.paths import SKILL_ROOT
from lark_delivery.domains.market_consultant import grade9_daily_runner, volume_runner

market_guarded = market.guarded
qing_guarded = qing.guarded
BATCHES = [module.BATCH for module in (koc, reports, process, sec, transformation)]
TIMES = "12:00 13:20 13:50 13:52 14:00 16:00 17:20 17:50 17:52 18:00 19:00 20:00 21:50 21:52 22:00".split()
QING = (qing.regular, qing.partner, qing.special, qing.sec, qing.conversion)


def at(day, hhmm):
    return datetime.fromisoformat(f"2026-12-{day}T{hhmm}").replace(tzinfo=runner.ZONE)


class Clock:
    def __init__(self, now):
        self.now = now
        self.waits = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        assert len(self.waits) < 5
        self.waits.append(seconds)
        self.now += timedelta(seconds=seconds)

    def run(self, batch):
        return runner.execute(batch, clock=self, sleeper=self.sleep)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "LOCK_ROOT", tmp_path / "locks")
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path / "logs")
    for module in QING:
        monkeypatch.setattr(module, "STATE", tmp_path / module.__name__)
    original = market.catalog.load_channel

    def local(name, *args, **kwargs):
        definition = original(name, *args, **kwargs)
        return dict(definition, state_dir=str(tmp_path / definition["channel_id"]))

    monkeypatch.setattr(market.catalog, "load_channel", local)
    before = push_policy.counts()[0]
    yield
    assert push_policy.counts()[0] == before
    logs = list(tmp_path.rglob("*.result.json"))
    if runner.LOCK_ROOT.exists():
        assert logs
    for path in logs:
        assert json.loads(path.read_text(encoding="utf-8"))["tiangong_read_calls"] == 0


def test_natural_week_all_times_and_17_converged_schedules():
    actual, expected = [], []
    schedules = {key.split("/")[1]: market.catalog.load_channel(key)["schedule"]
                 for key in market.catalog.registry()["channels"]}
    for day in range(14, 21):
        for hhmm in TIMES:
            instant = at(day, hhmm)
            for batch in BATCHES:
                jobs = batch.plan(instant)
                for job in jobs:
                    actual.append((job.slot, job.name))
                    if batch.domain == "market_consultant":
                        assert job.deadline == job.slot.replace(minute=51)
                    elif job.name.startswith("transformation"):
                        assert job.deadline == job.slot + timedelta(minutes=53)
                        friday = "20261211期" if day == 14 else "20261218期"
                        assert qing.conversion._period(job.slot.date()) == friday
                        assert job.slot.minute == (50 if job.name.endswith("dept") else 52)
                    else:
                        assert job.deadline == job.slot + timedelta(minutes=51)
                if batch == transformation.BATCH and hhmm == "13:52":
                    assert not jobs
            # Independent oracle from the pre-convergence definitions.
            for name, schedule in schedules.items():
                hours = schedule.get("weekend_hours", schedule["hours"]) if instant.weekday() >= 5 else schedule["hours"]
                if instant.hour in hours and instant.minute == schedule["send_minute"]:
                    expected.append((instant, name))
            if day in (15, 16, 17) and hhmm in ("13:50", "17:50", "21:50"):
                expected.extend([(instant, "process"), (instant, "partner_process")])
                if hhmm == "13:50":
                    expected.append((instant, "special_process"))
            if day != 14 and hhmm in ("12:00", "16:00", "20:00"):
                expected.append((instant, "sec_process"))
            if day in (14, 18, 19, 20):
                if hhmm == "13:50":
                    expected.append((instant, "transformation_dept"))
                if hhmm in ("13:52", "17:52", "21:52"):
                    expected.append((instant, "transformation"))
    assert sorted(actual) == sorted(expected)
    assert len(set(name for _, name in actual)) == 17
    assert len(actual) == 197


def test_offline_only_now_and_no_lock_on_dry_run(capsys):
    for batch in BATCHES:
        assert runner.main(batch, ["--dry-run", "--now", "2026-12-18T13:50"]) == 0
        assert json.loads(capsys.readouterr().out)["dry_run"]
        with pytest.raises(SystemExit):
            runner.main(batch, ["--now", "2026-12-18T13:50", "--confirm-send"])
    assert not runner.LOCK_ROOT.exists()


def test_lock_and_channel_failure_are_isolated():
    seen = []

    def run(job):
        seen.append(job.name)
        if len(seen) == 1:
            raise SystemExit(2)
        return 0

    clock = Clock(at(16, "14:00"))
    batch = replace(reports.BATCH, dispatch=run)
    with runner_lock(runner.LOCK_ROOT / batch.task):
        assert clock.run(batch) == 1
        assert seen == []
    assert clock.run(batch) == 1
    assert seen == list(reports.CHANNELS)


@pytest.mark.parametrize("elapsed,expected", [(155, ["transformation_dept", "transformation"]),
                                              (3300, ["transformation_dept"])])
def test_late_dept_does_not_shift_standard_slot_or_cutoff(elapsed, expected):
    clock = Clock(at(18, "13:50"))
    seen = []

    def run(job):
        seen.append(job.name)
        if len(seen) == 1:
            clock.now += timedelta(seconds=elapsed)
            raise ValueError("dept failed")
        assert job.slot == at(18, "13:52") and clock() >= job.slot
        return 0

    assert clock.run(replace(transformation.BATCH, dispatch=run)) == 1
    assert seen == expected and not clock.waits


@pytest.mark.parametrize("ready,delays,attempts", [(True, [60], 2), (False, [60, 180, 300], 4)])
def test_pending_source_has_one_finite_wait_loop(monkeypatch, ready, delays, attempts):
    clock = Clock(at(16, "13:50"))
    reads = []

    def read(*args):
        reads.append(clock())
        if not ready or len(reads) == 1:
            raise push_policy.SourcePending("writing")
        return [{"期次": qing.PERIOD}], dict(rev=1, pages=1, records_count=1, has_more=False)

    def dispatch(job):
        base_snapshot.snapshot("qingcheng", dict(base_token="offline", table_id="fixture"),
                               "user", qing.PERIOD, at=job.slot)
        return 0

    monkeypatch.setattr(base_snapshot, "_read", read)
    assert clock.run(replace(process.BATCH, dispatch=dispatch)) == int(not ready)
    assert clock.waits == delays and len(reads) == attempts


@pytest.mark.parametrize("batch,day,time,source,expected", [
    (process.BATCH, 16, "13:50", qing.regular, 12),
    (sec.BATCH, 16, "16:00", qing.sec, 8),
    (transformation.BATCH, 18, "13:50", qing.conversion, 11)])
def test_qing_real_runners_and_receipts(qing_guarded, monkeypatch, tmp_path, batch, day, time, source, expected):
    clock = Clock(at(day, time))
    reads, sent = qing.offline_sources_and_senders(monkeypatch, source, day, clock().hour, clock)
    assert clock.run(batch) == 0
    assert len(sent) == expected
    assert reads == [qing.source.TABLE_ID] + ([qing.conversion.TABLE_ID] if day == 18 else [])
    if day == 18:
        assert clock.waits == [120]
        assert all(msg["chat_id"] != "oc_7e4ac041d00e583b49749b9a0d01a64c" for msg in sent.values())
        assert any(msg["chat_id"] == "oc_be403f4efca7f1adcb0d18a066308627" for msg in sent.values())
        for folder in ("dept/slots/20261218-1350", "slots/20261218-1352"):
            data = json.loads((source.STATE / folder / "batch.json").read_text(encoding="utf-8"))
            assert not data["channels"]["public_pool"]["conversion_has_output"]
    # A fresh process has no in-memory or cross-process source cache.
    monkeypatch.setenv("CODEX_PUSH_COORDINATOR_ROOT", str(tmp_path / "empty-cache"))
    reads.clear()
    assert Clock(at(day, time)).run(batch) == 0
    assert reads == [] and len(sent) == expected


def test_mixed_historical_receipt_and_empty_terminal(qing_guarded, monkeypatch):
    slot = at(16, "16:00")
    folder = qing.sec.STATE / "slots" / "20261216-1600"
    reads, sent = qing.offline_sources_and_senders(monkeypatch, qing.sec, 16, 16, lambda: slot)
    assert Clock(slot).run(sec.BATCH) == 0
    name = "sec_no_friend_supervisor"
    receipt = folder / name / "send_receipt.json"
    receipt.rename(receipt.with_suffix(".saved"))
    qing.sec.save_skip(receipt.parent, qing.PERIOD, slot, name, "skipped_no_source_rows")
    assert (receipt.parent / "terminal_status.json").is_file()
    reads.clear()
    forbidden = Mock(side_effect=AssertionError("terminal reports must not read the source"))
    monkeypatch.setattr(base_snapshot, "shared_base_snapshot", forbidden)
    assert Clock(slot).run(sec.BATCH) == 0
    forbidden.assert_not_called()
    assert not reads and len(sent) == 8


@pytest.mark.parametrize("batch,time,expected", [
    (reports.BATCH, "14:00", 1), (koc.BATCH, "13:20", 1), (koc.BATCH, "17:20", 2)])
def test_market_real_runners(market_guarded, monkeypatch, tmp_path, batch, time, expected):
    clock = Clock(at(16, time))
    monkeypatch.setattr(market, "SLOT", clock())
    monkeypatch.setattr(market.scheduler, "now", clock)
    monkeypatch.setattr(market.scheduler, "verify_bot", Mock())
    for module in (grade9_daily_runner, volume_runner, market.volume_adapter):
        monkeypatch.setattr(module, "datetime", market.Clock)
    monkeypatch.setattr(market.FeishuReportPorts, "verify_target", Mock(return_value={"name": "test", "name_changed": False}))
    monkeypatch.setattr(market.FeishuReportPorts, "search_users", Mock(side_effect=ValueError("offline")))
    monkeypatch.setattr(market.scheduler.gp, "upload_image", Mock(return_value="img_test"))
    send = Mock(return_value={"message_id": "om_test"})
    monkeypatch.setattr(market.scheduler.gp, "send_markdown", send)
    monkeypatch.setattr(market.scheduler, "receipt_readback", Mock(return_value={"verified": True}))
    raw = base_snapshot._read

    def include_business(*args, **kwargs):
        rows, audit = raw(*args, **kwargs)
        if "实际进量" in rows[0]:
            rows.append(dict(rows[0], 渠道="KOC"))
            audit.update(records_count=len(rows))
        elif time == "17:20":
            rows.append(dict(rows[-1], 规则="a-b-KOC", lead_id="business"))
            audit.update(records_count=len(rows))
        elif time == "14:00":
            for name in ("grade9_supervisor_bundle", "high_school_supervisor_bundle"):
                for component in market.definition(name)["components"]:
                    for i in range(12):
                        rows.append(dict(rows[0], 渠道=component["source_values"][0],
                                         年级=component["grades"][0], lead_id=component["id"] + str(i)))
            audit.update(records_count=len(rows))
        return rows, audit

    monkeypatch.setattr(base_snapshot, "_read", include_business)
    assert clock.run(batch) == 0
    assert len(market_guarded) == expected
    assert len(list(tmp_path.rglob("deliveries.sqlite3"))) == len(batch.plan(clock()))
    if batch == koc.BATCH:
        assert send.call_count == (3 if time == "13:20" else 2)
    else:
        assert market.delivery.api.called
    before = market.delivery.api.call_count
    market_guarded.clear()
    monkeypatch.setenv("CODEX_PUSH_COORDINATOR_ROOT", str(tmp_path / "empty-cache"))
    send.reset_mock()
    assert clock.run(batch) == 0
    assert not market_guarded and not send.called and market.delivery.api.call_count == before


def test_installation_allowlist_and_direct_actions():
    script = (SKILL_ROOT / "scripts/install_converged_push_tasks.ps1").read_text(encoding="utf-8")
    assert script.isascii()
    assert not any(word in script for word in ("Start-ScheduledTask", "TempTables", "PT2M", "run_hidden_push"))
    for module in QING:
        config = module._batch() if hasattr(module, "_batch") else module._config()
        assert script.count("'" + config["windows_task_name"] + "'") == 1
    assert script.count("'" + qing.conversion._batch()["dept_schedule"]["windows_task_name"] + "'") == 1
    for batch in BATCHES:
        plan = next(line for line in script.splitlines() if f"Name='{batch.task}'" in line)
        if batch is reports.BATCH:
            assert "Times='14:00','19:00'; WeekendTimes='18:00','22:00'" in plan
            assert sorted(batch.triggers) == ["14:00", "18:00", "19:00", "22:00"]
        else:
            assert plan.split("Times=")[1].strip("}").replace("'", "").split(",") == list(batch.triggers)
        days = [at(14 + d, "12:00").strftime("%A") for d in batch.weekdays]
        if len(days) < 7:
            assert all(day in plan for day in days)
