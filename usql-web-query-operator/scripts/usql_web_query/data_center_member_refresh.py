"""Target one proven member of an existing schedule for a no-change refresh."""

from __future__ import annotations

import json
import re
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

from _shared.config import DATA_CENTER_RUNTIME_DIR
from _shared.errors import UsageError

from .data_center import DataCenterClient, DataCenterDatasetSql, DataCenterScheduleRun
from .data_center_replacement import DataCenterSqlReplacementPlan, sql_sha256
from .data_center_schedule import digest, parameter_values

LOCAL = timezone(timedelta(hours=8))
CLAIMS = DATA_CENTER_RUNTIME_DIR / "replacement" / "member-intents"
PAGE_SIZE = 100


def _timestamp(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=LOCAL)
    except (TypeError, ValueError) as exc:
        raise UsageError("Missing or ambiguous synchronization timestamp") from exc


def _check_target(plan: DataCenterSqlReplacementPlan, saved: DataCenterDatasetSql,
                  member: str) -> str:
    if (plan.plan_sha256 != plan.computed_sha256() or plan.status != "ready"
            or plan.content_change or not plan.allow_noop
            or plan.current_sql_sha256 != plan.replacement_sql_sha256
            or sql_sha256(saved.execute_sql) != plan.current_sql_sha256):
        raise UsageError("A schedule member requires a reviewed exact-hash no-op refresh")
    schedule = saved.detail_payload.get("schedule") or {}
    group = str(schedule.get("taskId") or "")
    expected = dict(saved.dataset.to_json(), dataSourceId=saved.data_source_id,
                    modelId=str(saved.detail_payload.get("modelId") or ""), scheduleTaskId=group)
    if expected != plan.dataset or not expected["modelId"] or not saved.data_source_id:
        raise UsageError("Member refresh dataset identity or schedule drift")
    if schedule.get("taskStatus") is not True or schedule.get("isExpire") is not False:
        raise UsageError("Member refresh requires an active, unexpired schedule")
    members = group.split(",")
    if (len(members) < 2 or len(set(members)) != len(members)
            or not all(re.fullmatch(r"[1-9][0-9]*", value) for value in members)
            or member not in members):
        raise UsageError("Select one exact task from this dataset's multi-task schedule")
    return group


def _baseline(client: DataCenterClient, plan: DataCenterSqlReplacementPlan,
              saved: DataCenterDatasetSql, member: str) -> tuple[dict[str, Any], set[str]]:
    group = _check_target(plan, saved, member)
    combined = client.fetch_schedule_runs(group, page_size=PAGE_SIZE)
    runs = client.fetch_schedule_runs(member, page_size=PAGE_SIZE)
    if not combined or not runs or not all(row.id for row in combined + runs):
        raise UsageError("Incomplete member or combined synchronization history")
    now = datetime.now(LOCAL)
    last = runs[0]
    if (last not in combined or last.status != "SUCCESS"
            or _timestamp(last.start_time).date() != now.date()
            or not _timestamp(last.start_time) <= _timestamp(last.end_time) <= now):
        raise UsageError("Member needs a completed SUCCESS today in both histories")
    if combined[0].status not in ("SUCCESS", "FAILED") or not combined[0].end_time:
        raise UsageError("Another synchronization may still be running")
    fields = parameter_values(saved.detail_payload)
    binding = {
        "task_id": member, "max_requests": 1, "member_latest": last.to_json(),
        "combined_latest": combined[0].to_json(),
        "schedule_sha256": digest(saved.detail_payload["schedule"]),
        "fields_sha256": digest(fields), "field_count": len(fields),
    }
    return binding, {row.id for row in combined + runs}


def bind_member(client: DataCenterClient, plan: DataCenterSqlReplacementPlan,
                saved: DataCenterDatasetSql, member: str) -> DataCenterSqlReplacementPlan:
    binding, _ = _baseline(client, plan, saved, member)
    bound = replace(plan, policy={**plan.policy, "member_refresh": binding})
    return replace(bound, plan_sha256=bound.computed_sha256())


def check_member_plan(plan: DataCenterSqlReplacementPlan, saved: DataCenterDatasetSql) -> str:
    binding = plan.policy.get("member_refresh")
    if not isinstance(binding, dict) or not isinstance(binding.get("task_id"), str):
        raise UsageError("Missing reviewed member binding")
    member = binding["task_id"]
    _check_target(plan, saved, member)
    if (binding.get("max_requests") != 1
            or binding.get("schedule_sha256") != digest(saved.detail_payload["schedule"])
            or binding.get("fields_sha256") != digest(parameter_values(saved.detail_payload))):
        raise UsageError("Member refresh schedule or saved fields drifted")
    return member


