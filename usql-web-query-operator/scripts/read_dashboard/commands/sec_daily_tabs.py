"""Put the intact SEC daily advisor pivot and a new same-subject rollup in native tabs."""
from __future__ import annotations

from copy import deepcopy
from datetime import date
from decimal import Decimal
import json
import re

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.env import load_env_file
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.query_auth import verify_query_identity
from ..common import write_json
from ..dashboard_change import _core_api
from ..dashboard_write_adapters import (
    UPDATE_UNIT_API, _recorded_post, _write_dashboard_schema, canonical_sha256 as sha, find_component_node,
)
from ..edit_profile import EDIT_API_ROOT, build_edit_url, fetch_edit_unit_detail, open_edit_page
from ..native_pivot_tabs import grid, pivot_slots, template, verify_pivot_tabs
from ..pivot_ratio_fields import projection
from ..profile import default_unit_value_payload, parse_dashboard_html, post_json
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .append_pivot_draft import (
    _draft, _fresh_field, _need, _read_profile, _snapshot_units, _units_sha256,
)
from .sec_columns import BOARD, NAME, NODES, OWNER, PHYSICAL, STANDARD, UNITS, check_math, published, read

OP = "group_sec_daily_advisor_supervisor_draft"
SOURCE, NODE = UNITS[0], NODES[0]
GRID = "node_ocllzw8twf1"
STYLE = "node_1541c65ecad91acb"
LABELS = ["顾问维度", "主管维度"]
NEW_NAME = "逐日-主管"
GROUP = "557980"
PLAN = "SecDailyTabsPlan"
FILTERS = ["548794", GROUP, "548795"]
ADD = [name for name in STANDARD if name in PHYSICAL]


def registry_hash():
    return draft_registry_hash(
        OP, cmd_sec_daily_tabs, creates_resources=True, endpoints=("config/update/unit", "config/save/dashboardHtml"),
        prerequisites=("group_appended_pivots_in_tabs_draft", "append_new_dataset_pivots_to_draft",
                       "align_qingcheng_sec_columns_draft", "append_same_model_pivot_to_draft"),
    )


def validate_source(unit):
    model = unit["dashboardModel"]
    _need(unit["unitId"] == SOURCE and unit["unitType"] == "u_pivot" and unit["unitName"] == "逐日"
          and unit["modelId"] == model["applicationModelId"] == 3180 and model["modelType"] == 2
          and model["dashboardId"] == BOARD and model["subjectId"] and not unit["unitColumnDimensionList"]
          and not unit["unitAideMeasureList"], "Daily pivot identity or model mismatch.")
    _need([(d["fieldId"], d["showName"]) for d in unit["unitDimensionList"]] ==
          [("548795", "SEC顾问"), (GROUP, "小组")], "Unexpected daily dimensions.")
    _need([m["showName"] for m in unit["unitMeasureList"]] == STANDARD == unit["format"]["fieldMeasureNameSortList"],
          "The daily indicator list changed.")
    filters = unit["unitFilterList"]
    _need([f["fieldId"] for f in filters] == FILTERS and len({f["filterUnitId"] for f in filters}) == 3
          and [f["format"]["displayFilterName"] for f in filters] == ["日", "小组", "顾问"]
          and filters[0]["format"]["dateType"] == 1 and filters[0]["format"]["dateFormat"] == "YYYY-MM-DD"
          and all(f["format"]["isDisplayFilter"] == 1 for f in filters)
          and all(not f["format"].get("filterValue") and not f["format"].get("dynamicsFilter")
                  for f in filters[1:]), "The local filter scope changed.")


def controls(unit, ids):
    result = []
    for original, ident in zip(unit["unitFilterList"], ids, strict=True):
        new = _fresh_field(original, original["fieldId"])
        new["filterUnitId"] = ident
        result.append(new)
    return result


def payload(unit, filters):
    supervisor = _fresh_field(unit["unitDimensionList"][1], GROUP)
    supervisor["showName"] = "主管"
    return dict(unitName=NEW_NAME, unitType="u_pivot", modelId=3180, description=unit.get("description") or "",
                format=deepcopy(unit["format"]), unitDimensionList=[supervisor], unitColumnDimensionList=[],
                unitMeasureList=[_fresh_field(f, f["fieldId"]) for f in unit["unitMeasureList"]],
                unitAideMeasureList=[], unitFilterList=deepcopy(filters))


