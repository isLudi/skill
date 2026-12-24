"""Fixed board, formula and consumer contracts for the Qingcheng rate changes."""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass

from .pivot_ratio_fields import require


OWNER = "lvshuai01"
DOMAIN = "qingcheng"
OLD_TITLE = "破蛋率"
NEW_TITLE = "出单率"
ADVISOR_EXPRESSION = "if(sum(${advisor_negative_income_rows})>0,null,ifnull(1.0*count(DISTINCT ${advisor_positive_revenue_key})/nullif(count(DISTINCT ${advisor_identity_key}),0),0))"
TEAM_EXPRESSION = "ifnull(sum(${podan_4})/sum(${emye_c}),0)"
FORMULA_ID = re.compile(r"customized_\d+")
FIELD_GROUPS = ("unitDimensionList", "unitColumnDimensionList", "unitMeasureList",
                "unitAideMeasureList", "unitFilterList")


@dataclass(frozen=True)
class Consumer:
    unit_id: str
    component_id: str
    name: str


@dataclass(frozen=True)
class Rate:
    formula_id: str
    model_id: int
    subject_id: int
    column_name: str
    expression: str
    title: str
    consumers: tuple[Consumer, ...]
    new_expression: str | None = None
    new_column_name: str | None = None
    new_title: str | None = None


@dataclass(frozen=True)
class Target:
    operation: str
    key: str
    dashboard_id: str
    dashboard_name: str
    rates: tuple[Rate, ...]


OPS = Target(
    "update_qingcheng_ops_advisor_rate", "ops",
    "dashboard_4019042032853901313", "青橙运营侧看板",
    (Rate(
        "customized_1051261872728870913", 2460, 221356, OLD_TITLE,
        "ifnull(sum(${podan})/sum(${v_lead}),0)", OLD_TITLE,
        (
            Consumer("unit_4019366832708866049", "node_ocmseenu7f1i", "部门"),
            Consumer("unit_4019293188301139968", "node_ocmseenu7fd", "小组"),
            Consumer("unit_4019383514155167745", "node_ocmsem5jse7", "团队顾问"),
            Consumer("unit_4019391769390014465", "node_ocmsem5jse9", "年级"),
            Consumer("unit_4026286046721392643", "node_ocmslf3yk14", "转化渠道汇总"),
            Consumer("unit_4019379753810636801", "node_ocmsem5jse6", "私域"),
            Consumer("unit_4019413773031190528", "node_ocmsengva61", "公域"),
            Consumer("unit_4019414176620449792", "node_ocmsengva62", "图书"),
            Consumer("unit_4019414443730329601", "node_ocmsengva68", "抖音"),
        ),
        new_expression=ADVISOR_EXPRESSION, new_column_name=NEW_TITLE, new_title=NEW_TITLE,
    ),),
)

SEC = Target(
    "align_qingcheng_sec_3791_call_rate", "sec",
    "dashboard_4007415299481022465", "SEC线索析出及转化结果",
    (Rate(
        "customized_1054043170159878145", 3791, 223791, "沟通率",
        "ifnull(sum(${call_status})/sum(${zong_call_ci}),0)", "接通率",
        (
            Consumer("unit_4211747822533111809", "node_c5059f2b4b724150", "一级渠道整体"),
            Consumer("unit_4211752536156672001", "node_06e489f656afbc3b", "二级渠道整体"),
            Consumer("unit_4211752595732566016", "node_84fe5d7bfb5b07c9", "伙伴数据"),
        ),
        new_expression="ifnull(sum(${call_status})/sum(${v_lead}),0)",
    ),),
)

CONVERSION = Target(
    "rename_qingcheng_order_rate_titles", "conversion",
    "dashboard_3885764906392891392", "转化数据看板",
    (Rate(
        "customized_1049690031219212288", 2460, 220105, OLD_TITLE,
        ADVISOR_EXPRESSION, OLD_TITLE,
        (
            Consumer("unit_3885802565373767680", "node_ocmoqwto596", "渠道-总"),
            Consumer("unit_3885799917415424001", "node_ocmoqwto595", "部门-总"),
            Consumer("unit_3916477914471084040", "node_ocmpl68wj33", "渠道-大组"),
            Consumer("unit_3885804389298036736", "node_ocmoqwto59b", "一级渠道-年级"),
            Consumer("unit_3885807778524864512", "node_ocmoqwto59c", "一级渠道-主管"),
            Consumer("unit_3885809281027678208", "node_ocmoqwto59d", "一级渠道-年级_副本_副本"),
            Consumer("unit_3885812440113995776", "node_ocmoqwto59h", "二级渠道-年级"),
            Consumer("unit_3885812858531909632", "node_ocmoqwto59i", "二级渠道-主管"),
            Consumer("unit_4169552851811827723", "node_ocmwinlb532", "APP渠道"),
        ),
        new_title=NEW_TITLE,
    ),),
)

