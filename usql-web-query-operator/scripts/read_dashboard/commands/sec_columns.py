"""Draft-only alignment of the four SEC reporting pivots. No arbitrary SQL or formulas."""
from __future__ import annotations

import copy
import json
import re
from decimal import Decimal

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.env import load_env_file
from _shared.fs_utils import safe_artifact_dir
from usql_web_query.data_center import DataCenterClient, select_dataset_for_replacement
from usql_web_query.data_center_replacement import sql_sha256
from usql_web_query.data_center_schedule import parameter_values
from usql_web_query.query_auth import verify_query_identity
from ..common import write_json
from ..dashboard_change import _core_api
from ..dashboard_write_adapters import (
    UPDATE_UNIT_API, _formula_item, _recorded_post, _write_dashboard_schema, _write_formula,
    _write_unit_detail, canonical_sha256 as sha, find_component_node,
)
from ..edit_profile import EDIT_API_ROOT, build_edit_url, fetch_edit_unit_detail, open_edit_page
from ..pivot_ratio_fields import formula_matches, projection
from ..profile import default_unit_value_payload, fetch_dashboard_config, parse_dashboard_html, post_json
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from .append_pivot_draft import _draft, _fresh_field, _need, _read_profile, _snapshot_units
from .dataset_pivots import read, subject_fields
from .receiving_key_draft import VERSION_LIST_API

OP = "align_qingcheng_sec_columns_draft"
BOARD = "dashboard_4007415299481022465"
NAME = "SEC线索析出及转化结果"
DATASET = "menu_set_4006225706505322496"
OWNER = "lvshuai01"
TITLES = ("逐日", "逐期", "顾问-渠道", "渠道线索析出及转化")
UNITS = ("unit_4007416489719218176", "unit_4029376967326695427", "unit_4206528510746128385", "unit_4156893687733006336")
NODES = ("node_ocms2tu9rm1", "node_ocmsoflms92", "node_ocmxj3s0x11", "node_0cdde77f54a706")
DIM = {"SEC顾问": "tmk_consultant_name", "顾问": "tmk_consultant_name", "渠道": "channel_map_2",
       "小组": "xiaozu", "年级": "lead_grade", "一级渠道": "channel_map_1", "二级渠道": "channel_map_2",
       "日": "assign_day", "期": "qici", "期次": "qici"}
DIMS = (["SEC顾问", "小组"], ["SEC顾问", "小组"], ["SEC顾问", "小组", "渠道", "年级"], ["一级渠道", "二级渠道", "年级"])
FILTERS = (["日", "小组", "顾问"], ["期", "小组", "顾问"], ["期次", "渠道", "年级", "小组", "顾问"],
           ["期次", "一级渠道", "二级渠道", "年级", "小组"])
PHYSICAL = {
    "带班量": "v_lead", "累计通次": "zong_call_ci", "累计接通": "call_status", "累计通时": "call_duration",
    "好友数": "friend_lead_count", "拉群数": "transfer_lead_count", "人头转化数": "deal_lead_count",
    "当期人头转化数": "current_deal_lead_count", "综合人头转化数": "deal_lead_count",
    "订单转化数": "deal_order_count", "当期营收": "current_period_income", "综合营收": "deal_amount",
    "退费": "refund_amount", "净GMV": "net_amount",
}
COMMON = "带班量 累计通次 累计接通 累计通时 外呼频次 接通率 户均通时 好友数 好友率 拉群数 拉群率 折损数 折损率".split()
FINAL = "综合营收 退费 净GMV 拉群单效 全量单效".split()
STANDARD = COMMON + "人头转化数 人头转化率 订单转化数 订单转化率 联报率".split() + FINAL
CHANNEL = COMMON + "当期人头转化数 当期人头转化率 综合人头转化数 综合人头转化率 订单转化数 订单转化率 联报率 当期营收".split() + FINAL
RATIOS = {
    "外呼频次": ("累计通次", "带班量"), "接通率": ("累计接通", "带班量"), "户均通时": ("累计通时", "累计接通"),
    "好友率": ("好友数", "带班量"), "拉群率": ("拉群数", "带班量"), "折损率": ("折损数", "好友数"),
    "人头转化率": ("人头转化数", "拉群数"), "当期人头转化率": ("当期人头转化数", "拉群数"),
    "订单转化率": ("订单转化数", "拉群数"), "联报率": ("订单转化数", "人头转化数"),
    "拉群单效": ("净GMV", "拉群数"), "全量单效": ("净GMV", "带班量")
}
PREVIOUS = {"外呼频次": "外呼频次", "拉群率": "线索析出率", "拉群单效": "后转单效", "全量单效": "全量单效"}
LOSS = "折损数"
MEASURES = (STANDARD, STANDARD, STANDARD, CHANNEL)


