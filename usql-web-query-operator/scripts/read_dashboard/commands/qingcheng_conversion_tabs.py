"""Fixed Qingcheng conversion tab migration and isolated, reversible P4C exercise."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import SimpleNamespace

from . import qingcheng_rates as q
from .capture_dashboard_build_evidence import _automate_dashboard_component_creation
from ..dashboard_build_adapters import TaitanDashboardBuildV1Adapter
from ..dashboard_build_evidence import menu_folder_snapshot
from ..dashboard_change import artifact_sha256, canonical_sha256 as sha
from ..dashboard_dataset_rebind import collect_formula_closure
from ..dashboard_write_adapters import (
    PUBLIC_FILTER_UPDATE_API, UPDATE_UNIT_API, _formula_item, _formula_projection, _recorded_post,
    _write_dashboard_schema, _write_filter_detail, _write_formula, _write_unit_detail,
    find_component_node, find_layout_item,
)
from ..draft_guard import require_verified
from ..edit_profile import _collect_public_filter_units
from ..filter_edit import extract_schema_ids
from ..menu import fetch_dashboard_menu
from ..native_pivot_tabs import template
from ..pivot_ratio_fields import require
from ..pivot_rebind import _cell_value
from ..qingcheng_course_pivot import (
    QINGCHENG_FOLDER, QINGCHENG_FOLDER_NAME, QINGCHENG_FOLDER_PATH, sandbox_name,
)
from ..write_capabilities import capability_by_operation, load_capability_registry

OP = "align_qingcheng_conversion_tabs_draft"
ENDPOINTS = ("config/update/unit", "config/update/public/relation/unit", "config/save/dashboardHtml")
PREREQUISITES = ("update_component_fields", "update_tab_label", "update_layout")
BUILD_CAPS = ("create_dashboard", "create_pivot_component", "create_public_filter", "assemble_new_dashboard")
FOLDER = dict(folder_id=QINGCHENG_FOLDER, folder_name=QINGCHENG_FOLDER_NAME, folder_path=QINGCHENG_FOLDER_PATH)
PROD = q.Target(OP, "conversion", "dashboard_4198885347401601024", "转化看板", ())
PROCESS = q.Target(OP, "process", "dashboard_4198763863865757697", "过程数据", ())
MODEL, SUBJECT = 3761, 225950
MATERIAL = "unit_4198885372231880704"
MATERIAL_NODE = "node_ocmoqwto591"
CARD_NODE = "node_ocmoqwto59p"
BASE_VERSION = "version_4227911839396737024"
BASE_SCHEMA = "a3602480c6bae7d1bfd4036894ad7022cd8b6649c3e18a882bf4296a9a6c9642"
DATASET_NAMES = ("普通线索转化数据_班课归因", "转化数据_归因3A沙箱_20261206")
BOOTSTRAP = "QingchengConversionTabsBootstrapReceipt"
PLAN = "QingchengConversionTabsPlan"
APPLY = "QingchengConversionTabsDraftReceipt"
SANDBOX = "QingchengConversionTabsSandboxReceipt"
PUBLISH = "QingchengConversionTabsPublishReceipt"
UPPER = ("channel", "department", "group", "app", "private")
LOWER = ("leader", "advisor")
ROLES = UPPER + ("card",) + LOWER
KEYS = ("e8at", "758s", "h15o", "hol0", "1367")
OLD_LABELS = ("渠道", "部门", "大组", "APP", "私域")
OLD_NAMES = ("渠道-总", "部门-总", "大组", "渠道-APP", "渠道-私域", "指标卡组", "主管", "顾问")
LABELS = ("整体", "年级", "小组", "地区")
NAMES = ("渠道-整体", "渠道-年级", "渠道-主管", "地区")
CHANNEL, PERIOD, PROVINCE = "717733", "694574", "714366"
SECOND = (("694582", "部门"), ("694576", "年级"), ("694583", "小组"), (PROVINCE, "省份"))
FILTERS = {
    PERIOD: ("qici", "期次"), "694575": ("channel_map_2", "渠道"), "694576": ("grade_1", "年级"),
    "694582": ("dept_2", "学部"), "694584": ("dazu", "大组"), PROVINCE: ("leads_ip_province", "省份"),
    CHANNEL: ("channel_map_1", "渠道大类"),
}
LOCAL = (("app", CHANNEL, "APP", 0), ("private", "694583", None, 1), ("private", CHANNEL, "私域", 0))
ORIGINAL_DIMS = (
    ("694575", "694576"), ("694575", "694582", "694576"), ("694575", "694584"),
    (CHANNEL, PROVINCE, "694576"), (CHANNEL, "694583", "694576"),
)
SUMS = tuple(str(i) for i in range(9931034303686656, 9931034303686666))
LEADS = SUMS[0]
# The display label 出单率 references the existing 破蛋率 definition.
MEASURES = (
    (SUMS[0], "线索量"), (SUMS[2], "当期人头转化数"), ("customized_1056977969490808833", "当期人头转化率"),
    (SUMS[1], "综合人头转化数"), ("customized_1056977970061234177", "综合人头转化率"),
    (SUMS[4], "当期订单转化数"), ("customized_1056977969721495552", "当期订单转化率"),
    (SUMS[3], "综合订单转化数"), ("customized_1056977970275143680", "综合订单转化率"),
    ("customized_1056977969599860737", "当期单效"), ("customized_1056977970166091776", "综合单效"),
    (SUMS[8], "当期营收"), ("customized_1056977969834741761", "往期营收"), (SUMS[5], "综合营收"),
    (SUMS[9], "退费人数"), (SUMS[6], "退费金额"), ("customized_1056977970619076608", "退费率"),
    (SUMS[7], "净产出"), ("customized_1056977969151070208", "人效"),
    ("customized_1056977970384195584", "联报率"), ("customized_1056977969264316417", "客单价"),
    ("customized_1056977969943793665", "出单率"), ("customized_1056977969377562624", "平均成交周期(天)"),
)
RECEIVING = "customized_1056977969042018304"
BREAK_RATE = "customized_1056977969943793665"
REFUND_SHARE = "customized_1056977970505830401"
FORMULA_NAMES = {k: name for k, name in MEASURES if k not in SUMS}
FORMULA_NAMES.update({RECEIVING: "接量人力", BREAK_RATE: "破蛋率", REFUND_SHARE: "退费占比"})
CARD = (SUMS[7], SUMS[5], SUMS[6], MEASURES[4][0], MEASURES[8][0], REFUND_SHARE)
PROD_SLOTS = (
    ("node_ocmoqwto598", "node_ocmoqwto596"), ("node_ocmoqwto599", "node_ocmoqwto595"),
    ("node_ocmpl68wj32", "node_ocmpl68wj33"), ("node_ocmy19emhs1", "node_ocmoqwto59b"),
    ("node_ocmy19emhs2", "node_ocmy19emhs3"), ("node_ocmoqwto59f", "node_ocmoqwto59c"),
    ("node_ocmoqwto59g", "node_ocmy19emhs5"),
)


@dataclass(frozen=True)
class Scope:
    target: q.Target
    subject: int
    upper: str
    lower: str
    relation: str
    units: dict
    leaves: dict
    local: tuple
    material: str = MATERIAL

    @property
    def sandbox(self):
        return self.target != PROD

    def identity(self):
        identity = dict(domain=q.DOMAIN, owner=q.OWNER, dashboard_id=self.target.dashboard_id,
                        dashboard_name=self.target.dashboard_name, model_id=MODEL, subject_id=self.subject,
                        upper_tabs_node_id=self.upper, lower_tabs_node_id=self.lower, relation_id=self.relation,
                        unit_roles=self.units, leaf_ids=self.leaves, local_filter_ids=list(self.local))
        if self.sandbox:
            identity["material_unit_id"] = self.material
        return identity


PRODUCTION = Scope(
    PROD, SUBJECT, "node_ocmoqwto597", "node_ocmoqwto59e", "public_filter_relation_4198885372248657932",
    dict(zip(ROLES, ("unit_4198885372248657922", "unit_4198885372248657921", "unit_4198885372248657946",
                     "unit_4198885372248657923", "unit_4224950031207706635", "unit_4198885372248657929",
                     "unit_4198885372248657924", "unit_4224957069313789960"), strict=True)),
    dict(zip(FILTERS, ("public_filter_4198885372248657930", "public_filter_4198885372248657933",
                       "public_filter_4198885372248657935", "public_filter_4198885372248657937",
                       "public_filter_4198885372248657939", "public_filter_4224956498905575425",
                       "public_filter_4227827585928183809"), strict=True)),
    ("filter_4227821180118683648", "filter_4226232135832395776", "filter_4227782392185143297"),
)


def one(items, label):
    require(isinstance(items, list) and len(items) == 1, f"Expected exactly one {label}.")
    return items[0]


def checked_scope(scope):
    if not scope.sandbox:
        require(scope == PRODUCTION, "Production identity mismatch.")
        return
    target = scope.target
    require(target.key == "sandbox" and target.operation == OP and re.fullmatch(r"dashboard_\d+", target.dashboard_id)
            and target.dashboard_id not in (PROD.dashboard_id, PROCESS.dashboard_id)
            and sandbox_name(target.dashboard_name) and any(x in target.dashboard_name for x in ("沙箱", "测试"))
            and type(scope.subject) is int and scope.subject > 0 and scope.subject != SUBJECT,
            "Invalid isolated sandbox identity.")
    require(scope.units.keys() == set(ROLES) and scope.leaves.keys() == FILTERS.keys()
            and len(scope.local) == 3 and scope.upper != scope.lower
            and all(re.fullmatch(r"node_[a-zA-Z0-9_]+", k) for k in (scope.upper, scope.lower)),
            "Incomplete sandbox role mapping.")
    for ids, prefix, production in (
        ([*scope.units.values(), scope.material], "unit_", [*PRODUCTION.units.values(), MATERIAL]),
        (scope.leaves.values(), "public_filter_", PRODUCTION.leaves.values()),
        (scope.local, "filter_", PRODUCTION.local),
        ([scope.relation], "public_filter_relation_", [PRODUCTION.relation]),
    ):
        require(len(set(ids)) == len(ids) and not set(ids).intersection(production)
                and all(re.fullmatch(prefix + r"\d+", k) for k in ids), "Sandbox resource identity collision.")


def check_model(unit, target, subject):
    model = unit["dashboardModel"]
    require(unit["modelId"] == MODEL and model["applicationModelId"] == MODEL and model["modelType"] == 2
            and model["subjectId"] == subject and model["dashboardId"] == target.dashboard_id,
            "Model, subject or dashboard identity differs.")


def relation_arrays(relation, scope, *, detached=False, subject=None):
    """Validate both representations independently, preserving each array's own order."""
    require(relation["unitId"] == scope.relation and relation["unitType"] == "public_filter_relation"
            and relation.get("relationType") == "public", "Unexpected public relation.")
    subject = scope.subject if subject is None else subject
    targets = set(scope.units.values())
    if detached:
        targets.remove(scope.units["private"])
    wrappers = relation["unitList"]
    require(len(wrappers) == 7 and len({w["unitId"] for w in wrappers}) == 7
            and all(w["unitType"] == "public_filter_relation" and w["relationType"] == "and"
                    for w in wrappers), "Unexpected public wrapper structure.")
    leaves = [one(w["unitList"], "public leaf") for w in wrappers]
    require({item["unitId"] for item in leaves} == set(scope.leaves.values()),
            "Unexpected public leaf set.")
    fields = {v: k for k, v in scope.leaves.items()}
    arrays = []
    for wrapper, leaf in zip(wrappers, leaves, strict=True):
        key = fields[leaf["unitId"]]
        physical, title = FILTERS[key]
        require(leaf["unitName"] == title and leaf["format"]["parentUnitId"] == wrapper["unitId"],
                "Public filter name or parent differs.")
        copies = []
        for side in ("format", "relationUnit"):
            binding = leaf[side]
            param = one(binding["filterUnitParamList"], "public parameter")
            dim = one(binding["unitConfig"]["unitDimensionList"], "public dimension")
            fmt = dim["format"]
            require(param["modelId"] == MODEL and param["subjectId"] == subject
                    and param["fieldId"] == dim["fieldId"] == key and dim["filterUnitId"] == leaf["unitId"]
                    and param["showName"] == dim["showName"] == physical and fmt["displayFilterName"] == title
                    and param["fieldType"] == dim["fieldType"] == param["format"]["orgParamType"] == 2
                    and fmt["condition"].lower() == "in" and fmt["orgParamType"] == 2
                    and fmt.get("isDisplayFilter") == 1 and fmt.get("multipleFilter") == 1
                    and not fmt.get("isExclude"),
                    "Invalid filter field, subject or condition.")
            if key == PERIOD:
                require(fmt.get("dynamicsFilter") is True and fmt.get("dynamicsFilterValue") == "2"
                        and not fmt.get("isSelectAll")
                        and len(fmt["filterValue"]) == 1 and fmt["filterValue"][0], "Unresolved dynamic period.")
            else:
                require(not fmt.get("filterValue") and not fmt.get("dynamicsFilter"), "Unexpected global default.")
            copies.append(q.stable_unit({"unitDimensionList": [dim]}))
            for ids in (binding["dashboardUnitList"], param["unitIdList"]):
                require(isinstance(ids, list) and len(ids) == len(targets) and set(ids) == targets,
                        "Public targets are duplicated, missing or outside this board.")
                arrays.append(ids)
        require(copies[0] == copies[1], "Public filter mirrors disagree.")
    require(len(arrays) == 28, "Expected 28 target arrays.")
    return arrays


