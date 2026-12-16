import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import sec_daily_tabs as d


def fixture():
    filters = [{"fieldId": key, "filterUnitId": "filter_" + str(i), "format": {"displayFilterName": label}}
               for i, (key, label) in enumerate(zip(d.FILTERS, ["日", "小组", "顾问"]))]
    filters[0]["format"].update(dateType=1, dateFormat="YYYY-MM-DD")
    for f in filters:
        f["format"]["isDisplayFilter"] = 1
    unit = dict(unitType="u_pivot", unitName="逐日", unitId=d.SOURCE, modelId=3180, modelName="SQL",
                dashboardModel=dict(applicationModelId=3180, dashboardId=d.BOARD, modelType=2, subjectId=100),
                unitDimensionList=[dict(fieldId="548795", showName="SEC顾问"), dict(fieldId=d.GROUP, showName="小组")],
                unitMeasureList=[dict(showName=n, fieldId=str(i)) for i, n in enumerate(d.STANDARD)],
                unitColumnDimensionList=[], unitAideMeasureList=[], unitFilterList=filters,
                format=dict(fieldMeasureNameSortList=list(d.STANDARD)))
    settings = dict(unitId=d.SOURCE, componentName="逐日", isShowComponentName=True, filterConfigList=filters)
    daily = dict(id=d.NODE, componentName="PivotTable", props=dict(settings=settings), hidden=False, isLocked=False)
    style = dict(componentName="SEC潜客过程数据", hideTab=False, tabPosition="left",
                 componentOtherConfig=dict(componentPaddingType="wide"), list=[])
    for i in range(3):
        ident = "old" + str(i)
        style["list"].append(dict(children=dict(type="JSSlot", value=[dict(id=ident, componentName="PivotTable")]),
                                  layouts=[dict(i=".$"+ident, w=10)]))
    tabs = dict(componentName="SingleTabs", id=d.STYLE, props=style, hidden=False, isLocked=False)
    layout = [dict(i=".$"+d.STYLE, x=0, y=0, w=20, h=47), dict(i=".$"+d.NODE, x=0, y=47, w=20, h=52)]
    root = dict(componentName="RootContentNew", id=d.GRID, children=[tabs, daily],
                props=dict(layout=layout, layoutMode="magnetic"))
    return unit, dict(componentsTree=[dict(componentName="Page", children=[root])])


class DailyTabsTests(unittest.TestCase):
    def test_only_one_new_dimension_and_same_metrics(self):
        u, _ = fixture()
        d.validate_source(u)
        original = deepcopy(u)
        controls = d.controls(u, ["filter_11", "filter_12", "filter_13"])
        created = d.payload(u, controls)
        self.assertEqual(u, original)
        self.assertEqual(len(created["unitDimensionList"]), 1)
        self.assertEqual(created["unitDimensionList"][0]["showName"], "主管")
        self.assertEqual(created["unitDimensionList"][0]["fieldId"], d.GROUP)
        self.assertEqual(d.projection(created)["unitMeasureList"], u["unitMeasureList"])
        self.assertNotIn("unitId", created)
        self.assertEqual(controls[0]["format"]["dateType"], 1)

    def test_no_reuse_of_filter_or_pivot(self):
        u, schema = fixture()
        with self.assertRaises(UsageError):
            d.project(schema, "unit_new", u["unitFilterList"])
        controls = d.controls(u, ["filter_11", "filter_12", "filter_13"])
        with self.assertRaises(UsageError):
            d.project(schema, d.SOURCE, controls)

    def test_exact_two_slots_preserving_neighbors(self):
        u, schema = fixture()
        before = deepcopy(schema)
        controls = d.controls(u, ["filter_11", "filter_12", "filter_13"])
        result, ident = d.project(schema, "unit_new", controls)
        self.assertEqual(schema, before)
        grid = d.grid(result, d.GRID)
        self.assertEqual(grid["children"][0], d.grid(before,d.GRID)["children"][0])
        slots = d.find_component_node(result, ident)["props"]["list"]
        self.assertEqual([v["label"] for v in slots], d.LABELS)
        self.assertEqual([v["children"]["value"][0]["props"]["settings"]["unitId"] for v in slots],
                         [d.SOURCE, "unit_new"])
        self.assertEqual(grid["props"]["layout"][1], dict(i=".$"+ident, x=0, y=47, w=20, h=52))

    def test_equal_totals_cannot_hide_a_wrong_group(self):
        u, _ = fixture()
        def row(team, count):
            values = {str(i): 0 for i in range(len(d.STANDARD))}
            values.update({d.GROUP:team, "0":count})
            return values
        ref = d.summarize(u, [row("A", 2), row("A", 7), row("B", 5)])
        supervisor = d.payload(u, [])
        d.compare(ref, d.summarize(supervisor, [row("B", 5), row("A", 9)]))
        with self.assertRaises(UsageError):
            d.compare(ref, d.summarize(supervisor, [row("B", 6), row("A", 8)]))

    def test_failed_allocation_records_no_layout_write(self):
        u, layout = fixture()
        units = {d.SOURCE:u}
        plan = dict(schema=d.sha(layout), public={}, units=d._units_sha256(units), profile="baseline")
        receipt = dict(writes=[],resources=[],ok=False)
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            d, current=lambda page:({"htmlId":"h"},layout), _snapshot_units=lambda *a:units,
            _read_profile=lambda *a:({},dict(profile_sha256="baseline")), published=lambda p:{},
            _recorded_post=lambda *a:{"data":d.SOURCE}
        ), patch.object(d,"_write_dashboard_schema") as save:
            d.apply_daily(None, SimpleNamespace(domain="qingcheng"), (plan,units,layout),None,
                          receipt,Path(tmp)/"attempt.json")
            save.assert_not_called()
            self.assertEqual(receipt["recovery"], "baseline_verified")
            self.assertEqual(len(receipt["possible_orphans"]),1)
