"""Offline host transfer tests. No task registration, credentials or remote calls."""
from contextlib import closing
from datetime import date
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from lark_delivery.core import catalog
from lark_delivery.domains.market_consultant import douyin_after_refund as report
from lark_delivery.domains.market_consultant import douyin_handoff as transfer
from lark_delivery.domains.market_consultant import douyin_slots as slots
from lark_delivery.domains.market_consultant import douyin_task as task
from lark_delivery.domains.market_consultant.douyin_dashboard import ReportError


@pytest.fixture
def destination(tmp_path, monkeypatch):
    root = tmp_path / "另一台电脑" / "new home"
    root.mkdir(parents=True)
    monkeypatch.setattr(catalog, "WORKSPACE_ROOT", root)
    cfg = catalog.load_channel(report.KEY)
    report.validate_definition(cfg)
    assert Path(cfg["state_dir"]) == root / "runtime/channel-broadcast-push/market_consultant/douyin_after_refund"
    # Use a synthetic archive, never the operator's private delivery history.
    archive = tmp_path / "history.json"
    monkeypatch.setattr(transfer, "ARCHIVE", archive)
    day = date(2026, 12, 18)
    times = [lo.isoformat() for lo, _ in slots.bounds(cfg, day)]
    rows = []
    for i, status in enumerate(("sent_verified", "uncertain", "failed"), start=1):
        slot = f"{day}-window-{i}"
        rows.append(dict(slot=slot, key=slots.delivery_key(cfg, slot), status=status,
                         digest="a" * 64, message_id="om_fixture" if i == 1 else None, at=times[i-1]))
    payload = dict(schema=1, channel=report.KEY, binding=report.BINDING, exported_at=times[-1],
                   days={day.isoformat(): times}, deliveries=rows,
                   events=[{k: v for k, v in row.items() if k != "digest" and v is not None} for row in rows])
    archive.write_text(json.dumps(dict(sha256=transfer.checksum(payload), payload=payload)), encoding="utf-8")
    return cfg


def test_empty_history_cannot_authorize_cutover(destination):
    payload = transfer.read_archive(destination)
    for key in ("events", "deliveries", "days"):
        with pytest.raises(ReportError, match="为空"):
            transfer.validate(destination, {**payload, key: []})


def test_imported_claims_do_not_replay_and_plans_do_not_change(destination):
    history = transfer.read_archive(destination)
    assert "text" not in {key for event in history["events"] for key in event}
    assert transfer.merge(destination, history) == {
        "added_days": len(history["days"]), "added_deliveries": len(history["deliveries"])}
    assert not any(transfer.merge(destination, history).values())
    transfer.verify_local(destination, history)
    with closing(slots.database(destination)) as db:
        for row in history["deliveries"]:
            assert not slots.claim(db, row["key"], row["slot"])
        assert slots.claim(db, slots.delivery_key(destination, "next"), "next")
    for d, times in history["days"].items():
        assert [t.isoformat() for t in slots.planned(destination, date.fromisoformat(d))] == times
    assert not any(transfer.merge(destination, history).values())
    with closing(slots.database(destination)) as db:
        assert db.execute("SELECT count(*) FROM deliveries WHERE slot='next'").fetchone() == (1,)


def test_history_revision_hash_and_foreign_key(destination, tmp_path):
    payload = transfer.read_archive(destination)
    wrapped = {"sha256": transfer.checksum(payload), "payload": payload}
    payload["deliveries"][0]["key"] = "dy-" + "a"*40
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(wrapped), encoding="utf-8")
    with pytest.raises(ReportError, match="校验失败"):
        transfer.read_archive(destination, path)
    with pytest.raises(ReportError, match="幂等键"):
        transfer.merge(destination, payload)
    assert not Path(destination["state_dir"]).exists()


def test_conflict_rolls_back_all_rows(destination):
    h = transfer.read_archive(destination)
    last = h["deliveries"][-1]
    with closing(slots.database(destination)) as db:
        slots.claim(db, last["key"], last["slot"])
    with pytest.raises(ReportError, match="不同投递记录"):
        transfer.merge(destination, h)
    with closing(slots.database(destination)) as db:
        assert db.execute("SELECT count(*) FROM days").fetchone() == (0,)
        assert db.execute("SELECT key,status FROM deliveries").fetchall() == [(last["key"], "reading")]


def test_secret_bearing_or_unknown_event_fields_never_exported():
    event = dict(at="2026-12-18T16:01:00+08:00", status="blocked", operation="飞书预检",
                 reason="private raw CLI message", stderr="not exportable", text="not exportable",
                 steps_s={"invalid value": "untrusted", "panel_mount": 1.25})
    assert transfer.safe_event(event) == {
        "at": event["at"], "status": "blocked", "operation": "飞书预检", "steps_s": {"panel_mount": 1.25}}


def test_import_refuses_active_task(destination, monkeypatch):
    client = pytest.importorskip("win32com.client")
    service = Mock()
    service.GetFolder.return_value.GetTasks.return_value = [
        SimpleNamespace(Name=destination["schedule"]["windows_task_name"], Enabled=True, State=3)]
    monkeypatch.setattr(client, "Dispatch", lambda name: service)
    with pytest.raises(ReportError, match="已启用"):
        transfer.execute(destination, "import-history")
    assert not Path(destination["state_dir"]).exists()


def test_runtime_escape_and_altered_suffix(destination):
    for bad in ("../other", "non-runtime", "runtime/../other", "runtime/C:/other"):
        with pytest.raises(ValueError):
            catalog._local_state("{codex_home}/"+bad)
    with pytest.raises(ReportError):
        report.validate_definition({**destination, "state_dir": destination["state_dir"] + "/other"})


def test_enabled_source_registers_disabled_only(destination, monkeypatch):
    client = pytest.importorskip("win32com.client")
    win32api = pytest.importorskip("win32api")
    root = catalog.WORKSPACE_ROOT
    executable = root / "test-env/pythonw.exe"
    machine = {"executables": {"python": str(executable.with_name("python.exe"))}}
    (root / "machine.local.json").write_text(json.dumps(machine), encoding="utf-8")
    monkeypatch.setattr(task, "WORKSPACE_ROOT", root)
    monkeypatch.setattr(task, "sys", SimpleNamespace(executable=str(executable)))
    monkeypatch.setattr(win32api, "GetUserNameEx", lambda mode: "TestUser")
    service = Mock()
    monkeypatch.setattr(client, "Dispatch", lambda name: service)
    folder = service.GetFolder.return_value
    folder.GetTasks.return_value = []
    spec = service.NewTask.return_value
    spec.Settings.RestartCount = 0
    spec.Actions.Count = 1
    spec.Actions.Item.return_value = spec.Actions.Create.return_value
    triggers = [SimpleNamespace(Type=3, Repetition=SimpleNamespace(Interval="")) for _ in range(3)]
    spec.Triggers = Mock(Create=Mock(side_effect=triggers), Count=3)
    spec.Triggers.__iter__ = Mock(return_value=iter(triggers))
    folder.RegisterTaskDefinition.return_value = SimpleNamespace(Enabled=False, Definition=spec)
    assert task.task(destination, root/"entry.py", "register-disabled") == 0
    assert spec.Settings.Enabled is False and folder.RegisterTaskDefinition.call_args.args[2] == 2
    assert [t.StartBoundary[11:16] for t in triggers] == ["16:00", "18:20", "20:40"]
    assert all(t.DaysOfWeek == 113 for t in triggers)
    assert not folder.RegisterTaskDefinition.return_value.Enabled