def detach_relation(relation, scope):
    result = deepcopy(relation)
    for ids in relation_arrays(result, scope):
        ids.remove(scope.units["private"])
    relation_arrays(result, scope, detached=True)
    return result


def layout_lists(schema):
    return dict(saveUnitList=extract_schema_ids(schema, {"unitId"}),
                allUnitList=extract_schema_ids(schema, {"unitId", "filterUnitId"}))


def row_template(field):
    result = deepcopy(field)
    require(result["fieldType"] == 2 and result["format"]["dimensionType"] == "row"
            and result["format"]["orgParamType"] == 2, "Expected a native physical row dimension.")
    for obj in (result, result["format"]):
        for key in ("filterUnitId", "sortValue", "filterValue", "defaultFilterValue", "isDisplayFilter",
                    "dynamicsFilter", "dynamicsFilterValue", "preFilterTaskId", "preFilterValueList",
                    "options", "displayFilterName", "isSelectAll", "multipleFilter", "autoSearchDefaultValue",
                    "uniqueKeyWithTimeStamp"):
            obj.pop(key, None)
    return result


def dimension_templates(board, scope):
    templates = {}
    for role in UPPER:
        for field in board.units[scope.units[role]]["unitDimensionList"]:
            key = field["fieldId"]
            if key in templates:
                require(row_template(field) == templates[key], "Conflicting row templates.")
            else:
                templates[key] = row_template(field)
    require({CHANNEL, *(k for k, _ in SECOND)} <= templates.keys(), "Missing native row dimension.")
    return templates


def new_row(templates, key, name, seed, index, ascending):
    field = deepcopy(templates[key])
    # Bind each generated key to the reviewed baseline so Plan and Apply rebuild identically.
    field.update(showName=name, uniqueKeyWithTimeStamp=instance_key(key, seed, index))
    if ascending:
        field["sortValue"] = "asc"
    return field


def instance_key(key, seed, index):
    return f"{key}-{1000000000000 + int(seed[:10], 16)}-{seed[10:26]}-{index + 1}"


def slot_settings(tab):
    return tab["children"]["value"][0]["props"]["settings"]


def local_controls(page, board, target):
    controls = {}
    for unit in board.units.values():
        for field in unit.get("unitFilterList") or []:
            key = field.get("filterUnitId")
            if not key:
                continue
            require(re.fullmatch(r"filter_\d+", key) and key not in controls, "Shared or invalid local control.")
            obj = q.fetch_edit_unit_detail(page, key, target.dashboard_id, board.version)
            require(obj["unitId"] == key and obj["unitType"] == "filter"
                    and obj["dashboardModel"]["dashboardId"] == target.dashboard_id
                    and one(obj["unitDimensionList"], "local dimension")["fieldId"] == field["fieldId"],
                    "Unexpected local filter identity.")
            controls[key] = obj
    return controls


def check_local(unit, settings, scope, role, controls, detached):
    fields = unit["unitFilterList"]
    expected = [(key, spec) for key, spec in zip(scope.local, LOCAL, strict=True) if spec[0] == role and not detached]
    mirror = settings["filterConfigList"]
    require(len(fields) == len(mirror) == len(expected), "Local filter mirrors differ.")
    for field, visual, (key, (_, fid, value, visible)) in zip(fields, mirror, expected, strict=True):
        require(field["filterUnitId"] == visual["filterUnitId"] == key, "Wrong local filter binding.")
        leaf = one(controls[key]["unitDimensionList"], "local filter")
        # The visual private filter carries UI options and omits the implicit IN.
        for item in (field, visual, leaf):
            fmt = item["format"]
            require(item["fieldId"] == fid and fmt.get("isDisplayFilter") == visible
                    and fmt.get("filterValue") == ([value] if value else []) and not fmt.get("dynamicsFilter")
                    and fmt.get("condition", "in").lower() == "in" and not fmt.get("isExclude")
                    and not fmt.get("isSelectAll") and not fmt.get("defaultFilterValue"), "Local predicate differs.")


def check_board(board, scope, controls, *, detached=False):
    checked_scope(scope)
    config = board.config
    # Published versions can remap the subject and all 15 formula keys. The
    # draft ID is fixed; the release must have one matching model and semantics.
    subject = one(list(board.subjects), "model subject")
    require(type(subject) is int and subject > 0 and
            (subject == scope.subject if board.version == "draft" else not scope.sandbox),
            "Unexpected draft subject or sandbox release.")
    require(config["dashboardId"] == scope.target.dashboard_id and config["dashboardName"] == scope.target.dashboard_name
            and board.profile["domain"] == q.DOMAIN and board.subjects == {subject: MODEL}
            and (board.version != "draft" or (config["ownerList"] == [q.OWNER] and config["haveEditPermission"] is True)),
            "Dashboard, domain, owner or model mismatch.")
    schema = board.schema
    upper = template(schema, scope.upper, expected_slots=4 if detached else 5)
    lower = template(schema, scope.lower, expected_slots=2)
    props = upper["props"]
    require(props["componentName"] == ("渠道" if detached else "") and upper["title"] == ""
            and not props["hideTab"] and props["tabPosition"] == "left", "Unexpected upper container.")
    layout = find_layout_item(schema, scope.upper)
    require([layout[k] for k in ("x", "y", "w", "h")] == [0, 22, 20, 39], "Upper layout differs.")
    tabs, bottom = props["list"], lower["props"]["list"]
    require([t["key"] for t in tabs] == list(KEYS[:len(tabs)])
            and [t["label"] for t in tabs] == list(LABELS if detached else OLD_LABELS)
            and [t["key"] for t in bottom] == list(KEYS[:2]) and [t["label"] for t in bottom] == ["小组", "顾问"]
            and [t["children"]["name"] for t in bottom] == ["slot_j44l", "slot_7bpy"],
            "Unexpected tab order, labels or shared keys.")
    roles = UPPER[:len(tabs)] + LOWER
    for tab, role in zip(tabs + bottom, roles, strict=True):
        slot = tab["children"]
        settings = slot_settings(tab)
        require(settings["unitId"] == scope.units[role] and settings["componentType"] == "u_pivot",
                "Pivot slot binding differs.")
        if not scope.sandbox:
            index = (UPPER + LOWER).index(role)
            require((slot["id"], slot["value"][0]["id"]) == PROD_SLOTS[index], "Production slot identity differs.")
    expected = set(scope.units.values()) | {scope.relation, scope.material}
    if detached:
        expected.remove(scope.units["private"])
    image = find_component_node(schema, MATERIAL_NODE)["props"]["settings"]
    require(image["unitId"] == scope.material and image["componentType"] == "u_material"
            and find_component_node(schema, CARD_NODE)["props"]["settings"]["unitId"] == scope.units["card"],
            "Protected image or card changed.")
    if board.version == "draft":
        card = board.units[scope.units["card"]]
        aliases = formula_aliases(board)
        require(tuple(aliases.get(m["fieldId"], m["fieldId"]) for m in card["unitMeasureList"]) == CARD,
                "Protected card measures changed.")
    lists = layout_lists(schema)
    require(set(lists["saveUnitList"]) == expected == board.units.keys()
            and set(lists["allUnitList"]) == expected | controls.keys(), "Mounted unit or local control set differs.")
    for key, ids in lists.items():
        if config.get(key) is not None:
            require(config[key] == ids, "Saved unit lists disagree with the tree.")
    require(not set(scope.local).intersection(controls) if detached else set(scope.local) <= controls.keys(),
            "Unexpected local filter set.")
    require(len(controls) == (4 if detached else 7), "Unexpected local filter count.")
    advisor = board.units[scope.units["advisor"]]
    require({f["filterUnitId"] for f in advisor["unitFilterList"]} == controls.keys() - set(scope.local),
            "Advisor local controls differ.")
    relation_arrays(board.units[scope.relation], scope, detached=detached, subject=subject)
    for role in roles + ("card",):
        unit = board.units[scope.units[role]]
        check_model(unit, scope.target, subject)
        require(unit["unitId"] == scope.units[role] and unit["unitType"] == ("card" if role == "card" else "u_pivot"),
                "Unexpected analysis unit.")
    for index, tab in enumerate(tabs):
        role = UPPER[index]
        unit = board.units[scope.units[role]]
        settings = slot_settings(tab)
        name = NAMES[index] if detached else OLD_NAMES[index]
        # Keep all four upper pivots collapsed (isOpen=0) to avoid Taitan's server-side
        # row-key collision when model 3761 has NULL dept_2 rows under channel_map_1.
        opened = 0
        fmt = unit["format"]
        require(unit["unitName"] == settings["componentName"] == name and settings["isShowComponentName"] is False
                and fmt["pageSize"] == settings["pageSize"] == 500 and fmt["isTotal"] == settings["isTotal"] == 1
                and fmt["isDownload"] == 1 and settings["showDownloadBtn"] is True
                and fmt["isOpen"] == settings.get("isOpen", opened) == opened
                and not unit.get("unitColumnDimensionList") and not unit.get("unitAideMeasureList"),
                "Unexpected pivot display contract.")
        check_local(unit, settings, scope, role, controls, detached)
        dims = unit["unitDimensionList"]
        measures = unit["unitMeasureList"]
        if board.version == "draft":
            require([(aliases.get(f["fieldId"], f["fieldId"]), f["showName"]) for f in measures] == list(MEASURES),
                    "Conversion columns differ.")
        require([f["showName"] for f in measures] == fmt["fieldMeasureNameSortList"]
                and len({f["fieldId"] for f in measures}) == len(measures)
                and {f["fieldId"] for f in measures if f["fieldId"] in SUMS} == set(SUMS),
                "Incomplete or reordered metric set.")
        if detached:
            require([(f["fieldId"], f["showName"]) for f in dims] == [(CHANNEL, "渠道大类"), SECOND[index]]
                    and [f.get("sortValue") for f in dims] == [None if index == 1 else "asc", None]
                    and [(f["fieldId"], f["sortValue"]) for f in measures if "sortValue" in f] == [(LEADS, "desc")],
                    "Projected dimensions or ordering differs.")
            for field in dims:
                clean = row_template(field)
                require(clean == {k: v for k, v in field.items() if k not in ("uniqueKeyWithTimeStamp", "sortValue")}
                        and field.get("uniqueKeyWithTimeStamp"), "Filter metadata leaked into the row dimension.")
        else:
            require(tuple(f["fieldId"] for f in dims) == ORIGINAL_DIMS[index], "Unexpected original row fields.")
    if detached:
        removed = [scope.units["private"], *scope.local]
        serialized = json.dumps([schema, board.units])
        require(not any(json.dumps(k) in serialized for k in removed),
                "Detached resource is still referenced.")
        keys = [f["uniqueKeyWithTimeStamp"] for role in UPPER[:4]
                for f in board.units[scope.units[role]]["unitDimensionList"]]
        require(len(set(keys)) == 8, "Row instance keys collide.")
    return lists