def cap_hash():
    return draft_registry_hash(
        OP, cmd_sec_columns,
        endpoints=("config/save/dashboardHtml", "config/update/unit", "model/customized/column/saveAndUpdate"),
        prerequisites=("sync_existing_pivot_fields_from_same_model_source", "append_new_dataset_pivots_to_draft",
                       "append_same_model_pivot_to_draft", "update_component_filter_label"),
    )


def check_headers(headers):
    for i, (row, pos, col) in enumerate(((3, 1, 1), (3, 2, 2), (8, 7, 2), (12, 11, 2))):
        _need(headers[str(row)] == DIMS[i] + MEASURES[i] and headers[str(pos)][col:] == FILTERS[i],
              "Unexpected SEC template headers, filters or order.")
    for row in ("4", "9", "13"):
        _need(headers[row][4:6] == ["累计通次/带班量", "累计接通/带班量"]
              and "累计通时/接通数" in headers[row] and "折损数/好友数" in headers[row]
              and "人头转化数/拉群数" in headers[row] and "订单转化数/拉群数" in headers[row]
              and "订单转化数/人头转化数" in headers[row], "The formula definitions changed.")


def model_info(page, args):
    receipt = read(args.extraction)
    ds = receipt["dataset"]
    _need(receipt["fully_verified"] is True and receipt["ok"] is True and ds["id"] == DATASET
          and ds["fileValue"] == "3180" and ds["subjectId"] == "3168" and ds["owner"] == OWNER
          and ds["name"] == "TMK线索转移明细" and receipt["workflow"]["latest_run"]["status"] == "SUCCESS",
          "A verified SEC extraction is required.")
    client = DataCenterClient(page, args.state_path)
    item = select_dataset_for_replacement(client.discover_datasets(), domain="qingcheng", dataset_id=DATASET)
    live = client.fetch_dataset_sql(item)
    _need(item.name == ds["name"] and item.file_value == "3180" and item.subject_id == "3168"
          and item.owner == OWNER and sql_sha256(live.execute_sql) == receipt["replacement_sql_sha256"]
          and live.data_source_id == ds["dataSourceId"], "Model identity or SQL drifted.")
    sched = live.detail_payload["schedule"]
    rid = receipt["workflow"]["latest_run"]["id"]
    _need(sched["taskId"] == ds["scheduleTaskId"] and any(r.id == rid and r.status == "SUCCESS"
          for r in client.fetch_schedule_runs(sched["taskId"], page_size=50)), "Extraction cannot be verified.")
    fields = parameter_values(live.detail_payload)
    ids = {f["fieldName"]: str(f["paramId"]) for f in fields}
    _need(len(set(ids.values())) == len(ids) == len(fields)
          and set(PHYSICAL.values()) <= {f["fieldName"] for f in fields if f["fieldType"] == "NUM"}
          and set(DIM.values()) <= ids.keys(), "Missing, mistyped or ambiguous SEC fields.")
    return ids, dict(sql=receipt["replacement_sql_sha256"], receipt=sha(receipt), run=rid, fields=sha(fields))


def specs(ids, subject):
    def term(name):
        if name == LOSS:
            return "(sum(${friend_lead_count})-sum(${transfer_lead_count}))"
        return "sum(${" + PHYSICAL[name] + "})"
    result = {}
    for name in [LOSS, *RATIOS]:
        if name == LOSS:
            formula = term(name)[1:-1]
        elif name == "折损率":
            # The editor cannot evaluate a repeated friend operand in this subject.
            formula = "ifnull(1-sum(${transfer_lead_count})/sum(${friend_lead_count}),0)"
        else:
            top, bottom = map(term, RATIOS[name])
            formula = (top + "/nullif(" + bottom + ",0)" if name in ("外呼频次", "全量单效")
                       else "ifnull(" + top + "/" + bottom + ",0)")
        variables = list(dict.fromkeys(re.findall(r"\$\{(\w+)\}", formula)))
        result[name] = dict(subjectId=subject, columnKey=None, columnName=PREVIOUS.get(name, "SEC全链路_" + name),
                            columnDesc="", dataType=1, formula=formula, globalFilterSpecialConfig=[],
                            dependencyIndicators=[dict(paramId=ids[k], orgParamType=1, needBoundaryValue=False)
                                                  for k in variables])
    return result


