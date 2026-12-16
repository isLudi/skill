"""Select reviewed Tiangong2 executions for local push consumers."""
from datetime import datetime
import json

TRIGGERS = ("SCHEDULE", "EXECUTE")


def execution_order(row):
    started = row.get("startTime") or row.get("dispatchTime")
    point = started or row.get("planRunTime") or row.get("periodTime")
    if not point:
        raise ValueError("Upstream execution chronology is missing")
    when = datetime.fromisoformat(point)
    if row.get("status") in (0, 1) and not started:
        when = datetime.min
    return when, int(row["id"])


def candidates(rows, upstream, period=None, *, market_slot=False):
    relevant = [row for row in rows if period is None or row.get("periodTime") == period]
    if len({row["id"] for row in relevant}) != len(relevant):
        raise ValueError("Duplicate upstream execution ID")
    successful = []
    for row in relevant:
        if row.get("status") != 6 or row.get("taskId") != upstream["nezha_task_id"]:
            continue
        run = json.loads(row.get("runConfig") or "{}")
        trigger = run.get("triggerSourceEnum")
        if trigger not in TRIGGERS or (market_slot and trigger == "SCHEDULE" and row.get("planRunTime") != period):
            continue
        successful.append((row, run))
    if not successful:
        raise ValueError("No successful upstream execution for the requested period")
    matching = [row for row, run in successful if run.get("execFileId") == upstream["exec_file_id"]
                and run.get("projectId", upstream["project_id"]) == upstream["project_id"]]
    if not matching:
        raise ValueError("published execution file changed or version does not match")
    ordered = sorted(matching, key=execution_order, reverse=True)
    matching_ids = {row["id"] for row in ordered}
    oldest = execution_order(ordered[-1])
    newest = execution_order(ordered[0])
    for row in rows:
        status = row.get("status")
        if row["id"] in matching_ids or status in (5, 7):
            continue
        order = execution_order(row)
        if status in (4, 6) and order > newest:
            raise ValueError("A newer upstream success has a different period, version or execution file")
        if status not in (4, 6) and order > oldest:
            raise ValueError("A newer upstream execution is unverified or Base may be replacing")
    return ordered


def first_complete(rows, verify):
    failures = []
    for row in rows:
        try:
            return verify(row)
        except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
            failures.append(f"{row['id']} ({exc})")
    raise ValueError("Successful upstream execution has incomplete log/write/readback evidence: " + "; ".join(failures))
