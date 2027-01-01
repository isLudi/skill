"""Offline production adapters and ledgers. No release or pre-send probes."""
from contextlib import closing
from datetime import datetime, timedelta
from unittest.mock import Mock
import pytest

from lark_delivery.common import base_snapshot, push_policy
from lark_delivery.common.report_ports import FeishuReportPorts
from lark_delivery.core import catalog
from lark_delivery.core.registry import adapter_for
from lark_delivery.domains.market_consultant import (
    grade_bundle_delivery as delivery, grade_bundle_source as bundle, bstation_grade9_source as bstation,
    grade_bundle_model, reporting, scheduler, immediate, upstream, volume_report, volume_adapter,
    grade9_daily_prepare, supervisor_report, grade_bundle_runner)
from lark_delivery.domains.market_consultant.channels import grade_compact
from lark_delivery.integrations import push_platform

SLOT = datetime(2026, 12, 16, 14, tzinfo=scheduler.TZ)
PERIOD = "20261218期"
CHANNELS = ["grade9_supervisor_bundle", "localization_advisor_bundle", "high_school_supervisor_bundle",
            "douyin_advisor_bundle", "supervisor_chenruichun", "bstation_grade9_advisor",
            "bstation_grade9_supervisor"]


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return SLOT


def definition(name):
    return catalog.load_channel("market_consultant/" + name)


def leads():
    for channel in ("西安直播江苏-抖音", "KOC-周帅数学", "KOC-孟亚飞数学", "自孵化KOC-5元纯课",
                    "B站信息流-亚飞", "朱汉祺", "抖音私信"):
        for i in range(12):
            yield {**dict.fromkeys(supervisor_report.PROCESS + supervisor_report.RESULT_REPORT, 1),
                   "年级": "初三" if channel in ("西安直播江苏-抖音", "B站信息流-亚飞") else "高一",
                   "渠道": channel, "分区日期": "20261216", "分区小时": "12", "期次": PERIOD,
                   "lead_id": channel + str(i), "顾问": "顾问甲", "顾问账号": "a", "主管": "主管甲", "经理": "经理甲",
                   "5min外呼线索数": 1, "2h外呼线索数": 1, "6h外呼线索数": 1, "联报人次": 1,
                   "退前线索": 1, "退后线索": 1,
                   "规则": "a-b-自孵化KOC", "异常流量标记": 0}


@pytest.fixture
def guarded(monkeypatch):
    from lark_delivery.domains.market_consultant import grade9_daily_runner
    monkeypatch.setattr(grade9_daily_runner, "datetime", Clock)
    forbidden = Mock(side_effect=AssertionError("Tiangong must not be called"))
    for obj, attr in [(scheduler, "upstream_ready"), (scheduler, "volume_upstream_ready"),
                      (scheduler, "operator"), (scheduler, "tiangong_read"), (push_platform, "tiangong_read"),
                      (immediate, "verify_publication"), (reporting, "assert_current_revision"),
                      (scheduler, "assert_current_revision"), (bstation, "read_clean_manifest"),
                      (catalog, "load_binding"), (volume_report, "assert_current_revisions")]:
        monkeypatch.setattr(obj, attr, forbidden)
    for module in [grade_compact, bundle, grade9_daily_prepare, grade_bundle_runner,
                   *(adapter_for(definition(n)) for n in CHANNELS)]:
        monkeypatch.setattr(module, "datetime", Clock, raising=False)
    reads = []
    def read(coords, identity, filters, fields, **kwargs):
        reads.append(coords["table_id"])
        if coords["table_id"] == "tblGUCxgUTZPjv3c":
            assert filters is None
            rows = [{"期次": PERIOD, "年级": "高一", "渠道": name, "预估量级": 20, "实际进量": 10,
                     "退前线索": 12, "退后线索": 10, "接量顾问数": 1} for name in ("自孵化KOC", "APP", "tmk3元")]
        else:
            assert filters["conditions"] == [["期次", "==", PERIOD]]
            rows = list(leads())
        return rows, dict(pages=1, rev=10, records_count=len(rows), has_more=False)
    monkeypatch.setattr(base_snapshot, "_read", read)
    monkeypatch.setattr(delivery.im, "verify_sender_membership", Mock())
    monkeypatch.setattr(delivery.im, "upload_image", Mock(return_value="img_test"))
    monkeypatch.setattr(upstream, "verify_bot", Mock())
    monkeypatch.setattr(delivery, "resolve_people", Mock(return_value={
        "resolved": {}, "display_names": {}, "fallback_reasons": {}}))
    monkeypatch.setattr(delivery, "api", Mock(return_value={"message_id": "om_test"}))
    monkeypatch.setattr(delivery, "readback", Mock(return_value={"message_id": "om_test", "verified": True}))
    start = push_policy.counts()
    yield reads
    assert push_policy.counts()[0] == start[0]
    forbidden.assert_not_called()