def project(board, scope, controls):
    check_board(board, scope, controls)
    templates = dimension_templates(board, scope)
    result = deepcopy(board)
    props = find_component_node(result.schema, scope.upper)["props"]
    props["componentName"] = "渠道"
    props["list"].pop()
    for index, tab in enumerate(props["list"]):
        unit = result.units[scope.units[UPPER[index]]]
        tab["label"] = LABELS[index]
        settings = slot_settings(tab)
        settings.update(componentName=NAMES[index], filterConfigList=[])
        opened = 0
        if "isOpen" in settings:
            settings["isOpen"] = opened
        unit["unitName"] = NAMES[index]
        unit["format"]["isOpen"] = opened
        unit["unitFilterList"] = []
        seed = sha([scope.target.dashboard_id, unit["unitId"], q.stable_unit(unit)])
        unit["unitDimensionList"] = [
            new_row(templates, CHANNEL, "渠道大类", seed, 0, index != 1),
            new_row(templates, *SECOND[index], seed, 1, False),
        ]
        for metric in unit["unitMeasureList"]:
            metric.pop("sortValue", None)
            if metric["fieldId"] == LEADS:
                metric["sortValue"] = "desc"
    result.units[scope.relation] = detach_relation(board.units[scope.relation], scope)
    del result.units[scope.units["private"]]
    result.config.update(dashboardHtmlJson=json.dumps(result.schema, ensure_ascii=False, separators=(",", ":")),
                         **layout_lists(result.schema))
    remaining = {k: v for k, v in controls.items() if k not in scope.local}
    check_board(result, scope, remaining, detached=True)
    return result


def formula_aliases(board):
    by_name = {name: key for key, name in FORMULA_NAMES.items()}
    return {key: by_name[f["columnName"]] for key, f in board.formulas.items()}


def check_formulas(board, scope):
    by_name = {f["columnName"]: f for f in board.formulas.values()}
    require(len(board.formulas) == 15 and set(by_name) == set(FORMULA_NAMES.values()), "Formula set changed.")
    if scope.sandbox:
        require(all(re.fullmatch(r"customized_\d+", key) for key in board.formulas)
                and not board.formulas.keys() & FORMULA_NAMES.keys(), "Sandbox formula identity collision.")
    elif board.version == "draft":
        require({k: f["columnName"] for k, f in board.formulas.items()} == FORMULA_NAMES, "Formula IDs changed.")
    subject = one(list(board.subjects), "formula subject")
    catalog = {str(f["key"]): f for f in board.catalogs[subject]}
    physical = {key: field["title"] for key, field in catalog.items()}
    for name, formula in by_name.items():
        require(formula["subjectId"] == subject, "Formula subject changed.")
        deps = [str(d["paramId"]) for d in formula["dependencyIndicators"]]
        refs = re.findall(r"\$\{([^}]+)\}", formula["formula"])
        require([physical[k] for k in deps] == refs
                and all(catalog[str(d["paramId"])]["org_param_type"] == d["orgParamType"]
                        for d in formula["dependencyIndicators"]), f"Formula dependencies differ: {name}")
    require(by_name["接量人力"]["formula"] == "count(DISTINCT ${receiving_advisor_period_key})"
            and by_name["破蛋率"]["formula"] == (
                "if(sum(${advisor_negative_income_rows})>0,null,ifnull(1.0*count(DISTINCT "
                "${advisor_positive_revenue_key})/nullif(count(DISTINCT ${advisor_identity_key}),0),0))")
            and [d["paramId"] for d in by_name["破蛋率"]["dependencyIndicators"]]
            == ["9931034303686671", "694589", "694588"], "Distinct-count or negative-income rule changed.")
    for key, (num, den) in RATIOS.items():
        expression = re.sub(r"\s+", "", by_name[FORMULA_NAMES[key]]["formula"])
        numerator = "sum(${" + physical[num] + "})"
        denominator = "${接量人力}" if den == RECEIVING else "sum(${" + physical[den] + "})"
        require(expression == f"ifnull({numerator}/{denominator},0)", "Ratio definition changed.")
    require(by_name["往期营收"]["formula"] == "sum(${income})-sum(${p_income})", "Revenue formula changed.")
    require([physical[k] for k in ("694660", "694589", "694588", "9931034303686671", "9931034303686667")]
            == ["receiving_advisor_period_key", "advisor_positive_revenue_key", "advisor_identity_key",
                "advisor_negative_income_rows", "sc"], "Diagnostic dependencies differ.")


RATIOS = {
    MEASURES[2][0]: (SUMS[2], LEADS), MEASURES[4][0]: (SUMS[1], LEADS),
    MEASURES[6][0]: (SUMS[4], LEADS), MEASURES[8][0]: (SUMS[3], LEADS),
    MEASURES[9][0]: (SUMS[8], LEADS), MEASURES[10][0]: (SUMS[7], LEADS),
    MEASURES[16][0]: (SUMS[6], SUMS[5]), MEASURES[18][0]: (SUMS[7], RECEIVING),
    MEASURES[19][0]: (SUMS[3], SUMS[1]), MEASURES[20][0]: (SUMS[7], SUMS[1]),
    MEASURES[22][0]: ("9931034303686667", SUMS[1]), REFUND_SHARE: (SUMS[6], SUMS[5]),
}
NEGATIVE = "9931034303686671"


def number(value):
    try:
        result = Decimal(str(_cell_value(value)))
    except InvalidOperation:
        raise q.UsageError("Expected a numeric cell.") from None
    require(result.is_finite(), "Non-finite value.")
    return result


def ifnull_ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return Decimal(0)
    return numerator / denominator


def check_break_rate(value, negative, positive=None, advisors=None, *, role=""):
    if negative is not None and negative > 0:
        require(value is None, "Negative revenue requires a NULL break rate.")
    elif negative is not None:
        require(value is not None, "Unexpected NULL without negative revenue.")
        if positive is not None and advisors is not None:
            label = f"{role} 破蛋率 none {value is None}".strip()
            close(value, ifnull_ratio(positive, advisors), label=label)
    if value is not None:
        require(0 <= value <= 1, "Break rate outside [0, 1].")


def close(actual, expected, *, label=""):
    if actual is None or abs(actual - expected) > Decimal("0.00000001"):
        diff = None if actual is None else abs(actual - expected)
        print(
            f"[close-mismatch] {label}: actual={actual} expected={expected} diff={diff}",
            file=sys.stderr,
        )
        msg = f"Formula value differs ({label})." if label else "Formula value differs."
        require(False, msg)


FLOAT_SUMS = frozenset(SUMS[5:9])
MONEY_TOLERANCE = Decimal("0.00000001")


def metrics_equal(key, actual, expected):
    if actual is None or expected is None:
        return actual is expected
    if key in FLOAT_SUMS or key.startswith("customized_"):
        return abs(actual - expected) <= MONEY_TOLERANCE
    return actual == expected


def check_computed(row, *, role=""):
    for key, (num, den) in RATIOS.items():
        if key in row and num in row and den in row:
            name = FORMULA_NAMES.get(key, key)
            label = f"{role} {name} none {row[key] is None}".strip()
            try:
                close(row[key], ifnull_ratio(row[num], row[den]), label=label)
            except q.UsageError:
                print(
                    f"[close-operands] role={role} key={name} num={row[num]} den={row[den]} actual={row[key]}",
                    file=sys.stderr,
                )
                raise
    previous = MEASURES[12][0]
    if previous in row:
        income, current = row[SUMS[5]], row[SUMS[8]]
        expected = None if income is None or current is None else income - current
        require(metrics_equal(previous, row[previous], expected), "Prior revenue differs.")
    if BREAK_RATE in row:
        check_break_rate(row[BREAK_RATE], row.get(NEGATIVE), row.get("694589"), row.get("694588"), role=role)


def complete_value(response, uid, *, is_card=False):
    require(not response.get("error") and response.get("errorCode") in (None, 0)
            and response.get("status") in (None, "success"), "Value endpoint failed.")
    table = (response.get("data") or {}).get(uid)
    has_more = table.get("hasMore") if isinstance(table, dict) else None
    has_more_ok = has_more in (False, None) if is_card else has_more is False
    require(isinstance(table, dict) and table.get("unitId") == uid and not table.get("error")
            and table.get("errorCode") in (None, 0) and has_more_ok
            and not (table.get("page") or {}).get("hasMore"),
            "Incomplete, mismatched or truncated unit result.")
    return table


def native_filter(key, leaf, values):
    return dict(paramId=key, fieldId=key, filterUnitId=leaf, filterValue=list(values),
                condition="in", orgParamType=2, isSelectAll=0)


def query(page, board, scope, role, selected):
    uid = scope.units[role]
    unit = board.units[uid]
    payload = q.default_unit_value_payload(uid, 1000)
    draft = board.version == "draft"
    if draft:
        payload.update(isConfig=True, versionId="draft")
    payload["publicFilterList"] = [native_filter(k, scope.leaves[k], values) for k, values in selected.items()]
    # Taitan's draft /value/unit endpoint requires active local predicates (including hidden fixed filters)
    # to be forwarded in filterList; once cleared by Plan A, unitFilterList is empty and filterList stays [].
    for field in unit.get("unitFilterList") or []:
        fmt = field.get("format") or {}
        if fmt.get("filterValue") and not fmt.get("isSelectAll"):
            payload["filterList"].append(native_filter(field["fieldId"], field["filterUnitId"], fmt["filterValue"]))
    api = q.EDIT_API_ROOT + "/value/unit" if draft else q.UNIT_VALUE_API
    table = complete_value(q.post_json(page, api, payload, timeout_ms=60_000), uid, is_card=(role == "card"))
    dims = unit.get("unitDimensionList") or []
    measures = unit["unitMeasureList"]
    fields = dims + measures
    ids = [f["fieldId"] for f in fields]
    titles = table.get("title") or []
    data = table.get("data")
    card_items = (
        role == "card"
        and not titles
        and isinstance(data, list)
        and data
        and all(isinstance(x, dict) and "paramId" in x for x in data)
    )
    if card_items:
        require([str(x["paramId"]) for x in data] == ids
                and [x.get("name") for x in data] == [f["showName"] for f in fields]
                and len(ids) == len(set(ids)), "Unexpected native field order or alias.")
        if all(x.get("value") is None for x in data):
            return [], {}
        data = [{str(x["paramId"]): x.get("value") for x in data}]
    elif role == "card" and not titles and data == []:
        return [], {}
    else:
        require([str(t.get("paramId")) for t in titles] == ids
                and [t.get("name") for t in titles] == [f["showName"] for f in fields]
                and len(ids) == len(set(ids)), "Unexpected native field order or alias.")
        if role == "card":
            if isinstance(data, dict):
                data = [data]
            require(isinstance(data, list) and len(data) <= 1, "Invalid card result.")
    require(isinstance(data, list), "Missing value rows.")
    aliases = formula_aliases(board)
    dim_ids = ids[:len(dims)]
    metric_ids = ids[len(dims):]

    def cells(raw, *, total=False):
        require(isinstance(raw, dict) and set(metric_ids) <= raw.keys(), "Missing metric cell.")
        result = {}
        if not total:
            require(set(dim_ids) <= raw.keys(), "Missing dimension cell.")
            result.update({k: _cell_value(raw[k]) for k in dim_ids})
        diagnostics = {RECEIVING, "9931034303686667", NEGATIVE, "694589", "694588"}
        for k in metric_ids + [x for x in raw if aliases.get(x, x) in diagnostics and x not in metric_ids]:
            result[aliases.get(k, k)] = None if _cell_value(raw[k]) is None else number(raw[k])
        if role in UPPER or role == "card":
            check_computed(result, role=role)
        return result

    rows = [cells(row) for row in data]
    total = table.get("totalData") or (data[0] if role == "card" and data else None)
    require(not rows or total, "Missing server total.")
    totals = cells(total, total=True) if (rows and total) else {}
    require(len({sha([r[k] for k in dim_ids]) for r in rows}) == len(rows), "Duplicate pivot grain.")
    visible_dims = dim_ids if (unit.get("format") or {}).get("isOpen") == 1 else dim_ids[:1]
    for key, values in selected.items():
        if key in visible_dims:
            require(all(r[key] in values for r in rows), "A visible dimension ignored the global filter.")
    if role in UPPER:
        check_sums(rows, totals, require_positive_leads=(set(selected) <= {PERIOD}))
    return rows, totals


