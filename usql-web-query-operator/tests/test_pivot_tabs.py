import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import pivot_tabs as tabs
from read_dashboard.dashboard_write_adapters import find_component_node


def fixture(detach):
    units = ["unit_1", "unit_2", "unit_3"]
    data = {uid: dict(unitId=uid, unitName=uid, format=dict(pageSize=50),
                      unitFilterList=[dict(filterUnitId="filter_" + uid, format={})]) for uid in units}
    def pivot(uid):
        settings = dict(unitId=uid, componentName=uid, componentType="u_pivot", pageSize=50,
                        filterConfigList=data[uid]["unitFilterList"])
        return dict(componentName="PivotTable", id="node_" + uid, hidden=False, isLocked=False,
                    props=dict(settings=settings))
    def package(name):
        return dict(componentName=name, exportName=name, package="taitan-components-pc", version="1")
    src = dict(componentsMap=[package("SingleTabs")], componentsTree=[dict(
        componentName="SingleTabs", id="node_example", hidden=False, isLocked=False,
        props=dict(hideTab=False, tabPosition="left",
                   list=[dict(children=dict(type="JSSlot", value=[pivot(uid)]),
                              layouts=[{"i": ".$node_" + uid, "w": 10}]) for uid in units],
                   componentOtherConfig=dict(componentPaddingType="wide", titleBottomMargin=14,
                     componentPadding={"padding" + side: "20px" for side in ["Top", "Bottom", "Left", "Right"]}),
                   contentMargin=dict(componentMarginType="wide", componentMargin=16)))])
    children = [pivot(uid) for uid in units[int(detach):]] + [dict(componentName="Text", id="node_other", props={})]
    layout = [dict(i=".$" + c["id"], w=20, h=30, x=0, y=i*30) for i, c in enumerate(children)]
    grid = dict(id="node_grid", componentName="RootContentNew", children=children,
                props=dict(layoutMode="magnetic", layout=layout))
    before = dict(componentsMap=[package("PivotTable")],
                  componentsTree=[dict(componentName="Page", id="page", props={}, children=[grid])])
    origin = dict(selection=dict(container_id="node_grid", target_id="dashboard_1", pivots=[dict(title=u) for u in units]),
                  components=[dict(layout=dict(i=".$node_" + u)) for u in units])
    return before, src, origin, units, data, "node_example", "Process"


class PivotTabsTests(unittest.TestCase):
    def test_projects_three_tabs_with_or_without_detached_first_unit(self):
        for detached in (False, True):
            inputs = fixture(detached)
            old = copy.deepcopy(inputs)
            result, ident = tabs.project(*inputs)
            self.assertEqual(inputs, old)
            node = find_component_node(result, ident)
            self.assertEqual([x["label"] for x in node["props"]["list"]], inputs[3])
            for item, uid in zip(node["props"]["list"], inputs[3]):
                settings = item["children"]["value"][0]["props"]["settings"]
                self.assertEqual(settings["unitId"], uid)
                self.assertEqual(settings["filterConfigList"], inputs[4][uid]["unitFilterList"])
                self.assertFalse(settings["isShowComponentName"])
            self.assertEqual(tabs.grid(result, "node_grid")["props"]["layout"][-1]["y"], 47)
            self.assertEqual(len(result["componentsMap"]), 2)
            self.assertEqual(tabs.project(*inputs)[0], result)

    def test_no_lost_filter_or_wrong_slot(self):
        inputs = fixture(True)
        node = tabs.grid(inputs[0], "node_grid")["children"][0]
        node["props"]["settings"]["filterConfigList"] = []
        with self.assertRaises(UsageError):
            tabs.project(*inputs)
        inputs = fixture(False)
        inputs[1]["componentsTree"][0]["props"]["list"].pop()
        with self.assertRaises(UsageError):
            tabs.project(*inputs)

    def test_no_collision_or_mixed_package(self):
        inputs = fixture(False)
        tabs.grid(inputs[0], "node_grid")["props"]["layout"][1]["y"] = 0
        with self.assertRaises(UsageError):
            tabs.project(*inputs)
        inputs = fixture(False)
        inputs[0]["componentsMap"][0]["version"] = "2"
        with self.assertRaises(UsageError):
            tabs.project(*inputs)

    def test_receipt_must_belong_to_previous_append(self):
        args = SimpleNamespace(domain="qingcheng", append_plan_sha256="../data", dashboard_id="dashboard_1")
        with self.assertRaises(UsageError):
            tabs.previous(args)

    def test_rollback_only_when_the_attempted_schema_is_current(self):
        for concurrent in (True, False):
            original, projected = {"state": 1}, {"state": 2}
            state = [original]
            plan = dict(baseline_sha256=tabs.sha(original), expected_sha256=tabs.sha(projected),
                        published_sha256="published", profile_sha256="profile", units_sha256=tabs.sha({}), uids=[])
            receipt = dict(writes=[], ok=False)
            def save(page, did, name, body, writes, expected_schema_sha256):
                self.assertEqual(tabs.sha(state[0]), expected_schema_sha256)
                state[0] = body
                if body == projected:
                    if concurrent:
                        state[0] = {"state": 3}
                    raise RuntimeError("readback interrupted")
            args = SimpleNamespace(domain="qingcheng", dashboard_id="dashboard_1", expected_dashboard_name="A")
            with tempfile.TemporaryDirectory() as tmp, patch.multiple(
                tabs, configuration=lambda *a: state[0], _write_dashboard_schema=save,
                published_hash=lambda *a: "published", read_units=lambda *a: {},
                _read_profile=lambda *a: ({}, {"profile_sha256": "profile"}),
            ):
                tabs.apply_layout(None, args, (plan, original, projected, {}), None, receipt, Path(tmp) / "test.json")
            self.assertFalse(receipt["ok"])
            self.assertEqual(state[0]["state"], 3 if concurrent else 1)
            self.assertEqual(receipt["recovery"], "manual_review_required" if concurrent else "baseline_verified")
