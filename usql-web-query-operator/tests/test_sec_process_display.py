import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import sec_process_display as d


def sample(uid):
    process = uid in d.PROCESS
    labels = d.SOURCE[:1] + ["好友率"] + d.SOURCE[1:-1] + ["unused" + str(i) for i in range(11)] if process else d.STANDARD
    model = 3791 if process else 3180
    fields = []
    for index, name in enumerate(labels):
        percent = name.endswith("率") or name == "8min"
        fmt = dict(dataType=1, measureType="main", orgParamType=4, changeParamType=4,
                   numberType=2 if percent else 1, decimalPlaces=2, conditionFormat={"flag": True})
        fields.append(dict(fieldId=str(index), showName=name, format=fmt))
    return dict(unitId=uid, unitType="u_pivot", modelId=model,
                dashboardModel=dict(dashboardId=d.BOARD, applicationModelId=model, modelType=2, subjectId=1),
                unitMeasureList=fields, unitFilterList=[dict(fieldId="p")], unitDimensionList=[dict(fieldId="d")],
                unitColumnDimensionList=[], unitAideMeasureList=[], format=dict(fieldMeasureNameSortList=labels, isDownload=0))


class SecProcessDisplayTests(unittest.TestCase):
    def test_header_and_date_preflight(self):
        args = SimpleNamespace(command="plan-sec-process-display", domain="qingcheng", dashboard_id=d.BOARD,
                               expected_dashboard_name=d.NAME, day="2026-12-11", period="20261211期", headers=None)
        headers = dict(sheet_id="bkTd77", range="B2:N2", columns=d.LABELS)
        registration = SimpleNamespace(validate_dashboard_domain_registration=lambda *a: ({"status":"registered"}, []))
        with patch.object(d, "_core_api", return_value=registration), patch.object(d, "read", return_value=headers):
            self.assertIsNone(d.preflight(args, "registry"))
            headers["columns"] = d.LABELS + ["拉群率"]
            with self.assertRaises(UsageError):
                d.preflight(args, "registry")

    def test_self_selection_keeps_bindings_and_order(self):
        u = sample(d.PROCESS[0])
        old = copy.deepcopy(u)
        v = d.configure(u)
        self.assertEqual(u, old)
        self.assertEqual(v["format"]["fieldMeasureNameSortList"], d.LABELS)
        self.assertEqual([f["showName"] for f in v["unitMeasureList"]], d.LABELS)
        self.assertEqual(len(v["unitMeasureList"]), 13)
        for f, source in zip(v["unitMeasureList"], d.SOURCE):
            original = next(o for o in u["unitMeasureList"] if o["showName"] == source)
            self.assertEqual(original["fieldId"], f["fieldId"])
            self.assertEqual(original["format"]["conditionFormat"], f["format"]["conditionFormat"])
        self.assertEqual(v["unitFilterList"], u["unitFilterList"])
        self.assertEqual(v["unitDimensionList"], u["unitDimensionList"])
        self.assertEqual(v["format"]["isDownload"], 1)

    def test_full_chain_precision_only(self):
        u = sample(d.FULL[0])
        v = d.configure(u)
        self.assertEqual(len(v["unitMeasureList"]), 23)
        self.assertEqual(u["format"]["fieldMeasureNameSortList"],v["format"]["fieldMeasureNameSortList"])
        for f in v["unitMeasureList"]:
            title = f["showName"]
            self.assertEqual(f["format"]["numberType"], 2 if title.endswith("率") else 1)
            self.assertEqual(f["format"]["decimalPlaces"], int(title.endswith("率") or title in ("外呼频次","户均通时")))

    def test_ambiguous_or_drifted_sources_stop(self):
        u = sample(d.PROCESS[1])
        u["unitMeasureList"][0]["showName"] = "其他"
        with self.assertRaises(UsageError):
            d.configure(u)
        u = sample(d.FULL[1])
        u["modelId"] = 3791
        with self.assertRaises(UsageError):
            d.configure(u)

    def test_only_download_visibility_in_layout(self):
        raw = [dict(id=nid,componentName="PivotTable",props=dict(settings=dict(unitId=uid,componentType="u_pivot")))
               for uid,nid in zip(d.ALL,d.NODES)]
        other = dict(id="unrelated",props={"enabled":False})
        result = d.show_buttons(raw+[other])
        self.assertEqual(result[-1],other)
        self.assertTrue(all(item["props"]["settings"]["showDownloadBtn"] for item in result[:-1]))
        self.assertFalse(any("showDownloadBtn" in item["props"]["settings"] for item in raw))

    def test_failed_second_write_restores_the_first_without_overwriting_drift(self):
        for concurrent in (False,True):
            before={"layout":1}
            units={k:dict(unitId=k,value="before") for k in d.ALL}
            proposed={k:dict(unitId=k,value="after") for k in d.ALL}
            state=copy.deepcopy(units)
            def write(page,did,u,observations):
                state[u["unitId"]]=copy.deepcopy(u)
                if u["unitId"]==d.ALL[1] and u["value"]=="after":
                    if concurrent:
                        state[d.ALL[0]]["value"]="outside"
                    raise RuntimeError("interrupted")
            plan=dict(schema=d.sha(before),original=d.fingerprints(units),expected=d.fingerprints(proposed),
                      public={},profile="base")
            receipt=dict(ok=False,writes=[])
            with tempfile.TemporaryDirectory() as tmp,patch.multiple(
                d,current_schema=lambda page:before,public_state=lambda page:{},_snapshot_units=lambda *a:state,
                fetch_edit_unit_detail=lambda page,uid,*a:state[uid],_write_unit_detail=write,
                _read_profile=lambda *a:({},dict(profile_sha256="base"))):
                d.apply_display(None,SimpleNamespace(domain="qingcheng"),(plan,units,before,proposed,{}),None,
                                receipt,Path(tmp)/"attempt.json")
            self.assertEqual(state[d.ALL[0]]["value"],"outside" if concurrent else "before")
            self.assertEqual(receipt["recovery"],"manual_review_required" if concurrent else "baseline_verified")
