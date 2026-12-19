"""One shared dynamic period and the per-call connected rate on the three SEC process pivots."""
from __future__ import annotations

import json
import re
from contextlib import nullcontext
from copy import deepcopy
from decimal import Decimal

from _shared.config import RUNTIME_DIR
from _shared.fs_utils import safe_artifact_dir
from ..common import write_json
from ..dashboard_change import _core_api, publish_config_sha256, require_complete_profile
from ..dashboard_write_adapters import (
    PUBLIC_FILTER_UPDATE_API, _formula_item, _formula_projection, _recorded_post,
    _write_dashboard_schema, _write_formula, _write_unit_detail, canonical_sha256 as sha,
)
from ..draft_guard import dashboard_write_lock, draft_registry_hash
from ..edit_profile import extract_loaded_html_id, profile_edit_dashboard
from ..filter_edit import fetch_edit_config, publish_dashboard
from ..pivot_ratio_fields import projection
from ..write_capabilities import capability_by_operation, load_capability_registry
from . import sec_calls as calls
from . import sec_process_display as d
from .append_pivot_draft import _draft, _need, _snapshot_units
from .sec_columns import BOARD, NAME, OWNER, read

OP = "align_qingcheng_sec_process_period"
PROCESS = d.PROCESS
SUBJECT = 223079
KEY = "customized_1053401121578106880"
PERIOD = "701692"
LOCAL = ("filter_4211747792910262273", "filter_4211752499591606272", "filter_4211752548855771136")
TAB = "node_1541c65ecad91acb"
NODE = "node_51bfec40a9613e12"
IDS = dict(v_lead="9982915321882625", call_status="9982915321882643", zong_call_ci="9982915321882642")
OLD = calls.NEW[0]
NEW = "ifnull(sum(${call_status})/sum(${zong_call_ci}),0)"
PLAN = "SECProcessPeriodPlan"
APPLY = "SECProcessPeriodDraftReceipt"
PUBLISH = "SECProcessPeriodPublishReceipt"
ENDPOINTS = ("config/update/public/relation/unit", "model/customized/column/saveAndUpdate",
             "config/update/unit", "config/save/dashboardHtml")


def registry_hash():
    return draft_registry_hash(OP, cmd_sec_period, endpoints=ENDPOINTS, creates_resources=True,
                               prerequisites=(calls.OP, d.OP, "create_public_filter", "update_filter_dynamic_default",
                                              "append_market_channel_tabs_draft", "update_layout"))


def definition(expr):
    _need(expr in (OLD, NEW), "Unknown call expression.")
    return dict(subjectId=SUBJECT, columnKey=KEY, columnName="沟通率", columnDesc="", dataType=1,
                formula=expr, globalFilterSpecialConfig=[],
                dependencyIndicators=[dict(paramId=IDS[k], orgParamType=1, needBoundaryValue=False)
                                      for k in re.findall(r"\$\{(\w+)\}", expr)])


def formula(page):
    return _formula_projection(_formula_item(page, KEY))


def expected_key(field_id, draft, expr):
    # Publication promotes the approved subject and rotates the next editable draft.
    # Only the prior online version must be isolated from the approved formula.
    return (field_id == KEY) == (draft or expr == NEW)