def check_sums(rows, totals, *, require_positive_leads=True):
    for key in SUMS:
        if not rows and not totals:
            continue
        require(key in totals and all(key in row for row in rows), "Missing additive measure.")
        actual = sum((row[key] for row in rows if row[key] is not None), Decimal(0))
        require(metrics_equal(key, actual, totals[key] or Decimal(0)), "Additive total differs from detail.")
    if rows:
        if require_positive_leads:
            require(totals[LEADS] is not None and totals[LEADS] > 0, "Expected positive lead volume.")
        else:
            require(totals[LEADS] is not None and totals[LEADS] >= 0, "Expected non-negative lead volume.")
        if BREAK_RATE in totals:
            # A single negative-income group suppresses the server's full-grain
            # rate. Never sum or average the per-group distinct-count ratios.
            require((totals[BREAK_RATE] is None) == any(row[BREAK_RATE] is None for row in rows),
                    "The negative-income NULL rule disagrees between detail and total.")
            if NEGATIVE in totals and all(NEGATIVE in row for row in rows):
                require(totals[NEGATIVE] == sum(row[NEGATIVE] for row in rows),
                        "Negative-income diagnostic does not reconcile.")


def summary(rows, totals):
    def fmt_value(k, v):
        if isinstance(v, Decimal):
            if k in FLOAT_SUMS or k.startswith("customized_"):
                return str(v.quantize(Decimal("0.000001")).normalize())
            return str(v.normalize())
        return v

    def digest(row):
        return sha({k: fmt_value(k, v) for k, v in row.items()})
    return dict(rows=len(rows), total_sha256=digest(totals), rows_sha256=sha(sorted(digest(row) for row in rows)),
                leads=str(totals[LEADS]) if totals.get(LEADS) is not None else None,
                negative_diagnostic_rows=sum(NEGATIVE in row for row in rows),
                negative_income_rows=sum(row.get(NEGATIVE) is not None and row[NEGATIVE] > 0 for row in rows),
                null_break_rates=sum(BREAK_RATE in row and row[BREAK_RATE] is None for row in rows),
                negative_total_checked=NEGATIVE in totals,
                formula_dependencies_observed=[k for k in (RECEIVING, "9931034303686667", NEGATIVE, "694589", "694588")
                                               if k in totals])


def compare_totals(actual, expected, scope):
    keys = tuple(k for k, _ in MEASURES)
    require(all(k in actual and k in expected and metrics_equal(k, actual[k], expected[k]) for k in keys),
            "Conversion measures differ from the all-channel baseline.")


def compare_card(card, baseline, scope):
    for key in CARD:
        reference = MEASURES[16][0] if key == REFUND_SHARE else key
        require(key in card and reference in baseline and metrics_equal(reference, card[key], baseline[reference]),
                "Card totals disagree with the conversion pivots.")


def option_values(page, board, scope, key):
    leaf = scope.leaves[key]
    draft = board.version == "draft"
    api = q.EDIT_API_ROOT + "/value/filter" if draft else q.UNIT_VALUE_API.rsplit("/", 1)[0] + "/filter"
    payload = dict(id=leaf, displayDataList=[], filterList=[], isConfig=draft)
    if draft:
        payload["versionId"] = "draft"
    response = q.post_json(page, api, payload, timeout_ms=45_000)
    value = response["data"][leaf]
    require(not response.get("error") and not value.get("error") and value.get("errorCode") in (0, None)
            and not value.get("hasMore") and isinstance(value["children"], list), "Missing native filter options.")
    values = list(dict.fromkeys(x["value"] for x in value["children"]
                                if isinstance(x.get("value"), str) and x["value"].strip()))
    require(values, "No native filter options.")
    return values


def default_period(board, scope):
    leaves = _collect_public_filter_units(board.units[scope.relation])
    leaf = next(x for x in leaves if x["unitId"] == scope.leaves[PERIOD])
    fmt = leaf["format"]["unitConfig"]["unitDimensionList"][0]["format"]
    return one(fmt["filterValue"], "resolved period")


def app_only(rows):
    require(rows and all(r[CHANNEL] == "APP" for r in rows), "Original APP predicate did not restrict results.")
    return len(rows)


def check_region(rows, channels):
    non_app = sum(r[CHANNEL] != "APP" for r in rows)
    require(non_app > 0 and {row[CHANNEL] for row in rows} == set(channels),
            "Region retained the APP predicate or differs from the channel baseline.")
    return non_app


def baseline_values(page, board, scope):
    period = default_period(board, scope)
    options = option_values(page, board, scope, PERIOD)
    require(period in options, "Dynamic default is absent from the current period options.")
    periods = [period]
    for other in options:
        if other != period and query(page, board, scope, "channel", {PERIOD: [other]})[0]:
            periods.append(other)
            break
    evidence = {}
    for current in periods:
        selected = {PERIOD: [current]}
        checks = {}
        for role in ("channel", "department", "card", *LOWER, "app"):
            rows, totals = query(page, board, scope, role, selected)
            require(rows, "A baseline returned no data.")
            checks[role] = summary(rows, totals)
            if role == "channel":
                base = totals
            elif role == "department":
                compare_totals(totals, base, scope)
            elif role == "card":
                compare_card(totals, base, scope)
            elif role == "app":
                checks[role]["app_rows"] = app_only(rows)
                require(totals[LEADS] < base[LEADS], "APP baseline must be a strict subset.")
        evidence[current] = checks
    # The old channel pivot groups by channel_map_2. Resolve channel_map_1
    # independently by testing each native option against the unfiltered pivot.
    channels = {}
    for value in option_values(page, board, scope, CHANNEL):
        rows, totals = query(page, board, scope, "channel", {PERIOD: [period], CHANNEL: [value]})
        if rows:
            channels[value] = totals[LEADS]
    require("APP" in channels and len(channels) > 1, "Missing APP or non-APP data.")
    base = query(page, board, scope, "channel", {PERIOD: [period]})[1]
    require(sum(channels.values()) == base[LEADS], "Channel options do not cover all leads.")
    require(channels["APP"] == Decimal(evidence[period]["app"]["leads"]), "APP total disagrees with the public filter.")
    return dict(default_period=period, periods=evidence, channel_leads={k: str(v) for k, v in channels.items()})


def filtered_values(page, board, scope, selected, *, empty=False):
    checks = {}
    for role in (*UPPER[:4], "card", *LOWER):
        rows, totals = query(page, board, scope, role, selected)
        checks[role] = summary(rows, totals)
        if empty:
            require((not rows or role == "card") and not totals.get(LEADS)
                    and not any(totals.get(k) for k in SUMS), "Expected an empty intersection.")
        elif role in UPPER:
            require(rows, "Expected a nonempty filtered pivot.")
            if role == "channel":
                baseline = totals
            else:
                compare_totals(totals, baseline, scope)
        elif role == "card":
            compare_card(totals, baseline, scope)
    return checks


def empty_selection(page, board, scope, initial, channels, region, choices):
    observed = {(row[CHANNEL], row[PROVINCE]) for row in region}
    for channel in channels:
        for province in sorted({p for _, p in observed if p}):
            if (channel, province) not in observed:
                return {**initial, CHANNEL: [channel], PROVINCE: [province]}
    # A complete channel/province cross can still have empty intersections
    # between other independently observed single selections.
    fields = [field for field in FILTERS if field != PERIOD]
    for index, first in enumerate(fields):
        for second in fields[index + 1:]:
            selection = {**initial, first: choices[first][:1], second: choices[second][:1]}
            if not query(page, board, scope, "channel", selection)[0]:
                return selection
    for province in option_values(page, board, scope, PROVINCE):
        selection = {**initial, CHANNEL: [choices[CHANNEL][0]], PROVINCE: [province]}
        if not query(page, board, scope, "channel", selection)[0]:
            return selection
    raise q.UsageError("No demonstrated empty intersection.")


def verify_values(page, board, scope, before):
    period = before["default_period"]
    require(default_period(board, scope) == period, "Dynamic default changed.")
    initial = {PERIOD: [period]}
    results = {}
    for current, old in before["periods"].items():
        selected = {PERIOD: [current]}
        checks = filtered_values(page, board, scope, selected)
        require(all(checks[r]["total_sha256"] == old["channel"]["total_sha256"] for r in UPPER[:4])
                and all(checks[r] == old[r] for r in ("card", *LOWER)), "Original period totals or protected values changed.")
        results[current] = checks
    region, _ = query(page, board, scope, "app", initial)
    count = check_region(region, before["channel_leads"])
    for channel, leads in before["channel_leads"].items():
        require(sum(row[LEADS] for row in region if row[CHANNEL] == channel) == Decimal(leads),
                "Region channel volume differs.")
    base = query(page, board, scope, "channel", initial)[1][LEADS]
    choices = {}
    singles = {}
    for key in FILTERS:
        values = option_values(page, board, scope, key)
        if key == CHANNEL:
            values = [v for v in values if v != "APP"] + ["APP"]
        if key == PERIOD:
            values = [v for v in values if v != period] + [period]
        candidates = []
        for value in values:
            selection = {**initial, key: [value]}
            rows, totals = query(page, board, scope, "channel", selection)
            if rows and (key == PERIOD or 0 < totals[LEADS] < base):
                candidates.append(value)
            if len(candidates) == 2:
                break
        require(candidates and (key != CHANNEL or candidates[0] != "APP"), "No discriminating filter sample.")
        choices[key] = candidates
        singles[key] = filtered_values(page, board, scope, {**initial, key: candidates[:1]})
        if key != PERIOD:
            require(0 < Decimal(singles[key]["channel"]["leads"]) < base, "Single selection did not change the baseline.")
        elif len(before["periods"]) > 1:
            require(candidates[0] != period and singles[key] == results[candidates[0]], "Period switch failed.")
    combos = {}
    for key, values in choices.items():
        if len(values) == 2:
            combos[key] = filtered_values(page, board, scope, {**initial, key: values})
            expected = sum(Decimal(query(page, board, scope, "channel", {**initial, key: [v]})[1][LEADS])
                           for v in values)
            require(Decimal(combos[key]["channel"]["leads"]) == expected, "Multi-select did not equal its disjoint parts.")
    require(CHANNEL in combos, "Missing multi-select evidence.")
    non_app = choices[CHANNEL][0]
    region_match = next((r for r in region if r[CHANNEL] == non_app and r[PROVINCE]), None)
    province = None
    expected = None
    if region_match is not None:
        province = region_match[PROVINCE]
        expected = sum(r[LEADS] for r in region if r[CHANNEL] == non_app and r[PROVINCE] == province)
    else:
        seen_provinces = set()
        for cand in choices[PROVINCE] + option_values(page, board, scope, PROVINCE):
            if cand in seen_provinces:
                continue
            seen_provinces.add(cand)
            rows_cp, totals_cp = query(page, board, scope, "app", {**initial, CHANNEL: [non_app], PROVINCE: [cand]})
            if rows_cp and totals_cp[LEADS] > 0:
                province, expected = cand, totals_cp[LEADS]
                break
    require(province is not None, "No non-APP province sample.")
    combination = {**initial, CHANNEL: [non_app], PROVINCE: [province]}
    combined = filtered_values(page, board, scope, combination)
    require(Decimal(combined["app"]["leads"]) == expected and 0 < expected <= Decimal(before["channel_leads"][non_app]),
            "Combined channel and province differ from the region baseline.")
    missing = empty_selection(page, board, scope, initial, before["channel_leads"], region, choices)
    empty = filtered_values(page, board, scope, missing, empty=True)
    require(filtered_values(page, board, scope, {**initial, CHANNEL: [non_app]}) == singles[CHANNEL]
            and filtered_values(page, board, scope, initial) == results[period], "Filter reset failed.")
    return dict(periods=results, non_app_rows=count, single=singles, multi=combos, combined=combined,
                combination=combination, empty=empty, empty_selection=missing,
                reset=True, native_value_checks=True, selected_values=choices)


