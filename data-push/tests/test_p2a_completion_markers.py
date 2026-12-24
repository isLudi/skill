"""Offline 2A projections and HTTP lifecycle against the host's redacted exploration."""
import ast
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, quote, urlparse
import uuid

import pytest

import qingcheng_snapshot as qing
from lark_delivery.common import base_snapshot as shared
from lark_delivery.common.push_policy import batch, RetryBudget, SourcePending
from lark_delivery.domains.market_consultant import market_snapshot as market, volume_report

SKILLS = Path(__file__).resolve().parents[2]
SOURCES = (SKILLS.parent / "runtime/usql-web-query-operator/tiangong2-task/explorations"
           / "20261216-192513-6316-244a4e61/sources")
PATCHES = SKILLS / "data-push/config/release/patches_2a"
with patch.object(sys, "path", [str(SKILLS / "usql-web-query-operator/scripts"), *sys.path]):
    from tiangong2_task import editing, maintenance, redaction

VOLUME, LEADS = "market_consultant.volume", "market_consultant.leads"
PROCESS, CONVERSION = "qingcheng.process", "qingcheng.transformation"
TASKS = {
    VOLUME: ("101900_market2lark_jinliang", "tblGUCxgUTZPjv3c"),
    LEADS: ("102754_market2lark", "tbljWRvaqKTdrCx4"),
    PROCESS: ("103625_qing2lark_guocheng", "tblXU4tla3bY36DE"),
    CONVERSION: ("103713_qing2lark_zhuanhua", "tbl9CcVtXPntqGvP"),
}
NOW = datetime(2026, 12, 16, 19, tzinfo=timezone(timedelta(hours=8)))
FIRST, SECOND = "20261218期", "20261225期"
MARKERS = json.loads(shared.MARKER_CONFIG.read_text(encoding="utf-8"))


def syntax_copy(source):
    # Redaction replaced a local variable with invalid Python. Never touch
    # quoted placeholders or write a repaired exploration back to disk.
    copy, n = re.subn(r"""(?<!['"])<redacted>""", "_masked_local", source)
    assert n == 4 and copy.replace("_masked_local", "<redacted>") == source
    return copy


def protected(source):
    regions = editing.extract_query_regions(source)
    return tuple(sha256(text.encode("utf-8")).hexdigest()
                 for text in (regions.query_text, regions.default_block))


@pytest.fixture(scope="module", params=TASKS)
def projection(request):
    key = request.param
    name, table = TASKS[key]
    raw = (SOURCES / (name + ".py")).read_bytes().decode("utf-8")
    payload, _ = maintenance._load_patch_file(PATCHES / (name[7:] + "_patch.json"))
    assert set(payload) == {"schema_version", "replacements"}
    assert payload["schema_version"] == "tiangong2-python-exact-patch-v1"
    exact = raw
    for index, item in enumerate(payload["replacements"], 1):
        old, new = item["old"], item["new"]
        assert raw.count(old) == exact.count(old) == item["expected_count"] == 1
        assert max(len(old), len(new)) <= 4096
        assert not any(redaction.SECRET_KEY.search(text) for text in (old, new))
        maintenance._validate_patch_text(old, new, index)
        assert raw.index(old) >= editing.extract_query_regions(raw).default_end
        exact = exact.replace(old, new, 1)
    projected, summary = maintenance.project_python_patch(syntax_copy(raw), payload)
    assert all(item["match_count"] == 1 for item in summary)
    assert syntax_copy(exact) == projected
    assert protected(raw) == protected(exact) == protected(projected)
    return key, table, ast.parse(projected)


def test_call_site(projection):
    key, _, tree = projection
    callers = [f.name for f in tree.body if isinstance(f, ast.FunctionDef)
               if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                      and n.func.id == "_write_with_markers" for n in ast.walk(f))]
    assert callers == ["_write_conversion_target" if key == CONVERSION else "main"]
    if key == PROCESS:
        assert CONVERSION not in ast.unparse(tree)
    if key == CONVERSION:
        assert PROCESS not in ast.unparse(tree)