def check_profile(rich, expr, draft):
    _need(rich["complete"] and rich["dashboard_id"] == BOARD and rich["dashboard_name"] == NAME
          and rich["domain"] == "qingcheng" and len(rich["pivot_units"]) == 8, "Incomplete SEC profile.")
    pivots = {u["unit_id"]: u for u in rich["pivot_units"]}
    _need(set(pivots) == set(d.ALL), "Unexpected SEC pivots.")
    for uid, u in pivots.items():
        fields = [f for f in u["fields"] if f["group"] == "measure"]
        process = uid in PROCESS
        names = d.LABELS if process else d.CHANNEL if uid == d.FULL[-1] else d.STANDARD
        _need(u["model_id"] == (3791 if process else 3180) and [f["show_name"] for f in fields] == names
              and u["component"]["show_download_btn"], "Download flag, headers or model drifted.")
        rate = fields[names.index("接通率")]
        _need(rate["formula"] == (expr if process else OLD) and (rate["number_type"], rate["decimal_places"]) == (2, 1)
              and fields[names.index("户均通时")]["formula"] == calls.NEW[1], "Rate or duration changed.")
        if process:
            [f] = [v for v in rich["formulas"] if v["formula_id"] == rate["field_id"]]
            _need(f["shared"] and sorted(f["component_ids"]) == sorted(d.NODES[:3]) and f["name"] == "沟通率"
                  and expected_key(rate["field_id"], draft, expr)
                  and rate["dependencies"] == definition(expr)["dependencyIndicators"]
                  and fields[10]["formula"] == "sum(${zong_call_ci})/sum(${v_lead})", "Unexpected SEC call consumers.")
    if draft:
        [dataset] = [x for x in rich["dataset_fields"] if x["subject_id"] == SUBJECT and x["model_type"] == 2]
        for name, key in {**IDS, "qici": PERIOD}.items():
            [f] = [v for v in dataset["fields"] if v["title"] == name or v["key"] == key]
            t = 2 if key == PERIOD else 1
            _need(f["key"] == key and f["title"] == name and f["org_param_type"] == f["change_param_type"]
                  == f["data_type"] == t and f["is_aggregation"] == (t == 1), "Unexpected physical field.")


def create_request():
    base = dict(dataType=2, definition=[], isAggregation=False, changeParamType=2, orgParamType=2,
                filterType=["detailFilter"])
    param = dict(fieldId=PERIOD, fieldType=2, showName="qici", modelId=3791, subjectId=SUBJECT,
                 format=base, unitIdList=list(PROCESS))
    fmt = dict(base, isDisplayFilter=1, displayFilterName="期次", multipleFilter=1, condition="in",
               filterValue=[], isSelectAll=0, isShowName=1, isNotNull=0, isNotNullStr=0, isExclude=0,
               defaultFilterValue=[], dynamicsFilter=True, dynamicsFilterValue="1", autoSearchDefaultValue=False,
               sortValue="desc", options=[])
    field = dict(fieldId=PERIOD, fieldType=2, sortValue="desc", showName="qici", format=fmt)
    leaf = dict(unitName="期次", isEditName=True, format=dict(isDisplayFilter=1, dashboardUnitList=list(PROCESS)),
                relationUnit=dict(filterUnitParamList=[param], unitConfig=dict(unitDimensionList=[field])))
    return dict(unitName="全局筛选器", unitType="public_filter_relation", relationType="public",
                unitList=[dict(relationType="and", unitList=[leaf])], clientType=1)


def check_relation(detail, rid, subject):
    _need(re.fullmatch(r"public_filter_relation_\d+", rid) and detail["unitId"] == rid
          and detail["relationType"] == "public" and detail["unitType"] == "public_filter_relation",
          "Invalid SEC period relation.")
    [group] = detail["unitList"]
    [leaf] = group["unitList"]
    key = leaf["unitId"]
    _need(group["relationType"] == "and" and re.fullmatch(r"public_filter_\d+", key)
          and leaf["unitName"] == "期次" and leaf["format"]["isDisplayFilter"] == 1, "Incorrect public filter.")
    for binding in (leaf["format"], leaf["relationUnit"]):
        [param] = binding["filterUnitParamList"]
        [field] = binding["unitConfig"]["unitDimensionList"]
        fmt = field["format"]
        _need(sorted(binding["dashboardUnitList"]) == sorted(param["unitIdList"]) == sorted(PROCESS)
              and param["modelId"] == 3791 and param["subjectId"] == subject
              and param["fieldId"] == field["fieldId"] == PERIOD and field["filterUnitId"] == key
              and field["showName"] == param["showName"] == "qici" and fmt["displayFilterName"] == "期次"
              and fmt["condition"] == "in" and fmt["isDisplayFilter"] == 1 and fmt["multipleFilter"] == 1
              and fmt["dynamicsFilter"] is True and str(fmt["dynamicsFilterValue"]) == "1"
              and not fmt.get("isSelectAll"), "Wrong shared period, default or target list.")
    return key