def verify_created(detail, ident, expected, original):
    _need(detail["unitId"] == ident and detail["dashboardModel"] == original["dashboardModel"]
          and detail["modelName"] == original["modelName"], "The new pivot is not on the daily subject.")
    actual = projection(detail)
    for key, value in projection(expected).items():
        _need(actual.get(key) == value, "Supervisor pivot readback mismatch: " + key)


def project(schema, supervisor_id, filters):
    """Replace just the original daily grid slot. Never clone its unit identity."""
    result = deepcopy(schema)
    root = grid(result, GRID)
    old = find_component_node(result, NODE)
    settings = old["props"]["settings"]
    _need(old in root["children"] and old["componentName"] == "PivotTable"
          and settings["unitId"] == SOURCE and settings["componentName"] == "逐日"
          and not old["hidden"] and not old["isLocked"], "Expected an editable root daily pivot.")
    _need([f["fieldId"] for f in filters] == FILTERS and supervisor_id not in json.dumps(schema)
          and len({f["filterUnitId"] for f in filters}) == 3
          and all(f["filterUnitId"] not in json.dumps(schema) for f in filters), "A new identity is not unique.")
    slots = [item for item in root["props"]["layout"] if item["i"] == ".$" + NODE]
    _need(len(slots) == 1 and slots[0]["h"] == 52, "Unreviewed daily slot size.")
    ref = template(result, STYLE, expected_slots=3)
    _need(ref in root["children"] and ref["props"]["componentName"] == "SEC潜客过程数据",
          "Expected a matching native SEC tab style.")
    seed = sha([BOARD, SOURCE, NEW_NAME])
    tabs = deepcopy(ref)
    tabs["id"] = "node_" + seed[:16]
    tabs["props"].update(componentName="逐日", list=[])
    used = json.dumps(schema)
    _need(tabs["id"] not in used and NEW_NAME not in json.dumps(schema, ensure_ascii=False), "Duplicate daily tabs.")
    supervisor = deepcopy(old)
    supervisor["id"] = "node_" + seed[16:32]
    _need(supervisor["id"] not in used, "Pivot ID collision.")
    supervisor["props"]["settings"].update(
        componentName=NEW_NAME, unitId=supervisor_id, filterConfigList=deepcopy(filters),
        refreshKey=sha([supervisor_id, NODE])[:18])
    keys = [seed[32:44], seed[44:56]]
    _need(all(key not in used for key in keys), "Tab key collision.")
    tabs["props"]["list"] = pivot_slots([old, supervisor], LABELS, keys, height=10)
    root["children"][root["children"].index(old)] = tabs
    slots[0]["i"] = ".$" + tabs["id"]
    grid(result, GRID)
    return result, tabs["id"]


def read_day(page, unit, day):
    uid = unit["unitId"]
    f = unit["unitFilterList"][0]
    body = default_unit_value_payload(uid, 1000)
    body.update(isConfig=True, versionId="draft", filterList=[
        dict(paramId=f["fieldId"], filterUnitId=f["filterUnitId"], filterValue=[day, day],
             orgParamType=2, isSelectAll=0)])
    v = post_json(page, EDIT_API_ROOT + "/value/unit", body, timeout_ms=60000)["data"][uid]
    _need(v.get("unitId") == uid and not v.get("error") and v["data"] and v.get("hasMore") is False,
          "Incomplete daily result for " + uid)
    fields = unit["unitDimensionList"] + unit["unitMeasureList"]
    _need([it["name"] for it in v["title"]] == [it["showName"] for it in fields],
          "Unexpected daily headers.")
    return summarize(unit, v["data"])


def summarize(unit, rows):
    levels = {}
    for row in rows:
        team = row[GROUP]
        _need(isinstance(team, str) and team.strip(), "Missing supervisor.")
        if len(unit["unitDimensionList"]) == 1:
            _need(team not in levels, "Duplicate supervisor.")
        counts = levels.setdefault(team, {name: Decimal(0) for name in ADD})
        measures = {m["showName"]: row[m["fieldId"]] for m in unit["unitMeasureList"]}
        check_math(measures)
        for name in ADD:
            counts[name] += Decimal(str(measures[name] or 0))
    normalized = {team: {k: str(v.quantize(Decimal("0.000001"))) for k, v in cells.items()}
                  for team, cells in levels.items()}
    total = sum(t["带班量"] for t in levels.values())
    _need(total > 0, "Choose a populated daily sample.")
    return dict(rows=len(rows), supervisors=len(levels), leads=int(total), groups_sha256=sha(normalized))