class Feishu:
    """Exercise actual search/create/update/delete adapters on synthetic tables."""

    def __init__(self, key, table):
        self.key = key
        self.table = table
        self.base = MARKERS[key]["base_token"]
        self.meta = MARKERS[key]["table_id"]
        self.main = {"old": {"期次": FIRST}}
        fields = dict(source_key=[{"text": key}], period=[{"text": FIRST}], status="READY")
        self.markers = dict(first=fields, duplicate=fields, expired=dict(fields, period="20261211期"),
                            other=dict(fields, source_key="unrelated"))
        self.events = []
        self.reject = None

    def request(self, method, url, *, headers, json, timeout):
        prefix = "/open-apis/bitable/v1/apps/" + self.base + "/tables/"
        parsed = urlparse(url)
        assert parsed.netloc == "open.feishu.cn" and parsed.path.startswith(prefix)
        table, path, *rest = parsed.path[len(prefix):].split("/")
        assert path == "records" and table in (self.meta, self.table)
        records = self.markers if table == self.meta else self.main
        op = rest[0] if rest else ""
        if table == self.table:
            self.events.append(op)
        data = {}
        if op == "search":
            assert method == "POST"
            data["items"] = [dict(record_id=i, fields=f) for i, f in records.items()]
        elif op == "batch_delete":
            assert method == "POST"
            for rid in json["records"]:
                del records[rid]
        elif op == "batch_create":
            assert table == self.table and method == "POST"
            data["records"] = []
            for i, row in enumerate(json["records"]):
                rid = "main" + str(i)
                records[rid] = row["fields"]
                data["records"].append({"record_id": rid})
        else:
            assert table == self.meta
            fields = json["fields"]
            assert fields["source_key"] == self.key
            assert (method == "PUT" and op in records) or (method == "POST" and not op)
            self.events.append((method, fields.copy()))
            if self.reject == (fields["status"], fields["period"]):
                raise RuntimeError("simulated marker outage")
            records[op or "new"] = fields
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                               json=lambda: dict(code=0, data=data))


def task_namespace(projection):
    key, table, tree = projection
    http = Feishu(key, table)
    # Load functions and reviewed constants only. No JDBC imports, task
    # initialization, default credentials or external sessions.
    names = {"_marker_source", "_marker_table", "EXPECTED_TABLE_ID", "EXPECTED_CONVERSION_TABLE_ID",
             "EXPECTED_CONVERSION_VIEW_ID", "CONVERSION_BASE_URL", "DELETE_BATCH_SIZE", "CREATE_BATCH_SIZE"}
    body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
            or (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in names)]
    mapping = dict(period_name="期次", record_key="记录键", snapshot_dt="分区日期", snapshot_hour="分区小时")
    ns = dict(datetime=datetime, timedelta=timedelta, uuid=uuid, json=json, quote=quote, text_type=str,
              urlparse=urlparse, parse_qs=parse_qs, SyncError=RuntimeError, HTTP_TIMEOUT_SECONDS=1,
              HTTP_RETRIES=1, field_mapping=mapping, ALL_FIELD_MAPPING=mapping, TEXT_FIELDS=set(mapping),
              DISPLAY_TEXT_FIELDS=set(), FLOW_TEXT_FIELDS=set())
    exec(compile(ast.Module(body=body, type_ignores=[]), "<offline task>", "exec"), ns)
    assert (ns["DELETE_BATCH_SIZE"], ns["CREATE_BATCH_SIZE"]) == (500, 1000)
    rows = [{"记录键": str(i), "期次": period, "分区日期": "20261216", "分区小时": hour}
            for i, (period, hour) in enumerate([(FIRST, "17"), (SECOND, "16"), (FIRST, "17")])]

    def parse(session, value, url):
        ns["_runtime_context"] = (session, value)
        return http.base, table

    ns.update(validate_config=Mock(), query_sql="", exec_kyuubi_sql=Mock(return_value=rows),
              _activate_schema=Mock(), snapshot_audit=Mock(return_value={}), CHANNEL_MAPPING_VERSION="test",
              requests=SimpleNamespace(Session=lambda: http), get_tenant_access_token=Mock(return_value="test"),
              base_url="", parse_and_validate_base_url=parse, validate_target_fields=Mock(),
              validate_same_period_replace_volume=Mock(), validate_records=Mock(), _safe_message=str,
              _auth_headers=Mock(return_value={}), sync_summary_keys=Mock(), EXPECTED_SUMMARY_TABLE_ID="unused")
    return ns, http


