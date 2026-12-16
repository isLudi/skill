import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import outbound_stages as stages

IDS = ["customized_1001","customized_1002","customized_1003"]


def pivot(uid):
    _, title, n = stages.TARGETS[uid]
    ids = [stages.DEN]+[str(100+i) for i in range(n-4)]+[stages.DUAL,stages.LESSON,"customized_23"]
    fields = [dict(fieldId=k, showName="m"+str(i)) for i,k in enumerate(ids)]
    fields[-3].update(showName="双沟率",fieldType=1,frontRender=0,
        format=dict(measureType="main",dataType=1,numberType=2,decimalPlaces=1,orgParamType=4,
                    changeParamType=4,isAggregation=False,filterType=["aggregationFilter"]))
    return dict(unitId=uid,unitName=title,unitType="u_pivot",modelId=2054,
                dashboardModel=dict(applicationModelId=2054,modelType=2,dashboardId=stages.BOARD,subjectId=stages.SUBJECT),
                unitMeasureList=fields,format=dict(fieldMeasureNameSortList=[f["showName"] for f in fields]))


def source():
    w = dict(remote_sql_saved=True,refresh_triggered=True,latest_run=dict(status="SUCCESS"),
             post_save_sql_sha256=stages.SQL,preview=dict(metaCount=39))
    receipt = dict(ok=True,status="success",fully_verified=True,workflow=w,replacement_sql_sha256=stages.SQL,
                   operation="apply_data_center_dataset_sql_replacement",
                   dataset=dict(id="menu_set_3730730014856388608",fileValue=2054))
    names = "qici datt valid_lead_count n470 n700 n850 n950 n955 n1050 is_shuanggou is_stage_daoke is_stage_puke is_stage_guandan".split()
    rows = [[p,"sample",200,8,5,4,3,100,2,10,11,9,5] for p in ["20261204期","20261211期","20261218期"]]
    return receipt, dict(status="success",data=dict(result=dict(
        taskId=1,hasMore=False,meta=[dict(name=k) for k in names],data=rows)))


class TestOutboundStages(unittest.TestCase):
    def test_normalize_only_measured_duration_noise(self):
        field = "8103974494234632"
        value = stages.control_value
        self.assertEqual(value(field, "127103.31"), value(field, "127103.30999999998"))
        self.assertNotEqual(value(field, "127103.31"), value(field, "127103.3100001"))
        self.assertNotEqual(value(stages.DEN, "127103.31"), value(stages.DEN, "127103.30999999998"))
        self.assertIsNone(value(field, None))
        with self.assertRaises(UsageError):
            value(field, "NaN")

    def test_three_targets_and_no_old_changes(self):
        for uid in stages.TARGETS:
            old = pivot(uid)
            projected = stages.project(old,uid,IDS)
            fields = projected["unitMeasureList"]
            self.assertEqual([f["showName"] for f in fields[-5:-2]],["到课率","铺课率","关单率"])
            self.assertEqual(fields[:-5]+fields[-2:],old["unitMeasureList"])
            self.assertEqual(old,pivot(uid))
            self.assertEqual(fields[-6]["format"],fields[-5]["format"])
            with self.assertRaises(UsageError):
                stages.project(projected,uid,IDS)
            old["dashboardModel"]["subjectId"] = 1
            with self.assertRaises(UsageError):
                stages.project(old,uid,IDS)

    def test_formula_dependencies(self):
        for formula, numerator in zip(stages.definitions(),["is_shuanggou","is_stage_daoke","is_stage_puke","is_stage_guandan"],strict=True):
            self.assertEqual(formula["formula"],"sum(${"+numerator+"})/sum(${valid_lead_count})")
            self.assertEqual(formula["dependencyIndicators"][1]["paramId"],stages.DEN)

    def test_stages_overlap_and_exclude_followup(self):
        r,response = source()
        self.assertEqual(stages.controls(r,response)[0]["counts"],[10,11,9,5])
        response["data"]["result"]["data"][0][-1] += 100
        with self.assertRaises(UsageError):
            stages.controls(r,response)
        r,response = source()
        r["workflow"]["latest_run"]["status"] = "failed"
        with self.assertRaises(UsageError):
            stages.controls(r,response)

    def test_ambiguous_success_flags_and_truncated_counts_are_blocked(self):
        for key in ("ok", "fully_verified", "remote_sql_saved", "refresh_triggered"):
            r, response = source()
            target = r if key in r else r["workflow"]
            target[key] = "false"
            with self.subTest(key=key), self.assertRaises(UsageError):
                stages.controls(r, response)
        for invalid in (200.1, True, None, "NaN", "-1", "Infinity"):
            r, response = source()
            response["data"]["result"]["data"][0][2] = invalid
            with self.subTest(value=invalid), self.assertRaises(UsageError):
                stages.controls(r, response)

    def test_hash_confirmation_and_scope(self):
        plan = dict(artifact_type=stages.PLAN,operation=stages.OP,version="draft",publish=False,
                    selection=stages.selection(stages.FIRST),domain=stages.DOMAIN,
                    units_sha256=stages.TARGETS,registry_sha256="abc")
        plan["plan_sha256"] = stages.sha(plan)
        args = SimpleNamespace(mode="apply",domain=stages.DOMAIN,confirm_production_write=True,plan_sha256=plan["plan_sha256"])
        stages.preflight(args,plan,"abc")
        for key,value in [("domain","qingcheng"),("confirm_production_write",False),("plan_sha256","bad")]:
            bad=deepcopy(args)
            setattr(bad,key,value)
            with self.assertRaises(UsageError):
                stages.preflight(bad,plan,"abc")

    def test_restore_in_reverse_and_reject_concurrent_change(self):
        units={uid:pivot(uid) for uid in stages.TARGETS}
        target={uid:stages.project(u,uid,IDS) for uid,u in units.items()}
        live=SimpleNamespace(plan=dict(schema_sha256="x",selection={},profile_sha256="base",published="pub"),schema={})
        for drift in (False,True):
            seen=deepcopy(target)
            if drift:
                seen[stages.FIRST]["unitName"]="changed"
            calls=[]
            def write(page,did,detail,log):
                calls.append(detail["unitId"])
                seen[detail["unitId"]]=detail
            with patch.multiple(stages,current=lambda p:deepcopy(seen),guard=Mock(),_write_unit_detail=write,
                                _write_dashboard_schema=Mock(),published=lambda p:"pub",
                                _profile=lambda *a:({},{"profile_sha256":"base"})):
                args=(None,live,units,target,list(units),None,dict(writes=[]))
                if drift:
                    with self.assertRaises(UsageError):
                        stages.restore(*args)
                    self.assertFalse(calls)
                else:
                    stages.restore(*args)
                    self.assertEqual(calls,list(reversed(units)))
                    self.assertEqual(seen,units)