def read_board(page, scope, folder, *, detached=False, public=False):
    board = q.capture_public(page, scope.target, folder) if public else q.capture(page, scope.target, "draft", folder)
    controls = local_controls(page, board, scope.target)
    check_formulas(board, scope)
    check_board(board, scope, controls, detached=detached)
    return board, controls


def state(board, controls):
    return dict(config_sha256=sha(q.config_state(board.config)), schema_sha256=sha(board.schema),
                units=q.unit_hashes(board.units), controls=q.unit_hashes(controls),
                formulas=sha(board.formulas), catalogs=sha(board.catalogs))


def reopen(page, args, target):
    q.open_edit_page(page, args, None, q.build_edit_url(target.dashboard_id))
    q.verify_query_identity(page, q.OWNER)
    require(q.parse_edit_url(page.url)["dashboard_id"] == target.dashboard_id, "Wrong editor identity.")


def check_folder(page, target):
    menu = menu_folder_snapshot(fetch_dashboard_menu(page), **FOLDER)
    require([x["dashboard_id"] for x in menu["dashboards"] if x["dashboard_name"] == target.dashboard_name]
            == [target.dashboard_id], "Dashboard is missing or ambiguous in the Qingcheng folder.")


def version_guard(page, scope):
    if scope.sandbox:
        response = q.post_json(page, q.VERSION_LIST_API, {"id": scope.target.dashboard_id})
        require(response.get("data") == [] and not response.get("error") and response.get("errorCode") in (0, None),
                "The sandbox must have no versions.")
    else:
        require(q.active_version(page, PROD) == dict(version=BASE_VERSION, schema_sha256=BASE_SCHEMA),
                "The production release changed.")


def reference(page, folder):
    check_folder(page, PROCESS)
    board = q.capture(page, PROCESS, "draft", folder)
    upper = template(board.schema, "node_ocml28zcv28", expected_slots=4)
    require(upper["props"]["componentName"] == "渠道大类" and board.profile["domain"] == q.DOMAIN
            and 3764 in board.subjects.values(), "Unexpected process board.")
    catalog = {str(f["key"]): f["title"] for subject, fields in board.catalogs.items()
               if board.subjects[subject] == 3764 for f in fields}
    for index, tab in enumerate(upper["props"]["list"]):
        settings = slot_settings(tab)
        unit = board.units[settings["unitId"]]
        dims = unit["unitDimensionList"]
        second = SECOND[index][0]
        require(tab["label"] == LABELS[index] and settings["componentName"] == NAMES[index]
                and unit["dashboardModel"]["applicationModelId"] == 3764
                and [catalog[f["fieldId"]] for f in dims]
                == ["channel_map_1", FILTERS[second][0] if second in FILTERS else "xiaozu"]
                and [f.get("sortValue") or None for f in dims] == [None if index == 1 else "asc", None],
                "Process reference dimensions changed.")
    return board


def public_baseline(page, folder, draft):
    public, controls = read_board(page, PRODUCTION, folder, public=True)
    require(public.version == BASE_VERSION and sha(public.schema) == BASE_SCHEMA
            and draft.schema == public.schema and q.semantic_sha256(draft) == q.semantic_sha256(public),
            "The draft and active release have different layouts or semantics.")
    return dict(fingerprints=q.fingerprints(public), controls=q.unit_hashes(controls),
                values=baseline_values(page, public, PRODUCTION))


def code_hash():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def inspect(page, scope, folder, registry, proof):
    check_folder(page, scope.target)
    version_guard(page, scope)
    before, controls = read_board(page, scope, folder)
    fingerprints = q.fingerprints(before)
    if scope.sandbox:
        require(fingerprints["profile_sha256"] == proof["profile_sha256"]
                and state(before, controls) == proof["baseline"], "Sandbox drift since bootstrap.")
    after = project(before, scope, controls)
    remaining = {k: v for k, v in controls.items() if k not in scope.local}
    plan = dict(artifact_type=PLAN, operation=OP, **scope.identity(), registry_sha256=registry,
                adapter_sha256=code_hash(), sandbox=scope.sandbox, registry_promoted=False, publish=False,
                bootstrap_receipt_sha256=proof["bootstrap_receipt_sha256"] if proof else None,
                baseline=fingerprints, before=state(before, controls), expected=state(after, remaining),
                expected_semantic_sha256=q.semantic_sha256(after), layout=layout_lists(after.schema),
                projection=dict(schema=after.schema, units={scope.units[r]: after.units[scope.units[r]] for r in UPPER[:4]},
                                relation=q.stable_unit(after.units[scope.relation])),
                raw=dict(config=q.config_state(before.config), units=before.units, controls=controls, formulas=before.formulas),
                values=baseline_values(page, before, scope))
    # The platform regenerates the prefilter task identifier on each read.
    plan["raw"]["units"] = {**before.units, scope.relation: q.stable_unit(before.units[scope.relation])}
    if not scope.sandbox:
        plan["reference"] = q.fingerprints(reference(page, folder))
        plan["published"] = public_baseline(page, folder, before)
        require(plan["published"]["values"] == plan["values"], "Draft and active data baselines differ.")
        plan.update(draft_semantic_equals_published=True, draft_schema_equals_published=True)
    guard(page, scope, before, controls)
    plan["plan_sha256"] = sha(plan)
    return plan, before, after, controls


def error_details(exc):
    """Only expose bounded, plain diagnostic text from operator errors."""
    kind = type(exc).__name__
    message = str(exc) if isinstance(exc, q.UsageError) else ""
    sensitive = re.search(
        r"://|cookie|token|bearer|basic\s|password|passwd|secret|credential|session|"
        r"device[\s_-]*code|verification[\s_-]*code|login|sso|x[-_]api|access[\s_-]*id|"
        r"api[\s_-]*key|access[\s_-]*key|private[\s_-]*key|signature|jwt|csrf|auth|"
        r"用户名|密码|凭据|令牌|密钥|验证码|登录|账号|[a-z0-9_+/=-]{32,}",
        message, re.IGNORECASE,
    )
    if sensitive or not re.fullmatch(r"[\w \u3000-\u303f\uff00-\uffef.,:!?()\-]+", message):
        message = kind
    trace = exc.__traceback__
    while trace and trace.tb_next:
        trace = trace.tb_next
    return dict(error_type=kind, failed_line=trace.tb_lineno if trace else None, error=message[:220])


class Drift(q.UsageError):
    pass


def guard(page, scope, expected, controls):
    """Check the complete known state, including detached resources during compensation."""
    target = scope.target
    config = q.checked_config(page, target, "draft")
    if q.config_state(config) != q.config_state(expected.config):
        raise Drift("Draft layout or metadata drifted.")
    for key, ids in layout_lists(expected.schema).items():
        if config.get(key) is not None and config[key] != ids:
            raise Drift("Draft unit lists drifted.")
    for key, original in {**expected.units, **controls}.items():
        current = q.fetch_edit_unit_detail(page, key, target.dashboard_id, "draft")
        if q.stable_unit(current) != q.stable_unit(original):
            raise Drift("Draft unit, filter or relation drifted.")
    for key, definition in expected.formulas.items():
        q.equal_formula(page, definition)
    version_guard(page, scope)


def write_step(page, scope, key, current, desired, controls, receipt, journal, *, restoring=False):
    for _ in range(2):
        guard(page, scope, current, controls)
    endpoint = ENDPOINTS[2 if key == "layout" else 1 if key == scope.relation else 0]
    before = current.schema if key == "layout" else q.stable_unit(current.units[key])
    after = desired.schema if key == "layout" else q.stable_unit(desired.units[key])
    step = dict(target=key, endpoint=endpoint, restoring=restoring, readback=False,
                before_sha256=sha(before), expected_sha256=sha(after))
    receipt["attempted"].append(step)
    q.record(receipt, journal)
    target = scope.target
    if key == "layout":
        _write_dashboard_schema(page, target.dashboard_id, target.dashboard_name, desired.schema,
                                receipt["writes"], expected_schema_sha256=sha(current.schema))
        actual = q.parse_dashboard_html(q.checked_config(page, target, "draft"))
        require(actual == desired.schema, "Layout readback differs.")
    else:
        if key == scope.relation:
            _write_filter_detail(page, target.dashboard_id, desired.units[key], receipt["writes"])
        else:
            _write_unit_detail(page, target.dashboard_id, desired.units[key], receipt["writes"])
        q.equal_unit(page, target, desired.units[key])
    step.update(readback=True, observed_sha256=step["expected_sha256"])
    q.record(receipt, journal)


def stage(before, after, scope, count):
    # Keep the original private unit addressable while reading the detached state.
    units = dict(before.units)
    for uid in [*(scope.units[r] for r in UPPER[:4]), scope.relation][:count]:
        units[uid] = after.units[uid]
    base = after if count == 6 else before
    return replace(base, units=units)


def restore(page, args, scope, folder, before, after, controls, receipt, journal):
    attempted = len(receipt["attempted"])
    current = stage(before, after, scope, attempted)
    try:
        guard(page, scope, current, controls)
    except Drift:
        # A request can fail before committing. Only its immediately preceding state is eligible.
        require(attempted and not receipt["attempted"][-1]["readback"], "Unknown third state; preserve the draft.")
        attempted -= 1
        current = stage(before, after, scope, attempted)
        guard(page, scope, current, controls)
    if attempted == 6:
        restored = stage(before, after, scope, 5)
        write_step(page, scope, "layout", current, restored, controls, receipt, journal, restoring=True)
        current = restored
        attempted -= 1
        # Saving the original layout can itself reconcile the relation. Accept only the
        # original relation or the exact 28-array contraction previously submitted.
        relation = q.fetch_edit_unit_detail(page, scope.relation, scope.target.dashboard_id, "draft")
        if q.stable_unit(relation) == q.stable_unit(before.units[scope.relation]):
            current = stage(before, after, scope, 4)
            attempted -= 1
            receipt["relation_restored_by_layout"] = True
        else:
            require(q.stable_unit(relation) == q.stable_unit(after.units[scope.relation]),
                    "Unknown relation after layout restore; preserve the draft.")
        guard(page, scope, current, controls)
    keys = [*(scope.units[r] for r in UPPER[:4]), scope.relation]
    for index in reversed(range(attempted)):
        restored = stage(before, after, scope, index)
        write_step(page, scope, keys[index], current, restored, controls, receipt, journal, restoring=True)
        current = restored
    reopen(page, args, scope.target)
    final, leaves = read_board(page, scope, folder)
    profile_hash = q.fingerprints(final)["profile_sha256"]
    require(state(final, leaves) == state(before, controls) and profile_hash == receipt["pre_profile_sha256"],
            "Full restoration differs from the original profile.")
    version_guard(page, scope)
    rows, _ = query(page, final, scope, "app", {PERIOD: [default_period(final, scope)]})
    receipt.update(restored_profile_sha256=profile_hash, restored_app_rows=app_only(rows), recovery="restored")