def project(schema, units, rid):
    result = deepcopy(schema)
    projected = deepcopy(units)
    root = result["componentsTree"][0]["children"][0]
    grid = root["props"]["layout"]
    children = root["children"]
    [tab] = [x for x in children if x["id"] == TAB]
    [pos] = [x for x in grid if x["i"] == ".$" + TAB]
    _need(tab["componentName"] == "SingleTabs" and tab["props"]["componentName"] == "SEC潜客过程数据"
          and root["props"]["layoutMode"] == "magnetic" and pos["x"] == 0 and pos["w"] == 20
          and not any(n["componentName"] == "GlobalFilter" or n["id"] == NODE for n in children),
          "Unexpected process tab or existing filter.")
    for i, (uid, slot) in enumerate(zip(PROCESS, tab["props"]["list"], strict=True)):
        [node] = slot["children"]["value"]
        cfg = node["props"]["settings"]
        raw = projected[uid]
        _need(cfg["unitId"] == uid and node["id"] == d.NODES[i] and cfg["showDownloadBtn"]
              and raw["dashboardModel"] == dict(applicationModelId=3791, dashboardId=BOARD, subjectId=SUBJECT, modelType=2)
              and raw["format"]["isDownload"] == 1 and raw["unitMeasureList"][9]["fieldId"] == KEY,
              "Unexpected process unit.")
        for filters in (raw["unitFilterList"], cfg["filterConfigList"]):
            _need([v["showName"] for v in filters] == ["qici", "channel_map_1", "grade_1"] +
                  (["channel_map_2", "xiaozu", "employee_email_name"] if i == 2 else []),
                  "Unexpected component filters.")
            period = filters.pop(0)
            _need(period["fieldId"] == PERIOD and period["filterUnitId"] == LOCAL[i]
                  and period["format"]["dynamicsFilter"] and period["format"]["dynamicsFilterValue"] == "1",
                  "Old period is not the reviewed local filter.")
    y = pos["y"]
    for item in grid:
        _need(item["y"] >= y or item["y"] + item["h"] <= y, "Overlapping dashboard grid.")
        if item["y"] >= y:
            item["y"] += 5
    grid.append(dict(w=20, h=5, x=0, y=y, i=".$" + NODE, minH=5, moved=False, static=False))
    settings = dict(showSearchBtn=False, affixed=False, unitId=rid, componentType="public_filter_relation",
                    componentName="全局筛选器")
    pad = {"padding" + side: "8px" for side in ("Top", "Right", "Bottom", "Left")}
    props = dict(themeType="default", backgroundColor="#FFF", settings=settings,
                 componentOtherConfig=dict(componentPaddingType="wide", componentPadding=pad))
    children.insert(children.index(tab), dict(componentName="GlobalFilter", id=NODE, props=props,
                                             hidden=False, title="", isLocked=False, condition=True, conditionGroup=""))
    components = result["componentsMap"]
    [base] = [n for n in components if n["componentName"] == "RootContentNew"]
    _need(not any(n["componentName"] == "GlobalFilter" for n in components), "Existing filter dependency.")
    components.insert(components.index(base), dict(base, componentName="GlobalFilter", exportName="GlobalFilter"))
    return result, projected


