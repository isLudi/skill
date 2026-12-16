"""Scheduled paths with real local slot files and no external processes."""
from contextlib import nullcontext
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

import fetch_qingcheng_process_source as source
import qingcheng_terminal as terminal
import run_qingcheng_partner_process as partner
import run_qingcheng_process as process
import run_qingcheng_sec_process as sec
import run_qingcheng_special_process as special
import run_qingcheng_transformation as conversion

TZ = ZoneInfo("Asia/Shanghai")
SLOT = datetime(2026, 12, 16, 13, 50, tzinfo=TZ)
FRIDAY = datetime(2026, 12, 18, 13, 52, tzinfo=TZ)
PERIOD = "20261218期"


def forbidden(*args, **kwargs):
    pytest.fail("unexpected source or delivery call")


def check_exit(monkeypatch, module, result):
    scope = Mock()
    monkeypatch.setattr(module, "run_scope", lambda *a: nullcontext(scope))
    monkeypatch.setattr(module, "_single_instance", lambda *a: nullcontext())
    monkeypatch.setattr(module, "run", lambda **kw: result)
    monkeypatch.setattr(sys, "argv", ["runner", "--confirm-send"])
    module.main()
    assert scope.exit_code == 0


def test_sec_two_verified_six_empty(monkeypatch, tmp_path):
    now = SLOT.replace(hour=16, minute=0)
    for name in ("sec_public_consultant", "sec_public_supervisor"):
        sec._write_json(tmp_path / name / "send_receipt.json",
                        {"status": "sent_verified", "message_id": "om_example"})
    audit = Mock(return_value={"raw_channel_counts": {"公域学霸": 2}, "period_row_count": 2,
                               "primary_secondary_counts": {"公域": {"公域学霸": 2}}})
    monkeypatch.setattr(sec, "_latest_verified_snapshot", audit)
    monkeypatch.setattr(sec, "_source_rows", forbidden)
    monkeypatch.setattr(sec, "_deliver", forbidden)
    first = sec.run(now=now, output=tmp_path)
    assert sum(v["status"] == "skipped_no_source_rows" for v in first["reports"].values()) == 6
    assert len(list(tmp_path.glob("*/terminal_status.json"))) == 6
    assert len(list(tmp_path.glob("*/send_receipt.json"))) == 2
    monkeypatch.setattr(sec, "_latest_verified_snapshot", forbidden)
    second = sec.run(now=now + timedelta(minutes=2), output=tmp_path)
    assert second["reports"] == first["reports"]
    audit.assert_called_once()
    check_exit(monkeypatch, sec, second)


@pytest.mark.parametrize("module", [partner, special, process])
def test_process_retries_blocked_then_short_circuits(monkeypatch, tmp_path, module):
    audit = Mock(side_effect=[TimeoutError("network"), {
        "raw_channel_counts": {"其他": 5}, "period_row_count": 5,
        "expected_counts": dict.fromkeys(process.AUDIT_CHANNELS, 0)}])
    monkeypatch.setattr(module, "_upstream_audit", audit)
    kwargs = {"output": tmp_path, "now": SLOT}
    if module is process:
        kwargs["confirm_send"] = True
        monkeypatch.setattr(module, "shared_fetch", forbidden)
        with pytest.raises(TimeoutError):
            module.run(**kwargs)
    else:
        monkeypatch.setattr(module, "_source", forbidden)
        assert "blocked_upstream" in str(module.run(**kwargs))
    assert not list(tmp_path.rglob("terminal_status.json"))
    first = module.run(**kwargs)
    assert list(tmp_path.rglob("terminal_status.json"))
    assert not list(tmp_path.rglob("*send*.json"))
    monkeypatch.setattr(module, "_upstream_audit", forbidden)
    second = module.run(**{**kwargs, "now": SLOT + timedelta(minutes=2)})
    assert first["channels"] == second["channels"]
    assert audit.call_count == 2
    check_exit(monkeypatch, module, second)


def test_slot_identity_and_receipt_precedence(tmp_path):
    terminal.save_skip(tmp_path, PERIOD, SLOT, "a", "skipped_no_eligible_rows")
    assert not terminal.read_skip(tmp_path, PERIOD, SLOT, "b")
    assert not terminal.read_skip(tmp_path, PERIOD, SLOT + timedelta(days=1), "a")
    assert not terminal.read_skip(tmp_path, "other", SLOT, "a")
    receipt = tmp_path / "send_receipt.json"
    receipt.write_text('{"status":"sent_unverifiable","message_id":"om_ack"}', encoding="utf-8")
    assert not terminal.read_skip(tmp_path, PERIOD, SLOT, "a")
    assert sec._receipt_status(receipt)["status"] == "sent_unverifiable"
    before = receipt.read_bytes()
    with pytest.raises(ValueError):
        terminal.save_skip(tmp_path, PERIOD, SLOT, "a", "skipped_no_source_rows")
    assert receipt.read_bytes() == before


def pool_batch(monkeypatch):
    batch = conversion._batch()
    batch["channels"] = [c for c in batch["channels"] if c["id"] == "public_pool"]
    assert batch["no_data_policy"] == "always_send_with_fallback_flag"
    monkeypatch.setattr(conversion, "_batch", lambda: batch)
    monkeypatch.setattr(conversion, "_index", lambda *a: None)
    monkeypatch.setattr(conversion, "_channel_levels", lambda *a: ("consultant",))
    monkeypatch.setattr(conversion, "_operator_read", forbidden)