def exercise_drift(page, scope, before, controls, receipt):
    stale = deepcopy(before)
    stale.units[scope.units["channel"]]["unitName"] += "_stale"
    try:
        guard(page, scope, stale, controls)
    except Drift:
        require(not receipt["writes"] and not receipt["attempted"], "The drift probe attempted a write.")
        guard(page, scope, before, controls)
        receipt["drift_rejected_without_write"] = True
        return
    raise q.UsageError("Stale baseline was accepted.")


def apply(page, args, scope, folder, plan, before, after, controls, receipt, journal):
    if scope.sandbox:
        exercise_drift(page, scope, before, controls, receipt)
    receipt["before_values"] = baseline_values(page, before, scope)
    require(receipt["before_values"] == plan["values"], "Value baseline changed before writing.")
    success = False
    try:
        keys = [*(scope.units[r] for r in UPPER[:4]), scope.relation, "layout"]
        for index, key in enumerate(keys):
            write_step(page, scope, key, stage(before, after, scope, index),
                       stage(before, after, scope, index + 1), controls, receipt, journal)
        reopen(page, args, scope.target)
        observed, leaves = read_board(page, scope, folder, detached=True)
        require(state(observed, leaves) == plan["expected"]
                and q.semantic_sha256(observed) == plan["expected_semantic_sha256"],
                "Projected draft, protected units or local controls differ.")
        receipt.update(result=q.fingerprints(observed), result_state=state(observed, leaves),
                       detached_resources=[scope.units["private"], *scope.local],
                       resource_policy="detached_only_no_verified_delete_api",
                       automatic_delete_attempted=False, public_target_arrays=28,
                       global_links=49, upper_links=28, layout=layout_lists(observed.schema))
        receipt["values"] = verify_values(page, observed, scope, plan["values"])
        guard(page, scope, observed, leaves)
        if not scope.sandbox:
            require(public_baseline(page, folder, before) == plan["published"], "Active release or values changed.")
        receipt["published_unchanged"] = True
        success = True
    except Exception as exc:
        receipt.update(status="failed", **error_details(exc))
    if receipt["attempted"] and (scope.sandbox or not success):
        receipt["recovery"] = "unverified"
        q.record(receipt, journal)
        try:
            restore(page, args, scope, folder, before, after, controls, receipt, journal)
        except Exception as exc:
            details = error_details(exc)
            receipt.update(status="recovery_stopped", recovery_error=details["error_type"],
                           recovery_failed_line=details["failed_line"], recovery_message=details["error"])
            if "error" not in receipt:
                receipt.update(details)
            raise
    if success:
        receipt.update(ok=True, status="sandbox_verified_restored" if scope.sandbox else "draft_verified")


def draft_transaction(page, args, scope, folder, root, plan, before, after, controls):
    journal = root / "apply.json"
    receipt = dict(artifact_type=SANDBOX if scope.sandbox else APPLY, **scope.identity(),
                   plan_sha256=plan["plan_sha256"], registry_sha256=plan["registry_sha256"],
                   pre_profile_sha256=plan["baseline"]["profile_sha256"], registry_promoted=False,
                   bootstrap_receipt_sha256=plan["bootstrap_receipt_sha256"], adapter_sha256=code_hash(),
                   ok=False, published=False, recovery="not_needed", status="starting", writes=[], attempted=[])
    q.mark(journal, receipt)
    try:
        backup = dict(plan=plan, profile=before.profile, catalogs=before.catalogs, config=before.config,
                      units=before.units, formulas=before.formulas, controls=controls)
        path = root / "baseline.json"
        with path.open("x", encoding="utf-8") as stream:
            json.dump(backup, stream, ensure_ascii=False)
        receipt["backup_sha256"] = sha(backup)
        require(sha(q.read_json_artifact(path, "baseline")) == receipt["backup_sha256"], "Backup readback differs.")
        q.record(receipt, journal)
        apply(page, args, scope, folder, plan, before, after, controls, receipt, journal)
    except Exception as exc:
        if "error" not in receipt:
            receipt.update(status="failed", **error_details(exc))
        raise
    finally:
        q.record(receipt, journal)
        q.write_json(receipt, args.output)
    return receipt


def dataset_manifest(source):
    names = set()
    for uid in PRODUCTION.units.values():
        unit = source.units[uid]
        check_model(unit, PROD, SUBJECT)
        names.add(unit.get("modelName") or unit["dashboardModel"].get("name"))
    require(len(names) == 1 and names <= set(DATASET_NAMES), "Unknown or ambiguous model 3761 dataset name.")
    return dict(dataset_name=names.pop(), application_model_id=MODEL, model_type=2,
                reuse_existing_dataset_for_sandbox=True)


def remap(value, mapping):
    """Rewrite complete IDs in keys, values and field-instance strings in one pass."""
    ids = {str(old): str(new) for old, new in mapping.items()}
    subject = ids.get(str(SUBJECT))
    if subject is not None:
        ids[f"subject_{SUBJECT}"] = f"subject_{subject}"
    if not ids:
        return deepcopy(value)
    alternatives = "|".join(re.escape(k) for k in sorted(ids, key=len, reverse=True))
    pattern = re.compile(r"(?<![A-Za-z0-9_])(?:" + alternatives + r")(?![A-Za-z0-9_])")

    def visit(item):
        if isinstance(item, str):
            return pattern.sub(lambda match: ids[match.group()], item)
        if isinstance(item, list):
            return [visit(child) for child in item]
        if isinstance(item, dict):
            result = {}
            for key, child in item.items():
                name = visit(key)
                require(name not in result, "Ambiguous sandbox reference mapping.")
                if key in ("subjectId", "subject_id", "value_source_subject_id") and subject and child is not None:
                    require(str(child) == str(SUBJECT), "Unexpected source subject.")
                    result[name] = int(subject)
                else:
                    result[name] = visit(child)
            return result
        return item

    return visit(value)


def clone_detail(detail):
    """Keep field instance keys and all formatting. Only server allocation and task IDs vary."""
    result = deepcopy(detail)
    for key in ("id", "htmlId", "versionId"):
        result.pop(key, None)

    def clean(item):
        if isinstance(item, dict):
            if "preFilterTaskId" in item and re.fullmatch(r"[\d,;]*", str(item["preFilterTaskId"] or "")):
                item.pop("preFilterTaskId")
            for child in item.values():
                clean(child)
        elif isinstance(item, list):
            for child in item:
                clean(child)

    clean(result)
    return result


def compare_clone(source, clone, mapping, controls, cloned_controls):
    """Compare the mapped production objects to the reopened sandbox, including dictionary keys."""
    subject = int(mapping[str(SUBJECT)])
    require(len(set(mapping.values())) == len(mapping) and not mapping.keys() & set(mapping.values()),
            "Non-bijective sandbox identity mapping.")
    require(clone.subjects == {subject: MODEL} and clone.config["dashboardId"] == mapping[PROD.dashboard_id]
            and clone.config["ownerList"] == source.config["ownerList"],
            "Sandbox model or dashboard identity differs.")
    expected = remap(source.schema, mapping)
    require(clone.schema == expected and layout_lists(clone.schema) == remap(layout_lists(source.schema), mapping),
            "Sandbox layout or unit lists differ.")
    for original, observed in ((source.units, clone.units), (controls, cloned_controls)):
        projected = remap({uid: clone_detail(unit) for uid, unit in original.items()}, mapping)
        require(projected == {uid: clone_detail(unit) for uid, unit in observed.items()},
                "Sandbox unit or filter payload differs.")
    require(remap(source.formulas, mapping) == clone.formulas, "Sandbox formulas differ.")
    expected_catalog = remap(source.catalogs[SUBJECT], mapping)
    require(sorted(expected_catalog, key=lambda f: str(f["key"])) == clone.catalogs[subject],
            "Sandbox field catalog differs.")


