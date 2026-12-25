"""Offline invariants for the isolated 3764 partner control transaction."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.commands import partner_filters as pf
from read_dashboard.commands import capture_dashboard_build_evidence as ui


def fixture():
    fields = [dict(fieldId=k, fieldType=2, filterUnitId=fid, showName=name,
                   format=dict(displayFilterName=label, condition="in", multipleFilter=1,
                               orgParamType=2, isDisplayFilter=1, filterValue=[], definition=[]))
              for (k, name), label, fid in zip(pf.FIELDS.items(), pf.NAMES, pf.ORIGINAL)]
    schema = dict(componentsTree=[dict(unitId=pf.PIVOT, componentType="u_pivot", filterConfigList=deepcopy(fields))])
    leaves = {key: dict(unitDimensionList=[dict(fieldId=old)]) for key, old in zip(pf.ORIGINAL, pf.OLD)}
    units = {pf.PIVOT: dict(unitFilterList=fields, unitName="伙伴数据", format={"width": 400}),
             "unit_17": dict(unitName="untouched")}
    return SimpleNamespace(schema=schema, units=units, config={}), leaves


class PartnerTest(TestCase):
    def test_only_four_identifiers_changed_and_inverse_matches(self):
        board, leaves = fixture()
        before = deepcopy(board)
        pf.verify_controls(board, pf.PROD, pf.PIVOT, leaves, before=True)
        ids = [f"filter_422628445895271219{k}" for k in range(1, 5)]
        wanted = pf.project(board, pf.PIVOT, ids)
        self.assertEqual(board, before)
        controls = {k: dict(unitDimensionList=[dict(fieldId=f)]) for k, f in zip(ids, pf.FIELDS)}
        pf.verify_controls(wanted, pf.PROD, pf.PIVOT, controls, before=False)
        inverse = pf.project(wanted, pf.PIVOT, pf.ORIGINAL)
        self.assertEqual(inverse.units, before.units)
        self.assertEqual(inverse.schema, before.schema)

    def test_reject_stale_duplicate_extra_or_invalid_id(self):
        board, _ = fixture()
        for keys in [pf.ORIGINAL, ["filter_12"] * 4, ["filter_12"], ["filter_1","filter_2","filter_3","unit_4"]]:
            with self.subTest(keys=keys), self.assertRaises(UsageError):
                pf.project(board, pf.PIVOT, keys)

    def test_cross_domain_and_wrong_name_rejected(self):
        for domain, name in [("market_consultant", "过程数据"), ("qingcheng", "过程数据报表-青橙")]:
            args = SimpleNamespace(domain=domain, dashboard_id=pf.PROD.dashboard_id, expected_dashboard_name=name)
            with self.assertRaises(UsageError):
                pf.preflight(args, pf.PROD, "a" * 64)

    def test_shape_and_reject_bad_field(self):
        board, _ = fixture()
        field = board.units[pf.PIVOT]["unitFilterList"][0]
        dim = pf.leaf_config(field)
        self.assertNotIn("filterUnitId", dim)
        self.assertEqual(dim["fieldId"], "695197")
        self.assertEqual(dim["format"]["displayFilterName"], "年级")
        for change in (dict(fieldId="275418"), dict(fieldType=1), dict(showName="xiaozu")):
            with self.assertRaises(UsageError):
                pf.leaf_config({**field, **change})

    def test_drift_and_shared_leaf_rejected(self):
        for key in ("label", "share", "changed_source", "layout"):
            board, leaves = fixture()
            if key == "label":
                board.units[pf.PIVOT]["unitFilterList"][0]["format"]["displayFilterName"] = "other"
            if key == "share":
                board.units["unit_17"]["filterUnitId"] = pf.ORIGINAL[0]
            if key == "changed_source":
                leaves[pf.ORIGINAL[2]]["unitDimensionList"][0]["fieldId"] = "695201"
            if key == "layout":
                board.schema["componentsTree"][0]["filterConfigList"].reverse()
            with self.subTest(key=key), self.assertRaises(UsageError):
                pf.verify_controls(board, pf.PROD, pf.PIVOT, leaves, before=True)

    def test_no_overwrite_on_unknown_state(self):
        board, _ = fixture()
        with patch.object(pf, "assert_version"), patch.object(pf.q, "checked_config", return_value={"other": 1}), \
                patch.object(pf.q, "config_state", side_effect=lambda c: c), \
                patch.object(pf, "_write_dashboard_schema") as schema, patch.object(pf, "_write_unit_detail") as pivot:
            with self.assertRaises(UsageError):
                pf.restore(None, pf.PROD, dict(unit_id=pf.PIVOT, public={}), board, None,
                           None, dict(writes=[]), None)
            schema.assert_not_called()
            pivot.assert_not_called()

    def test_duplicate_source_requires_a_unique_visible_tree_field(self):
        page = MagicMock()
        page.get_by_text.return_value.count.return_value = 2
        tree = page.locator.return_value.get_by_text.return_value
        tree.count.return_value = 2
        with patch.object(ui, "_drag_between_locators") as drag, self.assertRaises(UsageError):
            ui._drag_field_to_slot(page, "grade_1", "筛选")
        drag.assert_not_called()
        tree.count.return_value = 1
        target = page.get_by_text.return_value.nth.return_value.locator.return_value
        target.get_by_text.return_value.count.return_value = 1
        with patch.object(ui, "_drag_between_locators") as drag:
            ui._drag_field_to_slot(page, "grade_1", "筛选")
        drag.assert_called_once_with(page, tree.locator.return_value, target, "grade_1->筛选")
