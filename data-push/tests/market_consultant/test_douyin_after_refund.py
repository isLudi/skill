"""No browser or Feishu process is invoked by these tests."""
from contextlib import closing, nullcontext
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch
import json

import pytest

from lark_delivery.core import catalog
from lark_delivery.core.registry import adapter_for
from lark_delivery.domains.market_consultant import douyin_after_refund as report
from lark_delivery.domains.market_consultant import douyin_dashboard as dashboard
from lark_delivery.domains.market_consultant import douyin_slots as slots
from lark_delivery.domains.market_consultant import douyin_retry as retry


@pytest.fixture
def config():
    return catalog.load_channel(report.KEY)


def test_binding(config):
    assert adapter_for(config) is report
    assert config["schedule"]["first_send_at"] == "2026-12-18T16:00:00+08:00"
    config["targets"][0]["chat_id"] = "oc_wrong"
    with pytest.raises(dashboard.ReportError):
        report.validate_definition(config)


def test_eligible_days_and_random_bounds(config):
    assert not slots.draw(config, date(2026, 12, 17))
    assert len(slots.draw(config, date(2026, 12, 18))) == 3
    for i in range(7):
        d = date(2026, 12, 21) + timedelta(days=i)
        assert dashboard.friday(d) == "20261225期"
        first = slots.draw(config, d, lambda n: 0)
        last = slots.draw(config, d, lambda n: n-1)
        assert [t.strftime("%H:%M") for t in first] == (["16:00", "18:20", "20:40"] if i >= 3 else [])
        assert [t.strftime("%H:%M") for t in last] == (["18:19", "20:39", "22:59"] if i >= 3 else [])
    assert dashboard.friday(date(2026, 12, 21)) == "20261225期"
    assert dashboard.friday(date(2026, 12, 31)) == "20270101期"


def test_draw_survives_restart_and_no_catch_up(config, tmp_path):
    config["state_dir"] = str(tmp_path)
    d = date(2026, 12, 18)
    with patch.object(slots, "draw", wraps=slots.draw) as draw:
        first = slots.planned(config, d)
        assert slots.planned(config, d) == first
        assert draw.call_count == 1
    at = first[0]
    assert slots.wait_for_slot(config, at, now=lambda: at)[0] == at
    with pytest.raises(dashboard.ReportError):
        slots.wait_for_slot(config, at, now=lambda: at + timedelta(minutes=1))
    assert slots.wait_for_slot(config, at.replace(hour=23)) is None


def pivot(config):
    key = "temporary_measure"
    rows = [{"322466": "20261225期", "322470": "", key: "0"}]
    for name, value in [("青橙项目部", "87.011"), ("菁英班学部", "0"),
                        ("精品班学部", "45.22"), ("市场部", "76.67")]:
        rows.append({"322466": "20261218期", "322470": name, "322468": "", "322471": "",
                     key: value, "else": "900"})
    return {"unitId": config["source"]["unit_id"], "unitName": config["source"]["unit_name"],
            "hasMore": False, "page": {"pageNo": 1, "pageTotal": 1, "totalSize": len(rows)},
            "title": [{"paramId": k, "name": v} for k, v in
                      [("322466", "期次"), ("322470", "学部"), ("322468", "年级"), ("322471", "部门"),
                       ("else", "单效(当期)"), (key, "退后单效")]],
            "formatMap": {"退后单效": {"decimalPlaces": 1}},
            "pivotFilterValue": [[{"paramId": "322466", "orgParamType": 2, "checkValue": ["20261218期"]}]],
            "data": rows}


def test_exact_grain_and_metric(config):
    values = dashboard.parse_pivot(pivot(config), config, "20261218期")
    assert list(values.items()) == [("市场部", "76.7"), ("精品班学部", "45.2"), ("青橙项目部", "87.0")]


