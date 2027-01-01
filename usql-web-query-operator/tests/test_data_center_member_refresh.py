"""Offline tests, no production account, network or synchronization."""
from dataclasses import replace
from datetime import datetime
from pathlib import Path
import sys
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from usql_web_query import data_center_member_refresh as member
from usql_web_query import data_center_write as writer
from usql_web_query.data_center import DataCenterDataset, DataCenterDatasetSql, DataCenterScheduleRun
from usql_web_query.data_center_replacement import (
    DataCenterSqlReplacementPlan, build_replacement_plan, sql_sha256,
)


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 7, 14, 13, 30, 0, 550000, tzinfo=tz)


def row(key, start, status="SUCCESS"):
    return DataCenterScheduleRun(str(key), start, start, 0, status)


OLD = row(7, "2026-07-14 10:05:00")
OTHER = row(8, "2026-07-14 13:00:00")
NEW = row(9, "2026-07-14 13:30:01")


class Fake:
    def __init__(self, detail):
        self.detail = detail
        self.history = {"111,112": [OTHER, OLD], "112": [OLD]}
        self.requests = []
        self.page = MagicMock()
        self.page.wait_for_timeout.side_effect = AssertionError("Unexpected poll iteration")
        self.ack = "112"

    def fetch_schedule_runs(self, group, *, page_size):
        return list(self.history[group])

    def fetch_dataset_sql(self, dataset):
        assert dataset == self.detail.dataset
        return self.detail

    def discover_datasets(self):
        return [self.detail.dataset]

    def post_json(self, endpoint, payload):
        self.requests.append((endpoint, payload))
        assert endpoint == "set/schedules/executeOnce" and payload == {"id": "112"}
        self.history["111,112"].insert(0, NEW)
        self.history["112"].insert(0, NEW)
        return {"status": "success", "errorCode": 0, "data": self.ack}


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setattr(member, "CLAIMS", tmp_path / "claims")
    monkeypatch.setattr(member, "datetime", Clock)
    dataset = DataCenterDataset("menu_set_a", "menu_set_a", "example", "1111", "225",
                                "root", "owner", "2026-01-01", ("Root", "市场顾问部", "青橙项目部", "example"))
    detail = DataCenterDatasetSql(dataset, "select 1", "5", "0", {
        "modelId": 1111,
        "schedule": {"taskStatus": True, "isExpire": False, "taskId": "111,112",
                     "dateRange": ["2026-06-30", "2026-09-28"]},
        "dataParamList": [{"fieldName": "x", "paramId": 5, "fieldType": "BIGINT"}],
    })
    plan = build_replacement_plan(domain="qingcheng", dataset_sql=detail,
                                  sql_file=tmp_path / "raw.sql", replacement_sql=detail.execute_sql,
                                  allow_noop=True)
    return Fake(detail), plan, detail


def run(client, plan, detail):
    progress = dict(preview={"status": "success", "errorCode": 0, "metaCount": 1},
                    save_skipped_reason="confirmed_exact_hash_noop_refresh",
                    post_save_sql_sha256=plan.current_sql_sha256,
                    editor_readback_sha256=plan.current_sql_sha256)
    return member.refresh_member_once(client=client, plan=plan, saved=detail, progress=progress,
                                      interval_ms=1, timeout_ms=1000)


@pytest.mark.parametrize("target", ["1111", "11", "113", "111,112", "", " 112"])
def test_unbound_id_never_reaches_platform(case, target):
    c,p,d = case
    with pytest.raises(UsageError, match="exact task"):
        member.bind_member(c, p, d, target)
    assert not c.requests


@pytest.mark.parametrize("bad", [[], [row(6, "2026-07-13 09:00:00")],
                                 [row(7, "2026-07-14 10:05:00", "FAILED")],
                                 [row(8, "2026-07-14 14:30:00")]])
def test_requires_completed_member_today(case, bad):
    c,p,d = case
    c.history["112"] = bad
    c.history["111,112"] = [OTHER] + bad
    with pytest.raises(UsageError):
        member.bind_member(c, p, d, "112")
    assert not c.requests