def reconcile(before, after):
    _need(before.keys() == after.keys() and len(before) == 2, "Require two periods.")
    checks = {}
    for period, views in before.items():
        _need(set(views) == set(after[period]) == set(PROCESS), "Missing period targets.")
        checks[period] = {}
        for uid, rows in views.items():
            actual = after[period][uid]
            _need(rows.keys() == actual.keys(), "A process grouping changed.")
            totals = {}
            for key, old in rows.items():
                row = actual[key]
                _need(len(old) == len(row) == 13 and old[:9] + old[10:] == row[:9] + row[10:],
                      "An unrelated process metric changed.")
                leads = Decimal(old[0])
                connect, dial = [leads * Decimal(old[i]) for i in (9, 10)]
                n, m = round(connect), round(dial)
                _need(0 <= n <= m and abs(connect - n) < Decimal("0.00001") and abs(dial - m) < Decimal("0.00001"),
                      "Non-integral or inconsistent source call counts.")
                expected = Decimal(n) / m if m else Decimal(0)
                _need(abs(Decimal(row[9]) - expected) <= Decimal("0.000000001"), "Wrong per-call connection rate.")
                totals[key] = n, m
            pair = totals.pop("total")
            _need(pair == tuple(map(sum, zip(*totals.values()))) and pair[1] > 0, "Wrong cumulative counts.")
            checks[period][uid] = dict(rows=len(totals), zero_calls=sum(m == 0 for n, m in totals.values()),
                                       leads=int(Decimal(rows["total"][0])), connected=pair[0],
                                       calls=pair[1], rate=actual["total"][9])
        _need(len({v["rate"] for v in checks[period].values()}) == 1, "Different totals across the tabs.")
    return checks


def read_view(page, folder, draft, expr):
    public = d.public_state(page)
    version = "draft" if draft else public["version"]
    schema = d.current_schema(page) if draft else d.parse_dashboard_html(d.fetch_dashboard_config(page, BOARD))
    rich = profile_edit_dashboard(page, BOARD, None, d.build_edit_url(BOARD), version, folder, False, True, "qingcheng")
    check_profile(rich, expr, draft)
    profile = require_complete_profile(rich)
    units = {x["unit_id"]: d.fetch_edit_unit_detail(page, x["unit_id"], BOARD, version)
             for x in rich["components"] if x.get("unit_id")}
    _need(set(d.ALL) <= set(units) and sum(uid.startswith("public_filter_relation_") for uid in units) == (expr == NEW),
          "Missing or duplicate public filter.")
    ids = {units[k]["dashboardModel"]["subjectId"] for k in PROCESS}
    _need(len(ids) == 1 and (not draft or ids == {SUBJECT} and ids.isdisjoint(public["subjects"])),
          "SEC draft must have a dedicated subject.")
    if expr == NEW:
        _need(ids == {SUBJECT}, "Unexpected approved process subject.")
        [rid] = [k for k in units if k.startswith("public_filter_relation_")]
        fid = check_relation(units.pop(rid), rid, next(iter(ids)))
        [pf] = profile["public_filters"]
        _need(pf["filter_id"] == fid and pf["field_id"] == PERIOD
              and sorted(pf["target_component_ids"]) == sorted(d.NODES[:3]), "Wrong profile filter targets.")
    else:
        rid = fid = None
        _need(not profile["public_filters"], "An unplanned filter already exists.")
    _need(len(units) == 10 and (not draft or formula(page) == definition(expr)), "Unexpected formula or linked unit.")
    state = dict(profile=profile["profile_sha256"], schema=sha(schema), fingerprints=d.fingerprints(units),
                 semantic=calls.semantic_state(units, rich), relation=rid, leaf=fid, version=version)
    return state, schema, units, public


def inspect(page, folder, periods, registry):
    state, schema, units, public = read_view(page, folder, True, OLD)
    online, _, _, snap = read_view(page, folder, False, OLD)
    _need(public == snap and online["semantic"] == state["semantic"] and state["schema"] == online["schema"]
          == snap["layout"] and public == d.public_state(page), "Unrelated draft or publication drift.")
    after, projected = project(schema, units, "NEW_RELATION")
    samples = calls.values(page, units, periods)
    _need(len({samples[p][PROCESS[0]]["total"][0] for p in periods}) == 2, "Require distinct populated periods.")
    plan = dict(artifact_type=PLAN, name=NAME, domain="qingcheng", board=BOARD, version="draft", publish=False,
                registry=registry, public=public, online=online, state=state, samples=samples, periods=periods,
                before=definition(OLD), after=definition(NEW), relation=create_request(), layout_template=sha(after),
                expected=d.fingerprints(projected))
    return plan, schema, units, projected