def test_renumbered_pivot_with_reordered_measures(config):
    data = pivot(config)
    new_keys = {f["paramId"]: f"published_{i}" for i, f in enumerate(data["title"])}
    for f in data["title"]:
        f["paramId"] = new_keys[f["paramId"]]
    data["title"][-2:] = data["title"][-2:][::-1]
    data["data"] = [{new_keys[k]: val for k, val in row.items()} for row in data["data"]]
    data["pivotFilterValue"][0][0]["paramId"] = new_keys["322466"]
    assert dashboard.parse_pivot(data, config, "20261218期") == {
        "市场部": "76.7", "精品班学部": "45.2", "青橙项目部": "87.0"}
    data["title"][-1]["name"] = "退后单效"
    with pytest.raises(dashboard.ReportError, match="重复"):
        dashboard.parse_pivot(data, config, "20261218期")


def test_filters_resolve_names_after_republish(config):
    src = config["source"]
    fields = [dict(fieldId=f"new_{i}", filterUnitId=f"unit_{i}",
                   format=dict(displayFilterName=label, condition="in", orgParamType=2))
              for i, label in enumerate(["渠道", "年级", "期次"])]
    detail = dict(unitId=src["unit_id"], unitName=src["unit_name"], modelId=src["model_id"],
                  unitType="u_pivot", unitFilterList=fields)
    result = dashboard.filters(detail, src, config["channel"])
    assert [f["filterValue"] for f in result] == [["抖音私信"], [], []]
    assert result[0]["paramId"] == "new_0"
    fields[-1]["fieldId"] = fields[0]["fieldId"]
    with pytest.raises(dashboard.ReportError, match="标识缺失或重复"):
        dashboard.filters(detail, src, config["channel"])
    fields[-1]["fieldId"] = "new_2"
    fields[-1]["format"]["displayFilterName"] = "渠道"
    with pytest.raises(dashboard.ReportError):
        dashboard.filters(detail, src, config["channel"])


def test_message_uses_live_period_and_values(config):
    values = {"青橙项目部": "87.0", "市场部": "76.7", "精品班学部": "45.2"}
    assert dashboard.render(config, "20261218期", values) == (
        "【抖音私信】20261218期\n市场部　76.7\n精品班学部　45.2\n青橙项目部　87.0")
    values["市场部"] = "81.0"
    assert dashboard.render(config, "20261225期", values).splitlines()[:2] == [
        "【抖音私信】20261225期", "市场部　81.0"]


@pytest.mark.parametrize("fault", [
    "null", "wrong_week", "duplicate", "grade", "title", "more", "missing", "wrong_expansion",
])
def test_bad_pivots_stop(config, fault):
    data = pivot(config)
    row = data["data"][-1]
    if fault == "null":
        row["temporary_measure"] = None
    elif fault == "wrong_expansion":
        data["pivotFilterValue"][0][0]["paramId"] = "322470"
    elif fault == "wrong_week":
        row["322466"] = "20261225期"
    elif fault == "duplicate":
        row["322470"] = "青橙项目部"
    elif fault == "grade":
        row["322468"] = "初三"
    elif fault == "title":
        data["title"][-1]["name"] = "退前单效"
    elif fault == "more":
        data["hasMore"] = True
    else:
        row["322470"] = "其他"
    with pytest.raises(dashboard.ReportError):
        dashboard.parse_pivot(data, config, "20261218期")


def test_disabled_does_not_open_browser(config):
    config["schedule"]["enabled"] = False
    with patch.object(report, "log"), patch.object(report, "read_live") as read:
        with pytest.raises(dashboard.ReportError):
            report.schedule(config, config["targets"][0])
        read.assert_not_called()


