"""Fixed Qingcheng process-board contract, projections and offline acceptance checks."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import re
from typing import NamedTuple

from _shared.errors import UsageError
from .dashboard_change import _core_api, canonical_sha256 as sha, require_complete_profile
from .dashboard_write_adapters import find_component_node
from .native_pivot_tabs import grid, pivot_slots, template, verify_pivot_tabs
from .pivot_controls import exact_count
from .pivot_rebind import _cell_value
from .pivot_ratio_fields import require
from .profile import _walk_dicts, extract_component_units
from .qingcheng_course_pivot import checked_id, numeric, target_arrays
from .qingcheng_rate_contracts import FIELD_GROUPS, FORMULA_ID, Target

OPERATION = "append_qingcheng_process_channel_tabs_draft"
PROD = Target(OPERATION, "process", "dashboard_4198763863865757697", "过程数据", ())
MODEL = "3764"
DRAFT_SUBJECT = "225961"
PUBLIC_SUBJECT = "225957"
VERSION = "version_4228081331304189953"
PROFILE_SHA = "802074d389b0d2da0b342d2e5a084c0c22d2453786f87b73d9f6e9b72eea72a8"
SCHEMA_SHA = "e7f38591d1d64be30ca8f86e558ecbc01bfc8c2fac613b4c37d4c1443b1dc01e"
RELATION_SHA = "069e9dfde7a41e7ca0244ffc749f3bf4e6f76c33104f45bf97e09e9febdea749"
COMPARABLE_RELATION_SHA = "24a64401878e83e0d6e46f8b8193dda88acf750023cee941ce39e97db8cae7a1"
ROOT = "node_ocllzw8twf1"
SOURCE = "node_ocml28zcv28"
RELATION = "public_filter_relation_4198763889635561476"
PARTNER = "unit_4224989433841659906"
ORIGINAL = ("unit_4198763889635561490", "unit_4198763889635561491",
            "unit_4198763889635561492", "unit_4227999331067154437")
TARGETS = (PARTNER, *ORIGINAL)
NON_DATA = ("unit_4198763889635561473", "unit_4198763889635561482")
CONTROLS = ("filter_4226298109570371585", "filter_4226298141646696449",
            "filter_4226298176241315841", "filter_4226298207807844353", "filter_4227832449713647617")
LOCAL_FIELDS = ("695197", "695200", "695201", "695196", "695195")
FOLDER = dict(folder_id="menu_dashboard_3733927286941265921",
              folder_path="通用/H业务线/市场部/市场顾问部/青橙项目部", folder_name="青橙项目部")
SANDBOX_NAME = "青橙过程数据渠道模块P4C沙箱_20261227_01"
SANDBOX_NAME_PATTERN = re.compile(r"^青橙过程数据渠道模块P4C沙箱_20261227_\d{2}$")
ENDPOINTS = ("config/update/unit", "config/save/dashboardHtml", "config/update/public/relation/unit")
READBACK = ("data/menu/manage", "config/dashBoard", "value/unit/detail", "value/public/unit/relation/detail",
            "model/subject/paramList", "model/customized/column/list", "value/unit", "value/filter",
            "version/dashboard/searchPublishVersionList")
FILTERS = (
    ("期次", "695192", "qici", "public_filter_4198763889635561474"),
    ("渠道", "695196", "channel_map_2", "public_filter_4198763889635561477"),
    ("年级", "695197", "grade_1", "public_filter_4198763889635561479"),
    ("学部", "695198", "department", "public_filter_4198763889635561485"),
    ("省份", "714349", "leads_ip_province", "public_filter_4225004651112116226"),
    ("渠道大类", "695195", "channel_map_1", "public_filter_4227824108129824770"),
    ("大组", "717777", "dazu", "public_filter_4227851663212855297"),
)
DIMENSIONS = {fid: name for _, fid, name, _ in FILTERS}
DIMENSIONS.update({"695199": "dept_2", "695200": "xiaozu", "695201": "employee_email_name"})


class Tab(NamedTuple):
    label: str
    dimension: str
    display: str
    height: int
    page_size: int
    expanded: int

    @property
    def name(self):
        return "渠道细分-" + self.label


TABS = (Tab("整体", "695199", "部门", 8, 50, 1), Tab("年级", "695197", "年级", 8, 50, 0),
        Tab("小组", "695200", "小组", 19, 100, 0), Tab("地区", "714349", "省份", 8, 100, 0))
LABELS = [tab.label for tab in TABS]
PLACEHOLDERS = [f"unit_pending_{index}" for index in range(1, 5)]
MEASURES = (
    ("9937952622602241", "线索量", "v_lead"),
    ("customized_1057020367348301824", "好友率", "好友率"),
    ("customized_1057020367197306880", "APP率", "APP率"),
    ("customized_1057020367625125888", "等待时长(h)", "用户平均等待时长"),
    ("9937952622602257", "8min人数", "is_long_call"),
    ("customized_1057020367067283457", "8min", "8min"),
    ("9937952622602265", "15min人数", "is_long_call_15min"),
    ("customized_1057020366131953664", "15min", "15min"),
    ("customized_1057020366270365697", "1h首call率", "1h首call率"),
    ("customized_1057020366933065729", "4h首call率", "4h首call率"),
    ("customized_1057020365725106177", "12h首call率", "12h首call率"),
    ("customized_1057020366542995456", "24h首call率", "24h触达率"),
    ("customized_1057020366807236609", "48h首call率", "48h触达率"),
    ("customized_1057020368031973377", "首call率", "触达率"),
    ("customized_1057020366404583425", "24h接通率", "24h沟通率"),
    ("customized_1057020366677213184", "48h接通率", "48h沟通率"),
    ("customized_1057020367490908160", "接通率", "沟通率"),
    ("customized_1057020367755149313", "外呼时长(min)", "线索外呼时长"),
    ("customized_1057020367885172736", "外呼频次", "线索外呼频次"),
    ("9937952622602256", "总通时", "call_duration"),
    ("customized_1057020368157802497", "首节到课", "首节到课"),
    ("customized_1057020368287825920", "首节有效", "首节有效"),
    ("customized_1057020365993541633", "14天首call率", "14天首call率"),
    ("customized_1057020365863518208", "14天接通率", "14天沟通率"),
)
COUNTS = {MEASURES[index][0] for index in (0, 4, 6)}
LEADS = MEASURES[0][0]


def differences(left, right, path=""):
    """Lossless JSON Pointer diff, including missing keys and type changes."""
    if type(left) is dict and type(right) is dict:
        for key in sorted(left.keys() | right.keys()):
            child = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in left or key not in right:
                yield {"path": child, "missing": "draft" if key not in left else "published",
                       "value": right[key] if key not in left else left[key]}
            else:
                yield from differences(left[key], right[key], child)
    elif type(left) is list and type(right) is list:
        for i in range(max(len(left), len(right))):
            child = f"{path}/{i}"
            if i >= min(len(left), len(right)):
                yield {"path": child, "missing": "draft" if i >= len(left) else "published",
                       "value": right[i] if i >= len(left) else left[i]}
            else:
                yield from differences(left[i], right[i], child)
    elif type(left) is not type(right) or left != right:
        yield {"path": path, "draft": left, "published": right}


def profile_hashes(rich):
    profile = require_complete_profile(rich)
    profile_sha = _core_api().profile_sha256(profile)
    require(rich.get("complete") is True and not rich.get("errors")
            and rich["binding_validation"]["error_count"] == 0
            and rich["profile_sha256"] in (profile_sha, sha(rich["snapshot"])), "Invalid profile evidence.")
    return {"profile_sha256": profile_sha, "snapshot_sha256": sha(rich["snapshot"])}


def unit_ids(ids, *, placeholders=False):
    require(len(ids) == len(set(ids)) == 4 and (placeholders and ids == PLACEHOLDERS
            or all(isinstance(uid, str) and re.fullmatch(r"unit_\d+", uid) for uid in ids)),
            "Expected four distinct string unit IDs in tab order.")


def leaves(relation, subject, targets, *, production=False):
    wrappers = relation.get("unitList")
    require(relation.get("unitType") == "public_filter_relation" and relation.get("relationType") == "public"
            and isinstance(wrappers, list) and len(wrappers) == 7, "Expected seven public filter wrappers.")
    require(re.fullmatch(r"public_filter_relation_\d+", relation["unitId"]), "Invalid public relation ID.")
    ids = [relation["unitId"]]
    result = []
    for wrapper, (label, fid, name, leaf_id) in zip(wrappers, FILTERS, strict=True):
        require(wrapper.get("unitType") == "public_filter_relation" and wrapper.get("relationType") == "and"
                and len(wrapper.get("unitList", [])) == 1, "Expected one leaf per AND wrapper.")
        leaf = wrapper["unitList"][0]
        ids.extend([wrapper["unitId"], leaf["unitId"]])
        require(leaf.get("unitName") == label and (not production or leaf["unitId"] == leaf_id)
                and re.fullmatch(r"public_filter_\d+", leaf["unitId"])
                and re.fullmatch(r"public_filter_relation_\d+", wrapper["unitId"]), "Filter identity drift.")
        arrays = target_arrays(leaf)
        require(len(arrays) == 4 and all(a == targets for a in arrays), "All four ordered targets are required.")
        binding, fmt = leaf["relationUnit"], leaf["format"]
        require(fmt.get("parentUnitId") == wrapper["unitId"] and binding["unitConfig"] == fmt["unitConfig"]
                and binding["filterUnitParamList"] == fmt["filterUnitParamList"], "Filter copies disagree.")
        param = binding["filterUnitParamList"][0]
        fields = binding["unitConfig"]["unitDimensionList"]
        require(len(fields) == 1 and str(param["subjectId"]) == subject and str(param["modelId"]) == MODEL,
                "Filter subject, model or dimension count drift.")
        for field in (param, fields[0]):
            require(field["fieldId"] == fid and field["fieldType"] == 2 and field["showName"] == name
                    and field["format"]["orgParamType"] == 2, "Unexpected filter field binding.")
        spec = fields[0]["format"]
        require(fields[0]["filterUnitId"] == leaf["unitId"] and spec["displayFilterName"] == label
                and spec["condition"] == "in" and spec["isDisplayFilter"] == 1, "Invalid filter control.")
        result.append(leaf)
    require(len(set(ids)) == len(ids), "Duplicate public filter identity.")
    return result


def link(relation, subject, targets, ids):
    unit_ids(ids)
    require(not set(ids).intersection(targets), "Already linked pivot.")
    result = deepcopy(relation)
    for leaf in leaves(result, subject, targets):
        for array in target_arrays(leaf):
            array.extend(ids)
    leaves(result, subject, [*targets, *ids])
    return result


def board_ids(state):
    """Map the five original pivots by their exact native names on either board."""
    names = ("渠道-整体", "渠道-年级", "渠道-主管", "地区", "伙伴数据")
    pivots = [u for u in state["units"].values() if u["unitType"] == "u_pivot"]
    matches = [[u["unitId"] for u in pivots if u["unitName"] == name] for name in names]
    require(all(len(m) == 1 for m in matches), "Missing or ambiguous original pivot name.")
    return [m[0] for m in matches]


def relation_id(state):
    matches = [uid for uid, unit in state["units"].items() if unit["unitType"] == "public_filter_relation"]
    require(len(matches) == 1, "Expected a single public relation.")
    return matches[0]


def field_catalog(state):
    fields = state["catalog"]
    catalog = {checked_id(row["key"]): row for row in fields}
    require(len(fields) == len(catalog) == 62, "Expected 62 distinct fields.")
    formulas = state["formulas"]
    require(set(formulas) == {k for k in catalog if FORMULA_ID.fullmatch(k)} and len(formulas) == 20,
            "Expected 20 complete custom definitions.")
    aliases = {}
    for key, item in formulas.items():
        name = item["columnName"]
        require(item["columnKey"] == key and str(item["subjectId"]) == state["subject"]
                and name == catalog[key]["title"] and name and item["formula"]
                and isinstance(item["dependencyIndicators"], list)
                and item["dataType"] == catalog[key]["data_type"], "Formula identity or catalog mismatch.")
        aliases[key] = f"formula:{MODEL}:{name}"
        for dep in item["dependencyIndicators"]:
            dep_id = checked_id(dep["paramId"])
            require(dep_id in catalog and dep["orgParamType"] == catalog[dep_id]["org_param_type"],
                    "Unknown formula dependency.")
    require(len(set(aliases.values())) == len(aliases), "Ambiguous custom column name.")
    for fid, name in DIMENSIONS.items():
        require(catalog[fid]["title"] == name and catalog[fid]["org_param_type"] == 2
                and catalog[fid]["is_choice"] is True, "Dimension catalog drift.")
    return catalog, aliases


def measure_ids(state):
    catalog, _ = field_catalog(state)
    by_name = {item["columnName"]: key for key, item in state["formulas"].items()}
    fixed = state["subject"] == DRAFT_SUBJECT
    keys = []
    for fid, _, name in MEASURES:
        key = by_name.get(name) if FORMULA_ID.fullmatch(fid) else fid
        require(key in catalog and catalog[key]["title"] == name and (not fixed or key == fid),
                f"Incorrect catalog identity for {name}.")
        keys.append(key)
    return keys


def validate_model(unit, state):
    model = unit["dashboardModel"]
    require(str(model["applicationModelId"]) == MODEL and str(model["subjectId"]) == state["subject"]
            and model["modelType"] == 2 and model["dashboardId"] == state["dashboard_id"]
            and str(unit["modelId"]) == MODEL, "Unexpected dashboard model binding.")


def validate_pivots(state, added=()):
    units = state["units"]
    ids = board_ids(state)
    rel = relation_id(state)
    production = state["dashboard_id"] == PROD.dashboard_id
    require(len(units) == 8 + len(added) and all(u.get("unitId") == uid for uid, u in units.items())
            and sorted(u["unitType"] for u in units.values()) ==
            sorted(["u_text", "u_material", "public_filter_relation"] + ["u_pivot"] * (5 + len(added))),
            "Unexpected dashboard component inventory.")
    if production:
        require(ids == [*ORIGINAL, PARTNER] and rel == RELATION and set(NON_DATA) <= units.keys(),
                "Production unit identity drifted.")
    leaves(units[rel], state["subject"], [ids[-1], *ids[:4], *added], production=production)
    keys = measure_ids(state)
    labels = [item[1] for item in MEASURES]
    reference = units[ids[0]]["unitMeasureList"]
    for index, uid in enumerate([*ids, *added]):
        unit = units[uid]
        validate_model(unit, state)
        fields = unit["unitMeasureList"]
        count = 22 if index in (3, 4) else 24
        require([checked_id(f["fieldId"]) for f in fields] == keys[:count]
                and [f["showName"] for f in fields] == labels[:count]
                and (fields[0].get("sortValue") in (None, "desc") if index == 4 else fields[0].get("sortValue") == "desc")
                and unit["format"]["fieldMeasureNameSortList"] == labels[:count]
                and unit["format"]["isTotal"] == unit["format"]["isDownload"] == 1
                and not unit.get("unitColumnDimensionList") and not unit.get("unitAideMeasureList"),
                "Measure order, sort, display or aggregation drift.")
        for mi, (field, expected) in enumerate(zip(fields, reference)):
            left, right = without_instance(field), without_instance(expected)
            if index == 4 and mi == 0 and left.get("sortValue") is None:
                left = deepcopy(left)
                right = deepcopy(right)
                left["sortValue"] = right.get("sortValue")
            if index in (3, 4) and mi == 1:
                left, right = deepcopy(left), deepcopy(right)
                lbar = left.get("format", {}).get("conditionFormat", {}).get("progressBarFormat", {})
                rbar = right.get("format", {}).get("conditionFormat", {}).get("progressBarFormat", {})
                if lbar.get("color") in ("#7ed321", "#89e234") and rbar.get("color") in ("#7ed321", "#89e234"):
                    lbar["color"] = rbar["color"] = "#89e234"
            require(left == right, "Metric format or definition changed.")
        if index == 4:
            dims = ["695201", "695200", "695196", "695197"]
        else:
            tab = TABS[index if index < 4 else index - 5]
            dims = ["695195" if index < 4 else "695196", tab.dimension]
            require(not unit.get("unitFilterList") and unit["format"]["pageSize"] == tab.page_size
                    and unit["format"]["isOpen"] == tab.expanded, "Unexpected pivot controls or pagination.")
            if index >= 5:
                first, second = unit["unitDimensionList"]
                require(unit["unitName"] == tab.name and first["showName"] == "渠道"
                        and second["showName"] == tab.display
                        and first["sortValue"] == ("" if tab.label == "年级" else "asc"),
                        "Unexpected channel dimension, label or sort.")
        require([f["fieldId"] for f in unit["unitDimensionList"]] == dims
                and all(f["fieldType"] == f["format"]["orgParamType"] == 2 for f in unit["unitDimensionList"]),
                "Unexpected row grain.")
    partner = units[ids[-1]]
    local = partner["unitFilterList"]
    controls = [f["filterUnitId"] for f in local]
    require([f["fieldId"] for f in local] == list(LOCAL_FIELDS) and len(set(controls)) == 5
            and set(controls) == state["controls"].keys()
            and (not production or controls == list(CONTROLS)), "Five partner controls are required.")
    settings = pivot_node(state["schema"], ids[-1])["props"]["settings"]
    require([(f["fieldId"], f["filterUnitId"]) for f in settings["filterConfigList"]]
            == list(zip(LOCAL_FIELDS, controls)), "Partner layout bindings differ.")
    for fid, key in zip(LOCAL_FIELDS, controls):
        leaf = state["controls"][key]
        model = leaf["dashboardModel"]
        native_filter_model = {
            "applicationModelId": 1,
            "dashboardId": state["dashboard_id"],
            "modelType": 1,
        }
        same_model = model == partner["dashboardModel"] and str(leaf.get("modelId", MODEL)) == MODEL
        wrapper_model = model == native_filter_model and str(leaf.get("modelId", 1)) == "1"
        require(same_model or wrapper_model, "Unexpected local filter subject.")
        require(leaf["unitId"] == key and leaf["unitType"] == "filter"
                and [f["fieldId"] for f in leaf["unitDimensionList"]] == [fid], "Local control readback mismatch.")
    return ids


def pivot_node(schema, uid):
    matches = [obj for obj in _walk_dicts(schema["componentsTree"]) if obj.get("componentName") == "PivotTable"
               and obj.get("props", {}).get("settings", {}).get("unitId") == uid]
    require(len(matches) == 1, "Ambiguous pivot layout identity.")
    return matches[0]


def without_instance(field):
    return {k: v for k, v in field.items() if k != "uniqueKeyWithTimeStamp"}


def instance_key(fid, seed, index):
    # Deterministic for Plan replay. A field instance is scoped to one planned tab.
    token = sha([seed, index, fid])
    return f"{fid}-{int(token[:10], 16) + 1000000000000}-{token[10:26]}-1"


def project_unit(state, tab, seed):
    ids = board_ids(state)
    units = state["units"]
    ref = units[ids[0]]
    source = units[ids[TABS.index(tab)]]
    channel = next(f for f in units[ids[-1]]["unitDimensionList"] if f["fieldId"] == "695196")
    dims = deepcopy([channel, source["unitDimensionList"][1]])
    for field, label in zip(dims, ("渠道", tab.display)):
        field.pop("filterUnitId", None)
        require(field["fieldType"] == field["format"]["orgParamType"] == 2, "Invalid native row dimension.")
        field["showName"] = label
    dims[0]["sortValue"] = "" if tab.label == "年级" else "asc"
    dims[1]["sortValue"] = ""
    measures = deepcopy(ref["unitMeasureList"])
    replacements = {}
    for index, field in enumerate(dims + measures):
        old = field.get("uniqueKeyWithTimeStamp")
        field["uniqueKeyWithTimeStamp"] = instance_key(field["fieldId"], seed, index)
        if old:
            replacements[old] = field["uniqueKeyWithTimeStamp"]
    result = {k: deepcopy(ref[k]) for k in ("description", "mergeSwitch", "cashMin", "clientType",
                                             "modelName", "modelId", "dashboardModel", "unitType", "format") if k in ref}
    result.update(unitName=tab.name, unitDimensionList=dims, unitMeasureList=measures,
                  unitFilterList=[], unitColumnDimensionList=[], unitAideMeasureList=[])
    result["format"].update(pageSize=tab.page_size, isOpen=tab.expanded)
    for obj in _walk_dicts(result["format"]):
        for key, value in list(obj.items()):
            if isinstance(value, str) and value in replacements:
                obj[key] = replacements[value]
    require(not any(old in json.dumps(result) for old in replacements), "Old field instance reference retained.")
    return result


def project_layout(schema, original, ids, seed):
    unit_ids(ids, placeholders=True)
    result = deepcopy(schema)
    root = grid(result, ROOT)
    source = template(result, SOURCE, expected_slots=4)
    require(source in root["children"] and source["props"]["componentName"] == "渠道大类"
            and all(c.get("props", {}).get("componentName") != "渠道" for c in root["children"]),
            "Missing channel category or duplicate channel module.")
    slots = source["props"]["list"]
    require([s["children"]["value"][0]["props"]["settings"]["unitId"] for s in slots] == original[:4]
            and [s["label"] for s in slots] == LABELS, "Source slot order drifted.")
    layout = root["props"]["layout"]
    anchor = next(l for l in layout if l["i"] == ".$" + SOURCE)
    partner = pivot_node(result, original[-1])
    require(anchor["y"] == 19 and anchor["h"] == 44 and partner in root["children"]
            and any(l["i"] == ".$" + partner["id"] and l["y"] == 63 and l["h"] == 47 for l in layout),
            "Unexpected channel category or partner coordinates.")
    tabs = deepcopy(source)
    tabs["id"] = "node_" + sha([seed, "channel"])[:16]
    props = tabs["props"]
    props.update(componentName="渠道", tabPosition="left", hideTab=False, list=[])
    props["componentOtherConfig"].update(componentPaddingType="wide", titleBottomMargin=14,
                                          componentPadding=padding(20))
    used = json.dumps(schema, ensure_ascii=False)
    fresh = [tabs["id"], *ids]
    for tab, uid in zip(TABS, ids, strict=True):
        child = deepcopy(slots[0]["children"]["value"][0])
        child["id"] = "node_" + sha([seed, tab.name, "pivot"])[:16]
        cp = child["props"]
        cp["settings"].update(unitId=uid, componentName=tab.name, refreshKey=sha([seed, tab.name])[:18],
                              filterConfigList=[], pageSize=tab.page_size, isOpen=tab.expanded,
                              showDownloadBtn=True, isTotal=1)
        cp["pivotTableConfig"]["widthMode"] = "standard"
        cp["componentOtherConfig"].update(componentPaddingType="narrow", componentPadding=padding(10))
        cp["headerStyle"]["padding"] = "[4, 6, 4, 6]"
        key = sha([seed, tab.name, "slot"])[:12]
        new_slot = pivot_slots([child], [tab.label], [key], height=tab.height)[0]
        props["list"].append(new_slot)
        fresh.extend([key, child["id"], new_slot["children"]["id"], new_slot["children"]["name"],
                      cp["settings"]["refreshKey"]])
    require(len(fresh) == len(set(fresh)) and all(k not in used for k in fresh), "Layout identity collision.")
    for item in layout:
        if item["y"] >= 63:
            item["y"] += 44
    layout.insert(layout.index(anchor) + 1, dict(i=".$" + tabs["id"], x=0, y=63, w=20, h=44, minH=5, static=False))
    root["children"].insert(root["children"].index(source) + 1, tabs)
    grid(result, ROOT)
    template(result, tabs["id"], expected_slots=4)
    return result, tabs["id"]


def padding(px):
    return {"padding" + side: f"{px}px" for side in ("Top", "Right", "Bottom", "Left")}


def design(state, seed):
    original = validate_pivots(state)
    require(len(grid(state["schema"], ROOT)["children"]) == 5, "Expected the five-node production baseline.")
    schema, container = project_layout(state["schema"], original, PLACEHOLDERS, seed)
    relation = deepcopy(state["units"][relation_id(state)])
    for leaf in leaves(relation, state["subject"], [original[-1], *original[:4]]):
        for array in target_arrays(leaf):
            array.extend(PLACEHOLDERS)
    pivots = [project_unit(state, tab, seed + tab.name) for tab in TABS]
    keys = [f["uniqueKeyWithTimeStamp"] for unit in pivots
            for f in unit["unitDimensionList"] + unit["unitMeasureList"]]
    _, existing_keys = instance_aliases(state, {})
    require(len(set(keys)) == 104 and not set(keys).intersection(existing_keys),
            "Duplicate new field instances.")
    return dict(seed=seed, container_id=container, unit_ids=PLACEHOLDERS, schema=schema, relation=relation,
                pivots=pivots)


def verify_layout(state, container, ids):
    profile = state["profile"]
    node = find_component_node(state["schema"], container)
    require(node["props"]["componentName"] == "渠道", "Channel caption drifted.")
    verify_pivot_tabs(profile, container_id=container, title="渠道", labels=LABELS, unit_ids=ids)
    require(len(profile["data_units"]) == 9 and len(profile["public_filters"]) == 7
            and len(profile["component_filters"]) == 5 and len(grid(state["schema"], ROOT)["children"]) == 6,
            "Incomplete post-write profile.")


def instance_aliases(state, aliases):
    """Normalize only verified instance tokens, preserving per-unit uniqueness, field and suffix."""
    per_unit = {}
    all_keys = set()
    for uid, unit in {**state["units"], **state["controls"]}.items():
        unit_map = {}
        for group in FIELD_GROUPS:
            for field in unit.get(group) or []:
                if "uniqueKeyWithTimeStamp" not in field:
                    continue
                key = field["uniqueKeyWithTimeStamp"]
                fid = checked_id(field["fieldId"])
                require(isinstance(key, str) and key.startswith(fid + "-") and key not in unit_map,
                        "Unbound or repeated field instance.")
                tail = key[len(fid) + 1:]
                token = re.fullmatch(r"\d{13}(?:-[a-zA-Z0-9]{8,32})?(-\d+)?", tail)
                suffix = (token[1] or "") if token else "-" + tail
                unit_map[key] = f"{uid}/{group}/{aliases.get(fid, fid)}{suffix}"
                all_keys.add(key)
        per_unit[uid] = unit_map
    return per_unit, all_keys


def semantic(state):
    """Compare complete native objects. No display-name matching or truncated diff."""
    catalog, aliases = field_catalog(state)
    per_unit, _ = instance_aliases(state, aliases)
    subject = state["subject"]

    def make_normalize(instances):
        def replace(text):
            if text in instances:
                return instances[text]
            def formula(match):
                key = match.group()
                require(key in aliases, f"Unknown formula reference: {key}")
                return aliases[key]
            return FORMULA_ID.sub(formula, text)

        def normalize(value):
            if isinstance(value, str):
                return replace(value)
            if isinstance(value, list):
                return [normalize(v) for v in value]
            if not isinstance(value, dict):
                return value
            result = {}
            for key, data in value.items():
                if key in ("subjectId", "subject_id", "value_source_subject_id"):
                    require(str(data) == subject, "Subject reference drift.")
                    data = "model:" + MODEL
                if key == "dataset_id" and data is not None:
                    require(data == "subject_" + subject, "Unexpected profile dataset binding.")
                    data = "model:" + MODEL
                if key in ("fieldId", "paramId", "columnKey", "field_id", "formula_id"):
                    require(checked_id(data) in catalog, f"Unknown field reference: {data}")
                if key == "uniqueKeyWithTimeStamp":
                    require(data in instances and data.startswith(value["fieldId"] + "-"), "Instance mismatch.")
                if key == "preFilterTaskId" and re.fullmatch(r"[\d,;]+", str(data or "")):
                    data = "<task>"
                name = replace(key)
                require(name not in result, "Ambiguous normalized key.")
                result[name] = normalize(data)
            return result

        return normalize

    normalize_global = make_normalize({})
    partner_uid = board_ids(state)[-1]

    def detail(item):
        result = dict(item)
        # The outer record ID belongs to the version. Nested IDs are business references.
        for key in ("id", "htmlId", "versionId"):
            result.pop(key, None)
        return result

    result = {
        "metadata": normalize_global(state["metadata"]),
        "schema": make_normalize(per_unit.get(partner_uid, {}))(state["schema"]),
        "units": {uid: make_normalize(per_unit.get(uid, {}))(detail(item)) for uid, item in state["units"].items()},
        "controls": {uid: make_normalize(per_unit.get(uid, {}))(detail(item)) for uid, item in state["controls"].items()},
        "catalog": normalize_global({key: row for key, row in catalog.items()}),
        "formulas": normalize_global({key: {k: v for k, v in row.items() if k not in ("createTime", "updateTime")}
                                      for key, row in state["formulas"].items()}),
    }
    if "schema_version" in state["profile"]:
        profile = normalize_global({k: v for k, v in state["profile"].items()
                                    if k not in ("html_id", "version_id", "draft_revision", "profile_sha256")})
        profile["formulas"].sort(key=lambda f: f["formula_id"])
        for unit in profile["data_units"]:
            unit["formula_ids"].sort()
            for group in unit["field_groups"].values():
                group.sort()
        for component in profile["components"]:
            component["formula_ids"].sort()
        result["profile"] = profile
    return result


def protected(state):
    """Preserve exact IDs within a version, including instance keys and formula references."""
    return {key: state[key] for key in ("dashboard_id", "dashboard_name", "version", "subject",
                                         "metadata", "schema", "units", "controls", "catalog", "formulas")}


def comparable(value):
    if isinstance(value, list):
        return [comparable(v) for v in value]
    if isinstance(value, dict):
        return {key: ("<task>" if key == "preFilterTaskId" and re.fullmatch(r"[\d,;]+", str(v or ""))
                      else comparable(v)) for key, v in value.items()}
    return value


def check_inventory(state):
    schema = state["schema"]
    components = extract_component_units(schema)
    bindings = [obj["settings"]["unitId"] for obj in _walk_dicts(schema["componentsTree"])
                if isinstance(obj.get("settings"), dict) and obj["settings"].get("unitId")]
    require(len(bindings) == len(components) == len(state["units"])
            and set(bindings) == state["units"].keys(), "Duplicated or missing component binding.")
    nodes = [item["id"] for item in _walk_dicts(schema["componentsTree"])
             if "componentName" in item and "props" in item or item.get("type") == "JSSlot"]
    require(len(nodes) == len(set(nodes)) and all(isinstance(i, str) for i in nodes),
            "Duplicate or numeric node identity.")
    for item in components:
        require(item["component_type"] == state["units"][item["unit_id"]]["unitType"], "Unit type mismatch.")
    profile = state["profile"]
    require(profile["dashboard_id"] == state["dashboard_id"] and profile["version_id"] == state["version"]
            and profile["dashboard_name"] == state["dashboard_name"] and profile["domain"] == "qingcheng"
            and {c["unit_id"] for c in profile["components"] if c.get("unit_id")} == state["units"].keys(),
            "Profile and direct inventory disagree.")


def metric_equal(key, left, right):
    if key in COUNTS:
        return exact_count(left) == exact_count(right)
    return abs(left - right) <= Decimal("0.000001")


def read_values(request, unit, filters, *, draft, allow_empty=False):
    """Bounded native value read. Retain only dimensions and raw server totals."""
    fields = unit["unitDimensionList"] + unit["unitMeasureList"]
    dims = [checked_id(f["fieldId"]) for f in unit["unitDimensionList"]]
    metrics = [checked_id(f["fieldId"]) for f in unit["unitMeasureList"]]
    ids = dims + metrics
    require(len(set(ids)) == len(ids), "Duplicate value columns.")
    uid = unit["unitId"]
    rows, seen, totals = [], set(), None
    for page in range(1, 101):
        value = request(uid, filters, draft, page)
        require(value.get("unitId") == uid and value.get("errorCode") in (None, 0)
                and not value.get("error"), "Native value request failed.")
        titles = value["title"]
        require([checked_id(t["paramId"]) for t in titles] == ids
                and [t["name"] for t in titles] == [f["showName"] for f in fields], "Value columns or aliases drifted.")
        data = value["data"]
        more = value.get("hasMore")
        require(type(more) is bool and isinstance(data, list) and len(data) <= 200
                and (data or (allow_empty and page == 1 and not more)), "Empty or incomplete pagination.")
        if not data:
            return None
        total = value["totalData"]
        current = {key: numeric(total[key]) for key in metrics}
        for key in COUNTS & current.keys():
            exact_count(current[key])
        require(totals is None or current == totals, "Server total drift during pagination.")
        totals = current
        for row in data:
            require(set(ids) <= row.keys(), "Missing native value cell.")
            raw_values = {key: _cell_value(row[key]) for key in dims}
            require(
                all(
                    v is None or (isinstance(v, (int, str)) and not isinstance(v, bool))
                    for v in raw_values.values()
                ),
                "Null or malformed dimension value.",
            )
            values = {key: ("" if v is None else v) for key, v in raw_values.items()}
            key = sha(list(values.values()))
            require(key not in seen, "Duplicate dimension key.")
            seen.add(key)
            rows.append(values)
            for field_id in metrics:
                number = numeric(row[field_id])
                if field_id in COUNTS:
                    exact_count(number)
        if not more:
            collapsed_dims = dims[1:] if (unit.get("format") or {}).get("isOpen") == 0 else []
            return dict(rows=rows, totals=totals, pages=page, dimension_ids=dims,
                        collapsed_dimension_ids=collapsed_dims)
    raise UsageError("Value read exceeded 100 pages.")


def summary(result):
    return dict(pages=result["pages"], rows=len(result["rows"]), dimension_sha256=sha(result["rows"]),
                total_sha256=sha({k: str(v) for k, v in result["totals"].items()}),
                leads=exact_count(result["totals"][LEADS]))


def witness(result, field, selected):
    allowed = ("", selected) if field in result.get("collapsed_dimension_ids", ()) else (selected,)
    require(field in result["dimension_ids"] and all(row[field] in allowed for row in result["rows"]),
            "Filter witness includes unrelated rows.")


def check_samples(samples, state, added=()):
    ids = board_ids(state)
    controls = leaves(state["units"][relation_id(state)], state["subject"], [ids[-1], *ids[:4], *added])
    require(len(samples) == 7, "Seven pinned filter samples are required.")
    for sample, leaf, (_, fid, name, _) in zip(samples, controls, FILTERS, strict=True):
        require(sample["field_id"] == fid and sample["field_name"] == name
                and sample["filter_id"] == leaf["unitId"]
                and isinstance(sample["value"], str) and sample["value"].strip(), "Filter sample drift.")


def verify_values(request, options, state, samples, ids, payload):
    """Eight complete groups. Compare all 24 server totals to the contemporaneous reference."""
    unit_ids(ids)
    old = board_ids(state)
    base = old[0]
    units = state["units"]
    metrics = measure_ids(state)
    draft = state["version"] == "draft"
    witnesses = {"695196": old[4], "695197": old[1], "714349": old[3], "695195": base}
    check_samples(samples, state, ids)
    checks, unfiltered = [], {}
    clear_qici = dict(payload(samples[0]), filterValue=[])
    for index, sample in enumerate([None, *samples]):
        if sample is None:
            filters = [clear_qici]
        elif sample["field_id"] == "695192":
            filters = [payload(sample)]
        else:
            filters = [clear_qici, payload(sample)]
        fid = sample["field_id"] if sample else None
        if sample:
            require(fid == FILTERS[index - 1][1] and sample["value"] in options(sample["filter_id"], draft),
                    "The selected filter option is unavailable.")
        results = {uid: read_values(request, units[uid], filters, draft=draft) for uid in [base, *ids]}
        reference = results[base]["totals"]
        comparisons = {}
        for uid, result in results.items():
            leads = exact_count(result["totals"][LEADS])
            if not sample:
                unfiltered[uid] = leads
                require(leads > 0, "Unfiltered leads must be positive.")
            else:
                require(0 < leads < unfiltered[uid], "No strict filtered subset or dynamic default interference.")
                if fid in result["dimension_ids"]:
                    witness(result, fid, sample["value"])
            if uid != base:
                comparisons[uid] = {k: metric_equal(k, result["totals"][k], reference[k]) for k in metrics}
                require(all(comparisons[uid].values()), "Server metric totals disagree.")
        evidence = None
        if fid in witnesses:
            uid = witnesses[fid]
            result = results[uid] if uid in results else read_values(request, units[uid], filters, draft=draft)
            witness(result, fid, sample["value"])
            require(metric_equal(LEADS, result["totals"][LEADS], reference[LEADS]), "Witness total mismatch.")
            evidence = dict(unit_id=uid, **summary(result))
        checks.append(dict(field_id=fid, filter_sha256=sha(filters), witness=evidence, comparisons=comparisons,
                           results={uid: summary(result) for uid, result in results.items()}))
    return checks