def bindings(page, subject, ids, definitions):
    fields = subject_fields(page, BOARD, subject)
    physical = {f["title"]: str(f["key"]) for f in fields if str(f["key"]).isdigit()}
    _need(physical == ids, "Dashboard columns differ from the verified 3180 extraction.")
    result = {}
    for name, spec in definitions.items():
        matches = [f for f in fields if f["title"] == spec["columnName"]]
        _need(len(matches) <= 1, "Ambiguous formula: " + name)
        if matches:
            key = matches[0]["key"]
            _need(key.startswith("customized_") and formula_matches(_formula_item(page, key), spec, key),
                  "Mismatched calculation: " + name)
            result[name] = key
        else:
            _need(name not in PREVIOUS, "Missing approved existing calculation: " + name)
    return result


def new_filter(units, ids):
    source = [f for f in units[UNITS[3]]["unitFilterList"] if f["fieldId"] == ids["lead_grade"]]
    _need(len(source) == 1 and not source[0]["format"].get("filterValue")
          and source[0]["format"]["condition"] == "in", "Missing unfiltered grade template.")
    f = _fresh_field(source[0], ids["lead_grade"])
    f.pop("filterUnitId")
    return f


def build_unit(units, index, ids, calc, grade):
    u = copy.deepcopy(units[UNITS[index]])
    dims, metrics = DIMS[index], MEASURES[index]
    originals = {x["fieldId"]: x for x in u["unitDimensionList"]}
    available = {x["fieldId"]: x for uid in UNITS for x in units[uid]["unitDimensionList"]}
    template = {f["fieldId"]: f for f in units[UNITS[0]]["unitMeasureList"]}
    u["unitDimensionList"] = []
    for label in dims:
        fid = ids[DIM[label]]
        f = copy.deepcopy(originals[fid]) if fid in originals else _fresh_field(available[fid], fid)
        f["showName"] = label
        u["unitDimensionList"].append(f)
    filters = {f["fieldId"]: f for f in u["unitFilterList"]}
    if index == 2:
        _need(ids["lead_grade"] not in filters, "Grade filter already present.")
        filters[ids["lead_grade"]] = copy.deepcopy(grade)
    _need(set(filters) == {ids[DIM[n]] for n in FILTERS[index]}, "Unexpected local filter scope.")
    u["unitFilterList"] = []
    for label in FILTERS[index]:
        f = filters[ids[DIM[label]]]
        f["format"]["displayFilterName"] = label
        u["unitFilterList"].append(f)
    u["unitMeasureList"] = []
    for label in metrics:
        if label in PHYSICAL:
            key = ids[PHYSICAL[label]]
            field = _fresh_field(template[ids["v_lead"]], key)
            field["format"]["definition"][0]["functionParams"][0]["label"] = key
        else:
            key = calc["人头转化率" if label == "综合人头转化率" else label]
            field = _fresh_field(template[calc["拉群率"]], key)
        fmt = field["format"]
        if label.endswith("率"):
            fmt.update(numberType=2, decimalPlaces=2)
        elif label in ("累计通时", "户均通时", "外呼频次", "当期营收", "综合营收", "退费", "净GMV", "拉群单效", "全量单效"):
            fmt.update(numberType=1, decimalPlaces=2)
        elif label == LOSS:
            fmt.update(numberType=1, decimalPlaces=0)
        field["showName"] = label
        u["unitMeasureList"].append(field)
    u["format"]["fieldMeasureNameSortList"] = list(metrics)
    u["format"]["isOpen"] = 1
    return u


def layout(schema, proposed):
    result = copy.deepcopy(schema)
    for uid, nid in zip(UNITS, NODES):
        node = find_component_node(result, nid)
        cfg = node["props"]["settings"]
        _need(node["componentName"] == "PivotTable" and cfg["unitId"] == uid, "Wrong target node.")
        cfg["isOpen"] = 1
        fields = copy.deepcopy(proposed[uid]["unitFilterList"])
        for field in fields:
            field["format"].pop("preFilterTaskId", None)
        cfg["filterConfigList"] = fields
    return result