def test_dashboard_capture_rejects_wrong_usql_identity(config, monkeypatch):
    monkeypatch.syspath_prepend(str(dashboard.SKILLS_ROOT / "usql-web-query-operator" / "scripts"))
    from _shared.errors import UsageError

    args = SimpleNamespace(env_file=None, state_path=dashboard.SKILLS_ROOT / "unused-state",
                           artifacts_dir=dashboard.SKILLS_ROOT / "unused-artifacts",
                           browser_channel=None, executable_path=None)
    browser, context = Mock(), Mock()
    page = context.new_page.return_value
    parser = Mock()
    parser.parse_args.return_value = args
    with patch("read_dashboard.cli.build_parser", return_value=parser), \
            patch("_shared.env.load_env_file"), patch("_shared.fs_utils.ensure_runtime"), \
            patch("_shared.browser.import_playwright", return_value=lambda: nullcontext(None)), \
            patch("_shared.browser.launch_context", return_value=(browser, context)), \
            patch.object(dashboard, "platform_operation", return_value=nullcontext()), \
            patch("usql_web_query.query_auth.query_credentials", return_value=("expected", "fixture")), \
            patch("_shared.auth.ensure_authenticated"), \
            patch("usql_web_query.query_auth.verify_query_identity", side_effect=UsageError("account mismatch")) as verify, \
            patch.object(dashboard, "capture") as capture:
        with pytest.raises(UsageError, match="account mismatch"):
            dashboard.read_live(config, "20261218期")
        verify.assert_called_once_with(page, "expected")
        capture.assert_not_called()
        browser.close.assert_called_once()


def test_one_time_while_paused(config, tmp_path, monkeypatch):
    config["schedule"]["enabled"] = False
    monkeypatch.setattr(report.catalog, "load_channel", lambda key: config)
    target = config["targets"][0]
    ctx = dict(definition=config, target=target, text="测试", period=dashboard.current_period(),
               ocr_verified=True, read_at=datetime.now(dashboard.TZ).isoformat(), task_ids="1")
    monkeypatch.setattr(report, "log", Mock())
    monkeypatch.setattr(report, "prepare", Mock(return_value=ctx))
    monkeypatch.setattr(report, "dry_run", Mock())
    monkeypatch.setattr(report, "save_json", Mock())
    monkeypatch.setattr(report, "readback", Mock())
    send = Mock(return_value=json.dumps(dict(ok=True, identity="bot", data={"message_id": "om_mock"})))
    monkeypatch.setattr(report, "run_lark", send)
    db = slots.database
    monkeypatch.setattr(slots, "database", lambda cfg: db(dict(cfg, state_dir=str(tmp_path))))
    assert report.send_now(config, target, "once-test", preflight=True) == 0
    send.assert_not_called()
    assert report.send_now(config, target, "once-test") == 0
    with pytest.raises(dashboard.ReportError):
        report.send_now(config, target, "once-test")
    send.assert_called_once()
    report.readback.assert_called_once_with(ctx, "om_mock")
    assert not config["schedule"]["enabled"]


def test_schedule_respects_first_day_and_uses_saved_minutes(config, tmp_path, monkeypatch):
    config["schedule"]["enabled"] = True
    config["state_dir"] = str(tmp_path)
    target = config["targets"][0]
    first = date(2026, 12, 18)
    assert slots.planned(config, first - timedelta(days=1)) == []
    chosen = slots.planned(config, first)
    assert len(chosen) == 3
    with patch.object(slots, "draw", side_effect=AssertionError("must reuse saved times")):
        for i, (start, end) in enumerate(slots.bounds(config, first)):
            now = iter([start, chosen[i]])
            value = slots.wait_for_slot(config, start, now=lambda: next(now), sleep=lambda _: None)
            assert value == (chosen[i], end, f"2026-12-18-window-{i+1}")
    monkeypatch.setattr(report, "attempt", Mock(return_value=0))
    monkeypatch.setattr(slots, "wait_for_slot", Mock(return_value=value))
    monkeypatch.setattr(report, "sys", SimpleNamespace(executable="pythonw.exe"))
    monkeypatch.setattr(report, "log", Mock())
    assert report.schedule(config, target) == 0
    report.attempt.assert_called_once_with(config, target, value)


