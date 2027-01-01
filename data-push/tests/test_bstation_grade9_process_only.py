"""The B-station supervisor and advisor groups have independent report calendars."""
from datetime import datetime
from unittest.mock import Mock

import pytest

from lark_delivery.common import push_log
from lark_delivery.core import catalog
from lark_delivery.domains.market_consultant import (
    bstation_grade9_adapter as adapter, bstation_grade9_report as report,
    grade_bundle_runner as runner, grade_bundle_delivery as delivery,
)
from lark_delivery.domains.market_consultant.delivery_ledger import connect_ledger
from tests.test_p1_base_first_market import leads, PERIOD
import export_channel_registry_records as exporter


def channel(grain):
    return catalog.load_channel("market_consultant/bstation_grade9_" + grain)


@pytest.mark.parametrize("weekday", range(7))
def test_weekly_supervisor_and_advisor_routes(weekday):
    supervisor, advisor = channel("supervisor"), channel("advisor")
    assert adapter.sections_for(supervisor, weekday) == ["process"]
    assert adapter.sections_for(advisor, weekday) == (
        ["process"] if weekday < 2 else ["process", "result"] if weekday < 4 else ["result"])
    assert supervisor["targets"][0]["chat_id"] != advisor["targets"][0]["chat_id"]
    assert supervisor["schedule"]["hours"] == [14, 19]


def test_supervisor_conversion_disabled_and_export_consistent(tmp_path):
    definition = channel("supervisor")
    with pytest.raises(ValueError, match="not configured"):
        adapter.prepare(definition, definition["targets"][0], report_type="result", state_dir=tmp_path)
    fields = exporter._operator_record("market_consultant/bstation_grade9_supervisor", definition)
    assert fields["过程数据星期"] == ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    assert fields["转化数据星期"] == fields["转化指标（逐项勾选）"] == []
    assert fields["转化文字提醒名次"] == ["不适用"]
    assert fields["过程指标展示顺序（选填）"].endswith("当期单效、截面单效")


def test_process_financial_totals_and_no_person_reminders():
    rows = [dict(row, 当期净收款=50, 净收款=100) for row in leads() if row["渠道"] == "B站信息流-亚飞"]
    for row in rows[:5]:
        row.update(主管="主管乙", 当期净收款=20, 净收款=40)
    component = dict(channel("supervisor")["components"][0], show_totals=True)
    block = report.aggregate(component, "process", rows, PERIOD)["blocks"][0]
    assert block["reminders"]["process"] == []
    assert block["total"]["fields"]["当期单效"] == pytest.approx((5 * 20 + 7 * 50) / 12)
    assert block["total"]["fields"]["截面单效"] == pytest.approx((5 * 40 + 7 * 100) / 12)


@pytest.mark.parametrize("day,hour", [(16, 14), (17, 19), (18, 14), (19, 19), (20, 14)])
def test_only_one_process_claim_through_normal_runner(day, hour, monkeypatch, tmp_path):
    instant = datetime(2026, 12, day, hour, tzinfo=runner.TZ)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant

    definition = channel("supervisor")
    definition["state_dir"] = str(tmp_path / "state")
    monkeypatch.setattr(catalog, "load_channel", lambda key: definition)
    rows = [row for row in leads() if row["渠道"] == "B站信息流-亚飞"]
    proof = {"period": PERIOD, "snapshot": [instant.strftime("%Y%m%d"), hour - 2]}
    monkeypatch.setattr(runner, "datetime", Clock)
    monkeypatch.setattr(adapter, "datetime", Clock)
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path / "logs")
    monkeypatch.setattr(adapter.source, "read", Mock(return_value=(rows, proof)))
    send = Mock(return_value={"status": "sent_verified", "message_id": "om_test"})
    monkeypatch.setattr(delivery, "stage_and_send", send)
    assert adapter.schedule(definition, definition["targets"][0]) == 0
    send.assert_called_once()
    context = send.call_args.args[1]
    assert context["section"] == "process" and not context["artifacts"][0]["reminders"]
    assert send.call_args.args[2].endswith("|bstation|process|" + PERIOD)
    with connect_ledger(tmp_path / "state") as db:
        assert db.execute("SELECT section FROM bundle_request_bindings").fetchall() == [("process",)]