@pytest.mark.parametrize("mode", ["excluded", "other", "empty", "drift", "partial", "stale", "eligible"])
def test_pool_evidence_and_fallback(monkeypatch, tmp_path, mode):
    pool_batch(monkeypatch)
    assert source.PUBLIC_POOL_CHANNELS == ("顾问未加好友", "0元信息流")
    calls = []

    def page(args, **kwargs):
        calls.append(1)
        path = Path(args[args.index("--output") + 1])
        witness = "period_snapshot" in path.name
        row = {"一级渠道": "私域" if witness else "公海", "期次": PERIOD, "record_id": "a", "记录键": "k",
               "渠道": "私域" if witness else ("顾问未加好友" if mode == "eligible" else "SEC未加好友"),
               "分区日期": "20261212" if mode == "stale" else "20261218", "分区小时": "13"}
        present = mode in {"excluded", "stale", "eligible"} or (witness and mode != "empty")
        path.write_text(json.dumps(row) if present else "", encoding="utf-8")
        manifest = {"base_token": source.BASE_TOKEN, "table_id": source.TABLE_ID,
                    "records_count": int(present), "has_more": mode == "partial",
                    "rev": 99 if witness and mode == "drift" else 42}
        path.with_suffix(".manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    monkeypatch.setattr(source, "run_lark", page)
    monkeypatch.setattr(conversion, "shared_export_conversion", forbidden)
    if mode == "eligible":
        def export(channel, period, output, **kwargs):
            output.write_text("{}\n", encoding="utf-8")
            return {"rev": 88}
        monkeypatch.setattr(conversion, "shared_export_conversion", export)
        monkeypatch.setattr(conversion, "build", lambda *a, **kw: {
            "period": PERIOD, "process_snapshot": "20261218 13:00", "conversion_snapshot": "20261218 13:00"})
        monkeypatch.setattr(conversion, "probe_revision", lambda *a: 42)
        monkeypatch.setattr(conversion, "_probe_conversion_rev", lambda *a: 88)
        cli = Mock(return_value=SimpleNamespace(returncode=0, stdout='{"readback":{"verified":true,"message_id":"om_test"}}'))
        monkeypatch.setattr(conversion.subprocess, "run", cli)
    result = conversion.run(confirm_send=True, now=FRIDAY, output=tmp_path)
    channel = result["channels"]["public_pool"]
    status = channel["groups"]["consultant"]["status"]
    if mode == "eligible":
        assert status == "sent_verified" and channel["conversion_has_output"] is False
        assert "--allow-fallback" in cli.call_args.args[0]
    elif mode in {"excluded", "other"}:
        assert status == "skipped_no_source_rows"
        assert len(calls) == (1 if mode == "excluded" else 2)
        monkeypatch.setattr(conversion, "shared_fetch", forbidden)
        again = conversion.run(confirm_send=True, now=FRIDAY + timedelta(minutes=2), output=tmp_path)
        assert again["channels"]["public_pool"]["groups"] == channel["groups"]
        check_exit(monkeypatch, conversion, again)
        return
    else:
        assert status == "blocked_prepare"
    assert not list(tmp_path.rglob("terminal_status.json"))


@pytest.mark.parametrize("name", ["process_snapshot", "conversion_snapshot"])
def test_freshness_independent(name):
    review = {"period": PERIOD, "process_snapshot": "20261218 13:00", "conversion_snapshot": "20261218 13:00"}
    review[name] = "20261215 12:00"
    with pytest.raises(ValueError, match=name):
        conversion._fresh(review, PERIOD, FRIDAY, {"freshness_max_age_minutes": 1560})


def test_nonempty_source_below_threshold_does_not_render_or_retry(monkeypatch, tmp_path):
    batch = process._batch()
    batch["channels"] = [c for c in batch["channels"] if c["id"] == "public_pool"]
    monkeypatch.setattr(process, "_batch", lambda: batch)
    monkeypatch.setattr(process, "_upstream_audit", lambda *a: {
        "snapshot": ["20261216", "13"], "expected_counts": {"public_pool": 1}})
    monkeypatch.setattr(process, "_send_group", forbidden)

    def fetch(channel, period, output):
        row = {"record_id": "one", "记录键": "row", "期次": period, "一级渠道": "公海", "渠道": "0元信息流",
               "分区日期": "20261216", "分区小时": "13", "年级": "高一", "主管": "A", "顾问账号": "B", "退后线索": 0}
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(row), encoding="utf-8")
        return {"rev": 42, "records_count": 1, "has_more": False, "snapshot": ["20261216", "13"]}

    monkeypatch.setattr(process, "fetch", fetch)
    result = process.run(confirm_send=True, now=SLOT, output=tmp_path)
    groups = result["channels"]["public_pool"]["groups"]
    assert {v["status"] for v in groups.values()} == {"skipped_no_eligible_rows"}
    monkeypatch.setattr(process, "_upstream_audit", forbidden)
    monkeypatch.setattr(process, "shared_fetch", forbidden)
    again = process.run(confirm_send=True, now=SLOT + timedelta(minutes=2), output=tmp_path)
    assert again["channels"]["public_pool"]["groups"] == groups


@pytest.mark.parametrize("kind", ["transformation", "dept"])
def test_both_task_wrappers_use_ignore_new_on_create_and_update(kind):
    root = Path(conversion.__file__).parent
    wrapper = "special_transformation" if kind == "dept" else kind
    entry = (root / f"install_qingcheng_{wrapper}_task.ps1").read_text(encoding="utf-8")
    assert "install_qingcheng_schedule_task.ps1" in entry and f"-Kind {kind}" in entry
    code = (root / "install_qingcheng_schedule_task.ps1").read_text(encoding="utf-8")
    assert "-MultipleInstances Parallel" not in code and "-MultipleInstances IgnoreNew" in code
    assert "$settings = $existing.Settings" in code and "-Trigger $triggers -Settings $settings" in code
    assert "$registered.Settings.MultipleInstances -ne $settings.MultipleInstances" in code