def read_values(page, unit, key):
    uid = unit["unitId"]
    f = unit["unitFilterList"][0]
    selected = [key, key] if uid == UNITS[0] else [key]
    body = default_unit_value_payload(uid, 1000)
    body.update(isConfig=True, versionId="draft",
                filterList=[dict(paramId=f["fieldId"], filterUnitId=f["filterUnitId"],
                                 filterValue=selected, orgParamType=2, isSelectAll=0)])
    v = post_json(page, EDIT_API_ROOT + "/value/unit", body, timeout_ms=60000)["data"][uid]
    if v.get("unitId") != uid:
        status = {k: str(v[k])[:380] for k in ("errorCode", "errorMessage", "error", "msg", "message", "taskIds") if k in v}
        _need(False, f"Unexpected result for {uid}: {list(v.keys())[:20]}, {status}")
    _need(v["unitId"] == uid and not v.get("error") and v["data"] and v.get("hasMore") is False,
          "Incomplete filtered data for " + unit["unitName"])
    fields = unit["unitDimensionList"] + unit["unitMeasureList"]
    _need([f["name"] for f in v["title"]] == [f["showName"] for f in fields],
          "Visible headers differ for " + unit["unitName"])
    return v


def physical_totals(unit, v):
    return {f["fieldId"]: str(sum(Decimal(str(row[f["fieldId"]] or 0)) for row in v["data"]).quantize(Decimal("0.000001")))
            for f in unit["unitMeasureList"] if f["fieldId"].isdigit()}


def check_math(row):
    def number(label):
        if label == "人头转化数" and label not in row:
            label = "综合人头转化数"
        return Decimal(str(row[label] or 0))

    def close(label, expected):
        actual = number(label)
        _need(actual.is_finite() and abs(actual - expected) < Decimal("0.00001"),
              "Aggregate check failed for " + label)
    close(LOSS, number("好友数") - number("拉群数"))
    close("净GMV", number("综合营收") - number("退费"))
    for label in row.keys() & (RATIOS.keys() | {"综合人头转化率"}):
        a, b = RATIOS["人头转化率" if label == "综合人头转化率" else label]
        close(label, number(a) / number(b) if number(b) else Decimal(0))


def compare_data(unit, v, reference, ids):
    totals = physical_totals(unit, v)
    for key, expected in reference.items():
        dest = ids["transfer_lead_count"] if key == ids["lead_count"] else key
        if dest in totals:
            _need(abs(Decimal(totals[dest]) - Decimal(expected)) <= Decimal("0.00001"),
                  "Previously displayed physical aggregate changed: " + dest)
    metrics = unit["unitMeasureList"]
    for row in [*v["data"], *([v["totalData"]] if v.get("totalData") else [])]:
        check_math({f["showName"]: row[f["fieldId"]] for f in metrics})
    return dict(rows=len(v["data"]), columns=len(v["title"]), totals=totals,
                checked_rates=True, total_row=bool(v.get("totalData")))


def published(page):
    versions = post_json(page, VERSION_LIST_API, {"id": BOARD})["data"]
    matches = [v for v in versions if v["versionStatus"] == 1 and v["isGrayscale"] == 0]
    _need(len(matches) == 1 and matches[0]["dashboardId"] == BOARD and matches[0]["dashboardName"] == NAME,
          "Cannot bind the current published version.")
    ver = matches[0]["versionId"]
    schema = parse_dashboard_html(fetch_dashboard_config(page, BOARD))
    _need(schema == parse_dashboard_html(matches[0]), "Published schema mismatch.")
    previous = [projection(fetch_edit_unit_detail(page, uid, BOARD, ver)) for uid in UNITS]
    return dict(version=ver, schema=sha(schema), units=sha(previous),
                subjects=sorted({u["dashboardModel"]["subjectId"] for u in previous}))


def draft(page):
    cfg = _draft(page, BOARD, NAME, require_edit=True)
    _need(OWNER in cfg["ownerList"], "Missing dashboard ownership.")
    return cfg, parse_dashboard_html(cfg)


