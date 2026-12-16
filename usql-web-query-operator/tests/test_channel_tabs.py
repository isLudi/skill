import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import channel_tabs as c


def relation(ids):
    leaves = []
    for key, fid in c.FILTERS.items():
        param = dict(fieldId=key, subjectId=221250, modelId=2293, unitIdList=list(ids))
        dim = dict(fieldId=key, filterUnitId=fid, format=dict(condition="in"))
        data = dict(filterUnitParamList=[param], dashboardUnitList=list(ids), unitConfig=dict(unitDimensionList=[dim]))
        leaves.append(dict(unitId=fid, format=data, relationUnit=deepcopy(data)))
    return dict(unitId=c.RELATION, unitList=leaves)


def slot(idx):
    child = dict(componentName="PivotTable", id="node_old" + str(idx), props=dict(settings=dict(unitId=f"unit_{idx}")))
    return dict(label=c.LABELS[idx], key=f"old{idx}", children=dict(type="JSSlot", value=[child]),
                layouts=[dict(i=".$" + child["id"], x=0, y=0, w=10, h=6)])


def local():
    return dict(fieldId="319191", fieldType=2, filterUnitId="filter_0",
                format=dict(isDisplayFilter=0, isSelectAll=0, condition="in", dynamicsFilter=False,
                            filterType=["detailFilter"], filterValue=["B站信息流-亚飞"]))


