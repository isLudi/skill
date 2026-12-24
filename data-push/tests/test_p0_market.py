"""Offline retry-loop and diagnostics checks with temporary ledgers."""
from contextlib import nullcontext
from datetime import datetime
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from lark_delivery.common import push_log, runtime, push_policy
from lark_delivery.common.push_errors import permanent_error
from lark_delivery.domains.market_consultant import grade_bundle_runner as bundle
from lark_delivery.domains.market_consultant import scheduler, volume_runner as volume

SLOT = datetime(2026, 12, 16, 14, tzinfo=scheduler.TZ)
MISMATCH = "published execution file changed or version does not match"


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return SLOT


def no_retry(*args, **kwargs):
    pytest.fail("unexpected sleep/retry")


@pytest.mark.parametrize("reason,category", [
    (MISMATCH, "release_mismatch"),
    ("Published market2lark source/version no longer matches", "release_mismatch"),
    ("publication differs from the exact approved source/version", "release_mismatch"),
    ("分年级播报缺少原始字段：班级", "missing_fields"),
    ("missing required field: period", "missing_fields"),
    ("configured group or sender mismatch", "identity_mismatch"),
    ("群信息回读ID不匹配", "identity_mismatch"),
    ("Bundle configuration changed after preparation", "configuration_error"),
    ("No successful upstream execution for the requested period", None),
    ("A newer upstream execution is unverified or Base may be replacing", None),
    ("Connection reset", None), ("Base revision changed", None)])
def test_classification(reason, category):
    assert permanent_error(reason) == category


@pytest.mark.parametrize("runner", [bundle, volume])
@pytest.mark.parametrize("nested", [False, True])
def test_runner_stops_once(monkeypatch, tmp_path, runner, nested):
    log = push_log.RunScope(None)
    log.event = Mock()
    monkeypatch.setattr(push_log, "run_scope", lambda *a: nullcontext(log))
    monkeypatch.setattr(runner, "runner_lock", lambda *a: nullcontext(True))
    monkeypatch.setattr(runner, "datetime", Clock)
    monkeypatch.setattr(push_policy.time, "sleep", no_retry)
    definition = {"channel_id": "test", "components": [{"id": "x"}], "state_dir": str(tmp_path),
                  "schedule": {"hours": [14], "enabled": True, "windows_task_name": "offline",
                               "first_send_at": SLOT.isoformat(), "prepare_minute": 0,
                               "send_minute": 0, "deadline_minute": 50}}
    attempt = Mock(side_effect=ValueError(MISMATCH))
    if runner is bundle:
        if nested:
            attempt = Mock(return_value={"status": "needs_attention", "outcomes": {
                "x": {"status": "blocked_prepare", "reason": "Published task source/version no longer matches"}}})
        monkeypatch.setattr(bundle, "round_once", attempt)
    else:
        monkeypatch.setattr(volume.adapter, "schedule_config", lambda *a: definition["schedule"])
        monkeypatch.setattr(volume.window, "next_check", no_retry)
        if nested:
            monkeypatch.setattr(volume.adapter, "prepare", lambda *a, **k: {})
            monkeypatch.setattr(volume.adapter, "write_preview", lambda *a: None)
            attempt = Mock(return_value={"status": "blocked_delivery", "reason": "configured group or sender mismatch"})
            monkeypatch.setattr(volume.delivery, "stage_and_send", attempt)
        else:
            monkeypatch.setattr(volume.adapter, "prepare", attempt)
    assert runner.run(definition, {}) == log.exit_code == 1
    attempt.assert_called_once()
    assert any(call.args[0] == "retry_stopped" for call in log.event.call_args_list)


