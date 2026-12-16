import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import sec_columns as sec


class SecColumnsTests(unittest.TestCase):
    def test_full_template(self):
        self.assertEqual([len(a+b) for a,b in zip(sec.DIMS,sec.MEASURES)], [25,25,27,29])
        self.assertEqual(sec.PHYSICAL["带班量"], "v_lead")
        self.assertEqual(sec.PHYSICAL["累计接通"], "call_status")
        self.assertNotIn("期次", sec.DIMS[1])
        self.assertIn("年级", sec.FILTERS[2])

    def test_numeric_checks_for_mixed_cohorts(self):
        row = dict(zip(sec.CHANNEL, [
            100, 250, 150, 450, 2.5, 1.5, 3, 60, .6, 40, .4, 20, 1/3, 4, .1, 8, .2,
            12, .3, 1.5, 500, 900, 100, 800, 20, 8]))
        sec.check_math(row)
        for name in ["综合人头转化率","当期人头转化率","净GMV","联报率","折损数","户均通时","订单转化率","接通率"]:
            with self.assertRaises(UsageError):
                sec.check_math({**row, name: -1})
        sec.check_math(dict.fromkeys(sec.STANDARD,0))

    def test_exact_aggregated_ratios(self):
        ids = {key:str(i) for i,key in enumerate(sorted(set(sec.PHYSICAL.values())))}
        formulas = sec.specs(ids,123)
        self.assertEqual(formulas["折损率"]["formula"],
            "ifnull(1-sum(${transfer_lead_count})/sum(${friend_lead_count}),0)")
        for name in ("人头转化率","订单转化率","当期人头转化率"):
            self.assertIn("/sum(${transfer_lead_count})",formulas[name]["formula"])
        self.assertEqual([v["paramId"] for v in formulas["折损率"]["dependencyIndicators"]],
                         [ids["transfer_lead_count"],ids["friend_lead_count"]])

        self.assertEqual(formulas["接通率"]["formula"], "ifnull(sum(${call_status})/sum(${v_lead}),0)")

    def test_unexpected_staged_formula_blocks_update(self):
        with patch.object(sec,"_formula_item",return_value={"columnKey":"other"}),patch.object(sec,"_write_formula") as write:
            with self.assertRaises(UsageError):
                sec.correct_staged(None,{"key":"customized_1","before":{},"after":{}},[])
            write.assert_not_called()

    def test_channel_unit_reuses_all_existing_filters(self):
        ids = {v:str(i+100) for i,v in enumerate(sorted(set(sec.DIM.values())|set(sec.PHYSICAL.values())))}
        calc = {k:"customized_"+str(i) for i,k in enumerate(sec.specs(ids,123))}
        def field(key):
            return {"fieldId":key,"format":{}}
        units = {}
        for i,uid in enumerate(sec.UNITS):
            units[uid] = dict(unitDimensionList=[field(ids[sec.DIM[k]]) for k in sec.DIMS[i]],
                unitFilterList=[dict(field(ids[sec.DIM[k]]),filterUnitId=k) for k in sec.FILTERS[i]
                                if i!=2 or k!="年级"],format={},unitMeasureList=[
                dict(field(ids["v_lead"]),format={"definition":[{"functionParams":[{"label":ids["v_lead"]}]}]}),
                field(calc["拉群率"])])
        units[sec.UNITS[2]]["unitDimensionList"].pop()
        before = copy.deepcopy(units)
        grade = dict(field(ids["lead_grade"]), filterUnitId="new")
        for i in range(4):
            result=sec.build_unit(units,i,ids,calc,grade)
            self.assertEqual([f["showName"] for f in result["unitDimensionList"]],sec.DIMS[i])
            self.assertEqual([f["showName"] for f in result["unitMeasureList"]],sec.MEASURES[i])
            self.assertEqual([f["format"]["displayFilterName"] for f in result["unitFilterList"]],sec.FILTERS[i])
            self.assertEqual([f["filterUnitId"] for f in result["unitFilterList"]],
                             ["new" if i==2 and k=="年级" else k for k in sec.FILTERS[i]])
        self.assertEqual(before,units)

    def test_wrong_target_or_plan_hash_cannot_launch(self):
        with self.assertRaises(UsageError):
            sec.preflight(SimpleNamespace(dashboard_id="other"),"registry")
        args = SimpleNamespace(command="apply-sec-columns",domain="qingcheng",dashboard_id=sec.BOARD,
                               expected_dashboard_name=sec.NAME,headers=None,day="2026-12-11",period="20261211期",
                               plan=None,confirm_production_write=True,plan_sha256="invalid")
        with patch.object(sec,"check_headers"),patch.object(sec,"read",return_value={}):
            with self.assertRaises(UsageError):
                sec.preflight(args,"registry")

    def test_daily_stages_are_ordered_subsets_of_the_final_projection(self):
        u = dict(unitMeasureList=[dict(showName=n) for n in sec.STANDARD],
                 format=dict(fieldMeasureNameSortList=sec.STANDARD),unitId="unchanged")
        stages = list(sec.phases(u))
        self.assertEqual(stages[-1][1], u)
        previous = set()
        for _, unit in stages:
            names = unit["format"]["fieldMeasureNameSortList"]
            self.assertLess(previous, set(names))
            self.assertEqual(names, [name for name in sec.STANDARD if name in names])
            previous = set(names)