TEAM = Target(
    CONVERSION.operation, "team_completion",
    "dashboard_3872626876332130305", "团队转化完成度-青橙",
    (
        Rate(
            "customized_1028247710998163456", 2680, 204423, "破蛋率-退4",
            TEAM_EXPRESSION, OLD_TITLE,
            (
                Consumer("unit_3884268636652077057", "node_ocmoprqx1n1", "小组-期_退4"),
                Consumer("unit_3884652049659666436", "node_ocmopt186p1", "大组-期_退4"),
                Consumer("unit_3884652097619013635", "node_ocmopt186p2", "学部-期_退4"),
            ),
            new_title=NEW_TITLE,
        ),
        Rate(
            "customized_1028247707055517696", 2677, 204422, "破蛋率-退4",
            TEAM_EXPRESSION, OLD_TITLE,
            (
                Consumer("unit_3872631539138375680", "node_ocmoprqx1n3", "小组-月"),
                Consumer("unit_3884667936917241860", "node_ocmopt1cz41", "大组-月"),
                Consumer("unit_3884668794603847684", "node_ocmopt1cz42", "学部-月"),
            ),
            new_title=NEW_TITLE,
        ),
    ),
)
TITLE_TARGETS = {target.key: target for target in (CONVERSION, TEAM)}


def physical_dependencies(fields: list[dict], expression: str, *, model_id: int) -> list[dict]:
    """Resolve placeholders against one exact subject, preserving expression order."""
    names = list(dict.fromkeys(re.findall(r"\$\{(\w+)\}", expression)))
    require(names, "A rate formula needs reviewed physical dependencies.")
    dependencies = []
    for name in names:
        matches = [field for field in fields if field["title"] == name]
        require(len(matches) == 1, f"No unique physical field {name} in the model subject.")
        field = matches[0]
        key = str(field["key"])
        org_type = 2 if name in ("advisor_positive_revenue_key", "advisor_identity_key") else 1
        # The reviewed monthly team tree exposes this numeric field as a dimension.
        change_type = 2 if model_id == 2677 and name == "podan_4" else org_type
        require(key.isdigit() and sum(str(f["key"]) == key for f in fields) == 1
                and field["org_param_type"] == field["data_type"] == org_type
                and field["change_param_type"] == change_type
                and field["is_choice"] is True and field["is_aggregation"] is (change_type == 1),
                f"Physical field {name} has an unexpected identity or type.")
        dependencies.append({"paramId": key, "orgParamType": org_type, "needBoundaryValue": False})
    require(len({d["paramId"] for d in dependencies}) == len(dependencies),
            "Two formula placeholders resolve to the same field.")
    return dependencies


def formula_after(rate: Rate, before: dict, fields: list[dict]) -> dict:
    require(before["columnKey"] == rate.formula_id and before["subjectId"] == rate.subject_id
            and before["columnName"] == rate.column_name and before["dataType"] == 1
            and before["formula"] == rate.expression
            and before["dependencyIndicators"] == physical_dependencies(fields, rate.expression, model_id=rate.model_id),
            f"Formula identity, expression or ordered dependencies drifted: {rate.formula_id}")
    after = copy.deepcopy(before)
    if rate.new_expression is not None:
        after["formula"] = rate.new_expression
        after["dependencyIndicators"] = physical_dependencies(fields, rate.new_expression, model_id=rate.model_id)
    if rate.new_column_name is not None:
        after["columnName"] = rate.new_column_name
    return after


def rate_field(unit: dict, formula_id: str, title: str) -> dict:
    matches = [(group, field) for group in FIELD_GROUPS for field in unit.get(group) or []
               if field.get("fieldId") == formula_id]
    require(len(matches) == 1 and matches[0][0] == "unitMeasureList",
            f"The rate must be one existing measure: {unit.get('unitId')}")
    field = matches[0][1]
    fmt = field.get("format") or {}
    require(field.get("showName") == title and fmt.get("orgParamType") == 4
            and fmt.get("dataType") == 1 and fmt.get("numberType") == 2,
            f"Unexpected rate title, role or percentage format: {unit.get('unitId')}")
    return field


