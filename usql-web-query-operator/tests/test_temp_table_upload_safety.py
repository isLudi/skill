from __future__ import annotations

import sys
import tempfile
import unittest
import io
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from _shared.errors import UsageError
from usql_web_query.commands.upload_temp_table import assert_file_unchanged, assert_import_row_count, cmd_upload_temp_table, file_sha256
from usql_web_query.temp_table_upload import (
    advance_to_mapping, find_matching_history_row, install_reuse_request_guard, matching_table_ids, navigate_query_page, validate_mapping_fields,
    MappingNotReady, validate_reuse_mapping,
)


class TempTableUploadSafetyTests(unittest.TestCase):
    def test_reuse_rejects_swapped_fields_even_when_target_set_matches(self):
        frame = MagicMock()
        rows = frame.locator.return_value.last.locator.return_value
        rows.count.return_value = 2
        def row(index):
            cells = MagicMock()
            cells.count.return_value = 5
            def cell(col):
                field = self._mapping_cell(col, ["goal", "cost"][index])
                if col == 2:
                    field.inner_text.return_value = ["cost", "goal"][index]
                return field
            cells.nth.side_effect = cell
            return SimpleNamespace(locator=lambda _: cells)
        rows.nth.side_effect = row
        with self.assertRaisesRegex(UsageError, "mismatched source and target"):
            validate_mapping_fields(frame, "lvshuai01_test", verified_display_alias="lvshuai01_lvshuai01_test",
                                    expected_fields=["cost", "goal"], timeout_ms=0)

    def test_reuse_reloads_incomplete_mapping_only_once_with_verified_preview(self):
        module = "usql_web_query.temp_table_upload"
        frame = MagicMock()
        preview = frame.locator.return_value.last
        selected = MagicMock()
        selected.count.return_value = 1
        selected.first.inner_text.return_value = "lvshuai01_cost"
        radios, headers = MagicMock(), MagicMock()
        radios.all_inner_texts.return_value = ["复用现有表", "覆盖"]
        headers.all_inner_texts.return_value = ["", "cost", "goal"]
        preview.locator.side_effect = lambda selector: {
            ".ant-select-selection-item:visible": selected,
            ".ant-radio-wrapper-checked:visible": radios,
            "thead th:visible": headers,
        }[selector]
        def run():
            return validate_reuse_mapping(frame, "lvshuai01_cost", verified_display_alias="lvshuai01_lvshuai01_cost",
                                          expected_fields=["cost", "goal"], import_mode="overwrite")
        for second in (["cost", "goal"], MappingNotReady("missing")):
            with patch(module + ".validate_mapping_fields", side_effect=[MappingNotReady("missing"), second]) as validate, \
                 patch(module + ".click_modal_button") as back, patch(module + ".advance_to_mapping") as advance:
                if isinstance(second, Exception):
                    with self.assertRaises(MappingNotReady):
                        run()
                else:
                    self.assertEqual(run(), second)
                self.assertEqual(validate.call_count, 2)
                back.assert_called_once_with(frame, "上一步")
                advance.assert_called_once_with(frame, "lvshuai01_cost")
        for control, wrong_value in ((selected.first.inner_text, "lvshuai01_other"),
                                     (radios.all_inner_texts, ["复用现有表", "追加"]),
                                     (headers.all_inner_texts, ["", "goal", "cost"])):
            original = control.return_value
            control.return_value = wrong_value
            with patch(module + ".validate_mapping_fields", side_effect=MappingNotReady("missing")), \
                 patch(module + ".click_modal_button"), patch(module + ".advance_to_mapping") as advance:
                with self.assertRaisesRegex(UsageError, "field mapping"):
                    run()
                advance.assert_not_called()
            control.return_value = original

    def test_quotes_and_wrong_identity_are_not_recoverable_mapping_timeouts(self):
        module = "usql_web_query.temp_table_upload"
        for reason in ("contains quote characters", "target differs", "unselected source column"):
            with patch(module + ".validate_mapping_fields", side_effect=UsageError(reason)), \
                 patch(module + ".click_modal_button") as back:
                with self.assertRaisesRegex(UsageError, reason):
                    validate_reuse_mapping(MagicMock(), "lvshuai01_cost", verified_display_alias="lvshuai01_lvshuai01_cost",
                                           expected_fields=["cost"], import_mode="overwrite")
                back.assert_not_called()

    def test_empty_mapping_is_distinguished_from_invalid_field_values(self):
        frame = MagicMock()
        rows = frame.locator.return_value.last.locator.return_value
        rows.count.return_value = 0
        with self.assertRaisesRegex(MappingNotReady, "no loaded data rows"):
            validate_mapping_fields(frame, "lvshuai01_test", timeout_ms=0)
        rows.count.return_value = 1
        cells = rows.nth.return_value.locator.return_value
        cells.count.return_value = 5
        cells.nth.side_effect = lambda col: self._mapping_cell(col, '"cost"')
        with self.assertRaisesRegex(UsageError, "quote characters") as caught:
            validate_mapping_fields(frame, "lvshuai01_test", timeout_ms=0)
        self.assertNotIsInstance(caught.exception, MappingNotReady)

    def test_governed_upload_cannot_prompt_for_missing_login_input(self):
        page = MagicMock()
        page.url = "https://cas.baijia.com/login"
        args = SimpleNamespace(expected_account="lvshuai01", username=None, password=None)
        with patch("_shared.auth.fill_login_if_present") as interactive_login:
            with self.assertRaisesRegex(UsageError, "login required"):
                navigate_query_page(page, args)
            interactive_login.assert_not_called()

    def test_governed_upload_can_use_existing_session_without_prompt(self):
        page = MagicMock()
        page.url = "https://example.test/sql/"
        args = SimpleNamespace(expected_account="lvshuai01", username=None, password=None)
        with patch("_shared.auth.fill_login_if_present") as interactive_login:
            navigate_query_page(page, args)
            interactive_login.assert_not_called()

    def test_history_requires_matching_target_file_and_new_import_time(self):
        started = datetime(2026, 11, 14, 14, 30, 0)
        rows = [
            {"临时表名": "lvshuai01_other", "源文件": "cost.xlsx", "导入时间": "2026-11-14 14:30:01", "状态": "成功"},
            {"临时表名": "lvshuai01_cost", "源文件": "other.xlsx", "导入时间": "2026-11-14 14:30:01", "状态": "成功"},
            {"临时表名": "lvshuai01_cost", "源文件": "cost.xlsx", "导入时间": "2026-11-14 14:20:00", "状态": "成功"},
        ]
        self.assertIsNone(find_matching_history_row(rows, "cost", "lvshuai01_cost", started_at=started))
        matching = {"临时表名": "lvshuai01_cost", "源文件": "cost20261114.xlsx", "导入时间": "2026-11-14 14:30:01", "状态": "成功"}
        self.assertEqual(find_matching_history_row([*rows, matching], "cost", "lvshuai01_cost", started_at=started), matching)

    def test_file_hash_and_imported_count_are_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "table.csv"
            file.write_text("name\na\n", encoding="utf-8")
            expected = file_sha256(file)
            self.assertEqual(assert_file_unchanged(file, expected), expected)
            file.write_text("name\nb\n", encoding="utf-8")
            with self.assertRaisesRegex(UsageError, "SHA-256 changed"):
                assert_file_unchanged(file, expected)
        assert_import_row_count({"数据量": "10,079"}, 10079)
        with self.assertRaisesRegex(UsageError, "row count does not match"):
            assert_import_row_count({"数据量": "10,078"}, 10079)
        with self.assertRaisesRegex(UsageError, "row count does not match"):
            assert_import_row_count({}, 10079)

    def test_quoted_or_duplicate_mapping_columns_are_rejected(self):
        frame = MagicMock()
        modal = MagicMock()
        rows = MagicMock()
        frame.locator.return_value.last = modal
        modal.locator.return_value = rows
        rows.count.return_value = 2
        for fields, allowed in [(["channel", "channel_group"], True),
                                (['"channel"', '"channel_group"'], False),
                                (["channel", "CHANNEL"], False)]:
            def row(index):
                cells = MagicMock()
                cells.count.return_value = 5
                cells.nth.side_effect = lambda col: self._mapping_cell(col, fields[index])
                return SimpleNamespace(locator=lambda _: cells)
            rows.nth.side_effect = row
            if allowed:
                self.assertEqual(validate_mapping_fields(frame, "lvshuai01_test"), fields)
            else:
                with self.assertRaises(UsageError):
                    validate_mapping_fields(frame, "lvshuai01_test", timeout_ms=0)

    @staticmethod
    def _mapping_cell(column, field):
        cell = MagicMock()
        cell.inner_text.return_value = {1: "source.xlsx", 3: "lvshuai01_test"}.get(column, "")
        input_box = MagicMock()
        input_box.count.return_value = 1
        input_box.first.input_value.return_value = field
        cell.locator.return_value = input_box
        return cell

    def test_wrong_live_identity_stops_before_opening_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / "table.csv"
            file.write_text("name\na\n", encoding="utf-8")
            args = SimpleNamespace(env_file=None, username=None, password=None, expected_account="lvshuai01",
                                   file=file, file_type="csv", expected_file_sha256=file_sha256(file),
                                   expected_data_rows=1, registry_path=None, target_table="lvshuai01_table",
                                   validate_manual_table=True, strict_validation=False, state_path=root / "state.json",
                                   artifacts_dir=root / "artifacts", headed=False, browser_channel=None,
                                   executable_path=None, header_row=True, debug_artifacts=False,
                                   target_mode="new", import_mode="overwrite", timeout_ms=1000, keep_history_open=False)
            registry = MagicMock()
            registry.infer_target_table.return_value = ("lvshuai01_table", None)
            browser, context = MagicMock(), MagicMock()
            module = "usql_web_query.commands.upload_temp_table"
            with patch(module + ".query_credentials", return_value=("lvshuai01", "test-secret")), \
                 patch(module + ".ManualTableRegistry.load", return_value=registry), \
                 patch(module + ".validate_manual_table", return_value={"checked": True, "ok": True, "status": "passed"}), \
                 patch(module + ".import_playwright") as playwright, \
                 patch(module + ".launch_context", return_value=(browser, context)), \
                 patch(module + ".navigate_query_page"), \
                 patch(module + ".verify_query_identity", side_effect=UsageError("wrong live account")), \
                 patch(module + ".open_temp_table_panel") as open_panel, \
                 redirect_stdout(io.StringIO()):
                playwright.return_value.return_value.__enter__.return_value = MagicMock()
                self.assertEqual(cmd_upload_temp_table(args), 1)
                open_panel.assert_not_called()

    def test_rejects_double_prefixed_mapping_target(self):
        frame = MagicMock()
        modal = MagicMock()
        rows = MagicMock()
        frame.locator.return_value.last = modal
        modal.locator.return_value = rows
        rows.count.return_value = 1
        cells = MagicMock()
        cells.count.return_value = 5
        def cell(column):
            value = self._mapping_cell(column, "channel")
            if column == 3:
                value.inner_text.return_value = "lvshuai01_lvshuai01_test"
            return value
        cells.nth.side_effect = cell
        rows.nth.return_value.locator.return_value = cells
        with self.assertRaisesRegex(UsageError, "target differs"):
            validate_mapping_fields(frame, "lvshuai01_test", timeout_ms=0)
        self.assertEqual(validate_mapping_fields(frame, "lvshuai01_test",
                                                verified_display_alias="lvshuai01_lvshuai01_test"), ["channel"])

    def test_reuse_request_must_match_live_table_id_and_overwrite_mode(self):
        payload = {"data": [{"id": 14049, "name": "lvshuai01_jiagou_zx"},
                            {"id": 123, "name": "lvshuai01_other"}]}
        self.assertEqual(matching_table_ids(payload, "lvshuai01_jiagou_zx"), {"14049"})
        for table_id, mode, allowed in [(14049, 1, True), (123, 1, False), (14049, 2, False)]:
            context, route = MagicMock(), MagicMock()
            state = install_reuse_request_guard(context, "14049", "overwrite")
            guard = context.route.call_args.args[1]
            request = SimpleNamespace(url="https://example.test/uanalysis-sql/api/tempTable/reuseTable",
                                      method="POST", post_data_json={"tableId": table_id, "type": mode})
            guard(route, request)
            self.assertEqual(route.continue_.called, allowed)
            self.assertEqual(route.abort.called, not allowed)
            self.assertEqual(bool(state["error"]), not allowed)

    def test_mapping_waits_for_complete_stable_rows(self):
        frame = MagicMock()
        with patch("usql_web_query.temp_table_upload._read_mapping_fields", side_effect=[
            UsageError("mapping rows not loaded"), ["channel"], ["channel", "grade"], ["channel", "grade"],
        ]) as read:
            self.assertEqual(validate_mapping_fields(frame, "lvshuai01_test", expected_fields=["channel", "grade"]), ["channel", "grade"])
        self.assertEqual(read.call_count, 4)
        self.assertEqual(frame.wait_for_timeout.call_count, 3)

    def test_loaded_mapping_is_checked_even_when_summary_omits_the_table_name(self):
        frame = MagicMock()
        module = "usql_web_query.temp_table_upload"
        with patch(module + ".click_modal_button"), patch(module + ".active_modal") as modal, \
             patch(module + "._visible_modal_text", return_value="目标表信息 开始导入"), \
             patch(module + "._read_mapping_fields", return_value=["channel"]):
            advance_to_mapping(frame, "lvshuai01_test")
            self.assertEqual(validate_mapping_fields(frame, "lvshuai01_test", expected_fields=["channel"]), ["channel"])

    def test_complete_mapping_must_match_all_verified_workbook_columns(self):
        with patch("usql_web_query.temp_table_upload._read_mapping_fields", return_value=["channel", "wrong_field"]):
            with self.assertRaisesRegex(UsageError, "verified workbook columns"):
                validate_mapping_fields(MagicMock(), "lvshuai01_test", expected_fields=["channel", "grade"], timeout_ms=0)


if __name__ == "__main__":
    unittest.main()