class BootstrapBuilder:
    """Allocate a new subject and native public filter IDs, then clone the full draft by API."""

    def __init__(self, page, args, folder, receipt, journal):
        self.page, self.args, self.folder = page, args, folder
        self.receipt, self.journal = receipt, journal
        self.resources = receipt["retained_resources"]
        self.writes = receipt["writes"]
        self.mapping = {}
        self.source_ids = {PROD.dashboard_id, str(SUBJECT)}
        self.receipt["detached_resources"] = []

    def pending(self, kind, name):
        resource = dict(type=kind, name=name, id=None, status="outcome_unknown")
        self.resources.append(resource)
        q.record(self.receipt, self.journal)
        return resource

    def bind(self, old, uid, prefix, resource=None):
        require(isinstance(uid, str) and re.fullmatch(prefix + r"_\d+", uid)
                and uid not in self.source_ids and uid not in self.mapping.values()
                and all(r["id"] != uid for r in self.resources) and old not in self.mapping,
                "Expected a fresh, unique sandbox resource.")
        if old is not None:
            self.mapping[old] = uid
        if resource is not None:
            resource.update(id=uid, status="created" if old is not None else "detached_root_retained")
            if old is None:
                self.receipt["detached_resources"].append(uid)
            q.record(self.receipt, self.journal)

    def config(self):
        config = q.checked_config(self.page, self.target, "draft")
        response = q.post_json(self.page, q.VERSION_LIST_API, {"id": self.target.dashboard_id})
        require(response.get("data") == [] and not response.get("error") and response.get("errorCode") in (0, None),
                "Bootstrap dashboard acquired a version.")
        return config

    def detail(self, uid):
        return q.fetch_edit_unit_detail(self.page, uid, self.target.dashboard_id, "draft")

    def create(self, operation, name, manifest, old):
        before = q.extract_component_units(q.parse_dashboard_html(self.config()))
        known = {x["unit_id"] for x in before}
        resource = self.pending(operation, name)
        ui = SimpleNamespace(operation=operation, sandbox_dashboard_id=self.target.dashboard_id,
                             expected_dashboard_name=self.target.dashboard_name)
        _automate_dashboard_component_creation(self.page, ui, manifest, self.folder)
        after = q.extract_component_units(q.parse_dashboard_html(self.config()))
        require(known <= {x["unit_id"] for x in after}, "P4C removed an existing component.")
        added = one([x for x in after if x["unit_id"] not in known], "new native component")
        prefix = "public_filter_relation" if operation == "create_public_filter" else "unit"
        self.bind(old, added["unit_id"], prefix, resource)
        return added

    def field(self, key):
        entry = self.catalog[key]
        require(entry["org_param_type"] == (1 if key in SUMS else 2), "Unexpected physical field type.")
        return dict(field_id=key, field_name=entry["title"], physical_name=entry["title"])

    def model(self, dataset):
        name = OLD_NAMES[0]
        manifest = dict(dataset=dataset, component_name=name, dimensions=[self.field(k) for k in ORIGINAL_DIMS[0]],
                        measures=[self.field(LEADS)], local_filters=[])
        self.reference = self.create("create_pivot_component", name, manifest, PRODUCTION.units["channel"])
        uid = self.reference["unit_id"]
        detail = self.detail(uid)
        subject = detail["dashboardModel"]["subjectId"]
        require(type(subject) is int and subject > 0 and subject != SUBJECT, "Sandbox subject is not isolated.")
        check_model(detail, self.target, subject)
        require(detail["unitId"] == uid and detail["unitType"] == "u_pivot"
                and [f["fieldId"] for f in detail["unitDimensionList"]] == list(ORIGINAL_DIMS[0])
                and [f["fieldId"] for f in detail["unitMeasureList"]] == [LEADS]
                and not detail.get("unitFilterList"), "Reference allocation differs from the requested fields.")
        self.subject = self.receipt["subject_id"] = subject
        self.mapping[str(SUBJECT)] = str(subject)
        q.record(self.receipt, self.journal)

    def fields(self):
        tree = one(q.fetch_dataset_fields(self.page, self.target.dashboard_id, [self.subject], [2], []),
                   "sandbox field catalog")
        fields = {str(f["key"]): f for f in tree["fields"]}
        require(tree["subject_id"] == self.subject and tree["model_type"] == 2 and not tree.get("error")
                and len(fields) == len(tree["fields"]) == tree["field_count"], "Incomplete sandbox field catalog.")
        return fields

    def formulas(self, source):
        ordered, physical = collect_formula_closure(set(source.formulas), source.formulas)
        catalog = self.fields()
        expected = {k: v for k, v in self.catalog.items() if k not in source.formulas}
        require(len(ordered) == 15 and catalog == expected and physical <= catalog.keys(),
                "Sandbox catalog or formula closure differs.")
        for formula in ordered:
            old = formula["columnKey"]
            body = remap(_formula_projection(formula), self.mapping)
            body["columnKey"] = None
            resource = self.pending("formula", body["columnName"])
            self.config()
            _write_formula(self.page, body, self.writes)
            current = self.fields()
            uid = one(list(current.keys() - catalog.keys()), "new formula")
            require(catalog.keys() <= current.keys(), "Sandbox formula inventory changed.")
            self.bind(old, uid, "customized", resource)
            require(_formula_projection(_formula_item(self.page, uid)) == dict(body, columnKey=uid),
                    "Calculated field readback differs.")
            catalog = current

    def create_unit(self, old, source):
        config = self.config()
        body = remap(clone_detail(source), self.mapping)
        body.pop("unitId")
        body.update(
            dashboardId=self.target.dashboard_id,
            versionId="draft",
            clientType=body.get("clientType", 1),
            htmlId=config["htmlId"],
        )
        kind = body["unitType"]
        resource = self.pending(kind, body.get("unitName"))
        data = _recorded_post(self.page, UPDATE_UNIT_API, body, self.writes)["data"]
        uid = data["unitId"] if isinstance(data, dict) else data
        self.bind(old, uid, "filter" if kind == "filter" else "unit", resource)
        require(clone_detail(self.detail(uid)) == remap(clone_detail(source), self.mapping),
                "Sandbox unit readback differs.")

    def units(self, source, controls):
        for old, control in controls.items():
            self.create_unit(old, control)
        ref = PRODUCTION.units["channel"]
        for old, unit in source.units.items():
            if old not in (ref, PRODUCTION.relation):
                # The title material is a unit too. Preserve its native payload without inventing a data model.
                self.create_unit(old, unit)
        body = remap(clone_detail(source.units[ref]), self.mapping)
        self.config()
        _write_unit_detail(self.page, self.target.dashboard_id, body, self.writes)
        require(clone_detail(self.detail(body["unitId"])) == body, "Reference pivot configuration differs.")
        q.record(self.receipt, self.journal)

    def filters(self, source):
        relation = source.units[PRODUCTION.relation]
        remapped = remap(relation, self.mapping)
        create_unit_list = []
        source_leaves = []
        for src_wrapper, wrapper in zip(relation["unitList"], remapped["unitList"], strict=True):
            src_leaf = one(src_wrapper["unitList"], "source public leaf")
            leaf = one(wrapper["unitList"], "remapped public leaf")
            src_key = one(src_leaf["relationUnit"]["filterUnitParamList"], "source filter parameter")["fieldId"]
            param = deepcopy(one(leaf["relationUnit"]["filterUnitParamList"], "remapped filter parameter"))
            dim = deepcopy(one(leaf["relationUnit"]["unitConfig"]["unitDimensionList"], "remapped filter dimension"))
            dim.pop("filterUnitId", None)
            dim.pop("uniqueKeyWithTimeStamp", None)
            if isinstance(dim.get("format"), dict):
                dim["format"].pop("preFilterTaskId", None)
            require(param["modelId"] == MODEL and param["subjectId"] == self.subject
                    and param["fieldId"] == dim["fieldId"] == src_key
                    and len(param["unitIdList"]) == 8 and len(leaf["format"]["dashboardUnitList"]) == 8,
                    "Unexpected remapped public filter definition.")
            leaf_payload = dict(
                unitName=leaf["unitName"],
                isEditName=True,
                format=dict(
                    isDisplayFilter=leaf["format"].get("isDisplayFilter", 1),
                    dashboardUnitList=list(leaf["format"]["dashboardUnitList"]),
                ),
                relationUnit=dict(
                    filterUnitParamList=[param],
                    unitConfig=dict(unitDimensionList=[dim]),
                ),
            )
            create_unit_list.append(dict(relationType=wrapper.get("relationType", "and"), unitList=[leaf_payload]))
            source_leaves.append((src_wrapper, src_leaf, src_key))
        config = self.config()
        resource = self.pending("public_filter_relation", relation.get("unitName", "全局筛选器"))
        payload = dict(
            unitName=relation.get("unitName", "全局筛选器"),
            unitType="public_filter_relation",
            relationType="public",
            unitList=create_unit_list,
            clientType=1,
            htmlId=config["htmlId"],
        )
        response = _recorded_post(self.page, PUBLIC_FILTER_UPDATE_API, payload, self.writes)
        rid = response.get("data")
        if isinstance(rid, dict):
            rid = rid.get("unitId")
        require(isinstance(rid, str) and re.fullmatch(r"public_filter_relation_\d+", rid),
                "Expected a fresh public filter relation ID.")
        self.bind(PRODUCTION.relation, rid, "public_filter_relation", resource)
        allocated = self.detail(rid)
        require(allocated["unitId"] == rid and allocated["unitType"] == "public_filter_relation"
                and allocated["relationType"] == "public" and len(allocated["unitList"]) == len(relation["unitList"]) == 7,
                "Allocated public filter relation differs from the requested 7 leaves.")
        for (src_wrapper, src_leaf, src_key), new_wrapper in zip(source_leaves, allocated["unitList"], strict=True):
            new_leaf = one(new_wrapper["unitList"], "allocated public leaf")
            new_key = one(new_leaf["relationUnit"]["filterUnitParamList"], "allocated filter parameter")["fieldId"]
            require(new_key == src_key and new_leaf["unitName"] == src_leaf["unitName"]
                    and new_wrapper["relationType"] == "and",
                    "Allocated public filter leaf identity or order differs.")
            self.bind(src_wrapper["unitId"], new_wrapper["unitId"], "public_filter_relation")
            self.bind(src_leaf["unitId"], new_leaf["unitId"], "public_filter")
        ids = self.mapping
        scope = Scope(self.target, self.subject, PRODUCTION.upper, PRODUCTION.lower, ids[PRODUCTION.relation],
                      remap(PRODUCTION.units, ids), remap(PRODUCTION.leaves, ids),
                      tuple(ids[key] for key in PRODUCTION.local), ids[MATERIAL])
        checked_scope(scope)
        body = remap(relation, ids)
        relation_arrays(body, scope)
        self.receipt.update(scope.identity(), relation_payload_sha256=sha(body))
        self.config()
        q.record(self.receipt, self.journal)
        _write_filter_detail(self.page, self.target.dashboard_id, body, self.writes)
        observed = self.detail(scope.relation)
        require(relation_arrays(observed, scope) == relation_arrays(body, scope)
                and clone_detail(observed) == clone_detail(body), "Combined public relation readback differs.")
        return scope

    def assemble(self, source, controls):
        self.catalog = {str(f["key"]): f for f in source.catalogs[SUBJECT]}
        self.model(self.receipt["dataset"])
        self.formulas(source)
        self.units(source, controls)
        scope = self.filters(source)
        require(self.mapping.keys() == self.source_ids, "Incomplete sandbox mapping.")
        schema = remap(source.schema, self.mapping)
        config = self.config()
        self.receipt.update(mapping=self.mapping, layout_payload_sha256=sha(schema))
        q.record(self.receipt, self.journal)
        _write_dashboard_schema(self.page, self.target.dashboard_id, self.target.dashboard_name, schema, self.writes,
                                expected_schema_sha256=sha(q.parse_dashboard_html(config)))
        reopen(self.page, self.args, self.target)
        final, leaves = read_board(self.page, scope, self.folder)
        compare_clone(source, final, self.mapping, controls, leaves)
        version_guard(self.page, scope)
        values = baseline_values(self.page, final, scope)
        guard(self.page, scope, final, leaves)
        guard(self.page, PRODUCTION, source, controls)
        self.receipt.update(ok=True, status="sandbox_bootstrapped", baseline=state(final, leaves),
                            profile_sha256=q.fingerprints(final)["profile_sha256"], values=values,
                            version_list=[], public_target_arrays=28)

    def run(self, registry):
        name = self.args.expected_dashboard_name
        check_folder(self.page, PROD)
        source, controls = read_board(self.page, PRODUCTION, self.folder)
        version_guard(self.page, PRODUCTION)
        self.receipt["dataset"] = dataset_manifest(source)
        self.source_ids.update(source.units, controls, source.formulas, PRODUCTION.leaves.values())
        self.source_ids.update(w["unitId"] for w in source.units[PRODUCTION.relation]["unitList"])
        menu = menu_folder_snapshot(fetch_dashboard_menu(self.page), **FOLDER)
        require(not any(x["dashboard_name"] == name for x in menu["dashboards"]), "Sandbox name already exists.")
        shell = self.pending("dashboard", name)
        adapter = TaitanDashboardBuildV1Adapter(page=self.page, args=self.args)
        created = adapter.ensure_dashboard_shell(dict(dashboard_name=name, target_folder=FOLDER), {})["resource"]
        uid = created["dashboard_id"]
        require(uid != PROCESS.dashboard_id and all(d["dashboard_id"] != uid for d in menu["dashboards"]),
                "Unsafe sandbox dashboard identity.")
        self.bind(PROD.dashboard_id, uid, "dashboard", shell)
        self.target = q.Target(OP, "sandbox", uid, name, ())
        self.receipt["dashboard_id"] = uid
        with q.dashboard_write_lock(q.RUNTIME_DIR, uid, sha([name, uid]), registry):
            reopen(self.page, self.args, self.target)
            check_folder(self.page, self.target)
            require(not q.extract_component_units(q.parse_dashboard_html(self.config())), "Expected an empty shell.")
            self.assemble(source, controls)


def bootstrap(page, args, folder, registry, root):
    receipt = dict(artifact_type=BOOTSTRAP, operation=OP, domain=q.DOMAIN, owner=q.OWNER,
                   dashboard_name=args.expected_dashboard_name, registry_sha256=registry,
                   adapter_sha256=code_hash(), published=False, registry_promoted=False,
                   ok=False, status="starting", retained_resources=[], writes=[])
    journal = root / "bootstrap.json"
    q.mark(journal, receipt)
    try:
        BootstrapBuilder(page, args, folder, receipt, journal).run(registry)
    except Exception as exc:
        receipt.update(status="bootstrap_failed", manual_cleanup_required=True, **error_details(exc))
    finally:
        receipt.pop("receipt_sha256", None)
        receipt["bootstrap_receipt_sha256"] = sha(receipt)
        q.record(receipt, journal)
        receipt.pop("receipt_sha256")
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, ensure_ascii=False, indent=2)
    return receipt


def registry_for(args):
    if not args.sandbox:
        return q.draft_registry_hash(OP, cmd_qingcheng_conversion_tabs, endpoints=ENDPOINTS,
                                     prerequisites=PREREQUISITES)
    registry = load_capability_registry()
    require_verified(registry, (*BUILD_CAPS, *PREREQUISITES))
    if args.mode == "bootstrap":
        require_verified(registry, ("create_formula",))
    return registry["registry_sha256"]