def unit_after(unit: dict, rate: Rate) -> dict:
    """Change the alias at its existing position, including its native display order."""
    result = copy.deepcopy(unit)
    selected = rate_field(result, rate.formula_id, rate.title)
    if rate.new_title is None:
        return result
    names = [f["showName"] for f in result["unitMeasureList"]]
    fmt = result["format"]
    ordered_names = fmt.get("fieldMeasureNameSortList")
    require(isinstance(ordered_names, list) and len(names) == len(set(names))
            and len(ordered_names) == len(names) and set(ordered_names) == set(names)
            and rate.new_title not in names,
            f"Ambiguous measure name or display order: {unit['unitId']}")
    require(all(not fmt.get(k) for k in ("displayList", "switchGroups", "switchOrderList",
                                         "labelSelectList", "funnelConvertRateList")),
            f"Additional display-name bindings require review: {unit['unitId']}")
    selected["showName"] = rate.new_title
    ordered_names[ordered_names.index(rate.title)] = rate.new_title
    # The native sort list is the reviewed name-indexed display setting. Stop if
    # another exact name reference would be left behind in the unit format.
    require(json.dumps(rate.title, ensure_ascii=False) not in json.dumps(fmt, ensure_ascii=False),
            f"Unexpected additional rate-title reference: {unit['unitId']}")
    return result


def consumer_bindings(target: Target, rate: Rate, units: dict, profile: dict) -> None:
    expected = {c.unit_id for c in rate.consumers}
    actual = {uid for uid, unit in units.items()
              if rate.formula_id in FORMULA_ID.findall(json.dumps(unit, ensure_ascii=False))}
    require(actual == expected, f"Shared formula consumer set differs: {rate.formula_id}")
    formulas = [f for f in profile["formulas"] if f["formula_id"] == rate.formula_id]
    require(len(formulas) == 1 and formulas[0]["shared"] is True
            and set(formulas[0]["component_ids"]) == {c.component_id for c in rate.consumers}
            and formulas[0]["name"] == rate.column_name and formulas[0]["expression"] == rate.expression,
            f"Shared formula profile differs: {rate.formula_id}")
    for consumer in rate.consumers:
        unit = units[consumer.unit_id]
        component = [c for c in profile["components"] if c["unit_id"] == consumer.unit_id]
        require(len(component) == 1 and component[0]["component_id"] == consumer.component_id
                and component[0]["component_type"] == "u_pivot"
                and unit["unitId"] == consumer.unit_id and unit["unitType"] == "u_pivot"
                and unit["unitName"] == consumer.name and unit["modelId"] == rate.model_id
                and unit["dashboardModel"] == {
                    "dashboardId": target.dashboard_id, "applicationModelId": rate.model_id,
                    "subjectId": rate.subject_id, "modelType": 2,
                }, f"Pivot, component, model or subject identity differs: {consumer.unit_id}")
        rate_field(unit, rate.formula_id, rate.title)
        metrics = [f for f in component[0]["fields"]["metrics"] if f["field_id"] == rate.formula_id]
        require(len(metrics) == 1 and metrics[0]["display_name"] == rate.title
                and metrics[0]["business_name"] == rate.column_name
                and metrics[0]["role"] == "custom_measure",
                f"Profile measure binding differs: {consumer.unit_id}")


def reviewed_changes(target: Target, units: dict, profile: dict, catalogs: dict, formulas: dict) -> tuple[dict, dict]:
    proposed_formulas, proposed_units = {}, {}
    require(profile["domain"] == DOMAIN and profile["dashboard_id"] == target.dashboard_id
            and profile["dashboard_name"] == target.dashboard_name and profile["version_id"] == "draft",
            "The complete draft profile must belong to the registered board.")
    for rate in target.rates:
        require(rate.formula_id in formulas and rate.subject_id in catalogs,
                f"Reviewed formula or draft subject is absent: {rate.formula_id}")
        consumer_bindings(target, rate, units, profile)
        fields = catalogs[rate.subject_id]
        new = formula_after(rate, formulas[rate.formula_id], fields)
        if new["columnName"] != rate.column_name:
            require(not any(f["title"] == new["columnName"] for f in fields),
                    "The new custom column name already exists in the subject.")
        require(not any(str(d["paramId"]) == rate.formula_id
                        for f in formulas.values() for d in f["dependencyIndicators"]),
                f"Another calculation depends on the selected formula: {rate.formula_id}")
        proposed_formulas[rate.formula_id] = new
        for c in rate.consumers:
            proposed_units[c.unit_id] = unit_after(units[c.unit_id], rate)
    return proposed_formulas, proposed_units