@pytest.mark.parametrize("failure", ["ocr", "preflight", "send", "readback", "none"])
def test_one_claim_even_on_failure(config, tmp_path, monkeypatch, failure):
    config["state_dir"] = str(tmp_path)
    config["schedule"]["enabled"] = True
    target = config["targets"][0]
    now = datetime.now(dashboard.TZ)
    slot = (now, now + timedelta(minutes=10), "first")
    ctx = dict(definition=config, target=target, text="测试", period=dashboard.current_period(),
               ocr_verified=True, read_at=now.isoformat())
    prepare = Mock(return_value=ctx, side_effect=ValueError if failure == "ocr" else None)
    preflight = Mock(side_effect=ValueError if failure == "preflight" else None)
    send = Mock(return_value=json.dumps(dict(ok=True, identity="bot", data={"message_id": "om_mock"})),
                side_effect=TimeoutError if failure == "send" else None)
    monkeypatch.setattr(report, "log", Mock())
    monkeypatch.setattr(report.catalog, "load_channel", lambda key: config)
    monkeypatch.setattr(report, "prepare", prepare)
    monkeypatch.setattr(report, "dry_run", preflight)
    monkeypatch.setattr(report, "run_lark", send)
    monkeypatch.setattr(retry.time, "sleep", Mock())
    monkeypatch.setattr(report, "find_delivery", Mock(return_value=None))
    monkeypatch.setattr(report, "readback", Mock(side_effect=ValueError if failure == "readback" else None))
    if failure == "none":
        assert report.attempt(config, target, slot) == 0
    else:
        with pytest.raises(ValueError):
            report.attempt(config, target, slot)
    assert report.attempt(config, target, slot) == 0
    assert prepare.call_count == 1
    assert send.call_count == (4 if failure == "send" else int(failure not in ("ocr", "preflight")))
    if failure == "send":
        assert all(call == send.call_args for call in send.call_args_list)
        assert [c.args[0] for c in retry.time.sleep.call_args_list] == [15, 30, 60]
    with closing(slots.database(config)) as db:
        state, = db.execute("SELECT status FROM deliveries").fetchone()
        assert state == {"ocr": "failed", "preflight": "failed", "send": "uncertain",
                         "readback": "sent_unverified", "none": "sent_verified"}[failure]
        assert slots.claim(db, slots.delivery_key(config, "next"), "next")


def test_simulate_three_previews_never_delivers(config, tmp_path, monkeypatch):
    config["state_dir"] = str(tmp_path)
    monkeypatch.setattr(report, "validate_definition", Mock())
    result = dict(period="20261218期", read_at="test", text="测试", ocr_verified=True,
                  values={}, task_ids="1", timings_s=[])
    monkeypatch.setattr(report, "prepare", Mock(return_value=result))
    monkeypatch.setattr(report, "dry_run", Mock())
    monkeypatch.setattr(report, "deliver", Mock(side_effect=AssertionError()))
    assert report.simulate(config) == 0
    assert report.prepare.call_count == report.dry_run.call_count == 3
    report.deliver.assert_not_called()
    assert not (tmp_path / "delivery.sqlite3").exists()


@pytest.mark.parametrize("lost", [False, True])
def test_delayed_reply_never_posts_twice(config, tmp_path, monkeypatch, lost):
    cfg = dict(config, state_dir=str(tmp_path))
    target = cfg["targets"][0]
    now = datetime.now(dashboard.TZ)
    ctx = dict(definition=cfg, target=target, period=dashboard.current_period(), ocr_verified=True,
               text="本次预演", read_at=now.isoformat())
    success = json.dumps({"ok": True, "identity": "bot", "data": {"message_id": "om_read"}})
    send = Mock(return_value=success, side_effect=TimeoutError if lost else None)
    monkeypatch.setattr(retry.time, "sleep", Mock())
    monkeypatch.setattr(report, "log", Mock())
    monkeypatch.setattr(report, "run_lark", send)
    monkeypatch.setattr(report, "find_delivery", Mock(return_value="om_read"))
    monkeypatch.setattr(report, "dry_run", Mock())
    monkeypatch.setattr(report, "readback", Mock(side_effect=[TimeoutError, {}]))
    monkeypatch.setattr(report.catalog, "load_channel", lambda key: cfg)
    with closing(slots.database(cfg)) as db:
        assert slots.claim(db, "mock", "immediate-test")
        mid = report._deliver_verified(ctx, "immediate-test", now, now + timedelta(minutes=8), db, "mock")
        assert mid == "om_read"
        send.assert_called_once()
        assert report.readback.call_count == 2
        assert report.find_delivery.call_count == int(lost)
        assert db.execute("SELECT status FROM deliveries").fetchone() == ("sent_verified",)


