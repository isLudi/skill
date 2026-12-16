"""Pure, exact-scope contract for the Qingcheng operations course pivot.

Physical identifiers are strings, including identifiers above 2**53.  This
module has no network or write entry point and does not extend generic P4B.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
import re
from typing import Any

from _shared.errors import UsageError
from .dashboard_change import canonical_sha256
from .dashboard_write_adapters import find_component_node
from .pivot_ratio_fields import require
from .pivot_rebind import _cell_value

OPERATION = "append_qingcheng_ops_course_pivot_draft"
ADAPTER = "read_dashboard.commands.qingcheng_ops_course_pivot.cmd_qingcheng_course_pivot"
PLAN_TYPE = "QingchengOpsCoursePivotPlan"
RECEIPT_TYPE = "QingchengOpsCoursePivotDraftReceipt"
BOARD = "dashboard_4019042032853901313"
BOARD_NAME = "青橙运营侧看板"
RELATION = "public_filter_relation_4019550535730110464"
REFERENCE = "unit_4026286046721392643"
RECEIVING_ID = "customized_1049348965701046272"
OWNER = "lvshuai01"
TITLE = "分课程转化数据"
FOLDER = "menu_dashboard_3994311069518958593"
FOLDER_NAME = "P4C看板构建沙箱"
FOLDER_PATH = "通用/H业务线/市场部/市场顾问部/青橙项目部/P4C看板构建沙箱"
QINGCHENG_FOLDER = "menu_dashboard_3733927286941265921"
QINGCHENG_FOLDER_NAME = "青橙项目部"
QINGCHENG_FOLDER_PATH = "通用/H业务线/市场部/市场顾问部/青橙项目部"
ALLOWED_BOOTSTRAP_FOLDERS = {
    FOLDER: (FOLDER_NAME, FOLDER_PATH),
    QINGCHENG_FOLDER: (QINGCHENG_FOLDER_NAME, QINGCHENG_FOLDER_PATH),
}
OLD_RECEIVING = "count(DISTINCT ${legacy_receiving_key}) - 1"
NEW_RECEIVING = "count(DISTINCT ${receiving_advisor_period_key})"
ORIGINAL_TARGETS = (
    "unit_4019366832708866049", "unit_4019293188301139968", "unit_4019383514155167745",
    "unit_4019391769390014465", REFERENCE, "unit_4019379753810636801",
    "unit_4019413773031190528", "unit_4019414176620449792", "unit_4019414443730329601",
)
# All forty physical fields in the supplied, inspected 219969 field catalog.
DIMENSIONS = {
    "channel_map_2": "374753", "xiaozu": "388420", "qici": "408276", "grade_1": "408277",
    "employee_email_name": "408278", "virtual_direct_leader_email_name": "408279",
    "channel_1": "408280", "dept_2": "408282", "dazu": "439812", "jingli": "439813",
    "jieliang": "466955", "merge_root_lead_ids": "599851", "rule_name": "657857",
    "legacy_receiving_key": "658245", "advisor_identity_key": "664153",
    "advisor_positive_revenue_key": "664154", "receiving_advisor_period_key": "694539",
}
MEASURES = {
    "v_lead": "8626071195052032", "pay_user": "8626071195052033", "p_pay_user": "8626071195052034",
    "pay_sub": "8626071195052035", "p_pay_sub": "8626071195052036", "income": "8626071195052037",
    "refund": "8626071195052038", "promit": "8626071195052039", "p_income": "8626071195052040",
    "refund_user": "8626071195052041", "podan": "8626071195052042", "sc": "8626071195052043",
    "cost_lead": "8626071195052044", "merge_valid_lead_count": "9480955878074368",
    "merge_root_lead_count": "9480955878074369", "advisor_negative_income_rows": "9853622645581824",
    "class_income": "9928018101037056", "class_refund": "9928018101037057",
    "class_promit": "9928018101037058", "one_on_one_income": "9928018101037059",
    "one_on_one_refund": "9928018101037060", "one_on_one_promit": "9928018101037061",
    "one_on_one_pay_user": "9928018101037062",
}
PHYSICAL = {**DIMENSIONS, **MEASURES}
ROWS = (("qici", "期次"), ("channel_1", "一级渠道"), ("channel_map_2", "二级渠道"), ("grade_1", "年级"))
FILTERS = (("qici", "期次"), ("xiaozu", "小组"), ("grade_1", "年级"), ("dazu", "大组"))
NEW_FORMULAS = {
    "班课退费率": ("ifnull(sum(${class_refund})/sum(${class_income}),0)", ("class_refund", "class_income")),
    "一对一客单价": ("ifnull(sum(${one_on_one_promit})/sum(${one_on_one_pay_user}),0)", ("one_on_one_promit", "one_on_one_pay_user")),
}
# (physical name or shared formula name, display name, numberType, decimalPlaces)
COLUMNS = (
    ("class_income", "班课营收", 1, 2), ("class_refund", "班课退费", 1, 2),
    ("class_promit", "班课净收", 1, 2), ("班课退费率", "班课退费率", 2, 2),
    ("one_on_one_income", "一对一营收", 1, 2), ("one_on_one_refund", "一对一退费", 1, 2),
    ("one_on_one_pay_user", "一对一报名人数", 1, 0), ("一对一客单价", "一对一客单价", 1, 2),
    ("income", "总营收", 1, 2), ("refund", "总退费", 1, 2), ("promit", "总净收", 1, 2),
    ("退费率", "退费率", 2, 2), ("人效", "综合人效", 1, 2), ("综合单效", "综合单效", 1, 2),
)
SHARED = ("income", "refund", "promit", "退费率", "人效", "综合单效")
FIELD_GROUPS = ("unitDimensionList", "unitColumnDimensionList", "unitMeasureList", "unitAideMeasureList", "unitFilterList")


@dataclass(frozen=True)
class CoursePivotScope:
    dashboard_id: str = BOARD
    dashboard_name: str = BOARD_NAME
    relation_id: str = RELATION
    reference_unit_id: str = REFERENCE
    subject_id: int = 219969
    domain: str = "qingcheng"
    owner: str = OWNER
    model_id: int = 2460
    sandbox: bool = False

    def validate(self) -> None:
        require(type(self.sandbox) is bool and self.domain == "qingcheng" and self.owner == OWNER and type(self.model_id) is int
                and self.model_id == 2460 and type(self.subject_id) is int and self.subject_id > 0,
                "Only the exact Qingcheng owner and model 2460 are supported.")
        require(isinstance(self.dashboard_id, str) and re.fullmatch(r"dashboard_\d+", self.dashboard_id)
                and re.fullmatch(r"public_filter_relation_\d+", self.relation_id)
                and re.fullmatch(r"unit_\d+", self.reference_unit_id), "Stable dashboard, relation and pivot IDs are required.")
        if self.sandbox:
            require(self.dashboard_id != BOARD and self.subject_id != 219969
                    and sandbox_name(self.dashboard_name), "Use an isolated, explicitly named sandbox and subject.")
        else:
            require(asdict(self) == asdict(CoursePivotScope()), "The production scope is hard-bound to the operations board.")


def sandbox_name(name: Any) -> bool:
    return isinstance(name, str) and bool(name.strip()) and not re.search(r"[<>\x00-\x1f]", name) and any(
        marker in name.casefold() for marker in ("沙箱", "测试", "p4b", "p4c")
    )


def checked_id(value: Any) -> str:
    require(isinstance(value, str) and re.fullmatch(r"(?:customized_)?\d+", value),
            "Field IDs must remain literal strings; numeric/rounded identifiers are rejected.")
    return value


def dependencies(names: tuple[str, ...], org_type: int = 1) -> list[dict]:
    return [{"paramId": checked_id(PHYSICAL[name]), "orgParamType": org_type, "needBoundaryValue": False} for name in names]


def formula_definition(name: str, subject_id: int) -> dict:
    expression, inputs = NEW_FORMULAS[name]
    return {"subjectId": subject_id, "columnKey": None, "columnName": name, "columnDesc": "", "dataType": 1,
            "formula": expression, "dependencyIndicators": dependencies(inputs), "globalFilterSpecialConfig": []}


def assert_formula(actual: dict, expected: dict, field_id: str) -> None:
    checked_id(field_id)
    # Deliberately ordered. Do not use the generic ratio helper's sorted deps.
    require(all(isinstance(d.get("paramId"), str) for d in actual.get("dependencyIndicators", [])),
            "Formula dependencies must use strings.")
    for key, value in {**expected, "columnKey": field_id}.items():
        require(actual.get(key, [] if key == "globalFilterSpecialConfig" else None) == value,
                f"Exact formula readback mismatch: {expected['columnName']} / {key}.")


def receiving_definition(before: dict) -> dict:
    require(before.get("formula") == OLD_RECEIVING
            and before.get("dependencyIndicators") == dependencies(("legacy_receiving_key",), 2),
            "The receiving baseline must be the exact legacy-key minus-one formula.")
    return {**deepcopy(before), "formula": NEW_RECEIVING,
            "dependencyIndicators": dependencies(("receiving_advisor_period_key",), 2)}


def validate_physical_fields(fields: list[dict]) -> None:
    require(len({row.get("key") for row in fields}) == len(fields), "The field catalog contains duplicate IDs.")
    physical = [row for row in fields if row.get("org_param_type") in (1, 2)]
    require(len(physical) == 40, "Model 2460 must expose exactly the reviewed forty physical fields.")
    for name, field_id in PHYSICAL.items():
        matches = [row for row in fields if row.get("title") == name]
        kind = 2 if name in DIMENSIONS else 1
        require(len(matches) == 1 and checked_id(matches[0].get("key")) == field_id
                and matches[0].get("org_param_type") == matches[0].get("change_param_type") == kind
                and matches[0].get("data_type") == kind and matches[0].get("is_choice") is True,
                f"Physical field identity/type drift: {name}.")


def filter_leaves(detail: dict) -> list[dict]:
    wrappers = detail.get("unitList")
    require(detail.get("unitType") == "public_filter_relation" and isinstance(wrappers, list) and len(wrappers) == 4,
            "Expected one four-wrapper public filter relation.")
    leaves = []
    for wrapper in wrappers:
        require(wrapper.get("unitType") == "public_filter_relation" and len(wrapper.get("unitList", [])) == 1,
                "Each public filter wrapper must contain exactly one leaf.")
        leaf = wrapper["unitList"][0]
        require(re.fullmatch(r"public_filter_\d+", str(leaf.get("unitId") or "")), "Invalid leaf filter identity.")
        leaves.append(leaf)
    require([leaf.get("unitName") for leaf in leaves] == [label for _, label in FILTERS]
            and len({leaf["unitId"] for leaf in leaves}) == 4, "The four ordered filter leaf identities differ.")
    return leaves


def target_arrays(leaf: dict) -> tuple[list, ...]:
    relation = leaf.get("relationUnit") or {}
    params = relation.get("filterUnitParamList") or []
    require(len(params) == 1, "Expected one model/field binding per filter leaf.")
    fmt = leaf.get("format") or {}
    arrays_list = [relation.get("dashboardUnitList"), params[0].get("unitIdList"), fmt.get("dashboardUnitList")]
    fmt_params = fmt.get("filterUnitParamList")
    if fmt_params is not None:
        require(isinstance(fmt_params, list) and len(fmt_params) == 1, "Expected one format filterUnitParamList binding per filter leaf.")
        arrays_list.append(fmt_params[0].get("unitIdList"))
    arrays = tuple(arrays_list)
    require(all(isinstance(a, list) and all(isinstance(x, str) and re.fullmatch(r"unit_\d+", x) for x in a)
                and len(a) == len(set(a)) for a in arrays) and all(a == arrays[0] for a in arrays[1:]),
            "All ordered public-filter target arrays must agree.")
    return arrays


def validate_filters(detail: dict, scope: CoursePivotScope, targets: list[str]) -> None:
    require(detail.get("unitId") == scope.relation_id, "Public filter relation identity drift.")
    for leaf, (name, _) in zip(filter_leaves(detail), FILTERS):
        require(target_arrays(leaf)[0] == targets, "Public filter targets drifted from the exact plan baseline.")
        param = leaf["relationUnit"]["filterUnitParamList"][0]
        require(param.get("fieldId") == DIMENSIONS[name] and param.get("modelId") == 2460
                and param.get("subjectId") == scope.subject_id and param.get("fieldType") == 2,
                "Public filter field or subject binding drift.")


def append_filter_targets(detail: dict, scope: CoursePivotScope, targets: list[str], unit_id: str) -> dict:
    validate_filters(detail, scope, targets)
    require(re.fullmatch(r"unit_\d+", unit_id) and unit_id not in targets, "The new pivot must be absent from old targets.")
    result = deepcopy(detail)
    for leaf in filter_leaves(result):
        for array in target_arrays(leaf):
            array.append(unit_id)
    validate_filters(result, scope, [*targets, unit_id])
    return result


def root_grid(schema: dict) -> dict:
    roots = schema.get("componentsTree") or []
    require(len(roots) == 1 and roots[0].get("componentName") == "Page", "Expected one Page root.")
    grids = [x for x in roots[0].get("children", []) if x.get("componentName") == "RootContentNew"]
    require(len(grids) == 1 and grids[0].get("props", {}).get("layoutMode") == "magnetic", "Expected one top-level magnetic grid.")
    grid = grids[0]
    children = [node["id"] for node in grid.get("children", [])]
    slots = grid.get("props", {}).get("layout")
    require(isinstance(slots, list) and len(children) == len(set(children))
            and sorted(children) == sorted(str(x.get("i", "")).removeprefix(".$") for x in slots),
            "Top-level child and layout identities must be one-to-one.")
    for item in slots:
        require(all(type(item.get(k)) is int for k in ("x", "y", "w", "h"))
                and item["x"] >= 0 and item["y"] >= 0 and item["w"] > 0 and item["h"] > 0
                and item["x"] + item["w"] <= 24, "Invalid top-level grid bounds.")
    return grid


def bottom_layout(schema: dict, node_id: str, *, production: bool) -> dict:
    grid = root_grid(schema)
    bottom = max((item["y"] + item["h"] for item in grid["props"]["layout"]), default=0)
    require(not production or bottom == 161, "The production bottom must remain y=161.")
    require(node_id not in [x["id"] for x in grid["children"]], "The deterministic new node already exists.")
    return {"i": ".$" + node_id, "x": 0, "y": bottom, "w": 20, "h": 36, "minH": 5, "static": False}


def build_pivot(reference: dict, scope: CoursePivotScope, formula_ids: dict[str, str]) -> dict:
    scope.validate()
    require(reference.get("unitType") == "u_pivot" and reference.get("modelId") == 2460
            and not reference.get("unitColumnDimensionList") and not reference.get("unitFilterList"),
            "The native reference must be a model 2460 row pivot without local filters.")
    result = {k: deepcopy(reference[k]) for k in ("description", "mergeSwitch", "cashMin", "clientType", "modelName") if k in reference}
    result.update(unitName=TITLE, unitType="u_pivot", modelId=2460,
                  dashboardModel={"applicationModelId": 2460, "dashboardId": scope.dashboard_id, "subjectId": scope.subject_id, "modelType": 2},
                  unitColumnDimensionList=[], unitAideMeasureList=[], unitFilterList=[])
    result["unitDimensionList"] = []
    for index, (name, label) in enumerate(ROWS):
        matches = [x for x in reference.get("unitDimensionList", []) if x.get("fieldId") == DIMENSIONS[name]]
        require(len(matches) == 1, "Reference is missing a unique reviewed row dimension.")
        field = deepcopy(matches[0])
        field.pop("uniqueKeyWithTimeStamp", None)
        field.update(fieldId=checked_id(DIMENSIONS[name]), showName=label, sortValue="desc" if index == 0 else "")
        result["unitDimensionList"].append(field)
    result["unitMeasureList"] = []
    for name, label, number_type, decimals in COLUMNS:
        calculated = name not in MEASURES
        field_id = checked_id(formula_ids[name] if calculated else MEASURES[name])
        fmt = {"measureType": "main", "dataType": 1, "numberType": number_type, "decimalPlaces": decimals,
               "isAggregation": not calculated, "changeParamType": 4 if calculated else 1,
               "orgParamType": 4 if calculated else 1, "filterType": ["aggregationFilter" if calculated else "detailFilter"]}
        if not calculated:
            fmt["definition"] = [{"label": "sum", "type": 3, "functionParams": [{"label": field_id, "type": 1}]}]
        result["unitMeasureList"].append({"fieldId": field_id, "fieldType": 1, "showName": label, "frontRender": 0, "format": fmt})
    fmt = deepcopy(reference.get("format") or {})
    fmt.update(fieldMeasureNameSortList=[x[1] for x in COLUMNS], switchGroups=[], displayList=[], switchOrderList=[],
               labelSelectList=[], funnelConvertRateList=[], isTotal=1)
    result["format"] = fmt
    return result


def pivot_projection(unit: dict) -> dict:
    return {"unitName": unit.get("unitName"), "unitType": unit.get("unitType"), "modelId": unit.get("modelId"),
            "dashboardModel": unit.get("dashboardModel"),
            **{key: [{k: deepcopy(v) for k, v in row.items() if k != "uniqueKeyWithTimeStamp"} for row in unit.get(key, [])] for key in FIELD_GROUPS},
            "format": unit.get("format")}


def assert_pivot(actual: dict, expected: dict, unit_id: str) -> None:
    require(actual.get("unitId") == unit_id and pivot_projection(actual) == pivot_projection(expected),
            "The new native pivot readback differs in subject, ordered columns, aliases or formats.")
    for key in FIELD_GROUPS:
        for row in actual.get(key, []):
            checked_id(row.get("fieldId"))


def append_schema(schema: dict, reference_node_id: str, node_id: str, unit_id: str, layout: dict) -> dict:
    result = deepcopy(schema)
    grid = root_grid(result)
    node = deepcopy(find_component_node(result, reference_node_id))
    require(node.get("componentName") == "PivotTable", "Reference canvas node is not a native PivotTable.")
    node["id"] = node_id
    settings = node.setdefault("props", {}).setdefault("settings", {})
    settings.update(unitId=unit_id, componentType="u_pivot", componentName=TITLE, isShowComponentName=True, filterConfigList=[])
    grid["children"].append(node)
    grid["props"]["layout"].append(deepcopy(layout))
    return result


def numeric(value: Any) -> Decimal:
    try:
        result = Decimal(str(_cell_value(value)))
    except (InvalidOperation, ValueError, TypeError):
        raise UsageError("Native pivot returned a null or nonnumeric measure.") from None
    require(result.is_finite(), "Native pivot returned a nonfinite measure.")
    return result


def check_course_arithmetic(row: dict[str, Decimal]) -> None:
    def close(left: Decimal, right: Decimal, tolerance: str) -> bool:
        return abs(left - right) <= Decimal(tolerance)
    require(close(row["班课净收"], row["班课营收"] - row["班课退费"], "0.01"), "Class net revenue reconciliation failed.")
    class_rate = row["班课退费"] / row["班课营收"] if row["班课营收"] else Decimal(0)
    price = (row["一对一营收"] - row["一对一退费"]) / row["一对一报名人数"] if row["一对一报名人数"] else Decimal(0)
    require(close(row["班课退费率"], class_rate, "0.00000001"), "Class refund rate reconciliation failed.")
    require(close(row["一对一客单价"], price, "0.01"), "One-on-one net-price reconciliation failed.")
    require(row["一对一报名人数"] == row["一对一报名人数"].to_integral_value(), "Enrollment count is not an integer.")