def staged_grade(page, prior_hash, ids, current, originals, subject):
    _need(re.fullmatch(r"[0-9a-f]{64}", prior_hash), "Invalid prior plan hash.")
    root = RUNTIME_DIR / "sec-columns-attempts" / BOARD / prior_hash
    receipt = read(root / "attempt.json")
    original = read(root / "backup.json")["plan"]
    _need(sha(original) == receipt["plan_sha256"] == prior_hash and receipt["dashboard_id"] == BOARD
          and receipt["status"] == "failed" and receipt["recovery"] == "baseline_verified"
          and receipt["published"] is False and original["subject"] == subject
          and receipt["bindings"] == current and original["fields"] == ids
          and original["original"] == {uid: sha(projection(v)) for uid, v in originals.items()},
          "No reconciled SEC attempt with matching originals and formulas.")
    records = [r for r in receipt["resources"] if r["kind"] == "filter" and r["status"] == "created"]
    _need(len(records) == 1 and records[0]["name"] == "年级", "Expected one known grade filter.")
    fid = records[0]["id"]
    _need(re.fullmatch(r"filter_\d+", fid) and fid not in json.dumps(originals), "Grade filter already used.")
    detail = fetch_edit_unit_detail(page, fid, BOARD, "draft")
    _need(detail["unitId"] == fid and detail["unitType"] == "filter" and detail["unitName"] == "年级"
          and detail["dashboardModel"]["dashboardId"] == BOARD and len(detail["unitDimensionList"]) == 1
          and detail["unitDimensionList"][0]["fieldId"] == ids["lead_grade"]
          and not detail["unitDimensionList"][0]["format"].get("filterValue"), "Wrong allocated grade control.")
    return dict(id=fid, prior=prior_hash, receipt=sha(receipt), details=sha(projection(detail)))


def initial_bindings(page, args, subject, ids, definitions, units):
    """Only an unreferenced formula allocated by the exact restored SEC attempt is eligible."""
    key = getattr(args, "staged_plan_sha256", None)
    if not key:
        return bindings(page, subject, ids, definitions), None
    _need(re.fullmatch(r"[0-9a-f]{64}", key), "Invalid prior attempt.")
    root = RUNTIME_DIR / "sec-columns-attempts" / BOARD / key
    initial = read(root / "backup.json")["plan"]
    receipt = read(root / "attempt.json")
    _need(sha(initial) == key == receipt["plan_sha256"] and receipt.get("recovery") == "baseline_verified"
          and initial["subject"] == subject and initial["board"] == BOARD, "Invalid original SEC allocation.")
    label = "折损率"
    fid = receipt["bindings"][label]
    current = _formula_item(page, fid)
    if formula_matches(current, definitions[label], fid):
        return bindings(page, subject, ids, definitions), None
    old = initial["formulas"][label]
    _need(old["formula"] == "ifnull((sum(${friend_lead_count})-sum(${transfer_lead_count}))/sum(${friend_lead_count}),0)"
          and old["columnName"] == definitions[label]["columnName"] and old["subjectId"] == subject
          and any(r == dict(kind="formula", name=old["columnName"], status="created", id=fid)
                  for r in receipt["resources"]) and fid not in json.dumps(units)
          and formula_matches(current, old, fid), "The staged loss rate is no longer isolated.")
    fields = subject_fields(page, BOARD, subject)
    for f in fields:
        if str(f["key"]).startswith("customized_") and f["key"] != fid:
            _need(fid not in json.dumps(_formula_item(page, f["key"])), "A calculated column uses the staged formula.")
    original = {**definitions, label: old}
    return bindings(page, subject, ids, original), dict(key=fid, before=old, after=definitions[label])


def correct_staged(page, correction, writes, restore=False):
    key = correction["key"]
    before, after = correction["before"], correction["after"]
    if restore:
        before, after = after, before
        if formula_matches(_formula_item(page, key), after, key):
            return
    for _ in range(2):
        _need(formula_matches(_formula_item(page, key), before, key), "Staged loss formula drift.")
    _write_formula(page, {**after, "columnKey": key}, writes)
    _need(formula_matches(_formula_item(page, key), after, key), "Staged loss formula did not round-trip.")