@pytest.mark.parametrize("failure", [None, "final_read", "failure_marker"])
def test_main_http_lifecycle(projection, failure):
    ns, http = task_namespace(projection)
    # Qingcheng reuses the post-create read for its final ID-set check.
    qingcheng = http.key in (PROCESS, CONVERSION)
    gate = "_record_ids" if qingcheng else "verify_created_records"
    verify = ns[gate]
    error = RuntimeError("final read failed")

    def check(*args):
        result = verify(*args)
        if "batch_create" in http.events and (qingcheng or "batch_delete" in http.events):
            http.events.append("verified")
            if failure:
                raise error
        return result

    ns[gate] = check
    if failure:
        if failure == "failure_marker":
            http.reject = ("FAILED", FIRST)
        with pytest.raises(RuntimeError) as caught:
            ns["main"]()
        assert caught.value is error
    else:
        ns["main"]()
        assert len(http.main) == 3
    events = http.events
    assert events[2] == "search" and events[-3] == "verified" and events.count("verified") == 1
    assert ("batch_delete" in events and "batch_create" in events)
    assert (events.index("batch_delete") < events.index("batch_create")) == (http.key in (PROCESS, CONVERSION))
    assert set(http.markers) == {"first", "new", "other"}
    assert http.markers["other"]["source_key"] == "unrelated"
    changes = [event for event in events if isinstance(event, tuple)]
    assert [method for method, _ in changes] == ["PUT", "POST", "PUT", "PUT"]
    assert len({fields["batch_id"] for _, fields in changes}) == 1
    for period, n, hour, rid in [(FIRST, 2, "17", "first"), (SECOND, 1, "16", "new")]:
        pair = [f for _, f in changes if f["period"] == period]
        status = "FAILED" if failure else "READY"
        assert [(f["status"], f["row_count"]) for f in pair] == [("WRITING", 0), (status, 0 if failure else n)]
        for fields in pair:
            assert fields["partition"] == "20261216/" + hour and fields["batch_id"]
            datetime.strptime(fields["updated_at"], "%Y-%m-%d %H:%M:%S")
        if http.reject != (status, period):
            assert http.markers[rid] == pair[-1]


def test_writing_failure_blocks_main(projection):
    ns, http = task_namespace(projection)
    http.reject = ("WRITING", SECOND)
    with pytest.raises(RuntimeError, match="simulated marker outage"):
        ns["main"]()
    assert all(isinstance(event, tuple) for event in http.events)
    assert http.main == {"old": {"期次": FIRST}}


def ready(**kwargs):
    return dict(dict(source_key=LEADS, period=FIRST, status="READY", row_count=1,
                     partition="20261216/17", batch_id="a", updated_at="2026-12-16 18:20:00"), **kwargs)


def complete(rows):
    return rows, dict(rev=3, records_count=len(rows), pages=1, has_more=False)