def compare(reference, observed):
    _need(observed["rows"] == reference["supervisors"] and observed["leads"] == reference["leads"]
          and observed["groups_sha256"] == reference["groups_sha256"],
          "Supervisor groups do not reconcile with the advisor pivot.")


def current(page):
    cfg = _draft(page, BOARD, NAME, require_edit=True)
    _need(OWNER in cfg["ownerList"], "Target ownership changed.")
    return cfg, parse_dashboard_html(cfg)


def inspect(page, args, folder, registry):
    verify_query_identity(page, OWNER)
    _, before = current(page)
    public = published(page)
    _, profile = _read_profile(page, BOARD, args.domain, folder)
    units = _snapshot_units(page, before, BOARD)
    daily = units[SOURCE]
    validate_source(daily)
    _need(daily["dashboardModel"]["subjectId"] not in public["subjects"]
          and all(u["unitName"] != NEW_NAME for u in units.values()), "Duplicate or unisolated daily pivot.")
    _need(not any(SOURCE in f["config"]["target_unit_ids"] for f in profile["public_filters"]),
          "Source uses dashboard-wide controls.")
    mock = payload(daily, controls(daily, ["filter_new1", "filter_new2", "filter_new3"]))
    example, tab_id = project(before, "unit_new", projection(mock)["unitFilterList"])
    checks = {day: read_day(page, daily, day) for day in args.day}
    plan = dict(artifact_type=PLAN, domain=args.domain, board=BOARD, name=NAME, publish=False,
                version="draft", registry=registry, source=SOURCE, subject=daily["dashboardModel"]["subjectId"],
                schema=sha(before), profile=profile["profile_sha256"], units=_units_sha256(units),
                public=public, tab_id=tab_id, labels=LABELS, draft_projection=sha(example),
                proposed=projection(mock), checks=checks)
    _need(sha(current(page)[1]) == plan["schema"], "Draft layout drifted during preflight.")
    return plan, units, before


def apply_daily(page, args, live, folder, receipt, journal):
    plan, originals, before = live
    daily = originals[SOURCE]
    seen = set(originals)
    baseline = plan["schema"]
    writes = receipt["writes"]
    attempted = None

    def unchanged():
        return _units_sha256(_snapshot_units(page, before, BOARD)) == plan["units"] and published(page) == plan["public"]

    def allocate(body, kind):
        for _ in range(2):
            cfg, layout = current(page)
            _need(sha(layout) == baseline, "Layout drift before daily allocation.")
        _need(not {"unitId", "id", "dashboardId", "htmlId", "dashboardModel"}.intersection(body),
              "Only new units can be allocated.")
        resource = dict(kind=kind, label=body["unitName"], status="unknown")
        receipt["resources"].append(resource)
        write_json(receipt, journal)
        uid = _recorded_post(page, UPDATE_UNIT_API, {**body, "htmlId": cfg["htmlId"], "clientType": 1}, writes).get("data")
        _need(isinstance(uid, str) and re.fullmatch(kind + r"_\d+", uid) and uid not in seen
              and uid not in json.dumps(before), "Allocation has no unique identity.")
        seen.add(uid)
        resource.update(status="created", id=uid)
        write_json(receipt, journal)
        return uid

    def check(ident, expected):
        detail = fetch_edit_unit_detail(page, ident, BOARD, "draft")
        verify_created(detail, ident, expected, daily)
        results = {}
        for day, ref in plan["checks"].items():
            results[day] = read_day(page, detail, day)
            compare(ref, results[day])
        return results

    try:
        _need(unchanged(), "Draft unit or publication drift.")
        new_filters = []
        for item in daily["unitFilterList"]:
            field = _fresh_field(item, item["fieldId"])
            field.pop("filterUnitId")
            body = dict(unitName=field["format"]["displayFilterName"], unitType="filter", unitDimensionList=[field])
            new_filters.append(allocate(body, "filter"))
        fields = controls(daily, new_filters)
        expected = payload(daily, fields)
        uid = allocate(expected, "unit")
        observed = fetch_edit_unit_detail(page, uid, BOARD, "draft")
        write_json(observed, journal.with_name("created.json"))
        receipt["before_save"] = check(uid, expected)
        after, tab_id = project(before, uid, observed["unitFilterList"])
        _need(tab_id == plan["tab_id"] and unchanged(), "Original configuration changed before saving.")
        attempted = sha(after)
        receipt.update(status="saving", projected=attempted, supervisor=uid)
        write_json(receipt, journal)
        _write_dashboard_schema(page, BOARD, NAME, after, writes, expected_schema_sha256=baseline)
        _need(sha(current(page)[1]) == attempted, "Unexpected persisted layout.")
        rich, post = _read_profile(page, BOARD, args.domain, folder)
        verify_pivot_tabs(post, container_id=plan["tab_id"], title="逐日",
                          labels=LABELS, unit_ids=[SOURCE, uid])
        _need(set(_snapshot_units(page, after, BOARD)) == set(originals) | {uid}, "Unit set mismatch.")
        receipt["after_save"] = check(uid, expected)
        for day, ref in plan["checks"].items():
            _need(read_day(page, daily, day) == ref, "Advisor data changed during verification.")
        _need(unchanged() and sha(current(page)[1]) == attempted, "Original units or published version changed.")
        write_json(rich, journal.with_name("verified-profile.json"))
        receipt.update(ok=True, status="saved_draft_verified", tab_id=tab_id, original_units=len(originals),
                       profile_sha256=post["profile_sha256"], published_unchanged=True)
    except Exception as exc:
        receipt.update(status="failed", error=str(exc), recovery="manual_review_required",
                       possible_orphans=deepcopy(receipt["resources"]))
        write_json(receipt, journal)
        try:
            if attempted and sha(current(page)[1]) == attempted and unchanged():
                _write_dashboard_schema(page, BOARD, NAME, before, writes, expected_schema_sha256=attempted)
            _, restored = _read_profile(page, BOARD, args.domain, folder)
            if (sha(current(page)[1]) == baseline and restored["profile_sha256"] == plan["profile"] and unchanged()):
                receipt.update(recovery="baseline_verified")
        except Exception as recovery:
            receipt.update(recovery_error=str(recovery))