def sample(page, units, periods, fid, draft):
    data = {}
    for period in periods:
        data[period] = {}
        for uid in PROCESS:
            p = d.default_unit_value_payload(uid, 1000)
            p.update(isConfig=draft, publicFilterList=[dict(paramId=PERIOD, fieldId=PERIOD, filterUnitId=fid,
                                                            filterValue=[period], condition="in", orgParamType=2, isSelectAll=0)])
            if draft:
                p["versionId"] = "draft"
            v = d.post_json(page, d.EDIT_API_ROOT + "/value/unit", p, timeout_ms=60000)["data"][uid]
            data[period][uid] = calls.value_rows(units[uid], v)
    return data


def verify(page, folder, plan, draft, layout, approved=None):
    state, schema, units, public = read_view(page, folder, draft, NEW)
    _need(state["schema"] == layout, "Layout mismatch.")
    if draft:
        _need(state["fingerprints"] == plan["expected"] and public == plan["public"],
              "Unexpected neighboring change or publication.")
    else:
        _need(public["version"] != plan["public"]["version"] and public["layout"] == layout
              and state["semantic"] == approved["state"]["semantic"], "Unexpected published state.")
    values = sample(page, units, plan["periods"], state["leaf"], draft)
    checks = reconcile(plan["samples"], values)
    _need(d.public_state(page) == public, "Publication drift during verification.")
    return dict(state=state, checks=checks, data_hash=sha(values))


def detail(page, uid):
    return d.fetch_edit_unit_detail(page, uid, BOARD, "draft")


def guard(page, schema, expected, expr, public):
    _need(sha(d.current_schema(page)) == sha(schema) and d.public_state(page) == public and formula(page) == definition(expr),
          "Concurrent layout, publication or expression edit.")
    units = _snapshot_units(page, schema, BOARD)
    for k in list(units):
        if k.startswith("public_filter_relation_"):
            check_relation(units.pop(k), k, SUBJECT)
    _need(d.fingerprints(units) == expected, "Concurrent pivot edit.")


def allocate(page, plan, receipt, journal):
    cfg = _draft(page, BOARD, NAME, require_edit=True)
    _need(OWNER in cfg["ownerList"] and sha(d.parse_dashboard_html(cfg)) == plan["state"]["schema"]
          and plan["relation"] == create_request(), "Unexpected shared filter payload.")
    receipt.update(resource_status="attempting")
    write_json(receipt, journal)
    response = _recorded_post(page, PUBLIC_FILTER_UPDATE_API, dict(create_request(), htmlId=cfg["htmlId"]),
                              receipt["writes"])
    data = response.get("data")
    rid = data.get("unitId") if isinstance(data, dict) else data
    if not isinstance(rid, str) or not re.fullmatch(r"public_filter_relation_\d+", rid):
        write_json(response, journal.with_name("allocation-response.json"))
        _need(False, "Missing new period relation identity. Inspect allocation receipt.")
    receipt.update(relation=rid, resource_status="allocated")
    write_json(receipt, journal)
    relation = detail(page, rid)
    write_json(relation, journal.with_name("created-period.json"))
    receipt["leaf"] = check_relation(relation, rid, SUBJECT)
    write_json(receipt, journal)
    return rid