def test_budget_shared_between_steps_and_rate_limit(monkeypatch):
    waits = []
    monkeypatch.setattr(retry.time, "sleep", waits.append)
    budget = retry.Budget(Mock())
    assert budget.run("dashboard", Mock(side_effect=[TimeoutError, "ok"])) == "ok"
    assert budget.run("chat", Mock(side_effect=[RuntimeError("HTTP 429"), "ok"])) == "ok"
    read = Mock(side_effect=TimeoutError)
    with pytest.raises(TimeoutError):
        budget.run("readback", read)
    assert read.call_count == 2 and waits == [15, 120, 60]


def test_no_retry_on_wrong_recipient_or_expired_window(monkeypatch):
    monkeypatch.setattr(retry.time, "sleep", Mock())
    budget = retry.Budget(Mock(), datetime.now(dashboard.TZ) + timedelta(seconds=7))
    with pytest.raises(dashboard.ReportError):
        budget.run("chat", Mock(side_effect=dashboard.ReportError("群配置不符")))
    with pytest.raises(TimeoutError):
        budget.run("dashboard", Mock(side_effect=TimeoutError))
    retry.time.sleep.assert_not_called()
    assert budget.used == 0


def test_safe_diagnostics():
    err = RuntimeError('sensitive detail "code": 99991400')
    assert retry.diagnosis(err) == {"cause": "rate_limit", "api_code": 99991400, "error_type": "RuntimeError"}


def test_dashboard_timeout_reports_innermost_step_without_browser_details():
    trace = dashboard.ReadTrace()
    trace.call("channel_open", lambda: None)
    failure = TimeoutError("Timeout 15000ms exceeded; private browser details")
    with pytest.raises(TimeoutError) as caught:
        with trace.step("channel_response"):
            trace.call("channel_close", Mock(side_effect=failure))
    info = retry.diagnosis(caught.value)
    assert info["cause"] == "timeout" and info["timeout_ms"] == 15000
    assert info["dashboard_step"] == "channel_close" and info["step_elapsed_s"] >= 0
    assert set(info["steps_s"]) == {"channel_open"}
    assert "private" not in json.dumps(info)


def test_dashboard_timeout_keeps_shared_backoff_and_details(monkeypatch):
    emit = Mock()
    waits = []
    monkeypatch.setattr(retry.time, "sleep", waits.append)
    mock = Mock(side_effect=[TimeoutError("Timeout 30000ms exceeded"), "ready"])
    result = retry.Budget(emit).run("dashboard", lambda: dashboard.ReadTrace().call("panel_mount", mock))
    assert result == "ready" and waits == [15]
    assert emit.call_args.kwargs["dashboard_step"] == "panel_mount"
    assert emit.call_args.kwargs["timeout_ms"] == 30000


def test_dashboard_failure_does_not_preload_model_or_send(config, monkeypatch):
    from lark_delivery.domains.market_consultant import douyin_ocr
    engine = Mock(side_effect=AssertionError("model used before a frame was available"))
    monkeypatch.setattr(report, "sys", SimpleNamespace(executable="pythonw.exe"))
    monkeypatch.setattr(report, "log", Mock())
    monkeypatch.setattr(report, "run_lark", Mock(side_effect=AssertionError("unexpected IM call")))
    monkeypatch.setattr(douyin_ocr, "ocr_engine", engine)
    monkeypatch.setattr(report, "ocr_engine", engine, raising=False)
    monkeypatch.setattr(report, "read_live", Mock(side_effect=TimeoutError))
    monkeypatch.setattr(retry.time, "sleep", Mock())
    with pytest.raises(dashboard.ReportError, match="TimeoutError"):
        report.prepare(config, config["targets"][0])
    assert report.read_live.call_count == 4
    engine.assert_not_called()
    report.run_lark.assert_not_called()