def bootstrap_scope(args, registry):
    proof = q.read_json_artifact(args.bootstrap_receipt, BOOTSTRAP)
    require(proof.get("bootstrap_receipt_sha256") == args.bootstrap_receipt_sha256
            == artifact_sha256(proof, "bootstrap_receipt_sha256")
            and proof.get("artifact_type") == BOOTSTRAP and proof.get("operation") == OP
            and proof.get("status") == "sandbox_bootstrapped" and proof.get("ok") is True
            and proof.get("published") is False and proof.get("registry_promoted") is False
            and proof.get("version_list") == [] and proof.get("registry_sha256") == registry
            and proof.get("adapter_sha256") == code_hash(), "Invalid bootstrap proof.")
    target = q.Target(OP, "sandbox", args.dashboard_id, args.expected_dashboard_name, ())
    scope = Scope(target, proof["subject_id"], proof["upper_tabs_node_id"], proof["lower_tabs_node_id"],
                  proof["relation_id"], proof["unit_roles"], proof["leaf_ids"], tuple(proof["local_filter_ids"]),
                  proof["material_unit_id"])
    checked_scope(scope)
    require(all(proof.get(k) == v for k, v in scope.identity().items()), "Bootstrap identity differs.")
    resources = {r["id"] for r in proof["retained_resources"] if r["status"] == "created"}
    controls = set(proof["baseline"]["controls"])
    require(len(controls) == 7 and set(scope.local) <= controls
            and {target.dashboard_id, *scope.units.values(), scope.material, scope.relation, *controls} <= resources
            and len({uid for uid in resources if uid.startswith("customized_")}) == 15,
            "Incomplete bootstrap resource inventory.")
    return scope, proof


def release_preflight(args, registry, plan):
    require(args.release_registry_sha256 == registry, "Release registry approval differs.")
    if args.mode == "publish":
        cap = capability_by_operation(load_capability_registry(), "publish_dashboard")
        require(args.confirm_publish and cap["phase"] == "publish" and cap["write_policy"] == "separate_confirmation"
                and cap["adapter"] == "read_dashboard.filter_edit.publish_dashboard", "Separate publish approval required.")
    applied = q.read_json_artifact(args.apply_receipt, APPLY)
    require(applied.get("receipt_sha256") == args.receipt_sha256 == artifact_sha256(applied, "receipt_sha256")
            and applied.get("artifact_type") == APPLY and applied.get("ok") is True
            and applied.get("status") == "draft_verified" and applied.get("published") is False
            and applied.get("published_unchanged") is True and applied.get("recovery") == "not_needed"
            and applied.get("registry_sha256") in (registry, plan.get("registry_sha256"))
            and (plan.get("adapter_sha256") is None or applied.get("adapter_sha256") == plan.get("adapter_sha256"))
            and applied.get("plan_sha256") == plan["plan_sha256"]
            and applied.get("result_state") == plan["expected"]
            and applied["result"]["semantic_sha256"] == plan["expected_semantic_sha256"]
            and applied["values"]["non_app_rows"] > 0 and len(applied["values"]["single"]) == 7
            and len(applied["attempted"]) == 6 and all(s["readback"] and not s["restoring"] for s in applied["attempted"])
            and all(applied.get(k) == v for k, v in PRODUCTION.identity().items()),
            "An exact, successful and unpublished draft receipt is required.")
    return applied


def preflight(args, registry):
    require(args.domain == q.DOMAIN, "Expected Qingcheng domain.")
    if args.sandbox:
        require(args.mode in ("bootstrap", "plan", "verify"), "Unexpected sandbox phase.")
        if args.mode != "plan":
            require(args.headed and args.confirm_sandbox_write, "Visible sandbox write approval required.")
        if args.mode == "bootstrap":
            name = args.expected_dashboard_name
            require(sandbox_name(name) and any(x in name for x in ("沙箱", "测试")) and name == name.strip(),
                    "Expected a dedicated sandbox/test dashboard name.")
            return None, None, None, None
        scope, proof = bootstrap_scope(args, registry)
    else:
        require(args.mode in ("plan", "apply", "publish", "verify") and args.dashboard_id == PROD.dashboard_id
                and args.expected_dashboard_name == PROD.dashboard_name, "Only the registered conversion board is supported.")
        for target in (PROD, PROCESS):
            registered, issues = q._core_api().validate_dashboard_domain_registration(target.dashboard_id, q.DOMAIN)
            require(registered["status"] == "registered" and not issues, "Dashboard domain registration differs.")
        scope, proof = PRODUCTION, None
    if args.mode == "plan":
        return scope, proof, None, None
    plan = q.read_json_artifact(args.plan, PLAN)
    strict_plan_hash = scope.sandbox or args.mode == "apply"
    require(plan.get("plan_sha256") == args.plan_sha256 == artifact_sha256(plan, "plan_sha256")
            and plan.get("artifact_type") == PLAN and plan.get("operation") == OP
            and (not strict_plan_hash or (plan.get("registry_sha256") == registry
                                          and plan.get("adapter_sha256") == code_hash()))
            and plan.get("publish") is False and plan.get("sandbox") is scope.sandbox
            and plan.get("registry_promoted") is False
            and plan.get("bootstrap_receipt_sha256") == (args.bootstrap_receipt_sha256 if scope.sandbox else None)
            and all(plan.get(k) == v for k, v in scope.identity().items()), "Plan, registry or scope mismatch.")
    if scope.sandbox:
        return scope, proof, plan, None
    require(plan.get("draft_semantic_equals_published") is True and plan.get("draft_schema_equals_published") is True
            and plan["published"]["fingerprints"]["version"] == BASE_VERSION
            and plan["published"]["fingerprints"]["schema_sha256"] == BASE_SCHEMA, "Unapproved release baseline.")
    if args.mode == "apply":
        require(args.confirm_production_write, "Production draft confirmation required.")
        return scope, proof, plan, None
    return scope, proof, plan, release_preflight(args, registry, plan)


def verify_online(page, plan, applied, folder, receipt):
    require(receipt["artifact_type"] == PUBLISH and receipt["plan_sha256"] == plan["plan_sha256"]
            and receipt["apply_sha256"] == applied["receipt_sha256"]
            and (receipt["registry_sha256"] == plan["registry_sha256"]
                 or receipt.get("plan_registry_sha256") == plan["registry_sha256"])
            and receipt.get("result", {}).get("publish_status") == "success"
            and receipt["result"].get("publish_error_code") in (None, 0), "No acknowledged release for this draft.")
    public, controls = read_board(page, PRODUCTION, folder, public=True, detached=True)
    require(public.version != BASE_VERSION and q.semantic_sha256(public) == plan["expected_semantic_sha256"],
            "The active version differs from the approved draft.")
    results = verify_values(page, public, PRODUCTION, receipt.get("publish_baseline") or plan["values"])
    require(q.active_version(page, PROD) == dict(version=public.version, schema_sha256=sha(public.schema)),
            "Active version changed during online verification.")
    receipt.update(ok=True, status="published_verified", published=True, fully_verified=True,
                   version=public.version, online=q.fingerprints(public), controls=q.unit_hashes(controls), values=results)


def release(page, args, plan, applied, folder, root):
    require(q.read_json_artifact(root / "apply.json", APPLY) == applied, "Original draft journal differs.")
    journal = root / "publication.json"
    if args.mode == "publish":
        draft, controls = read_board(page, PRODUCTION, folder, detached=True)
        require(q.fingerprints(draft) == applied["result"] and state(draft, controls) == plan["expected"],
                "Approved draft changed.")
        public, locals_ = read_board(page, PRODUCTION, folder, public=True)
        require(q.fingerprints(public) == plan["published"]["fingerprints"]
                and q.unit_hashes(locals_) == plan["published"]["controls"], "Published baseline changed.")
        live_baseline = baseline_values(page, public, PRODUCTION)
        verify_values(page, draft, PRODUCTION, live_baseline)
        for _ in range(2):
            guard(page, PRODUCTION, draft, controls)
        editor = q.parse_edit_url(page.url)
        html = editor["html_id"]
        require(editor["dashboard_id"] == PROD.dashboard_id and re.fullmatch(r"html_\d+", html or ""),
                "Wrong loaded editor.")
        cfg = q.checked_config(page, PROD, "draft")
        digest = q.publish_config_sha256(cfg, html)
        require(q.config_state(cfg) == q.config_state(draft.config) and editor == q.parse_edit_url(page.url)
                and registry_for(args) == args.release_registry_sha256, "Final publish payload or registry drifted.")
        receipt = dict(artifact_type=PUBLISH, plan_sha256=plan["plan_sha256"], apply_sha256=applied["receipt_sha256"],
                       registry_sha256=args.release_registry_sha256, plan_registry_sha256=plan["registry_sha256"],
                       publish_baseline=live_baseline, payload_sha256=digest, ok=False,
                       status="publish_requested_unverified", fully_verified=False, published=False)
        q.mark(journal, receipt)
        q.write_json(receipt, args.output)
        try:
            result = q.publish_dashboard(page, cfg, "转化看板渠道页签调整为整体、年级、小组、地区", html)
            receipt["result"] = {k: v for k, v in result.items() if k != "publish_warn"}
            q.record(receipt, journal)
        except Exception as exc:
            receipt.update(**error_details(exc))
            q.record(receipt, journal)
            return receipt
    else:
        receipt = q.read_json_artifact(journal, PUBLISH)
        require(receipt["receipt_sha256"] == artifact_sha256(receipt, "receipt_sha256"), "Publish journal changed.")
    try:
        verify_online(page, plan, applied, folder, receipt)
    except Exception as exc:
        receipt.update(ok=False, status="publish_requested_unverified", fully_verified=False, published=False,
                       **error_details(exc))
    if args.mode == "publish":
        q.record(receipt, journal)
    else:
        q.seal(receipt)
    return receipt


def execute(page, args, scope, proof, registry, folder, root, plan, applied):
    if args.mode == "bootstrap":
        return bootstrap(page, args, folder, registry, root)
    check_folder(page, scope.target)
    if applied:
        return release(page, args, plan, applied, folder, root)
    fresh, before, after, controls = inspect(page, scope, folder, registry, proof)
    if args.mode == "plan":
        return fresh
    require(fresh == plan, "Reviewed plan differs from the live baseline. No write.")
    return draft_transaction(page, args, scope, folder, root, plan, before, after, controls)


def cmd_qingcheng_conversion_tabs(args):
    registry = registry_for(args)
    scope, proof, plan, applied = preflight(args, registry)
    work = q.RUNTIME_DIR / "qingcheng-conversion-tabs"
    digest = plan["plan_sha256"] if plan else sha([QINGCHENG_FOLDER, args.expected_dashboard_name])
    root = work / (scope.target.dashboard_id if scope else "bootstrap") / digest
    repo = Path(__file__).resolve().parents[4]
    require(not args.output.exists() and not args.output.resolve().is_relative_to(root.resolve())
            and not args.output.resolve().is_relative_to(repo) and not args.artifacts_dir.resolve().is_relative_to(repo),
            "Use a new runtime output and artifact directory outside the skills repository.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    folder = q.safe_artifact_dir(args.artifacts_dir)
    args.username, args.password = q.query_credentials(args.env_file)
    writing = args.mode in ("apply", "publish") or (args.sandbox and args.mode == "verify")
    lock = q.dashboard_write_lock(q.RUNTIME_DIR, scope.target.dashboard_id, digest, registry) if writing else nullcontext()
    with lock, q.import_playwright()() as pw:
        if writing or args.mode == "bootstrap":
            root.mkdir(parents=True, exist_ok=True)
            require(registry_for(args) == registry, "Registry changed before execution.")
        browser, context = q.launch_context(pw, args.state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            page = context.new_page()
            target = scope.target if scope else PROD
            q.open_edit_page(page, args, context, q.build_edit_url(target.dashboard_id))
            q.verify_query_identity(page, q.OWNER)
            require(q.parse_edit_url(page.url)["dashboard_id"] == target.dashboard_id, "Wrong dashboard editor.")
            result = execute(page, args, scope, proof, registry, folder, root, plan, applied)
            if args.mode != "bootstrap":
                q.write_json(result, args.output)
            require(q.read_json_artifact(args.output, "output") == result, "Output readback differs.")
        finally:
            browser.close()
    print(json.dumps({k: result[k] for k in ("ok", "status", "plan_sha256", "bootstrap_receipt_sha256",
                      "receipt_sha256", "registry_sha256", "version", "recovery", "error_type", "failed_line", "error")
                      if k in result}, ensure_ascii=False))
    return 0 if result.get("ok", True) else 1