def apply(page, folder, live, receipt, journal):
    plan, before, units, proposed = live
    expected = dict(plan["state"]["fingerprints"])
    writes = receipt["writes"]
    after = None
    touched = []
    try:
        guard(page, before, expected, OLD, plan["public"])
        rid = allocate(page, plan, receipt, journal)
        after, _ = project(before, units, rid)
        receipt.update(layout=sha(after), status="applying")
        write_json(receipt, journal)
        guard(page, before, expected, OLD, plan["public"])
        _need(formula(page) == plan["before"], "Formula drift before update.")
        _write_formula(page, plan["after"], writes)
        _need(formula(page) == plan["after"], "Rate definition readback failed.")
        for uid in PROCESS:
            for _ in range(2):
                _need(sha(projection(detail(page, uid))) == expected[uid] and formula(page) == plan["after"]
                      and sha(d.current_schema(page)) == plan["state"]["schema"], "Concurrent pivot edit.")
            touched.append(uid)
            receipt["attempted"] = touched
            write_json(receipt, journal)
            _write_unit_detail(page, BOARD, proposed[uid], writes)
            expected[uid] = plan["expected"][uid]
            _need(sha(projection(detail(page, uid))) == expected[uid], "SEC unit readback failed.")
        guard(page, before, expected, NEW, plan["public"])
        _need(check_relation(detail(page, rid), rid, SUBJECT) == receipt["leaf"], "Relation drift.")
        _write_dashboard_schema(page, BOARD, NAME, after, writes, expected_schema_sha256=plan["state"]["schema"])
        receipt["result"] = verify(page, folder, plan, True, sha(after))
        _need(receipt["result"]["state"]["relation"] == rid, "Saved filter mismatch.")
        receipt.update(ok=True, status="saved_draft_verified", published_unchanged=True, resource_status="attached")
    except Exception as exc:
        receipt.update(error=str(exc)[:320], status="failed", recovery="manual_review_required")
        write_json(receipt, journal)
        try:
            _need(d.public_state(page) == plan["public"], "Published version changed during recovery.")
            current = d.current_schema(page)
            _need(current in (before, after) and formula(page) in (plan["before"], plan["after"]), "Unknown edit state.")
            for uid in units:
                digest = sha(projection(detail(page, uid)))
                _need(digest == plan["state"]["fingerprints"][uid] or uid in touched and digest == plan["expected"][uid],
                      "Unrecognized pivot state.")
            if current != before:
                _write_dashboard_schema(page, BOARD, NAME, before, writes, expected_schema_sha256=sha(after))
            if formula(page) == plan["after"]:
                _need(formula(page) == plan["after"], "Concurrent rate edit.")
                _write_formula(page, plan["before"], writes)
            for uid in reversed(touched):
                if sha(projection(detail(page, uid))) != plan["state"]["fingerprints"][uid]:
                    _need(sha(projection(detail(page, uid))) == plan["expected"][uid], "Unknown pivot on recovery.")
                    _write_unit_detail(page, BOARD, units[uid], writes)
            guard(page, before, plan["state"]["fingerprints"], OLD, plan["public"])
            if touched:
                _write_dashboard_schema(page, BOARD, NAME, before, writes, expected_schema_sha256=sha(before))
            restored, *_ = read_view(page, folder, True, OLD)
            _need(restored == plan["state"], "Full profile recovery failed.")
            receipt.update(recovery="baseline_verified", orphan=receipt.get("relation"))
        except Exception as recovery:
            receipt["recovery_error"] = str(recovery)[:320]


def preflight(args, registry):
    _need(args.domain == "qingcheng" and args.dashboard_id == BOARD and args.expected_dashboard_name == NAME,
          "Only the registered SEC dashboard is supported.")
    record, issues = _core_api().validate_dashboard_domain_registration(BOARD, args.domain)
    _need(record["status"] == "registered" and not issues, "Missing domain registration.")
    if args.mode == "plan":
        _need(len(set(args.period)) == len(args.period) == 2 and all(re.fullmatch(r"20\d{6}期", p) for p in args.period),
              "Select two distinct periods.")
        return None, None
    plan = read(args.plan)
    _need(sha(plan) == args.plan_sha256 and plan["artifact_type"] == PLAN and plan["registry"] == registry
          and plan["board"] == BOARD and plan["domain"] == "qingcheng" and plan["name"] == NAME
          and plan["version"] == "draft" and plan["publish"] is False and plan["relation"] == create_request()
          and plan["before"] == definition(OLD) and plan["after"] == definition(NEW), "Reviewed SEC plan required.")
    if args.mode == "apply":
        _need(args.confirm_production_write, "Explicit draft confirmation required.")
        return plan, None
    receipt = read(args.apply_receipt)
    _need(args.mode in ("publish", "verify") and args.release_registry_sha256 == registry
          and sha(receipt) == args.receipt_sha256 and receipt["artifact_type"] == APPLY
          and receipt["plan_sha256"] == args.plan_sha256 and receipt["status"] == "saved_draft_verified"
          and receipt["ok"] is True and receipt["published_unchanged"] is True and receipt["published"] is False,
          "The successful draft receipt and current registry must be verified.")
    if args.mode == "publish":
        cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
        _need(args.confirm_publish and cap["write_policy"] == "separate_confirmation", "Confirm publication separately.")
    return plan, receipt