def inspect_live(page, args, folder, registry):
    verify_query_identity(page, OWNER)
    _, schema = draft(page)
    _, profile = _read_profile(page, BOARD, "qingcheng", folder)
    ids, source = model_info(page, args)
    public = published(page)
    units = _snapshot_units(page, schema, BOARD)
    _need({k for k, u in units.items() if u.get("modelId") == 3180} == set(UNITS), "Unexpected 3180 consumers.")
    subject = units[UNITS[0]]["dashboardModel"]["subjectId"]
    _need(subject not in public["subjects"] and subject != 3168, "No isolated draft subject.")
    for i, uid in enumerate(UNITS):
        u = units[uid]
        _need(u["unitName"] == TITLES[i] and u["unitId"] == uid and u["unitType"] == "u_pivot"
              and u["dashboardModel"] == dict(applicationModelId=3180, modelType=2, dashboardId=BOARD, subjectId=subject)
              and not u["unitAideMeasureList"] and not u["unitColumnDimensionList"]
              and len(u["unitMeasureList"]) == (11 if i == 3 else 19)
              and u["unitMeasureList"][0]["fieldId"] == ids["v_lead"]
              and u["unitMeasureList"][0]["showName"] == "线索量", "SEC source pivot identity changed.")
    definitions = specs(ids, subject)
    current, correction = initial_bindings(page, args, subject, ids, definitions, units)
    placeholders = {name: current.get(name, "new_" + name) for name in definitions}
    grade = {**new_filter(units, ids), "filterUnitId": "new_grade"}
    previews = {uid: build_unit(units, i, ids, placeholders, grade) for i, uid in enumerate(UNITS)}
    layout(schema, previews)
    checks = {}
    for i, uid in enumerate(UNITS):
        period = args.day if i == 0 else args.period
        checks[uid] = physical_totals(units[uid], read_values(page, units[uid], period))
        _need(Decimal(checks[uid][ids["v_lead"]]) > 0, "Missing check-period intake.")
    plan = dict(artifact_type="QingchengSECColumnsPlan", domain="qingcheng", version="draft", publish=False,
                board=BOARD, name=NAME, registry=registry, template=sha(read(args.headers)), source=source,
                profile=profile["profile_sha256"], schema=sha(schema), published=public, subject=subject,
                original={uid: sha(projection(v)) for uid, v in units.items()}, fields=ids,
                formulas=definitions, existing=current, day=args.day, period=args.period, checks=checks,
                projections={uid: sha(projection(v)) for uid, v in previews.items()},
                columns={uid: DIMS[i] + MEASURES[i] for i, uid in enumerate(UNITS)}, filters=FILTERS)
    _need(sha(draft(page)[1]) == plan["schema"], "Draft changed during inspection.")
    if getattr(args, "staged_plan_sha256", None):
        plan["grade"] = staged_grade(page, args.staged_plan_sha256, ids, current, units, subject)
    if correction:
        plan["correction"] = correction
    plan["day_stages"] = {k: sha(projection(v)) for k, v in phases(previews[UNITS[0]])}
    _need(sha(draft(page)[1]) == plan["schema"], "Concurrent layout change.")
    return plan, units, schema


def phases(unit):
    groups = [
        ("physical", set(PHYSICAL)),
        ("contact", set(PHYSICAL) | {"外呼频次", "接通率", "户均通时", "好友率", "拉群率"}),
        ("conversion", set(STANDARD) - {LOSS, "折损率"}),
        ("difference", set(STANDARD) - {"折损率"}),
        ("complete", set(STANDARD)),
    ]
    for label, names in groups:
        result = copy.deepcopy(unit)
        fields = [f for f in result["unitMeasureList"] if f["showName"] in names]
        result["unitMeasureList"] = fields
        result["format"]["fieldMeasureNameSortList"] = [f["showName"] for f in fields]
        yield label, result


