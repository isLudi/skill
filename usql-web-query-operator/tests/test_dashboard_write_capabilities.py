from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from _shared.errors import UsageError  # noqa: E402
from _shared.fs_utils import safe_artifact_dir  # noqa: E402
from read_dashboard.write_capabilities import (  # noqa: E402
    build_probe_artifact,
    load_capability_registry,
    preflight_manual_probe,
    registry_summary,
    request_key_paths,
)


class DashboardWriteCapabilityRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.registry = load_capability_registry()

    def test_registry_exposes_verified_p4b_apply_operations(self) -> None:
        summary = registry_summary(self.registry)
        self.assertEqual(56, summary["capability_count"])
        self.assertEqual(
            {"allowlisted": 46, "blocked": 6, "sandbox_only": 3, "separate_confirmation": 1},
            summary["by_write_policy"],
        )
        self.assertEqual(
            [
                "align_qingcheng_conversion_tabs_draft",
                "align_qingcheng_sec_3791_call_rate",
                "align_qingcheng_sec_call_metrics",
                "align_qingcheng_sec_columns_draft",
                "align_qingcheng_sec_process_period",
                "align_sec_process_display_draft",
                "append_market_channel_tabs_draft",
                "append_market_outbound_2h_draft",
                "append_market_outbound_stages_draft",
                "append_market_pace_rates_draft",
                "append_new_dataset_pivots_to_draft",
                "append_qingcheng_ops_course_pivot_draft",
                "append_qingcheng_process_channel_tabs_draft",
                "append_same_model_pivot_to_draft",
                "assemble_new_dashboard",
                "assemble_tab_slots",
                "create_bar_component",
                "create_dashboard",
                "create_formula",
                "create_metric_group_component",
                "create_pie_component",
                "create_pivot_component",
                "create_public_filter",
                "create_tab_container",
                "create_text_component",
                "group_appended_pivots_in_tabs_draft",
                "group_sec_daily_advisor_supervisor_draft",
                "rebind_dashboard_dataset_draft",
                "rebind_period_and_date_dimensions_draft",
                "rebuild_qingcheng_partner_filters_draft",
                "rename_new_component_metrics",
                "rename_qingcheng_order_rate_titles",
                "retire_qingcheng_ops_public_tabs_draft",
                "style_new_components",
                "sync_existing_pivot_fields_from_same_model_source",
                "update_component_fields",
                "update_component_filter_label",
                "update_component_title",
                "update_filter_dynamic_default",
                "update_formula",
                "update_layout",
                "update_public_filter_title",
                "update_qingcheng_ops_advisor_rate",
                "update_qingcheng_shared_advisor_rate",
                "update_tab_label",
                "update_theme",
            ],
            summary["allowlisted_operations"],
        )
        self.assertEqual(
            ["change_draft_conversion_ratio_denominators", "configure_pivot_ratio_fields_draft", "rebuild_pivot_unit_by_copy"],
            summary["sandbox_only_operations"],
        )
        self.assertEqual(["publish_dashboard"], summary["separate_confirmation_operations"])
        self.assertEqual(
            [
                "bind_dataset",
                "clone_dashboard",
                "move_dashboard_folder",
                "replace_pivot_measure_fields",
                "update_component_filter",
                "update_permissions",
            ],
            summary["blocked_operations"],
        )
        self.assertEqual(
            "creation_saga_no_auto_delete",
            next(
                item
                for item in self.registry["capabilities"]
                if item["operation"] == "create_dashboard"
            )["recovery_policy"],
        )
        self.assertEqual(
            "compensating_restore",
            next(
                item
                for item in self.registry["capabilities"]
                if item["operation"] == "update_layout"
            )["transaction_class"],
        )

    def test_conversion_tabs_are_verified_and_scoped(self) -> None:
        from read_dashboard.commands.qingcheng_conversion_tabs import (
            ENDPOINTS, PREREQUISITES, cmd_qingcheng_conversion_tabs,
        )
        from read_dashboard.draft_guard import draft_registry_hash
        from read_dashboard.write_capabilities import capability_by_operation

        operation = "align_qingcheng_conversion_tabs_draft"
        cap = capability_by_operation(self.registry, operation)
        self.assertEqual(cap["phase"], "draft")
        self.assertEqual((cap["maturity"], cap["write_policy"], cap["readback_coverage"]),
                         ("verified", "allowlisted", "full"))
        self.assertEqual(cap["transaction_class"], "compensating_restore")
        self.assertEqual(cap["recovery_policy"], "compensating_restore")
        self.assertEqual(cap["adapter"],
                         "read_dashboard.commands.qingcheng_conversion_tabs.cmd_qingcheng_conversion_tabs")
        self.assertEqual(cap["write_endpoints"], [
            "config/update/unit", "config/update/public/relation/unit", "config/save/dashboardHtml",
        ])
        self.assertEqual(PREREQUISITES, ("update_component_fields", "update_tab_label", "update_layout"))
        self.assertIn("references/dashboard_qingcheng_conversion_tabs_sandbox_evidence.json",
                      [entry["source_path"] for entry in cap["evidence"]])
        self.assertEqual(
            draft_registry_hash(operation, cmd_qingcheng_conversion_tabs,
                                endpoints=ENDPOINTS, prerequisites=PREREQUISITES),
            self.registry["registry_sha256"],
        )

    def test_process_channel_tabs_are_verified_and_scoped(self) -> None:
        from read_dashboard.commands.qingcheng_process_channel_tabs import (
            ENDPOINTS, cmd_qingcheng_process_channel_tabs,
        )
        from read_dashboard.draft_guard import draft_registry_hash
        from read_dashboard.qingcheng_process_channel_tabs import OPERATION, READBACK
        from read_dashboard.write_capabilities import capability_by_operation

        cap = capability_by_operation(self.registry, OPERATION)
        self.assertEqual(
            (cap["phase"], cap["risk"], cap["maturity"], cap["write_policy"], cap["readback_coverage"]),
            ("draft", "high", "verified", "allowlisted", "full"),
        )
        self.assertEqual(cap["transaction_class"], "creation_saga")
        self.assertEqual(cap["recovery_policy"], "creation_saga_no_auto_delete")
        self.assertEqual(cap["adapter"], "read_dashboard.commands.qingcheng_process_channel_tabs.cmd_qingcheng_process_channel_tabs")
        self.assertEqual(cap["write_endpoints"], ["config/update/unit", "config/save/dashboardHtml",
                                                  "config/update/public/relation/unit"])
        self.assertEqual(cap["readback_endpoints"], list(READBACK))
        self.assertIn("references/dashboard_qingcheng_process_channel_tabs_evidence_20261227.json",
                      [entry["source_path"] for entry in cap["evidence"]])
        self.assertEqual(
            draft_registry_hash(OPERATION, cmd_qingcheng_process_channel_tabs,
                                endpoints=ENDPOINTS, creates_resources=True),
            self.registry["registry_sha256"],
        )

    def test_manual_probe_requires_visible_confirmed_sandbox(self) -> None:
        with self.assertRaisesRegex(UsageError, "confirm-sandbox-write"):
            preflight_manual_probe(
                self.registry,
                operation="update_layout",
                dashboard_id="dashboard_123",
                expected_dashboard_name="P4A sandbox",
                domain="market_consultant",
                headed=True,
                confirmed=False,
            )
        with self.assertRaisesRegex(UsageError, "requires --headed"):
            preflight_manual_probe(
                self.registry,
                operation="update_layout",
                dashboard_id="dashboard_123",
                expected_dashboard_name="P4A sandbox",
                domain="market_consultant",
                headed=False,
                confirmed=True,
            )

    def test_publish_and_permissions_are_not_manual_probe_operations(self) -> None:
        for operation in ("publish_dashboard", "update_permissions"):
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(UsageError, "not eligible"):
                    preflight_manual_probe(
                        self.registry,
                        operation=operation,
                        dashboard_id="dashboard_123",
                        expected_dashboard_name="P4A sandbox",
                        domain="market_consultant",
                        headed=True,
                        confirmed=True,
                    )

    def test_manual_probe_rejects_business_dashboard_name(self) -> None:
        with self.assertRaisesRegex(UsageError, "Sandbox dashboard name"):
            preflight_manual_probe(
                self.registry,
                operation="update_layout",
                dashboard_id="dashboard_123",
                expected_dashboard_name="市场顾问转化数据",
                domain="market_consultant",
                headed=True,
                confirmed=True,
            )

    def test_request_shape_keeps_keys_not_values(self) -> None:
        payload = {
            "dashboardId": "dashboard_secret",
            "config": {"fieldId": "user_email", "values": ["sensitive"]},
        }
        paths = request_key_paths(payload)
        self.assertIn("dashboardId", paths)
        self.assertIn("config.fieldId", paths)
        self.assertIn("config.values[]", paths)
        self.assertNotIn("dashboard_secret", paths)
        self.assertNotIn("sensitive", paths)

    def test_probe_artifact_never_promotes_registry(self) -> None:
        probe = build_probe_artifact(
            operation="update_layout",
            domain="market_consultant",
            dashboard_id="dashboard_123",
            dashboard_name="P4A sandbox",
            started_at="2026-07-11T00:00:00+00:00",
            before_profile_sha256="a" * 64,
            after_profile_sha256="b" * 64,
            observations=[
                {
                    "method": "POST",
                    "url_path": "/candidate/update",
                    "host": "example.invalid",
                    "payload_bytes": 10,
                    "request_key_paths": ["dashboardId"],
                    "response_status": 200,
                    "response_content_type": "application/json",
                    "blocked": False,
                }
            ],
            blocked_requests=[],
        )
        self.assertEqual("evidence_captured", probe["status"])
        self.assertTrue(probe["profile_changed"])
        self.assertEqual(64, len(probe["probe_sha256"]))
        self.assertNotIn("registry_promoted", probe)

    def test_artifact_directories_are_unique_within_one_second(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first = safe_artifact_dir(root)
            second = safe_artifact_dir(root)
        self.assertNotEqual(first.name, second.name)


if __name__ == "__main__":
    unittest.main()
