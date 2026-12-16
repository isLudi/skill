"""Cross-dashboard native tab projections and local readback, without platform calls."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard.cli import main
from read_dashboard.edit_profile import build_dashboard_snapshot, canonical_sha256
from read_dashboard.native_pivot_tabs import pivot_slots, verify_pivot_tabs
from read_dashboard.dashboard_change import require_complete_profile


def pivot(i):
    return dict(componentName="PivotTable", id=f"node_{i}", props=dict(settings=dict(
        unitId=f"unit_{i}", componentType="u_pivot", componentName=f"P{i}", isShowComponentName=True,
        filterConfigList=[dict(filterUnitId=f"filter_{i}")])))


def profile(domain, board, count):
    slots = pivot_slots([pivot(i) for i in range(count)], [f"T{i}" for i in range(count)],
                        [f"k{i}" for i in range(count)], height=9)
    tab = dict(componentName="SingleTabs", id="tabs", props=dict(componentName="Report", list=slots))
    data = [dict(unit_id=f"unit_{i}", unit_type="u_pivot", component=dict(component_id=f"node_{i}"))
            for i in range(count)]
    snapshot = build_dashboard_snapshot(
        domain=domain, dashboard_id=board, dashboard_name="Demo", version_id="draft", html_id=None,
        dashboard_html=dict(componentsTree=[tab]), pivot_units=data, public_filters={})
    return dict(artifact_type="DashboardProfile", domain=domain, dashboard_id=board, version_id="draft",
                source="taitan_edit_readonly", ok=True, complete=True, snapshot=snapshot,
                profile_sha256=canonical_sha256(snapshot))


class NativePivotTests(unittest.TestCase):
    def test_projection_preserves_bindings_and_rejects_collisions(self):
        children = [pivot(1), pivot(2)]
        original = deepcopy(children)
        slots = pivot_slots(children, ["A", "B"], ["a", "b"], height=12)
        self.assertEqual(children, original)
        for slot, node in zip(slots, children, strict=True):
            projected = slot["children"]["value"][0]
            self.assertEqual(slot["layouts"][0]["i"], ".$" + node["id"])
            self.assertFalse(projected["props"]["settings"]["isShowComponentName"])
            self.assertEqual(projected["props"]["settings"]["filterConfigList"],
                             node["props"]["settings"]["filterConfigList"])
        for keys in (["a", "a"], ["1", "b"], ["a"], ["", "b"]):
            with self.assertRaises(UsageError):
                pivot_slots(children, ["A", "B"], keys, height=10)
        children[1]["props"]["settings"]["unitId"] = "unit_1"
        with self.assertRaises(UsageError):
            pivot_slots(children, ["A", "B"], ["a", "b"], height=10)

    def run_cli(self, raw, count, **overrides):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            args = ["check-pivot-tabs", "--profile", str(path), "--dashboard-id", overrides.get("id", raw["dashboard_id"]),
                    "--domain", overrides.get("domain", raw["domain"]), "--container-id", "tabs", "--title", "Report"]
            for i in range(count):
                args.extend(["--tab", f"T{i}", f"unit_{i}"])
            with patch("_shared.browser.launch_context", side_effect=AssertionError("Offline only")), \
                    redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                code = main(args)
            self.assertEqual(list(Path(tmp).iterdir()), [path])
            return code, json.loads(out.getvalue()) if code == 0 else None

    def test_offline_checks_bind_multiple_boards_and_tab_counts(self):
        for domain, board, count in (("market_consultant", "dashboard_31", 2), ("qingcheng", "dashboard_49", 4)):
            raw = profile(domain, board, count)
            code, result = self.run_cli(raw, count)
            self.assertEqual(code, 0)
            self.assertEqual((result["write_calls"], result["tab_count"], result["dashboard_id"]), (0, count, board))
            self.assertEqual(result["profile_sha256"], raw["profile_sha256"])
            self.assertEqual(self.run_cli(raw, count - 1)[0], 2)

    def test_wrong_scope_incomplete_or_tampered_snapshot_fails(self):
        raw = profile("qingcheng", "dashboard_1", 2)
        self.assertEqual(self.run_cli(raw, 2, id="dashboard_2")[0], 2)
        self.assertEqual(self.run_cli(raw, 2, domain="market_consultant")[0], 2)
        self.assertEqual(self.run_cli(dict(raw, complete=False), 2)[0], 2)
        raw["snapshot"]["data_units"][0]["component_id"] = "wrong"
        self.assertEqual(self.run_cli(raw, 2)[0], 2)
        raw["profile_sha256"] = canonical_sha256(raw["snapshot"])
        self.assertEqual(self.run_cli(raw, 2)[0], 2)

    def test_readback_rejects_wrong_order_duplicate_keys_and_extra_members(self):
        for fault in ("order", "keys", "members", "container", "unit", "type"):
            actual = require_complete_profile(profile("qingcheng", "dashboard_1", 2))
            first, second, tab = actual["components"]
            slots = tab["config"]["slots"]
            if fault == "order":
                slots.reverse()
            elif fault == "keys":
                slots[1]["key"] = second["tab_id"] = slots[0]["key"]
            elif fault == "members":
                slots[0]["component_ids"].append("unexpected")
            elif fault == "container":
                first["container_id"] = "other"
            elif fault == "unit":
                first["unit_id"] = second["unit_id"]
            else:
                first["component_type"] = "u_bar"
            with self.subTest(fault=fault), self.assertRaises(UsageError):
                verify_pivot_tabs(actual, container_id="tabs", title="Report",
                                  labels=["T0", "T1"], unit_ids=["unit_0", "unit_1"])

    def test_explicit_additional_filter_does_not_relax_other_slots(self):
        actual = require_complete_profile(profile("market_consultant", "dashboard_2", 2))
        slots = actual["components"][-1]["config"]["slots"]
        slots[0]["component_ids"].append("filter")
        actual["components"].append(dict(component_id="filter", component_type="filter", container_id="tabs",
                                         tab_id="k0"))
        params = dict(container_id="tabs", title="Report", labels=["T0", "T1"], unit_ids=["unit_0", "unit_1"])
        with self.assertRaises(UsageError):
            verify_pivot_tabs(actual, **params)
        verify_pivot_tabs(actual, **params, slot_sizes=[2, 1])
