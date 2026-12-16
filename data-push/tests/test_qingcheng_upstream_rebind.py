"""Upstream rebinding for the Qingcheng process push: qing2lark -> qing2lark_guocheng.

The task was renamed (and republished as V29) on 2026-09-28 while keeping the same
immutable Nezha task id. These tests pin the reviewed binding and the two places a
rename leaks into: the execution ledger keeps the name a row was created with, and
the stage log filename carries the task name.
"""

import hashlib
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CONFIG_DIR = Path(__file__).resolve().parents[1] / "config/departments/qingcheng"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("qingcheng_process_rebind", SCRIPTS / "run_qingcheng_process.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

PROCESS_REFERENCE = {"task_key": "qingcheng.process"}
REVIEWED = {
    "project_id": 308, "folder": "吕帅", "menu_id": 103625, "task_id": 47728,
    "nezha_task_id": 67318, "task_name": "qing2lark_guocheng", "owner": "lvshuai01",
    "published_version": "V41", "version_id": 224568, "exec_file_id": 871465,
    "source_sha256": "49a66d4a4b5d4a937ab79cb1cacef39f3974bcc1a71f9e4f8a294966f52749bf",
    "audit_schema": "market2lark-two-period-audit-v1", "table_id": "tblXU4tla3bY36DE",
}
BATCH_FILES = ("process_batch_preview.json", "sec_process_batch.json", "special_process_batch.json",
               "partner_process_batch.json")
SLOT = datetime(2026, 9, 29, 14, 2, tzinfo=ZoneInfo("Asia/Shanghai"))


def upstream(path):
    return json.loads(path.read_text(encoding="utf-8"))["upstream"]


def test_every_qingcheng_process_batch_uses_the_same_producer_key():
    for name in BATCH_FILES:
        assert upstream(CONFIG_DIR / name) == PROCESS_REFERENCE, name


def test_process_runner_loads_a_new_binding_without_changing_batch_config(monkeypatch):
    new_binding = {**REVIEWED, "published_version": "V42", "version_id": 225001, "exec_file_id": 872001}

    def load(task_key, *, expected_domain, config_root):
        assert task_key == "qingcheng.process"
        assert expected_domain == "qingcheng"
        assert config_root == CONFIG_DIR.parents[1]
        return new_binding

    monkeypatch.setattr(MODULE, "load_binding", load)
    batch = MODULE._batch()
    assert batch["upstream"] == PROCESS_REFERENCE
    assert batch["upstream_binding"] == new_binding
    assert batch["windows_task_name"] == "Codex-Lark-Qingcheng-Process-GroupPush"


def test_operator_read_uses_the_configured_identity(monkeypatch):
    captured = []

    class Result:
        returncode = 0
        stdout = json.dumps({"ok": True, "read_only": True, "remote_mutations": 0, "artifact_dir": "x"})
        stderr = ""

    def run(argv, **kwargs):
        captured.append(argv)
        return Result()

    monkeypatch.setattr(MODULE.subprocess, "run", run)
    MODULE._operator_read({**REVIEWED, "menu_id": 104002, "task_name": "qing_process_current"},
                          "list-execution-history", "--limit", "50")
    argv = captured[0]
    assert argv[argv.index("--task-name") + 1] == "qing_process_current"
    assert argv[argv.index("--folder") + 1] == "吕帅"
    assert argv[argv.index("--menu-id") + 1] == "104002"
    assert argv[argv.index("--project-id") + 1] == "308"


def _artifact(tmp_path, *, row_name="qing2lark", stage_name="stage_4123_qing2lark_guocheng.log",
              exec_file_id=871465, trigger="EXECUTE", execution_id=173400001, row_count=3,
              status=6, field_count=33):
    period = MODULE._period(SLOT.date())
    current_hour = MODULE._expected_upstream_period_time(SLOT)
    history_dir = tmp_path / "history"
    history_dir.mkdir(parents=True)
    row = {
        "id": execution_id, "taskId": 67318, "taskName": row_name, "status": status,
        "periodTime": current_hour, "planRunTime": current_hour, "startTime": current_hour,
        "triggerSource": 0 if trigger == "SCHEDULE" else 1,
        "runConfig": json.dumps({"projectId": 308, "execFileId": exec_file_id, "triggerSourceEnum": trigger}),
    }
    (history_dir / "history.json").write_text(json.dumps({"executions": [row]}), encoding="utf-8")
    audit = {"schema_version": "market2lark-two-period-audit-v1", "field_count": field_count, "row_count": row_count,
             "periods": {period: {"snapshots": [["20260928", "19"]], "row_count": row_count,
                                  "channel_counts": {"顾问未加好友": row_count}}}}
    log_dir = tmp_path / "log"
    log_dir.mkdir(parents=True)
    (log_dir / stage_name).write_text("\n".join([
        "process表快照清单：{0}".format(json.dumps(audit, ensure_ascii=False)),
        f"目标多维表格校验通过：table_id={REVIEWED['table_id']}",
        "渠道映射版本：qingcheng-full-link-attribution-v1",
        "新记录回读校验通过",
        f"新记录创建完成：{row_count}条",
        "最终回读校验通过：{0}条".format(row_count),
        "SUCCESS: 青橙项目部最新两期{0}过程数据已独立覆盖写入并回读通过".format(period),
        "exit_code:  0",
    ]), encoding="utf-8")
    (log_dir / "execution.json").write_text(json.dumps({
        "scope": {"project_id": 308, "menu_id": 103625, "task_id": 47728,
                  "nezha_task_id": 67318, "execution_id": execution_id},
        "execution": row, "execution_detail": {"status": status},
        "stages": [{"metadata": {"statusDesc": "success", "taskId": 67318}, "log_file": stage_name,
                    "log_sha256": hashlib.sha256((log_dir / stage_name).read_bytes()).hexdigest()}],
        "identity": {"name": "lvshuai01"},
        "diagnostic": {"classification": "execution_success"},
    }), encoding="utf-8")
    return history_dir, log_dir


def test_sec_uses_completed_writer_without_a_fixed_slot_and_waits_for_replacement(monkeypatch, tmp_path):
    history_dir, log_dir = _artifact(tmp_path)
    path = history_dir / "history.json"
    history = json.loads(path.read_text(encoding="utf-8"))
    current = history["executions"][0]
    previous_hour = datetime.fromisoformat(current["periodTime"]) - timedelta(hours=2)
    current.update(periodTime=previous_hour.isoformat(sep=" "), startTime=previous_hour.isoformat(sep=" "),
                   endTime=(previous_hour + timedelta(minutes=15)).isoformat(sep=" "))
    queued = {"id": current["id"] + 1, "status": 0, "planRunTime": SLOT.strftime("%Y-%m-%d %H:%M:%S")}
    history["executions"].append(queued)
    path.write_text(json.dumps(history), encoding="utf-8")
    monkeypatch.setattr(MODULE, "_operator_read", lambda _, command, *args: {
        "artifact_dir": str(history_dir if command == "list-execution-history" else log_dir)})
    period = MODULE._period(SLOT.date())
    result = MODULE.latest_completed_process_audit(period, REVIEWED)
    assert result["execution_id"] == current["id"] and result["upstream_period_time"] == current["periodTime"]
    assert result["completed_at"].endswith(":15:00+08:00")
    queued.update(status=1, dispatchTime=queued["planRunTime"])
    path.write_text(json.dumps(history), encoding="utf-8")
    with pytest.raises(ValueError, match="Base may be replacing"):
        MODULE.latest_completed_process_audit(period, REVIEWED)


def _audit(tmp_path, *, binding=REVIEWED, **kwargs):
    history_dir, log_dir = _artifact(tmp_path, **kwargs)

    def fake(bound, command, *args):
        assert bound is binding
        return {"artifact_dir": str(history_dir if command == "list-execution-history" else log_dir)}

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(MODULE, "_operator_read", fake)
        return MODULE._upstream_audit(MODULE._period(SLOT.date()), SLOT, binding)


def test_audit_requires_the_resolved_release_and_reports_it(tmp_path):
    new_binding = {**REVIEWED, "published_version": "V42", "version_id": 225001, "exec_file_id": 872001}
    result = _audit(tmp_path / "new", binding=new_binding, exec_file_id=872001)
    assert (result["task_key"], result["version_id"], result["exec_file_id"]) == (
        "qingcheng.process", 225001, 872001)
    with pytest.raises(ValueError, match="published execution file changed"):
        _audit(tmp_path / "previous", binding=new_binding)


def test_audit_accepts_both_the_old_and_new_execution_row_name(tmp_path):
    for row_name in ("qing2lark_guocheng", "qing2lark"):
        result = _audit(tmp_path / row_name, row_name=row_name)
        assert result["snapshot"] == ["20260928", "19"]
        assert result["period_row_count"] == 3
        # AUDIT_CHANNELS maps 顾问未加好友 to public_pool only.
        assert result["expected_counts"] == {"public_pool": 3, "private": 0, "douyin_dm": 0}


def test_audit_maps_on_the_hour_local_slot_to_the_upstream_40_minute_run():
    slot = datetime(2026, 10, 1, 12, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
    assert MODULE._expected_upstream_period_time(slot) == "2026-10-01 11:00:00"


def test_audit_accepts_either_stage_log_filename(tmp_path):
    for stage in ("stage_4123_qing2lark_guocheng.log", "stage_4123_qing2lark.log"):
        assert _audit(tmp_path / stage, stage_name=stage)["raw_channel_counts"] == {"顾问未加好友": 3}


def test_audit_rejects_an_unrelated_task_name(tmp_path):
    with pytest.raises(ValueError, match="not the qing2lark task"):
        _audit(tmp_path, row_name="qing2lark_zhuanhua")


@pytest.mark.parametrize("superseded", [831661, 837871, 840241, 841333, 841428, 850663, 851129, 855219])
def test_audit_rejects_the_superseded_exec_file(tmp_path, superseded):
    with pytest.raises(ValueError, match="published execution file changed"):
        _audit(tmp_path, exec_file_id=superseded)


def test_audit_rejects_an_hour_without_a_successful_backfill(tmp_path):
    # The 2026-09-29 20:00 shape: the SCHEDULE row died on the upstream defect and
    # no successful V29 execution exists for the hour, so the audit refuses.
    with pytest.raises(ValueError, match="No successful upstream execution"):
        _audit(tmp_path, status=7)


def test_audit_rejects_an_unrelated_stage_log(tmp_path):
    with pytest.raises(ValueError, match="stage log path or task differs"):
        _audit(tmp_path, stage_name="stage_4123_market2lark.log")


def _audit_with_other_execution(tmp_path, monkeypatch, other):
    history_dir, log_dir = _artifact(tmp_path)
    path = history_dir / "history.json"
    history = json.loads(path.read_text(encoding="utf-8"))
    history["executions"].append(other)
    path.write_text(json.dumps(history), encoding="utf-8")
    monkeypatch.setattr(MODULE, "_operator_read", lambda binding, command, *args: {
        "artifact_dir": str(history_dir if command == "list-execution-history" else log_dir)})
    return MODULE._upstream_audit(MODULE._period(SLOT.date()), SLOT, REVIEWED)


def test_audit_accepts_later_started_schedule_with_smaller_id(tmp_path, monkeypatch):
    # The real 2026-10-16 shape: the 15:40 schedule was queued before the 15:02
    # validation acquired its ID. Its newer actual start remains authoritative.
    result = _audit_with_other_execution(tmp_path, monkeypatch, {
        "id": 173400002, "periodTime": "2026-09-29 12:00:00", "status": 6,
        "startTime": "2026-09-29 12:02:00", "planRunTime": "2026-09-29 12:02:00"})
    assert result["execution_id"] == 173400001


def test_audit_rejects_newer_actual_start_even_with_smaller_id(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="A newer"):
        _audit_with_other_execution(tmp_path, monkeypatch, {
            "id": 173400000, "periodTime": "2026-09-29 12:00:00", "status": 3,
            "startTime": "2026-09-29 13:01:00"})


def test_audit_ignores_unstarted_future_queue_that_cannot_replace_base(tmp_path, monkeypatch):
    result = _audit_with_other_execution(tmp_path, monkeypatch, {
        "id": 173400002, "periodTime": "2026-09-29 15:00:00", "status": 0,
        "startTime": None, "planRunTime": "2026-09-29 15:40:00"})
    assert result["execution_id"] == 173400001


def test_audit_blocks_a_newer_dispatched_row_even_before_start_time(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="A newer"):
        _audit_with_other_execution(tmp_path, monkeypatch, {
            "id": 173400002, "periodTime": "2026-09-29 12:00:00", "status": 0,
            "startTime": None, "dispatchTime": "2026-09-29 13:01:00"})


def test_audit_rejects_missing_execution_chronology(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="chronology"):
        _audit_with_other_execution(tmp_path, monkeypatch, {"id": 173400002, "status": 0})


@pytest.mark.parametrize("field_count", [27, 30, 32])
def test_audit_rejects_unreviewed_process_field_count(tmp_path, field_count):
    with pytest.raises(ValueError, match="fields"):
        _audit(tmp_path, field_count=field_count)


def test_traffic_dimensions_require_the_reviewed_release_field_count(tmp_path):
    binding = {**REVIEWED, "audit_field_count": 50}
    assert _audit(tmp_path / "extended", binding=binding, field_count=50)["version_id"] == binding["version_id"]
    with pytest.raises(ValueError, match="fields"):
        _audit(tmp_path / "old", binding=binding, field_count=33)
    with pytest.raises(ValueError, match="fields"):
        _audit(tmp_path / "unreviewed", field_count=50)