def preflight(args, registry):
    _need(args.domain == "qingcheng" and args.dashboard_id == BOARD and args.expected_dashboard_name == NAME,
          "Only the SEC daily pivot is eligible.")
    entry, errors = _core_api().validate_dashboard_domain_registration(BOARD, args.domain)
    _need(entry["status"] == "registered" and not errors, "Invalid SEC registration.")
    _need(len(args.day) == len(set(args.day)) == 2 and all(date.fromisoformat(v).isoformat() == v for v in args.day),
          "Provide two separate ISO dates for the daily reconciliation.")
    if args.command == "plan-sec-daily-tabs":
        return None
    plan = read(args.plan)
    _need(args.command == "apply-sec-daily-tabs" and args.confirm_production_write and sha(plan) == args.plan_sha256
          and plan["artifact_type"] == PLAN and plan["version"] == "draft" and plan["publish"] is False
          and plan["registry"] == registry and plan["board"] == BOARD and plan["source"] == SOURCE
          and plan["domain"] == args.domain, "Require a confirmed exact SEC daily plan.")
    return plan


def cmd_sec_daily_tabs(args):
    registry = registry_hash()
    plan = preflight(args, registry)
    folder = safe_artifact_dir(args.artifacts_dir)
    load_env_file(args.env_file)
    with import_playwright()() as pw:
        browser, ctx = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = ctx.new_page()
            open_edit_page(page, args, ctx, build_edit_url(BOARD))
            live = inspect(page, args, folder, registry)
            if plan is None:
                write_json(live[0], args.output)
                print(json.dumps(dict(ok=True, writes=0, plan_sha256=sha(live[0]))))
                return 0
            _need(plan == live[0], "Daily plan drift. No write attempted.")
            root = RUNTIME_DIR / "sec-daily-tabs-attempts" / BOARD / args.plan_sha256
            root.mkdir(parents=True, exist_ok=True)
            journal = root / "attempt.json"
            with dashboard_write_lock(RUNTIME_DIR, BOARD, args.plan_sha256, registry):
                receipt = dict(artifact_type="SecDailyTabsReceipt", plan_sha256=args.plan_sha256, ok=False,
                               board=BOARD, published=False, journal=str(journal), writes=[], resources=[])
                with journal.open("x", encoding="utf-8") as f:
                    json.dump(receipt, f)
                write_json(dict(plan=plan, units=live[1], schema=live[2]), root / "backup.json")
                apply_daily(page, args, live, folder, receipt, journal)
                write_json(receipt, journal)
                write_json(receipt, args.output)
        finally:
            browser.close()
    print(json.dumps({k: receipt.get(k) for k in ("ok", "status", "error", "recovery", "after_save")}, ensure_ascii=False))
    return 0 if receipt["ok"] else 1