def apply_exact(page, args, live, folder, journal, receipt):
    plan, original, before = live
    ids, definitions = plan["fields"], plan["formulas"]
    subject = plan["subject"]
    created, writes = receipt["resources"], receipt["writes"]
    touched, desired = [], {}
    projected = None

    def log():
        write_json(receipt, journal)

    def guard(uid=None, state=None):
        for _ in range(2):
            cfg, schema = draft(page)
            _need(sha(schema) == plan["schema"], "Concurrent layout change.")
            if uid:
                current = fetch_edit_unit_detail(page, uid, BOARD, "draft")
                _need(projection(current) == projection(state), "Concurrent unit change: " + uid)
        return cfg

    def check_units(snap):
        actual = _snapshot_units(page, snap, BOARD)
        _need(set(actual) == set(original), "Unexpected dashboard membership.")
        for uid, unit in actual.items():
            expected = desired.get(uid, original[uid])
            _need(projection(unit) == projection(expected), "Unexpected unit readback: " + uid)
        return actual

    def verify(actual):
        result = {}
        for i, uid in enumerate(UNITS):
            val = read_values(page, actual[uid], plan["period"] if i else plan["day"])
            result[uid] = compare_data(actual[uid], val, plan["checks"][uid], ids)
        return result

    try:
        guard()
        check_units(before)
        _need(published(page) == plan["published"], "Published version changed before staging.")
        if plan.get("correction"):
            guard()
            receipt["staged_formula"] = plan["correction"]["key"]
            log()
            correct_staged(page, plan["correction"], writes)
        for name, spec in definitions.items():
            if name in plan["existing"]:
                continue
            fields = subject_fields(page, BOARD, subject)
            _need(all(f["title"] != spec["columnName"] for f in fields), "Concurrent formula creation.")
            guard()
            entry = dict(kind="formula", name=spec["columnName"], status="unknown")
            created.append(entry)
            log()
            _write_formula(page, spec, writes)
            entry["status"] = "acknowledged"
            fields = subject_fields(page, BOARD, subject)
            matches = [f["key"] for f in fields if f["title"] == spec["columnName"]]
            _need(len(matches) == 1 and matches[0].startswith("customized_"), "Missing or duplicate new formula.")
            entry.update(id=matches[0], status="created")
            log()
            _need(formula_matches(_formula_item(page, matches[0]), spec, matches[0]), "New formula readback mismatch.")
        mapping = bindings(page, subject, ids, definitions)
        _need(set(mapping) == set(definitions) and all(mapping[k] == v for k, v in plan["existing"].items()),
              "Incomplete formula binding.")
        grade = new_filter(original, ids)
        cfg = guard(UNITS[2], original[UNITS[2]])
        if plan.get("grade"):
            prior = staged_grade(page, plan["grade"]["prior"], ids, mapping, original, subject)
            _need(prior == plan["grade"], "Grade allocation changed.")
            fid = prior["id"]
            receipt["reconciled"] = prior
        else:
            resource = dict(kind="filter", name="年级", status="unknown")
            created.append(resource)
            log()
            res = _recorded_post(page, UPDATE_UNIT_API,
                                 dict(unitType="filter", unitName="年级", unitDimensionList=[copy.deepcopy(grade)],
                                      clientType=1, htmlId=cfg["htmlId"]), writes)
            fid = res.get("data")
            resource.update(id=fid, status="created")
        _need(isinstance(fid, str) and re.fullmatch(r"filter_\d+", fid) and fid not in json.dumps(original),
              "The grade filter did not receive a fresh identifier.")
        grade["filterUnitId"] = fid
        receipt["bindings"] = mapping
        log()
        desired.update({uid: build_unit(original, i, ids, mapping, grade) for i, uid in enumerate(UNITS)})
        schema = layout(before, desired)
        write_json({"units": desired, "schema": schema}, journal.with_name("projected.json"))
        for uid in UNITS:
            prior = original[uid]
            stages = list(phases(desired[uid])) if uid == UNITS[0] else [("complete", desired[uid])]
            for label, target in stages:
                guard(uid, prior)
                if uid not in touched:
                    touched.append(uid)
                receipt.update(attempted=list(touched), phase=label)
                log()
                previous_state = prior
                desired[uid] = target
                _write_unit_detail(page, BOARD, target, writes)
                observed = fetch_edit_unit_detail(page, uid, BOARD, "draft")
                write_json(observed, journal.with_name(uid + "." + label + ".json"))
                _need(projection(target) == projection(observed), "Field readback mismatch: " + uid)
                period = plan["day"] if uid == UNITS[0] else plan["period"]
                check = read_values(page, observed, period)
                if label == "complete":
                    receipt.setdefault("unit_checks", {})[uid] = compare_data(observed, check, plan["checks"][uid], ids)
                else:
                    counts = physical_totals(observed, check)
                    _need(counts[ids["v_lead"]] == plan["checks"][uid][ids["v_lead"]], "Staged intake mismatch.")
                    receipt.setdefault("stage_check", {})[label] = counts
                prior = target
                log()
        check_units(before)
        receipt["checked_before_save"] = verify(desired)
        _need(model_info(page, args) == (ids, plan["source"]) and published(page) == plan["published"],
              "Dataset or publication changed before draft save.")
        guard()
        projected = sha(schema)
        receipt.update(status="saving", expected_schema=projected)
        log()
        _write_dashboard_schema(page, BOARD, NAME, schema, writes, expected_schema_sha256=plan["schema"])
        _need(sha(draft(page)[1]) == projected, "Draft schema readback mismatch.")
        rich, profile = _read_profile(page, BOARD, "qingcheng", folder)
        write_json(rich, journal.with_name("final-profile.json"))
        actual = check_units(schema)
        receipt["verified"] = verify(actual)
        _need(receipt["verified"] == receipt["checked_before_save"], "Aggregate or row-count mismatch after save.")
        _need(bindings(page, subject, ids, definitions) == mapping and published(page) == plan["published"]
              and sha(draft(page)[1]) == projected, "Formula, version or schema drift after save.")
        receipt.update(ok=True, status="saved_draft_verified", profile=profile["profile_sha256"],
                       schema=projected, published_unchanged=True, preserved=len(actual)-len(UNITS))
    except Exception as exc:
        receipt.update(status="failed", error=str(exc), recovery="manual_review_required",
                       possible_orphans=copy.deepcopy(created))
        log()
        try:
            current = sha(draft(page)[1])
            _need(published(page) == plan["published"], "Publication drift during recovery.")
            if projected and current == projected:
                check_units(schema)
                _write_dashboard_schema(page, BOARD, NAME, before, writes, expected_schema_sha256=projected)
            _need(sha(draft(page)[1]) == plan["schema"], "Unexpected layout during recovery.")
            for uid in reversed(touched):
                observed = fetch_edit_unit_detail(page, uid, BOARD, "draft")
                if projection(observed) == projection(original[uid]):
                    continue
                eligible = [desired[uid]]
                if uid == touched[-1] and previous_state["unitId"] == uid:
                    eligible.append(previous_state)
                _need(any(projection(observed) == projection(state) for state in eligible),
                      "Unit changed outside the attempted stage.")
                guard(uid, observed)
                _write_unit_detail(page, BOARD, original[uid], writes)
                guard(uid, original[uid])
            desired.clear()
            check_units(before)
            if receipt.get("staged_formula"):
                guard()
                correct_staged(page, plan["correction"], writes, restore=True)
            _, profile = _read_profile(page, BOARD, "qingcheng", folder)
            _need(profile["profile_sha256"] == plan["profile"] and published(page) == plan["published"],
                  "Restored profile or publication mismatch.")
            receipt.update(recovery="baseline_verified")
        except Exception as recovery:
            receipt.update(recovery_error=str(recovery))


