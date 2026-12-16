from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT.parent / "usql-web-query-operator/scripts"))
import governed_temp_table_sync as workflow
from governed_temp_table_event_service import families_for_chat, is_chat_approver, parse_command
from usql_web_query.manual_table_registry import ManualTableRegistry

QING = "oc_e604e064976c022ab4289fc2fb979332"
MARKET = "oc_7b9873ee89b18d11cf60c8768c6eba9e"
CUIHAO = "ou_6ed2164f47fc0634ca45fd3cb02fa384"
OWNER = "ou_adde1ef52a52e60a272fb4b8a416eb01"


class QingChannelTests(unittest.TestCase):
    def setUp(self):
        self.registry = workflow.load_registry(ROOT / "references/workflow_registry.json")
        self.family = workflow.family_map(self.registry)["qing_channel"]

    @staticmethod
    def row(name, channel="原渠道"):
        return {"rule_name": name, "channel_map": "公海", "channel": channel}

    def test_named_sources_and_group_are_both_required(self):
        for name in ("qing_channel.xlsx", "20261211_qing_channel_v2.xlsx", "青橙渠道映射表（1）.xlsx"):
            for sender in (CUIHAO, OWNER):
                message = {"msg_type": "file", "chat_id": QING, "sender": {"id": sender},
                           "content": f'<file key="file_test" name="{name}"/>'}
                self.assertEqual(workflow.classify_source_message(self.registry, message), "qing_channel")
                message["chat_id"] = MARKET
                self.assertIsNone(workflow.classify_source_message(self.registry, message))
        message = {"msg_type": "file", "chat_id": QING, "sender": {"id": "ou_other"},
                   "content": '<file key="file_test" name="qing_channel.xlsx"/>'}
        self.assertIsNone(workflow.classify_source_message(self.registry, message))

    def test_command_and_approval_are_chat_scoped(self):
        config = {"bot_names": ["管家"], "chat_ids": [QING, MARKET],
                  "approver_ids": [OWNER], "approver_ids_by_chat": {QING: [CUIHAO]}}
        for actor in (OWNER, CUIHAO):
            self.assertTrue(is_chat_approver(config, actor, QING))
        self.assertFalse(is_chat_approver(config, CUIHAO, MARKET))
        for action in ("预检", "上传"):
            command = f"@管家 {action} qing_channel"
            intent = parse_command(command, config, self.registry, families_for_chat(self.registry, QING))
            self.assertEqual(intent.family_ids, ["qing_channel"])
            intent = parse_command(command, config, self.registry, families_for_chat(self.registry, MARKET))
            self.assertEqual(intent.action, "unknown")

    def test_incremental_patch_updates_adds_and_preserves_unmentioned_rules(self):
        target = [self.row("保留规则"), self.row("修改规则")]
        patch = [self.row("修改规则", "新渠道"), self.row("新增规则", "新增渠道")]
        merged, effective, diff = workflow.merge_records(self.family, target, target, patch, patch)
        self.assertEqual({r["rule_name"]: r for r in merged}, {
            "保留规则": target[0], "修改规则": patch[0], "新增规则": patch[1]})
        self.assertEqual(merged, effective)
        self.assertEqual(diff["deleted_slices"], [])
        self.assertEqual(diff["target_rows_after"], 3)
        self.assertTrue(diff["changed"])
        self.assertEqual(workflow.validate_source_records(self.family, effective), [])

    def test_single_row_patch_passes_without_qici_and_replay_is_unchanged(self):
        now = datetime.now(timezone.utc)
        target, patch = [self.row("已有规则")], [self.row("新规则")]
        message = {"create_time": now.isoformat()}
        report = workflow.evaluate_source_quality(self.family, message, patch, target, now=now)
        self.assertEqual(report["status"], "pass")
        merged, effective, _ = workflow.merge_records(self.family, target, target, patch, patch)
        _, _, diff = workflow.merge_records(self.family, merged, effective, patch, patch)
        self.assertFalse(diff["changed"])
        report = workflow.evaluate_source_quality(self.family, message, patch, [], now=now)
        self.assertEqual(report["status"], "blocked")

    def test_empty_duplicates_blanks_and_expired_attachments_block(self):
        now = datetime.now(timezone.utc)
        row = self.row("已有规则")
        for rows in ([], [row, row], [{**row, "channel": ""}]):
            self.assertTrue(workflow.validate_source_records(self.family, rows))
        report = workflow.evaluate_source_quality(self.family,
            {"create_time": (now - timedelta(hours=361)).isoformat()}, [row], [row], now=now)
        self.assertEqual(report["status"], "blocked")
        self.assertIn("source_max_age", {x["rule"] for x in report["issues"]})

    def test_upload_registry_matches_complete_workbook_contract(self):
        registry = ManualTableRegistry.load()
        target, entry = registry.infer_target_table(Path(self.family["target_workbook"]), None)
        self.assertEqual(target, self.family["platform_temp_table"])
        self.assertEqual(entry.raw["headers"], self.family["target_columns"])
        self.assertEqual(entry.raw["sheet"], self.family["target_sheet"])
        self.assertIn({"type": "unique_key", "columns": ["rule_name"]}, entry.raw["validation_rules"])


if __name__ == "__main__":
    unittest.main()