class ChannelTabsTest(unittest.TestCase):
    def setUp(self):
        self.ids = [f"unit_{i}" for i in range(8)]
        self.rel = relation(self.ids)
        self.schema = dict(id=c.TAB, props=dict(list=[slot(i) for i in range(8)]))
        self.added = ["unit_8", "unit_9"]

    def test_exact_pair_and_native_slots(self):
        fields = [(uid, c.fixed_filter(local(), ch)) for uid, (_, ch) in zip(self.added, c.CHANNELS)]
        new = c.projection(self.schema, c.TAB, fields, "seed")
        slots = new["props"]["list"]
        self.assertEqual(slots[:8], self.schema["props"]["list"])
        self.assertEqual([s["label"] for s in slots[8:]], ["安徽本地化", "江苏本地化"])
        self.assertEqual(len({s["key"] for s in slots}), 10)
        for s, (uid, f) in zip(slots[8:], fields):
            child = s["children"]["value"][0]
            self.assertEqual(s["layouts"][0]["i"], ".$" + child["id"])
            self.assertEqual(child["props"]["settings"]["unitId"], uid)
            self.assertEqual(child["props"]["settings"]["filterConfigList"], [f])
        with self.assertRaises(UsageError):
            c.projection(new, c.TAB, fields, "seed")
        with self.assertRaises(UsageError):
            c.projection(self.schema, c.TAB, fields[::-1], "seed")
        with self.assertRaises(UsageError):
            c.fixed_filter(local(), "西安直播江苏-视频号")

    def test_preserve_filter_pair_and_reject_drift(self):
        after = c.link(self.rel, self.ids, self.added, 221250, c.FILTERS)
        self.assertEqual(self.rel, relation(self.ids))
        self.assertEqual(after, relation(self.ids + self.added))
        for path in ("relationUnit", "format"):
            bad = deepcopy(self.rel)
            bad["unitList"][2][path]["filterUnitParamList"][0]["unitIdList"].pop()
            with self.assertRaises(UsageError):
                c.link(bad, self.ids, self.added, 221250, c.FILTERS)
        with self.assertRaises(UsageError):
            c.link(self.rel, self.ids, self.added, 221251, c.FILTERS)
        with self.assertRaises(UsageError):
            c.link(self.rel, self.ids, ["unit_2", "unit_9"], 221250, c.FILTERS)

    def test_boundaries_before_browser(self):
        a = SimpleNamespace(sandbox_receipt=None, domain="qingcheng", check_period="20261211期",
                            dashboard_id=c.TARGET, expected_dashboard_name=c.NAME, command="apply-channel-tabs")
        with self.assertRaises(UsageError):
            c.preflight(a)
        a.domain = c.DOMAIN
        a.dashboard_id = c.SANDBOX_ID
        with self.assertRaises(UsageError):
            c.preflight(a)
        a.dashboard_id = c.TARGET
        a.plan, a.plan_sha256 = None, "f"*64
        with patch.object(c, "registry_hash", return_value="x"), patch.object(c, "read", return_value={}):
            with self.assertRaises(UsageError):
                c.preflight(a)

    def test_exact_period_before_public_binding(self):
        counts = {"退前线索": 8, "退后线索": 7}
        titles = [dict(name=k, paramId=str(i)) for i, k in enumerate([*counts, *range(20)])]
        row = {"319190": "selected", "0": "8", "1": "7"}
        result = dict(title=titles, data=[{"319190": "other", "0": "99"}, row])
        c.staged_period(result, "selected", counts)
        with self.assertRaises(UsageError):
            c.staged_period(result, "absent", counts)
        result["data"].append(row)
        with self.assertRaises(UsageError):
            c.staged_period(result, "selected", counts)

    def test_reject_forged_allocation(self):
        with patch.object(c, "read", side_effect=[{"plan": {}}, {"status": "failed"}]):
            with self.assertRaises(UsageError):
                c.recover_allocations(None, {}, {}, {}, {})

    def test_known_and_unknown_state_recovery(self):
        for fault in ("layout", "concurrent", "readback", "pruned"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp:
                self.run_recovery(fault, Path(tmp))

    def run_recovery(self, fault, folder):
        plan = dict(dashboard_id=c.SANDBOX_ID, dashboard_name=c.SANDBOX, owner="user", relation_id=c.RELATION,
                    model=dict(subjectId=221250), members=self.ids, targets=self.ids, tab_id=c.TAB,
                    registry_sha256="test", schema_sha256="abc", original_units_sha256=c.sha({"unit_1": {}}),
                    filter_ids=c.FILTERS, sandbox=True, published_sha256="published", profile_sha256="old", controls=[])
        units = {"unit_1": {}, c.RELATION: self.rel}
        current = [self.schema, self.rel]
        events = []
        def save_rel(page, did, rel, observations):
            events.append("link" if rel != self.rel else "unlink")
            current[1] = rel

        def save_layout(page, did, name, schema, observations, expected_schema_sha256):
            self.assertEqual(c.sha(current[0]), expected_schema_sha256)
            if schema == self.schema:
                events.append("restore")
                if fault == "pruned":
                    current[1] = self.rel
            else:
                events.append("layout")
                if fault == "layout":
                    raise UsageError("save failed")
                if fault == "concurrent":
                    current[0] = dict(unknown=True)
                    raise UsageError("drift")
            current[0] = schema
        def profile(*args):
            if current[0] != self.schema:
                raise UsageError("readback failed")
            return {}, {"profile_sha256": "old"}

        receipt = dict(writes=[], resources=[])
        with patch.multiple(c, _draft=lambda *a, **kw: dict(ownerList=["user"], htmlId="current"),
                            parse_dashboard_html=lambda cfg: current[0], fetch_edit_unit_detail=lambda *a: current[1],
                            _snapshot_units=lambda *a: units, published=lambda *a: "published",
                            verify_query_identity=lambda *a: None, registry_hash=lambda *a: "test",
                            _recorded_post=lambda *a: {"data": ("unit_" if a[2]["unitType"] == "u_pivot" else "filter_") + str(10+len(receipt["resources"]))},
                            _check_pivot=lambda *a: None, pivot_payload=lambda *a: dict(unitType="u_pivot"),
                            _write_filter_detail=save_rel, _write_dashboard_schema=save_layout,
                            _read_profile=profile, checks=lambda *a: []):
            def get_detail(page, uid, *args):
                if uid == c.RELATION:
                    return current[1]
                return dict(unitFilterList=[local()])
            with patch.object(c, "fetch_edit_unit_detail", get_detail):
                c.apply_live(None, None, (plan, self.schema, units, local()), folder, receipt, folder/"attempt.json")
        self.assertEqual(events[:2], ["link", "layout"])
        if fault == "concurrent":
            self.assertEqual(receipt["recovery"], "manual_review_required")
            self.assertEqual(current[0], dict(unknown=True))
            self.assertEqual(len(events), 2)
        else:
            self.assertEqual(receipt["recovery"], "baseline_verified")
            self.assertEqual(current, [self.schema, self.rel])
            self.assertEqual(events[2:], {"layout": ["unlink"], "readback": ["restore", "unlink"],
                                          "pruned": ["restore"]}[fault])