def preflight(args, registry):
    _need(args.dashboard_id == BOARD and args.expected_dashboard_name == NAME and args.domain == "qingcheng",
          "Only the registered SEC dashboard is supported.")
    reg, diagnostics = _core_api().validate_dashboard_domain_registration(BOARD, args.domain)
    _need(reg.get("status") == "registered" and not diagnostics, "SEC registration required.")
    check_headers(read(args.headers))
    _need(re.fullmatch(r"20\d\d-\d\d-\d\d", args.day) and re.fullmatch(r"20\d{6}期", args.period),
          "Check day and period must be concrete.")
    if args.command == "plan-sec-columns":
        return None
    plan = read(args.plan)
    _need(args.command == "apply-sec-columns" and args.confirm_production_write and args.plan_sha256 == sha(plan)
          and plan["artifact_type"] == "QingchengSECColumnsPlan" and plan["board"] == BOARD
          and plan["domain"] == args.domain and plan["registry"] == registry
          and plan["version"] == "draft" and plan["publish"] is False and plan["template"] == sha(read(args.headers)),
          "A confirmed, exact draft plan is required.")
    return plan


def cmd_sec_columns(args):
    registry = cap_hash()
    reviewed = preflight(args, registry)
    folder = safe_artifact_dir(args.artifacts_dir)
    load_env_file(args.env_file)
    with import_playwright()() as pw:
        browser, context = launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            open_edit_page(page, args, context, build_edit_url(BOARD))
            live = inspect_live(page, args, folder, registry)
            if reviewed is None:
                write_json(live[0], args.output)
                print(json.dumps(dict(ok=True, plan_sha256=sha(live[0]), writes=0)))
                return 0
            _need(sha(live[0]) == args.plan_sha256, "SEC dashboard, input, period or publication drift.")
            root = RUNTIME_DIR / "sec-columns-attempts" / BOARD / args.plan_sha256
            root.mkdir(exist_ok=True, parents=True)
            journal = root / "attempt.json"
            with dashboard_write_lock(RUNTIME_DIR, BOARD, args.plan_sha256, registry):
                receipt = dict(artifact_type="SECColumnsReceipt", plan_sha256=args.plan_sha256, ok=False,
                               status="starting", dashboard_id=BOARD, published=False, journal=str(journal),
                               resources=[], writes=[])
                with journal.open("x", encoding="utf-8") as stream:
                    json.dump(receipt, stream)
                write_json(dict(schema=live[2], units=live[1], plan=reviewed), root / "backup.json")
                apply_exact(page, args, live, folder, journal, receipt)
                write_json(receipt, journal)
                write_json(receipt, args.output)
        finally:
            browser.close()
    print(json.dumps({k: receipt.get(k) for k in ("ok", "status", "error", "recovery", "recovery_error")}, ensure_ascii=False))
    return 0 if receipt["ok"] else 1