@pytest.mark.parametrize("temporary", [True, False])
def test_scheduler_retries_only_temporary(monkeypatch, tmp_path, temporary):
    cfg = {"slot_reports": {"14": "volume"}, "deadline_minute": 50, "send_minute": 0}
    events = Mock()
    probe = Mock(side_effect=([TimeoutError("network")] if temporary else []) + [ValueError(MISMATCH)])
    sleep = Mock()
    monkeypatch.setattr(scheduler, "now", lambda: SLOT)
    monkeypatch.setattr(scheduler, "verify_bot", probe)
    monkeypatch.setattr(scheduler, "emit", events)
    with push_policy.batch(push_policy.RetryBudget(clock=lambda: SLOT, sleeper=sleep)):
        assert scheduler.run_slot(cfg, False, SLOT, tmp_path, None) == 1
    assert sleep.call_count == int(temporary)
    assert probe.call_count == 1 + int(temporary)
    assert events.call_args.args == ("retry_stopped",)
    assert events.call_args.kwargs["category"] == "release_mismatch"


def test_log_counts_actual_reads_per_run_and_redacts(monkeypatch, tmp_path):
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path)
    monkeypatch.setattr(runtime, "resolve_lark_cli", lambda: "fake")
    cli = Mock(return_value=SimpleNamespace(returncode=0, stdout="{}"))
    monkeypatch.setattr(runtime.subprocess, "run", cli)
    for count in (2, 0):
        with push_log.run_scope("qingcheng", "offline", f"job{count}", SLOT) as log:
            for _ in range(count):
                runtime.run_lark(["base", "+record-list", "--base-token", "hidden-value"])
            runtime.run_lark(["auth", "status"])
            log.outcome("a", "blocked_source", MISMATCH + " cookie=hidden-value")
            log.event("probe", access_token="hidden-value")
            print("Authorization: Bearer hidden-value")
            log.outcome("b", "skipped_schedule_disabled")
        result = json.loads(log.log.result_path.read_text(encoding="utf-8"))
        assert result == json.loads(log.log.index_path.read_text(encoding="utf-8").splitlines()[-1])
        assert result["needs_attention"] == ["a"]
        assert result["base_read_calls"] == count
        assert result["error_categories"] == ["release_mismatch"]
        for path in (log.log.stream_path, log.log.index_path, log.log.result_path, log.log.process_path):
            assert "hidden-value" not in path.read_text(encoding="utf-8")
    assert cli.call_count == 4


def test_log_failure_does_not_change_exit(monkeypatch, tmp_path):
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path)
    monkeypatch.setattr(push_log, "_write_atomic", Mock(side_effect=OSError("unavailable")))
    monkeypatch.setattr(push_log, "_warned", False)
    with push_log.run_scope("qingcheng", "offline", "job", SLOT) as log:
        log.outcome("x", "sent_verified")
        log.exit_code = 0
    assert log.exit_code == 0
    assert push_log._warned


def test_unhandled_network_failure_still_propagates(monkeypatch, tmp_path):
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path)
    with pytest.raises(TimeoutError):
        with push_log.run_scope("qingcheng", "offline", "test", SLOT) as log:
            raise TimeoutError("network timeout cookie=hidden-value")
    summary = json.loads(log.log.result_path.read_text(encoding="utf-8"))
    assert summary["error_categories"] == ["transport"]
    assert summary["exit_code"] == 1
    assert "hidden-value" not in log.log.stream_path.read_text(encoding="utf-8")


def test_channel_prepare_stop(monkeypatch, tmp_path):
    cfg = {"slot_reports": {"14": "volume"}, "deadline_minute": 50, "send_minute": 0}
    events = Mock()
    prepare = Mock(side_effect=ValueError("missing required field: period"))
    monkeypatch.setattr(scheduler, "now", lambda: SLOT)
    monkeypatch.setattr(scheduler, "verify_bot", lambda *a: None)
    monkeypatch.setattr(scheduler, "upstream_ready", lambda *a: {})
    monkeypatch.setattr(scheduler, "emit", events)
    monkeypatch.setattr(scheduler, "next_check", no_retry)
    monkeypatch.setattr(scheduler.vr, "prepare_context", prepare)
    assert scheduler.run_slot(cfg, False, SLOT, tmp_path, None) == 1
    prepare.assert_called_once()
    assert events.call_args.kwargs["category"] == "missing_fields"
