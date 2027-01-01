"""Narrow projection rules for the two Qingcheng operations dashboard SQL subjects.

No browser or write API. The rebind transaction owns identity, readback and recovery.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import re
from typing import Any, Mapping

from _shared.errors import UsageError

PROFILE = "qingcheng_ops_class_attribution"
DASHBOARD = "dashboard_4019042032853901313"
FOLDER = "menu_set_3733928758527856640"


@dataclass(frozen=True)
class Panel:
    source_name: str
    target_name: str
    target_model: int
    target_key: str
    source_channels: tuple[str, str]
    target_channels: tuple[str, str]
    relation_id: str
    period_id: str
    control_names: tuple[str, ...]
    summaries: tuple[str, ...]
    channel_tabs: tuple[str, ...]
    teams: tuple[str, ...]
    public_removed: bool = False

    @property
    def ids(self) -> set[str]:
        ids = set(self.summaries + self.channel_tabs + self.teams)
        return ids - {self.channel_tabs[1]} if self.public_removed else ids

    def retained(self):
        return replace(self, public_removed=True)


COURSE = "unit_4198716353776390145"
PANELS = {
    2064: Panel(
        "青橙-过程数据", "普通线索过程数据_班课归因", 3764, "3750", ("275417", "281834"), ("695195", "695196"),
        "public_filter_relation_4019042056526553091", "public_filter_4019042056526553089",
        ("qici", "xiaozu", "grade_1", "department"), ("unit_4026277129521852418",),
        ("unit_4019042056543330313", "unit_4019535982580654082", "unit_4019537115816660995", "unit_4020643086500487181"),
        ("unit_4019042056543330316", "unit_4019522046457061386", "unit_4019522994834432007", "unit_4019525382466785289"),
    ),
    2460: Panel(
        "转化数据", "普通线索转化数据_班课归因", 3761, "3747", ("408280", "374753"), ("717733", "694575"),
        "public_filter_relation_4019550535730110464", "public_filter_4019550535730110466",
        ("qici", "xiaozu", "grade_1", "dazu"), ("unit_4026286046721392643", COURSE),
        ("unit_4019379753810636801", "unit_4019413773031190528", "unit_4019414176620449792", "unit_4019414443730329601"),
        ("unit_4019366832708866049", "unit_4019293188301139968", "unit_4019383514155167745", "unit_4019391769390014465"),
    ),
}
NAMES = ("channel_map_1", "channel_map_2")
HEADERS = ("渠道大类", "渠道")
CATEGORIES = ("私域", "公域", "APP", "抖音私信")


def _require(ok: Any, reason: str) -> None:
    if not ok:
        raise UsageError("Qingcheng operations rebind: " + reason)


def validate_scope(selection: Mapping[str, Any], *, sandbox: bool) -> Panel:
    mid = selection.get("source_model_id")
    panel = PANELS.get(mid)
    intent = selection.get("channel_tab_policy")
    if intent is not None:
        _require(intent == "remove_public_and_filter_douyin_by_channel" and panel, "Unknown channel tab policy.")
        if mid == 2064:
            panel = panel.retained()
    _require(
        not sandbox and selection.get("rebind_profile") == PROFILE
        and selection.get("domain") == "qingcheng" and selection.get("dashboard_id") == DASHBOARD
        and selection.get("dashboard_name") == "青橙运营侧看板" and selection.get("owner") == "lvshuai01"
        and panel and selection.get("target_model_id") == panel.target_model
        and selection.get("target_model_list_key") == panel.target_key
        and selection.get("target_dataset_name") == panel.target_name and selection.get("source_subject_id")
        and sorted(selection.get("target_unit_ids") or []) == sorted(panel.ids),
        "dashboard, owner, model, or complete panel identity mismatch.",
    )
    filters = selection.get("verification_filters") or []
    _require(
        len(filters) == 1 and filters[0]["field_name"] == "qici" and filters[0]["filter_id"] == panel.period_id
        and len(filters[0]["values"]) == 1 and re.fullmatch(r"\d{8}期", filters[0]["values"][0]),
        "one panel-specific period is required for live checks.",
    )
    return panel


def validate_columns(
    panel: Panel, source: Mapping, target: Mapping, formulas: list, physical: set[str],
) -> None:
    source_names = ("channel_1", NAMES[1]) if panel == PANELS[2460] else NAMES
    _require(set(panel.source_channels) <= physical, "both channel dimensions must be referenced.")
    _require("channel_1" not in target, "ambiguous target channel columns.")
    for i, old in enumerate(panel.source_channels):
        src, dst = source.get(old, {}), target.get(NAMES[i], {})
        _require(
            src.get("title") == source_names[i] and src.get("org_param_type") == 2 and src.get("data_type") == 2
            and dst.get("field_id") == panel.target_channels[i] and dst.get("org_param_type") == 2
            and dst.get("name_en") == NAMES[i] and dst.get("kind") == "dimension",
            "channel ID, name or dimension type mismatch.",
        )
    for formula in formulas:
        deps = {d["paramId"] for d in formula["dependencyIndicators"]}
        _require(
            not deps.intersection(panel.source_channels)
            and not re.search(r"\$\{(?:channel_1|channel_map_[12])\}", formula["formula"]),
            "channel-dependent measures are outside the reviewed mapping.",
        )


def checked_controls(panel: Panel, relation: Mapping, leaves: list, model: int, subject: int) -> None:
    _require(relation.get("unitId") == panel.relation_id and len(leaves) == 4,
             "expected a single four-leaf public filter group.")
    for name, leaf in zip(panel.control_names, leaves):
        if name == "qici":
            _require(leaf.get("unitId") == panel.period_id, "period control identity mismatch.")
        left, right = leaf.get("relationUnit") or {}, leaf.get("format") or {}
        for key in ("dashboardUnitList", "unitConfig", "filterUnitParamList"):
            _require(left.get(key) is not None and left[key] == right.get(key), "public filter copies differ.")
        params = left["filterUnitParamList"]
        dims = left["unitConfig"].get("unitDimensionList") or []
        _require(
            len(params) == len(dims) == 1 and params[0].get("modelId") == model
            and params[0].get("subjectId") == subject and params[0].get("fieldId") == dims[0].get("fieldId")
            and dims[0].get("showName") == name
            and sorted(left["dashboardUnitList"]) == sorted(params[0]["unitIdList"]) == sorted(panel.ids),
            f"public control {name} has an unexpected value source or target range.",
        )


def set_filter_labels(panel: Panel, uid: str, filters: list, *, embedded: bool = False) -> None:
    """Operate on projected field IDs only. Keep physical names distinct from UI labels."""
    if uid in panel.channel_tabs:
        _require(len(filters) == 1 and filters[0].get("relationType") == "and", "channel filter group changed.")
        leaves = filters[0].get("childrenList") or []
        _require(len(leaves) == 2 and leaves[1].get("showName") == "xiaozu", "group filter changed.")
        leaf, index = leaves[0], 0
        category = CATEGORIES[panel.channel_tabs.index(uid)]
        _require(leaf["format"].get("filterValue") == [category] and leaf["format"].get("isDisplayFilter") == 0,
                 "channel tab selection or visibility changed.")
    elif uid == COURSE:
        _require(len(filters) == 1 and filters[0]["format"].get("isDisplayFilter") == 1
                 and filters[0]["format"].get("isSelectAll") == 1 and not filters[0]["format"].get("filterValue")
                 and filters[0]["format"].get("displayFilterName") == "二级渠道", "course selector changed.")
        leaf, index = filters[0], 1
    else:
        _require(not filters, "unexpected local filters.")
        return
    original = "channel_1" if index == 0 and panel == PANELS[2460] else NAMES[index]
    # Older drag/drop schema copies omit condition. The authoritative unit must have explicit IN.
    condition = leaf["format"].get("condition", "in" if embedded else None)
    _require(leaf.get("fieldId") == panel.target_channels[index] and leaf.get("showName") == original
             and condition == "in", "local channel identity changed.")
    leaf["showName"] = NAMES[index]
    leaf["format"]["displayFilterName"] = HEADERS[index]


def set_unit_labels(panel: Panel, unit: dict) -> None:
    uid = unit["unitId"]
    _require(uid in panel.ids and unit["unitType"] == "u_pivot" and unit["modelId"] == panel.target_model,
             "unexpected data unit.")
    dims = unit["unitDimensionList"]
    channels = [v for v in dims if v["fieldId"] in panel.target_channels]
    if uid in panel.summaries:
        _require(len(dims) == 4 and channels == dims[1:3]
                 and tuple(v["fieldId"] for v in channels) == panel.target_channels
                 and [v["showName"] for v in channels] == ["一级渠道", "二级渠道"],
                 "channel order or original labels changed.")
        for dim, label in zip(channels, HEADERS):
            dim["showName"] = label
    else:
        _require(not channels, "unexpected channel field.")
    set_filter_labels(panel, uid, unit.get("unitFilterList") or [])


def unit_period(uid: str, verification: Mapping[str, Any]) -> dict:
    # Both groups have their own period control. Never send one group's ID to its sibling.
    panels = [panel for panel in PANELS.values() if uid in panel.ids]
    _require(len(panels) == 1, "unit has no unique period group.")
    return {**verification, "filter_id": panels[0].period_id}


def check_values(unit: Mapping, raw: Mapping, public_filters: list) -> None:
    fields = unit["unitDimensionList"] + (unit.get("unitColumnDimensionList") or []) + unit["unitMeasureList"]
    expected = [(f["fieldId"], f["showName"]) for f in fields]
    actual = [(str(t.get("paramId")), t.get("name")) for t in raw.get("title") or []]
    _require(raw.get("unitId") == unit["unitId"] and not raw.get("error") and expected == actual,
             f"live column identities, names or order differ on {unit['unitId']}.")
    if public_filters:
        period = public_filters[0]
        _require(period["fieldId"] == fields[0]["fieldId"] and raw.get("data")
                 and all(r.get(period["fieldId"]) in period["filterValue"] for r in raw["data"]),
                 f"period selection did not reach {unit['unitId']}.")
