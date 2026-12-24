"""Zhu IP weekend routing and process-only reminders through the real adapters."""
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from lark_delivery.core import catalog
from lark_delivery.domains.market_consultant import (
    chenruichun_daily_adapter as adapter, grade_bundle_source as source,
    grade_bundle_runner as runner, grade_bundle_delivery as delivery,
)
from lark_delivery.domains.market_consultant.window import TZ, scheduled_hours
from lark_delivery.common import push_log
from tests.test_p1_base_first_market import leads, PERIOD
from run_batch_market_channel_reports import BATCH, CHANNELS, ZHU_IP


def at(day, hour):
    return datetime(2026, 12, day, hour, tzinfo=TZ)


@pytest.fixture
def definition():
    return catalog.load_channel(adapter.KEY)


def test_weekly_plan_preserves_every_other_channel(definition):
    schedule = definition["schedule"]
    for day in range(14, 21):
        weekend = day >= 19
        expected_hours = [14, 18, 22] if weekend else [14, 19]
        assert scheduled_hours(schedule, at(day, 14)) == expected_hours
        for hour in (14, 18, 19, 22):
            actual = [job.name for job in BATCH.plan(at(day, hour))]
            expected = [name for name in CHANNELS if name != ZHU_IP or hour in expected_hours] if hour in (14, 19) else []
            if hour in (18, 22) and weekend:
                expected = [ZHU_IP]
            assert actual == expected
            if hour in expected_hours:
                upstream = source.source_slot(at(day, hour), at(day, hour), schedule=schedule)
                assert upstream.hour == {14: 13, 18: 17, 19: 17, 22: 21}[hour]
            else:
                with pytest.raises(ValueError, match="configured send hours"):
                    source.source_slot(at(day, hour), at(day, hour), schedule=schedule)


@pytest.fixture
def fixed_source(monkeypatch):
    rows = [row for row in leads() if row["渠道"] == "朱汉祺"]
    # Both approved keyword families contribute to a single message.
    other = [dict(row, 渠道="朱博士-抖音199", 顾问="顾问乙", lead_id="second-" + row["lead_id"]) for row in rows]
    rows += other
    proof = {"period": PERIOD, "snapshot": ["20261216", 12],
             "evidence": {"mode": "base_first", "periods": {PERIOD: {"channel_counts": {
                 "朱汉祺": len(other), "朱博士-抖音199": len(other)}, "row_count": len(rows)}}}}
    read = Mock(return_value=(rows, proof))
    monkeypatch.setattr(source, "read", read)
    return read


@pytest.mark.parametrize("section", ["process", "result"])
def test_native_reminders_and_image_metrics(definition, fixed_source, tmp_path, section):
    target = definition["targets"][0]
    context = adapter.prepare(definition, target, state_dir=tmp_path, report_type=section)
    assert context["period"] == PERIOD
    assert context["source_channel_values"] == ["朱博士-抖音199", "朱汉祺"]
    assert len(context["artifacts"]) == 1
    assert len(context["computed_report"]["blocks"][0]["rows"]) == 2
    assert context["computed_report"]["blocks"][0]["total"]["fields"]["退后线索"] == 24
    names = [name for item in context["artifacts"] for reminder in item["reminders"] for name in reminder["names"]]
    people = {"resolved": {name: "ou_" + str(i) for i, name in enumerate(names)},
              "display_names": {name: name for name in names}}
    post = delivery.native_post(context, ["img_test"], people)
    tags = [item for row in post["zh_cn"]["content"] for item in row]
    assert sum(item["tag"] == "img" for item in tags) == 1
    if section == "process":
        assert names and any(item["tag"] == "at" for item in tags)
    else:
        assert not names
        assert not any(item["tag"] == "at" or "截面单效较低" in item.get("text", "") for item in tags)
    columns, _ = adapter.image_columns(definition, section)
    assert len(columns) == (16 if section == "process" else 12)


@pytest.mark.parametrize("day,hour", [(19, 18), (19, 22), (20, 18), (20, 22), (18, 19)])
def test_normal_runner_prepares_configured_conversion_slot(definition, fixed_source, monkeypatch, tmp_path, day, hour):
    instant = at(day, hour)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant

    monkeypatch.setattr(runner, "datetime", Clock)
    monkeypatch.setattr(push_log, "log_root", lambda: tmp_path / "logs")
    definition["state_dir"] = str(tmp_path / "state")
    assert adapter.schedule(definition, definition["targets"][0], preflight=True) == 0
    assert fixed_source.call_args.args[3] == instant
    assert (Path(definition["state_dir"]) / "slots" / instant.strftime("%Y%m%d-%H00") / "last-run.json").is_file()


def test_weekend_old_19_slot_is_rejected(definition, monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return at(19, 19)

    monkeypatch.setattr(runner, "datetime", Clock)
    with pytest.raises(ValueError, match="authorized bundle send window"):
        adapter.schedule(definition, definition["targets"][0], preflight=True)