def test_rejects_unrelated_history_modified_plan_and_sql_change(case):
    c,p,d = case
    bound = member.bind_member(c,p,d,"112")
    assert "member_refresh" not in p.policy
    assert bound.plan_sha256 != p.plan_sha256
    payload = bound.to_json()
    payload["policy"]["member_refresh"]["task_id"] = "111"
    with pytest.raises(UsageError, match="hash"):
        DataCenterSqlReplacementPlan.from_json(payload)
    c.history["111,112"] = [OTHER]
    with pytest.raises(UsageError, match="both histories"):
        member.bind_member(c,p,d,"112")
    changed = build_replacement_plan(domain="qingcheng", dataset_sql=d, sql_file=Path(p.sql_file),
                                     replacement_sql="select 2", allow_noop=True)
    with pytest.raises(UsageError, match="no-op"):
        member.bind_member(c,changed,d,"112")
    assert not c.requests


@pytest.mark.parametrize("drift", ["schedule", "fields", "group", "sql", "owner", "member"])
def test_drift_rejected_before_request(case, drift):
    c,p,d = case
    bound = member.bind_member(c,p,d,"112")
    if drift == "schedule":
        d.detail_payload["schedule"]["dateRange"][0] = "2026-06-29"
    elif drift == "fields":
        d.detail_payload["dataParamList"][0]["paramId"] = 33
    elif drift == "group":
        c.history["111,112"].insert(0, row(10,"2026-07-14 13:15:00"))
    elif drift == "sql":
        d = replace(d, execute_sql="select 3")
    elif drift == "owner":
        d = replace(d, dataset=replace(d.dataset, owner="other"))
    elif drift == "member":
        c.history["112"] = [OTHER]
    with pytest.raises(UsageError):
        run(c,bound,d)
    assert not c.requests


def test_group_only_or_member_only_never_accepted(case, monkeypatch):
    c,_,_ = case
    def poll():
        now = iter([0,0,2])
        monkeypatch.setattr(member.time, "monotonic", lambda: next(now))
        c.page.wait_for_timeout.side_effect = None
        return member._poll(c,"111,112","112",{"7","8"},Clock.now(member.LOCAL),1000,5)
    c.history["111,112"].insert(0, NEW)
    with pytest.raises(UsageError, match="No matching"):
        poll()
    c.history["111,112"].remove(NEW)
    c.history["112"].insert(0, NEW)
    with pytest.raises(UsageError, match="No matching"):
        poll()


@pytest.mark.parametrize("batch", [[row(11,"2026-07-14 13:29:59")],
                                    [row(11,"2026-07-14 13:30:05","FAILED")],
                                    [NEW,row(12,"2026-07-14 13:30:03")]])
def test_wrong_time_failure_or_ambiguity_never_accepted(case, batch):
    c,_,_ = case
    c.history["112"] = batch + [OLD]
    c.history["111,112"] = batch + [OTHER, OLD]
    with pytest.raises(UsageError):
        member._poll(c,"111,112","112",{"7","8"},Clock.now(member.LOCAL),1000,5)


def test_uncertain_or_wrong_echo_consumes_claim(case):
    c,p,d = case
    bound = member.bind_member(c,p,d,"112")
    c.ack = "111,112"
    with pytest.raises(UsageError, match="acknowledge"):
        run(c,bound,d)
    c.history = {"111,112": [OTHER, OLD], "112": [OLD]}
    with pytest.raises(UsageError, match="already attempted"):
        run(c,bound,d)
    assert len(c.requests) == 1


def test_executor_preview_readback_and_one_member_write(case, monkeypatch):
    c,p,d = case
    bound = member.bind_member(c,p,d,"112")
    monkeypatch.setattr(writer, "_wait_for_editor_sql_hash", lambda **kwargs: d.execute_sql)
    monkeypatch.setattr(writer, "_set_codemirror_sql", lambda *args: None)
    monkeypatch.setattr(writer, "_get_codemirror_sql", lambda *args: d.execute_sql)
    monkeypatch.setattr(writer, "_require_success_response", lambda *args, **kwargs: {
        "status":"success","errorCode":0,"data":{"result":{"meta":[{}],"data":[]}}
    })
    e = writer.DataCenterReplacementExecutor(page=c.page, client=c, plan=bound,
        replacement_sql=d.execute_sql, preview_timeout_ms=1000, refresh_timeout_ms=1000,
        poll_interval_ms=1)
    got = e.execute()
    assert got["fully_verified"] and got["refresh_triggered"]
    assert not got["remote_sql_saved"] and not got.get("save_request_attempted")
    assert got["post_save_sql_sha256"] == sql_sha256(d.execute_sql)
    assert got["combined_history_verified"] and got["member_history_verified"]
    assert got["latest_run"]["id"] == "9" and got["refresh_task_id"] == "112"
    assert c.requests == [("set/schedules/executeOnce", {"id":"112"})]
    c.page.get_by_text.assert_not_called()