def _poll(client: DataCenterClient, group: str, member: str, baseline: set[str],
          sent: datetime, timeout_ms: int, interval_ms: int) -> DataCenterScheduleRun:
    deadline = time.monotonic() + timeout_ms / 1000
    pending = None
    while time.monotonic() < deadline:
        rows = client.fetch_schedule_runs(member, page_size=PAGE_SIZE)
        new = [r for r in rows if r.id and r.id not in baseline]
        if len(new) > 1 or (new and pending and pending != new[0].id):
            raise UsageError("Ambiguous new runs on the selected schedule member")
        if new:
            run = new[0]
            pending = run.id
            if run.status in ("FAILED", "FAILURE", "CANCELLED", "CANCELED", "ERROR"):
                raise UsageError(f"Selected member synchronization failed: {run.id}")
            if run.status == "SUCCESS":
                if not sent.replace(microsecond=0) <= _timestamp(run.start_time) <= _timestamp(run.end_time):
                    raise UsageError("Synchronization is inconsistent with the manual trigger time")
                combined = client.fetch_schedule_runs(group, page_size=PAGE_SIZE)
                if run in combined:
                    return run
        client.page.wait_for_timeout(interval_ms)
    raise UsageError("No matching new SUCCESS in both member and dataset histories")


def refresh_member_once(*, client: DataCenterClient, plan: DataCenterSqlReplacementPlan,
                        saved: DataCenterDatasetSql, progress: dict[str, Any],
                        timeout_ms: int, interval_ms: int) -> DataCenterScheduleRun:
    """Called only by the locked replacement executor after preview and saved SQL readback."""
    member = check_member_plan(plan, saved)
    binding, baseline = _baseline(client, plan, saved, member)
    if binding != plan.policy["member_refresh"]:
        raise UsageError("Refresh member or combined history changed after planning")
    preview = progress.get("preview") or {}
    if (progress.get("refresh_request_attempted") or progress.get("save_request_attempted")
            or progress.get("save_skipped_reason") != "confirmed_exact_hash_noop_refresh"
            or progress.get("post_save_sql_sha256") != plan.current_sql_sha256
            or progress.get("editor_readback_sha256") != plan.current_sql_sha256
            or preview.get("status") != "success" or preview.get("errorCode") != 0
            or preview.get("metaCount") != binding["field_count"]
            or not 0 < interval_ms < timeout_ms):
        raise UsageError("Missing or inconsistent preconditions for one member refresh")
    group = plan.dataset["scheduleTaskId"]
    progress.update(phase="refresh_trigger", schedule_task_id=group, refresh_task_id=member,
                    baseline_latest_run=binding["combined_latest"],
                    baseline_member_latest_run=binding["member_latest"])
    CLAIMS.mkdir(parents=True, exist_ok=True)
    sent = datetime.now(LOCAL)
    try:
        with (CLAIMS / (plan.plan_sha256 + ".json")).open("x", encoding="utf-8") as stream:
            json.dump({"plan_sha256": plan.plan_sha256, "task_id": member,
                       "at": sent.isoformat()}, stream, ensure_ascii=True)
    except FileExistsError as exc:
        raise UsageError("This member refresh was already attempted") from exc
    progress.update(refresh_request_attempted=True, refresh_request_count=1,
                    refresh_triggered_at=sent.isoformat())
    # The native button only sends the entire list. This opt-in path binds the same
    # executeOnce operation to one reviewed member, with no group send or retry.
    result = client.post_json("set/schedules/executeOnce", {"id": member})
    if (result.get("status") != "success" or result.get("errorCode") != 0
            or str(result.get("data")) != member):
        raise UsageError("The manual refresh did not acknowledge the selected task")
    progress.update(refresh_triggered=True, phase="refresh_poll",
                    refresh_response={"status": "success", "errorCode": 0, "data": member})
    run = _poll(client, group, member, baseline, sent, timeout_ms, interval_ms)
    progress.update(member_history_verified=True, combined_history_verified=True,
                    latest_run=run.to_json(), phase="refresh_readback")
    if check_member_plan(plan, client.fetch_dataset_sql(saved.dataset)) != member:
        raise UsageError("Saved member identity changed during refresh")
    return run