def test_seven_runners_share_one_read(guarded, tmp_path):
    for name in CHANNELS:
        cfg = definition(name)
        folder = tmp_path / name
        folder.mkdir()
        log = Mock(outcomes={})
        log.outcome.side_effect = lambda key, *a, **kw: log.outcomes.update({key: {}})
        with push_policy.batch(), closing(scheduler.connect_ledger(folder)) as db:
            result = grade_bundle_runner.round_once(cfg, cfg["targets"][0], db, folder, SLOT, SLOT.isoformat(),
                                                    lambda: None, False, log)
            assert result["status"] == "complete", (name, result["outcomes"])
            assert any(o["status"] == "sent_verified" for o in result["outcomes"].values()), name
    assert guarded == ["tbljWRvaqKTdrCx4"]


@pytest.mark.parametrize("name", ["self_incubated_koc_5", "business_koc_math"])
def test_koc_scheduler(guarded, tmp_path, monkeypatch, name):
    d = definition(name)
    slot = SLOT.replace(hour=13)
    monkeypatch.setattr(scheduler, "now", lambda: slot + timedelta(minutes=25))
    monkeypatch.setattr(scheduler, "verify_bot", Mock())
    monkeypatch.setattr(FeishuReportPorts, "verify_target", Mock(return_value={"name": "test", "name_changed": False}))
    monkeypatch.setattr(FeishuReportPorts, "search_users", Mock(side_effect=ValueError("offline")))
    monkeypatch.setattr(scheduler.gp, "upload_image", Mock(return_value="img_test"))
    monkeypatch.setattr(scheduler.gp, "send_markdown", Mock(return_value={"message_id": "om_test"}))
    monkeypatch.setattr(scheduler, "receipt_readback", Mock(return_value={"verified": True}))
    with push_policy.batch(), closing(scheduler.connect_ledger(tmp_path)) as db:
        cfg = catalog.schedule_config(d, d["targets"][0])
        cfg["state_dir"] = str(tmp_path)
        assert scheduler.run_slot(cfg, False, slot, tmp_path, db) == 0
        assert scheduler.gp.send_markdown.call_count == len(cfg["channels"])
    assert guarded == ["tbljWRvaqKTdrCx4"]


def test_volume_sharing(guarded, tmp_path, monkeypatch):
    monkeypatch.setattr(volume_adapter, "datetime", Clock)
    slot = SLOT.replace(hour=17)
    for name in ("app_volume", "outbound_volume"):
        d = definition(name)
        folder = tmp_path / name
        with push_policy.batch() as budget, closing(scheduler.connect_ledger(folder)) as db:
            budget.bind(slot, slot+timedelta(minutes=51))
            context = volume_adapter.prepare(d, d["targets"][0], state_dir=folder, slot=slot)
            delivery.init(db)
            assert delivery.stage_and_send(db, context, slot.isoformat(), lambda: None)["status"] == "sent_verified"
    d = definition("self_incubated_koc_5")
    with push_policy.batch() as budget:
        budget.bind(slot, slot+timedelta(minutes=51))
        cfg = catalog.schedule_config(d, d["targets"][0])
        ctx = volume_report.prepare_context(cfg, tmp_path)
        assert ctx["period"] == PERIOD and ctx["rows"][0]["实际进量"] == 10
    assert guarded == ["tblGUCxgUTZPjv3c", "tbljWRvaqKTdrCx4"]


def test_irrelevant_column_does_not_change_chart_data(guarded, tmp_path):
    d = definition("grade9_supervisor_bundle")
    rows, proof = bundle.read(d, d["targets"][0], tmp_path, SLOT)
    def calculate(data):
        return grade_bundle_model.calculate(data, proof["evidence"], PERIOD, "process", d["components"][:1])
    baseline = calculate(rows)
    assert baseline[0][0]["report"]["blocks"]
    assert calculate([dict(row, unrelated=17) for row in rows]) == baseline
    assert calculate([{k: v for k, v in row.items() if k != "6h外呼线索数"} for row in rows]) == baseline
    assert not calculate([{k: v for k, v in row.items() if k != "退后线索"} for row in rows])[0]