@pytest.mark.parametrize("rule,channel,grades", [
    (volume_report.RULE_KOC_AND_SELF_INCUBATED, "自孵化KOC", None),
    (volume_report.RULE_KOC_NOT_SELF_INCUBATED, "KOC-周帅", None),
    (volume_report.RULE_APP, "app", None),
    (volume_report.RULE_OUTBOUND, "唐山TMK", ["高一", "高二", "高三"]),
])
def test_latest_volume_period_is_channel_scoped(monkeypatch, rule, channel, grades):
    marker = MARKERS[VOLUME]
    spec = dict(base_token=marker["base_token"], volume_table_id=TASKS[VOLUME][1],
                channel_rule=rule, period_rule="latest_available", included_grades=grades)
    fields = volume_report.VOLUME_FIELDS
    def row(period, name, grade="高一"):
        return {"期次": period, "年级": grade, "渠道": name, **dict.fromkeys(fields[3:], 1)}
    rows = [row(FIRST, channel), row(SECOND, "其他渠道"), row(SECOND, channel)]
    markers = [ready(source_key=VOLUME, period=FIRST), ready(source_key=VOLUME, period=SECOND, row_count=2)]
    def read(coords, identity, filters, names, **kwargs):
        if coords["table_id"] == marker["table_id"]:
            assert filters["conditions"] == [["source_key", "==", VOLUME]]
            return complete(markers)
        assert filters is None
        return complete(rows)
    monkeypatch.setattr(shared, "_read", read)
    with batch(RetryBudget(sleeper=pytest.fail)):
        period, selected, audit = market.volume_snapshot(spec, "user", NOW, fields)
        assert period == SECOND and len(selected) == 2
        assert audit["selected_period"] == SECOND and audit["completion_marker"]["count"] == 2
    rows.pop()
    markers[1].update(row_count=1, batch_id="b")
    with batch(RetryBudget(sleeper=pytest.fail)):
        period, selected, audit = market.volume_snapshot(spec, "user", NOW, fields)
        assert period == FIRST and selected == [rows[0]]
    # Unknown channel absence in an incomplete newer period cannot trigger fallback.
    markers[1].update(row_count=2, batch_id="c")
    budget = RetryBudget(deadline=NOW, clock=lambda: NOW, sleeper=pytest.fail)
    with batch(budget), pytest.raises(SourcePending, match="counts differ"):
        market.volume_snapshot(spec, "user", NOW, fields)
    markers[1]["status"] = "WRITING"
    with batch(RetryBudget(deadline=NOW, clock=lambda: NOW, sleeper=pytest.fail)), pytest.raises(SourcePending, match="writer is active"):
        market.volume_snapshot(spec, "user", NOW, fields)


def test_filter_and_optional_metadata(monkeypatch):
    config = dict(MARKERS[LEADS], enabled=True)
    read = Mock(return_value=complete([ready()]))
    monkeypatch.setattr(shared, "_read", read)
    proof = shared._marker(config, "user", FIRST)
    read.assert_called_once_with(config, "user", {"logic": "and", "conditions": [
        ["source_key", "==", LEADS], ["period", "==", FIRST]]},
        ("source_key", "period", "status", "row_count", "partition", "batch_id", "updated_at"))
    assert proof == dict(rev=3, count=1, partition="20261216/17", batch_id="a", updated_at="2026-12-16 18:20:00")
    read.return_value = complete([dict(source_key=LEADS, period=SECOND, status="READY", row_count=0.0)])
    assert shared._marker(config, "user", SECOND)["count"] == 0
    assert read.call_args.args[2]["conditions"][1] == ["period", "==", SECOND]


@pytest.mark.parametrize("rows,exc,msg", [
    ([], SourcePending, "Waiting for completion marker"),
    ([ready(), ready()], ValueError, "Ambiguous completion marker"),
    ([ready(status="WRITING")], SourcePending, "Base writer is active"),
    ([ready(status="FAILED")], ValueError, "Base writer failed or unknown marker status"),
    ([ready(status="unexpected")], ValueError, "Base writer failed or unknown marker status"),
    ([ready(period=SECOND)], SourcePending, "Waiting for current business period"),
    *[([ready(row_count=n)], ValueError, "Invalid completion marker count")
      for n in (-1, 0.2, True, "1", None, float("inf"), float("nan"))],
])
def test_marker_errors(monkeypatch, rows, exc, msg):
    monkeypatch.setattr(shared, "_read", Mock(return_value=complete(rows)))
    with pytest.raises(exc, match=msg) as caught:
        shared._marker(dict(MARKERS[LEADS], enabled=True), "user", FIRST)
    assert type(caught.value) is exc