def execute(page, args, folder, root, reg, plan, applied):
    if args.mode in ("plan", "apply"):
        live = inspect(page, folder, args.period if plan is None else plan["periods"], reg)
        if plan is None:
            write_json(live[0], args.output)
            return dict(ok=True, writes=0, plan_sha256=sha(live[0]), registry=reg)
        _need(plan == live[0], "Baseline drift. No writes.")
        journal = root / "apply.json"
        receipt = dict(artifact_type=APPLY, plan_sha256=sha(plan), published=False, ok=False, status="starting", writes=[])
        calls.mark(journal, receipt)
        write_json(dict(plan=plan, schema=live[1], units=live[2]), root / "before.json")
        apply(page, folder, live, receipt, journal)
    else:
        journal = root / "publication.json"
        _need(read(root / "apply.json") == applied, "The approved receipt changed.")
        if args.mode == "publish":
            html = extract_loaded_html_id(page.url)
            cfg = fetch_edit_config(page, BOARD)
            _need(html and verify(page, folder, plan, True, applied["layout"]) == applied["result"],
                  "Draft changed after verification.")
            fresh = fetch_edit_config(page, BOARD)
            digest = publish_config_sha256(fresh, html)
            _need(extract_loaded_html_id(page.url) == html and digest == publish_config_sha256(cfg, html)
                  and fresh["dashboardId"] == BOARD and fresh["dashboardName"] == NAME
                  and sha(d.parse_dashboard_html(fresh)) == applied["layout"] and registry_hash() == reg
                  and formula(page) == plan["after"] and d.public_state(page) == plan["public"], "Publication drift.")
            receipt = dict(artifact_type=PUBLISH, plan_sha256=sha(plan), apply_sha256=sha(applied),
                           payload_hash=digest, ok=False, status="publish_requested_unverified", fully_verified=False)
            calls.mark(journal, receipt)
            write_json(receipt, args.output)
            receipt["result"] = publish_dashboard(page, fresh, "SEC潜客过程三表共用期次，接通率按累计接通次数除以累计外呼次数", html)
            write_json(receipt, journal)
            write_json(receipt, args.output)
        else:
            receipt = read(journal)
        _need(receipt["artifact_type"] == PUBLISH and receipt["plan_sha256"] == sha(plan)
              and receipt["apply_sha256"] == sha(applied) and receipt["result"]["publish_status"] == "success",
              "Publication acknowledgment required. Never publish twice.")
        checked = verify(page, folder, plan, False, applied["layout"], applied["result"])
        _need(checked["data_hash"] == applied["result"]["data_hash"] and checked["checks"] == applied["result"]["checks"],
              "Online values did not match the approved draft.")
        receipt.update(ok=True, status="published_verified", fully_verified=True, online=checked,
                       version=checked["state"]["version"])
    if args.mode != "verify":
        write_json(receipt, journal)
    write_json(receipt, args.output)
    return {k: v for k, v in receipt.items() if k not in ("writes", "result", "online")} | {"receipt_sha256": sha(receipt)}


def cmd_sec_period(args):
    reg = registry_hash()
    plan, applied = preflight(args, reg)
    folder = safe_artifact_dir(args.artifacts_dir)
    d.load_env_file(args.env_file)
    with d.import_playwright()() as pw:
        browser, ctx = d.launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = ctx.new_page()
            d.open_edit_page(page, args, ctx, d.build_edit_url(BOARD))
            d.verify_query_identity(page, OWNER)
            root = RUNTIME_DIR / "sec-period-attempts" / BOARD / sha(plan or {})
            write = args.mode in ("apply", "publish")
            if write:
                root.mkdir(parents=True, exist_ok=True)
            with dashboard_write_lock(RUNTIME_DIR, BOARD, sha(plan), reg) if write else nullcontext():
                summary = execute(page, args, folder, root, reg, plan, applied)
        finally:
            browser.close()
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["ok"] else 1