@pytest.mark.parametrize("problem", ["count", "batch", "empty"])
def test_retry_with_current_marker(monkeypatch, problem):
    reads = [complete([ready(row_count=2 if problem == "count" else 1)]),
             complete([] if problem == "empty" else [{"期次": FIRST}])]
    current = complete([ready(batch_id="b")])
    if problem == "batch":
        reads.append(current)
    reads.extend([current, complete([{"期次": FIRST}]), current])
    reader = Mock(side_effect=reads)
    monkeypatch.setattr(shared, "_read", reader)
    delays = []
    rows, audit = shared.snapshot("market_consultant", {"base_token": "fixture", "table_id": "data"},
                                  "user", FIRST, at=NOW, marker=dict(MARKERS[LEADS], enabled=True),
                                  budget=RetryBudget(sleeper=delays.append))
    assert rows == [{"期次": FIRST}] and audit["completion_marker"]["batch_id"] == "b"
    assert delays == [60] and reader.call_count == len(reads)


def test_enabled_registry():
    assert set(MARKERS) == set(TASKS)
    for key, spec in MARKERS.items():
        coords = (("PmpybDuXGaudYost6I3cTwChn3d", "tblYdZfa1OPy6sin") if key in (VOLUME, LEADS)
                  else ("QOVib6QCXaUvJ2s2PsbcnMmsnGg", "tbljUJGkbvCjXXkR"))
        assert spec == dict(base_token=coords[0], table_id=coords[1], source_key=key, enabled=True)
        assert shared.completion_marker(key) == spec


@pytest.mark.parametrize("key", TASKS)
def test_independent_rollout(monkeypatch, tmp_path, key):
    registry = tmp_path / "fixture.json"
    monkeypatch.setattr(shared, "MARKER_CONFIG", registry)
    config = {name: dict(spec, enabled=False) for name, spec in MARKERS.items()}
    config[key] = dict(config[key], enabled=True)
    registry.write_text(json.dumps(config), encoding="utf-8")
    for other in set(TASKS) - {key}:
        assert shared.completion_marker(other) is None
    seen = []

    def read(coords, identity, filters, fields):
        period = filters["conditions"][-1][2]
        if coords["table_id"] == config[key]["table_id"]:
            assert filters["conditions"][0] == ["source_key", "==", key]
            seen.append(period)
            return complete([ready(period=period, source_key=key)])
        assert coords["table_id"] == TASKS[key][1]
        return complete([{"期次": period, "分区日期": "20261216", "分区小时": "17", "记录键": period,
                          "一级渠道": "公域", "渠道": "APP", "年级": "高一", "实际进量": 2}])

    monkeypatch.setattr(shared, "_read", read)
    for override in ({}, {"completion_marker": {"enabled": False}}):
        seen.clear()
        spec = dict(override, base_token=config[key]["base_token"], raw_table_id=TASKS[key][1])
        with batch(RetryBudget(sleeper=pytest.fail)) as budget:
            budget.slot = NOW
            budget.cache["config"] = override
            if key == LEADS:
                market.leads(dict(source=spec, base_identity="user"), NOW, following=True)
            elif key == VOLUME:
                spec.update(volume_table_id=TASKS[key][1], channel_rule=volume_report.RULE_APP)
                market.volume_snapshot(spec, "user", NOW, ("期次", "年级", "渠道", "实际进量"))
            else:
                qing._period_rows(FIRST, qing.process if key == PROCESS else qing.conversion)
        expected = [FIRST, FIRST] + ([SECOND, SECOND] if key == LEADS else [])
        assert seen == ([] if override else expected)
