from __future__ import annotations

import errno
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from xml.etree import ElementTree

from openpyxl import Workbook, load_workbook


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from governed_temp_table_sync import (  # noqa: E402
    WorkflowError,
    _command_argv,
    _load_source_baselines,
    apply_local,
    assert_plan_source_quality_current,
    build_selection_spec,
    classify_source_message,
    earliest_source_timestamp,
    latest_source_timestamp,
    evaluate_source_quality,
    inspect_external_link_integrity,
    list_chat_messages_bot,
    main,
    merge_records,
    load_registry,
    plan_sync,
    read_records,
    replace_file_with_retry,
    resolve_lark_cli,
    run_json_command,
    run_lark_read_command,
    select_messages,
    select_source_records_for_merge,
    sha256_file,
    source_slice_snapshot,
    transform_source_records,
    update_source_baseline_state,
    validate_source_records,
    write_artifact,
)


SPREADSHEET_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
OFFICE_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MARKUP_COMPATIBILITY_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"
EXTERNAL_LINK_2021_NS = "http://schemas.microsoft.com/office/spreadsheetml/2021/extlinks2021"


def _xml_bytes(element: ElementTree.Element) -> bytes:
    return ElementTree.tostring(element, encoding="utf-8", xml_declaration=True)


def _inject_dual_external_link(workbook_path: Path, external_path: Path) -> None:
    ElementTree.register_namespace("", SPREADSHEET_MAIN_NS)
    ElementTree.register_namespace("r", OFFICE_REL_NS)
    ElementTree.register_namespace("mc", MARKUP_COMPATIBILITY_NS)
    ElementTree.register_namespace("xxl21", EXTERNAL_LINK_2021_NS)

    with zipfile.ZipFile(workbook_path) as archive:
        workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
        sheets = workbook.find(f"{{{SPREADSHEET_MAIN_NS}}}sheets")
        external_references = ElementTree.Element(
            f"{{{SPREADSHEET_MAIN_NS}}}externalReferences"
        )
        ElementTree.SubElement(
            external_references,
            f"{{{SPREADSHEET_MAIN_NS}}}externalReference",
            {f"{{{OFFICE_REL_NS}}}id": "rId99"},
        )
        workbook.insert(list(workbook).index(sheets) + 1, external_references)

        workbook_relationships = ElementTree.fromstring(
            archive.read("xl/_rels/workbook.xml.rels")
        )
        ElementTree.SubElement(
            workbook_relationships,
            f"{{{PACKAGE_REL_NS}}}Relationship",
            {
                "Id": "rId99",
                "Type": f"{OFFICE_REL_NS}/externalLink",
                "Target": "externalLinks/externalLink1.xml",
            },
        )

        content_types = ElementTree.fromstring(archive.read("[Content_Types].xml"))
        ElementTree.SubElement(
            content_types,
            f"{{{CONTENT_TYPES_NS}}}Override",
            {
                "PartName": "/xl/externalLinks/externalLink1.xml",
                "ContentType": (
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.externalLink+xml"
                ),
            },
        )

        worksheet = ElementTree.fromstring(
            archive.read("xl/worksheets/sheet1.xml")
        )
        formula_cell = worksheet.find(
            f".//{{{SPREADSHEET_MAIN_NS}}}c[@r='A2']"
        )
        formula_value = formula_cell.find(f"{{{SPREADSHEET_MAIN_NS}}}v")
        formula_value.text = "7"

        replacements = {
            "xl/workbook.xml": _xml_bytes(workbook),
            "xl/_rels/workbook.xml.rels": _xml_bytes(workbook_relationships),
            "[Content_Types].xml": _xml_bytes(content_types),
            "xl/worksheets/sheet1.xml": _xml_bytes(worksheet),
        }
        entries = [
            (info, replacements.get(info.filename, archive.read(info.filename)))
            for info in archive.infolist()
        ]

    external_link = ElementTree.Element(
        f"{{{SPREADSHEET_MAIN_NS}}}externalLink",
        {f"{{{MARKUP_COMPATIBILITY_NS}}}Ignorable": "xxl21"},
    )
    external_book = ElementTree.SubElement(
        external_link,
        f"{{{SPREADSHEET_MAIN_NS}}}externalBook",
        {f"{{{OFFICE_REL_NS}}}id": "rId1"},
    )
    alternate_urls = ElementTree.SubElement(
        external_book, f"{{{EXTERNAL_LINK_2021_NS}}}alternateUrls"
    )
    ElementTree.SubElement(
        alternate_urls,
        f"{{{EXTERNAL_LINK_2021_NS}}}absoluteUrl",
        {f"{{{OFFICE_REL_NS}}}id": "rId2"},
    )
    sheet_names = ElementTree.SubElement(
        external_book, f"{{{SPREADSHEET_MAIN_NS}}}sheetNames"
    )
    ElementTree.SubElement(
        sheet_names,
        f"{{{SPREADSHEET_MAIN_NS}}}sheetName",
        {"val": "Sheet1"},
    )
    sheet_data_set = ElementTree.SubElement(
        external_book, f"{{{SPREADSHEET_MAIN_NS}}}sheetDataSet"
    )
    sheet_data = ElementTree.SubElement(
        sheet_data_set,
        f"{{{SPREADSHEET_MAIN_NS}}}sheetData",
        {"sheetId": "0"},
    )
    row = ElementTree.SubElement(
        sheet_data, f"{{{SPREADSHEET_MAIN_NS}}}row", {"r": "1"}
    )
    cell = ElementTree.SubElement(
        row,
        f"{{{SPREADSHEET_MAIN_NS}}}cell",
        {"r": "A1", "t": "n"},
    )
    ElementTree.SubElement(cell, f"{{{SPREADSHEET_MAIN_NS}}}v").text = "7"

    external_relationships = ElementTree.Element(
        f"{{{PACKAGE_REL_NS}}}Relationships"
    )
    for relationship_id in ("rId2", "rId1"):
        ElementTree.SubElement(
            external_relationships,
            f"{{{PACKAGE_REL_NS}}}Relationship",
            {
                "Id": relationship_id,
                "Type": f"{OFFICE_REL_NS}/externalLinkPath",
                "Target": external_path.resolve().as_uri(),
                "TargetMode": "External",
            },
        )

    temporary_path = workbook_path.with_name(f"{workbook_path.name}.fixture.tmp")
    with zipfile.ZipFile(temporary_path, "w") as output:
        for info, payload in entries:
            output.writestr(info, payload)
        output.writestr(
            "xl/externalLinks/externalLink1.xml", _xml_bytes(external_link)
        )
        output.writestr(
            "xl/externalLinks/_rels/externalLink1.xml.rels",
            _xml_bytes(external_relationships),
        )
    temporary_path.replace(workbook_path)


class LarkReadRetryTests(unittest.TestCase):
    def test_registered_reads_retry_tls_timeout_and_preserve_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            for operation in (
                "+messages-mget",
                "+messages-search",
                "+chat-messages-list",
                "+messages-resources-download",
            ):
                with self.subTest(operation=operation):
                    args = ["im", operation]
                    if operation == "+messages-resources-download":
                        args.extend(["--output", "source.xlsx"])
                    with mock.patch(
                        "governed_temp_table_sync.run_json_command",
                        side_effect=[WorkflowError("net/http: TLS handshake timeout"), {"ok": True}],
                    ) as run, mock.patch("governed_temp_table_sync.time.sleep") as sleep:
                        self.assertEqual(run_lark_read_command("lark-cli", args, cwd=cwd), {"ok": True})
                    self.assertEqual(run.call_count, 2)
                    self.assertEqual(run.call_args_list[0], run.call_args_list[1])
                    sleep.assert_called_once_with(1.0)

    def test_read_timeout_has_bounded_attempts(self) -> None:
        with mock.patch(
            "governed_temp_table_sync.run_json_command",
            side_effect=subprocess.TimeoutExpired("lark-cli", 60),
        ) as run, mock.patch("governed_temp_table_sync.time.sleep") as sleep:
            with self.assertRaises(subprocess.TimeoutExpired):
                run_lark_read_command("lark-cli", ["im", "+messages-mget"])
        self.assertEqual(run.call_count, 4)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1.0, 2.0, 4.0])

    def test_permission_error_is_not_retried(self) -> None:
        with mock.patch(
            "governed_temp_table_sync.run_json_command",
            side_effect=WorkflowError("permission denied"),
        ) as run, mock.patch("governed_temp_table_sync.time.sleep") as sleep:
            with self.assertRaisesRegex(WorkflowError, "permission denied"):
                run_lark_read_command("lark-cli", ["im", "+messages-mget"])
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()

    def test_partial_download_is_not_retried_or_removed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            partial = cwd / "source.xlsx"

            def fail_after_partial(*args: object, **kwargs: object) -> None:
                partial.write_bytes(b"partial")
                raise subprocess.TimeoutExpired("lark-cli", 60)

            with mock.patch(
                "governed_temp_table_sync.run_json_command", side_effect=fail_after_partial
            ) as run, mock.patch("governed_temp_table_sync.time.sleep") as sleep:
                with self.assertRaises(subprocess.TimeoutExpired):
                    run_lark_read_command(
                        "lark-cli", ["im", "+messages-resources-download", "--output", "source.xlsx"], cwd=cwd
                    )
            self.assertEqual(run.call_count, 1)
            self.assertEqual(partial.read_bytes(), b"partial")
            sleep.assert_not_called()

    def test_write_commands_cannot_use_read_retry_and_remain_single_attempt(self) -> None:
        with mock.patch("governed_temp_table_sync.run_json_command") as run:
            with self.assertRaisesRegex(WorkflowError, "restricted"):
                run_lark_read_command("lark-cli", ["im", "+messages-reply"])
            run.assert_not_called()
        result = SimpleNamespace(
            returncode=1,
            stdout=json.dumps({"ok": False, "error": {"message": "TLS handshake timeout"}}),
            stderr="",
        )
        with mock.patch("governed_temp_table_sync.subprocess.run", return_value=result) as run:
            with self.assertRaisesRegex(WorkflowError, "TLS handshake timeout"):
                run_json_command("lark-cli", ["im", "+messages-reply"])
            self.assertEqual(run.call_count, 1)

    def test_download_cannot_escape_plan_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch("governed_temp_table_sync.run_json_command") as run:
                with self.assertRaisesRegex(WorkflowError, "escaped"):
                    run_lark_read_command(
                        "lark-cli", ["im", "+messages-resources-download", "--output", "../source.xlsx"], cwd=Path(directory)
                    )
                run.assert_not_called()


class QingchengFilenameCompatibilityTests(unittest.TestCase):
    def test_architecture_four_and_eight_digit_periods_keep_routing_boundaries(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")

        def message(filename: str, chat: str = "oc_e604e064976c022ab4289fc2fb979332") -> dict:
            return {"message_id": "om_source", "chat_id": chat, "msg_type": "file",
                    "sender": {"id": "ou_6ed2164f47fc0634ca45fd3cb02fa384"},
                    "content": f'<file key="file_source" name="{filename}"/>'}

        for filename in (
            "0101期带班架构.xlsx", "20270101期带班架构.xlsx",
            "青橙_20270101期_带班架构_v2.xlsx", "带班架构_20270101期.xlsx",
            "1211期带班架构_v2.xlsx", "20270101带班架构.xlsx", "jiagou_db.xlsx",
        ):
            with self.subTest(accepted=filename):
                self.assertEqual(classify_source_message(registry, message(filename)), "period_architecture")
                self.assertNotEqual(classify_source_message(
                    registry, message(filename, "oc_7b9873ee89b18d11cf60c8768c6eba9e")), "period_architecture")
        for filename in (
            "20271期带班架构.xlsx", "202701期带班架构.xlsx", "2027010期带班架构.xlsx",
            "202701011期带班架构.xlsx", "20270101期带班架构.xls",
            "20270101期带班架构.xlsx.exe", "20270101期随意说明带班架构.xlsx",
        ):
            with self.subTest(rejected=filename):
                self.assertIsNone(classify_source_message(registry, message(filename)))

    def test_registered_names_dates_versions_and_copy_suffixes_route_uniquely(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")
        names = {
            "personal_period_goal": ["qing_goal.xlsx", "12月个人期度目标表（1）.xlsx", "2026-12-11_个人期次目标_v2.xlsx"],
            "team_period_goal": ["qing_team_goal_qi.xlsx", "qing_team_g_qi.xlsx", "12月团队期度目标表_更新版.xlsx"],
            "team_month_goal": ["qing_team_goal_moth.xlsx", "qing_team_goal.xlsx", "青橙_团队月度目标表_v2.xlsx"],
            "result_architecture": ["qing_team_jg.xlsx", "20261211_qing_team_jg_v2(1).xlsx", " Qing_Team_Jg (2).XLSX", "青橙_1211期_结果数据架构_更新版.xlsx"],
            "period_architecture": ["jiagou_db.xlsx", "daiban.xlsx", "1211期带班架构_v2.xlsx"],
            "course_schedule": ["qing_daoke.xlsx", "daoke_t_one_six_qing.xlsx", "20261211_青橙行课_更新版.xlsx"],
        }

        def message(filename: str, chat: str = "oc_e604e064976c022ab4289fc2fb979332") -> dict:
            return {"message_id": "om_source", "chat_id": chat, "msg_type": "file",
                    "sender": {"id": "ou_6ed2164f47fc0634ca45fd3cb02fa384"},
                    "content": f'<file key="file_source" name="{filename}"/>'}

        for family, variants in names.items():
            for filename in variants:
                with self.subTest(filename=filename):
                    self.assertEqual(classify_source_message(registry, message(filename)), family)
        for filename in ["0月个人期度目标表.xlsx", "13月团队期度目标表.xlsx", "qing_team_jg_wrong.xlsx", "qing_team_jg.csv", "qing_team_jg.xlsx.exe", "随机文件.xlsx"]:
            with self.subTest(rejected=filename):
                self.assertIsNone(classify_source_message(registry, message(filename)))
        self.assertIsNone(classify_source_message(registry, message("qing_team_jg.xlsx", "oc_7b9873ee89b18d11cf60c8768c6eba9e")))

    def test_cumulative_result_architecture_retains_total_and_per_period_limits(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")
        family = next(f for f in registry["families"] if f["id"] == "result_architecture")
        now = datetime(2026, 12, 10, tzinfo=timezone.utc)
        message = {"create_time": now.isoformat()}
        records = []
        for period in range(34):
            qici = (datetime(2026, 4, 24) + timedelta(weeks=period)).strftime("%Y%m%d期")
            for person in range(120):
                row = {column: f"user{person}" for column in family["target_columns"]}
                row["qici"] = qici
                records.append(row)
        target = records[:-120]
        quality = evaluate_source_quality(family, message, records, target, now=now)
        self.assertEqual(quality["status"], "pass")
        larger_period = records + [dict(records[-1]) for _ in range(43)]
        quality = evaluate_source_quality(family, message, larger_period, target, now=now)
        self.assertTrue(quality["row_count"]["ok"])
        self.assertFalse(quality["relative_change"]["slices"][-1]["ok"])
        self.assertEqual(quality["status"], "blocked")
        over_limit = records + [dict(records[-1]) for _ in range(10001 - len(records))]
        quality = evaluate_source_quality(family, message, over_limit, target, now=now)
        self.assertFalse(quality["row_count"]["ok"])


class MergeWorkflowTests(unittest.TestCase):
    def test_replace_file_with_retry_recovers_from_transient_permission_error(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "candidate.xlsx"
            target = root / "target.xlsx"
            source.write_bytes(b"new")
            target.write_bytes(b"old")
            attempts = []
            original_replace = os.replace

            def flaky_replace(source_path: Path, target_path: Path) -> None:
                attempts.append((source_path, target_path))
                if len(attempts) < 3:
                    raise PermissionError(
                        errno.EACCES,
                        "simulated sharing violation",
                        str(target_path),
                    )
                original_replace(source_path, target_path)

            result = replace_file_with_retry(
                source,
                target,
                max_attempts=3,
                initial_delay_seconds=0,
                replace_func=flaky_replace,
                sleep_func=lambda _: None,
            )

            self.assertEqual(result["attempts"], 3)
            self.assertEqual(result["retries"], 2)
            self.assertEqual(len(result["retry_errors"]), 2)
            self.assertEqual(target.read_bytes(), b"new")
            self.assertFalse(source.exists())

    def test_replace_file_with_retry_reports_persistent_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "candidate.xlsx"
            target = root / "target.xlsx"
            source.write_bytes(b"new")
            target.write_bytes(b"old")
            attempts = []

            def locked_replace(source_path: Path, target_path: Path) -> None:
                attempts.append((source_path, target_path))
                raise PermissionError(
                    errno.EACCES,
                    "simulated sharing violation",
                    str(target_path),
                )

            with self.assertRaisesRegex(
                WorkflowError,
                "Atomic workbook replacement failed after 3 attempt",
            ):
                replace_file_with_retry(
                    source,
                    target,
                    max_attempts=3,
                    initial_delay_seconds=0,
                    replace_func=locked_replace,
                    sleep_func=lambda _: None,
                )

            self.assertEqual(len(attempts), 3)
            self.assertEqual(target.read_bytes(), b"old")
            self.assertEqual(source.read_bytes(), b"new")

    def test_apply_local_persistent_lock_writes_verified_failure_receipt(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_dir = root / "run"
            run_dir.mkdir()
            target = root / "target.xlsx"
            source = run_dir / "source.xlsx"
            stage = run_dir / "stage.xlsx"
            target.write_bytes(b"old")
            source.write_bytes(b"source")
            stage.write_bytes(b"new")

            registry = {
                "domains": {
                    "test": {
                        "business_name": "Test",
                        "chat": {
                            "name": "Test chat",
                            "expected_chat_id": "oc_test",
                        },
                        "default_sender_name": "Source",
                        "default_sender_open_id": "ou_source",
                    }
                },
                "families": [
                    {
                        "id": "test_family",
                        "domain": "test",
                        "source_filename_patterns": ["^source\\.xlsx$"],
                    }
                ],
                "upload_order": ["test_family"],
            }
            registry_path = root / "registry.json"
            registry_path.write_text(
                json.dumps(registry, ensure_ascii=False),
                encoding="utf-8",
            )
            plan = {
                "status": "ready",
                "registry_path": str(registry_path),
                "registry_sha256": sha256_file(registry_path),
                "runtime_dir": str(run_dir),
                "selection": {
                    "family_ids": ["test_family"],
                    "after": None,
                    "explicit_message_ids": {
                        "test_family": "om_test",
                    },
                    "selection_modes": {
                        "test_family": "explicit_message_id",
                    },
                },
                "selected_message_ids": {
                    "test_family": "om_test",
                },
                "tables": [
                    {
                        "family_id": "test_family",
                        "target_path": str(target),
                        "target_before_sha256": sha256_file(target),
                        "target_after_sha256": sha256_file(stage),
                        "source_message": {
                            "download_path": str(source),
                            "source_sha256": sha256_file(source),
                        },
                        "stage_path": str(stage),
                        "diff": {"changed": True},
                        "allow_baseline_target_errors": False,
                        "validation_before": {
                            "error_count": 0,
                            "issues": [],
                        },
                    }
                ],
            }
            plan_path = run_dir / "sync_plan.json"
            plan_sha256 = write_artifact(
                plan_path,
                plan,
                "plan_sha256",
            )
            args = SimpleNamespace(
                plan=plan_path,
                expected_plan_sha256=plan_sha256,
                confirm_local_write=True,
            )

            def persistent_lock(source_path: Path, target_path: Path) -> None:
                raise PermissionError(
                    errno.EACCES,
                    "simulated persistent target lock",
                    str(target_path),
                )

            with (
                mock.patch(
                    "governed_temp_table_sync.discover_live_messages",
                    return_value=(
                        {"name": "test", "chat_id": "oc_test"},
                        [],
                    ),
                ),
                mock.patch(
                    "governed_temp_table_sync.select_messages",
                    return_value=(
                        {
                            "test_family": {
                                "message_id": "om_test",
                            }
                        },
                        {},
                        [],
                    ),
                ),
                mock.patch(
                    "governed_temp_table_sync.os.replace",
                    side_effect=persistent_lock,
                ),
                mock.patch("governed_temp_table_sync.time.sleep"),
                self.assertRaisesRegex(
                    WorkflowError,
                    "all targets remain at their pre-plan hashes",
                ),
            ):
                apply_local(args)

            self.assertEqual(target.read_bytes(), b"old")
            self.assertFalse(
                (run_dir / "local_apply_receipt.json").exists()
            )
            self.assertFalse((run_dir / "upload_receipt.json").exists())
            failure_receipt = json.loads(
                (
                    run_dir / "local_apply_failure_receipt.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(
                failure_receipt["status"],
                "failed_rolled_back",
            )
            replacement = failure_receipt["replacements"][0]
            self.assertEqual(replacement["status"], "failed")
            self.assertEqual(replacement["attempts"], 8)
            self.assertEqual(replacement["retries"], 7)
            self.assertEqual(len(replacement["retry_errors"]), 8)
            self.assertTrue(
                Path(replacement["temporary_path"]).exists()
            )
            self.assertTrue(
                failure_receipt["rollback_verification"][0]["verified"]
            )

    def test_main_serializes_unexpected_errors(self) -> None:
        captured_stdout = io.StringIO()
        with (
            mock.patch(
                "governed_temp_table_sync.plan_sync",
                side_effect=PermissionError(
                    errno.EACCES,
                    "simulated internal failure",
                ),
            ),
            redirect_stdout(captured_stdout),
        ):
            exit_code = main(["plan"])

        payload = json.loads(captured_stdout.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["type"], "internal")
        self.assertEqual(payload["error"]["subtype"], "PermissionError")

    def test_registry_upload_order_must_cover_each_family_once(self) -> None:
        registry = {
            "domains": {
                "test": {
                    "business_name": "Test",
                    "chat": {
                        "name": "Test chat",
                        "expected_chat_id": "oc_test",
                    },
                }
            },
            "families": [
                {
                    "id": "a",
                    "domain": "test",
                    "source_filename_patterns": ["^a\\.xlsx$"],
                },
                {
                    "id": "b",
                    "domain": "test",
                    "source_filename_patterns": ["^b\\.xlsx$"],
                },
            ],
            "upload_order": ["a", "a"],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "upload_order"):
                load_registry(path)

    def test_registered_families_require_complete_source_quality_gates(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")
        self.assertTrue(registry["require_source_quality_gates"])
        self.assertEqual(len(registry["families"]), 12)
        self.assertEqual(
            {
                domain: sum(
                    family["domain"] == domain
                    for family in registry["families"]
                )
                for domain in registry["domains"]
            },
            {"qingcheng": 7, "market_consultant": 5},
        )
        course_family = next(
            family
            for family in registry["families"]
            if family["id"] == "course_schedule"
        )
        self.assertEqual(course_family["source_kind"], "file_attachment")
        self.assertTrue(course_family["source_filename_patterns"])
        self.assertEqual(course_family["source_merge_mode"], "all_source_slices")
        self.assertEqual(course_family["source_quality"]["row_count"]["max"], 10000)
        self.assertFalse(
            any(rule.get("type") == "single_slice" for rule in course_family["validation_rules"])
        )
        self.assertFalse(
            any(
                key.startswith(("source_url", "source_env", "source_browser"))
                or key in {"source_expected_title_pattern", "source_message_patterns"}
                for key in course_family
            ),
            "course_schedule must not keep retired link-source fields",
        )
        for family in registry["families"]:
            quality = family["source_quality"]
            self.assertGreater(quality["max_age_hours"], 0)
            if quality["row_count"].get("mode") == "cumulative_baseline":
                self.assertEqual(family["id"], "market_attendance_schedule")
                self.assertGreater(quality["row_count"]["min"], 0)
            else:
                self.assertGreaterEqual(quality["row_count"]["max"], quality["row_count"]["min"])
            self.assertEqual(
                quality["relative_change"]["baseline"],
                "same_slice_or_latest_target",
            )
            self.assertTrue(quality["required_column_null_rate"])

    def test_market_local_temp_table_inventory_is_one_to_one(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")
        inventory = registry["local_temp_table_inventories"]["market_consultant"]
        mappings = inventory["mappings"]

        self.assertEqual(inventory["platform_database"], "temp_table")
        self.assertEqual(inventory["verification"]["method"], "import_history_and_schema")
        self.assertEqual(inventory["verification"]["account"], "lvshuai01")
        self.assertEqual(len(mappings), 8)
        self.assertEqual(
            {
                mapping["local_filename"]: mapping["platform_temp_table"]
                for mapping in mappings
            },
            {
                "ceshiqudao_pingyou.xlsx": "lvshuai01_ceshiqudao_pingyou",
                "cost.xlsx": "lvshuai01_cost",
                "daoke_1_6_t.xlsx": "lvshuai01_daoke_1_6_t",
                "jiagou_db.xlsx": "lvshuai01_jiagou_db",
                "jiagou_xinren.xlsx": "lvshuai01_jiagou_xinren",
                "jiagou_zx.xlsx": "lvshuai01_jiagou_zx",
                "jinliang_goal.xlsx": "lvshuai01_jinliang_goal",
                "plan_id.xlsx": "lvshuai01_plan_id",
            },
        )
        self.assertEqual(
            sum(mapping["automation_scope"] == "managed" for mapping in mappings),
            5,
        )
        self.assertEqual(
            sum(mapping["automation_scope"] == "mapping_only" for mapping in mappings),
            3,
        )

    def test_goal_source_filenames_accept_only_bounded_month_prefixes(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")

        def source_message(filename: str) -> dict[str, object]:
            return {
                "message_id": f"om_{filename}",
                "chat_id": "oc_e604e064976c022ab4289fc2fb979332",
                "sender": {
                    "id": "ou_bf111effd2d71a52ee40c58c7cb4d105",
                    "name": "郅玲玉",
                },
                "msg_type": "file",
                "content": f'<file key="file_test" name="{filename}"/>',
            }

        accepted = {
            "个人期度目标表.xlsx": "personal_period_goal",
            "8月个人期度目标表.xlsx": "personal_period_goal",
            "08月个人期次目标表.xlsx": "personal_period_goal",
            "12月团队期度目标表.xlsx": "team_period_goal",
            "1月团队期次目标表.xlsx": "team_period_goal",
            "8月团队月度目标表.xlsx": "team_month_goal",
            "09月月度目标表.xlsx": "team_month_goal",
        }
        for filename, family_id in accepted.items():
            with self.subTest(filename=filename):
                self.assertEqual(
                    classify_source_message(registry, source_message(filename)),
                    family_id,
                )

        for filename in (
            "0月个人期度目标表.xlsx",
            "13月团队期度目标表.xlsx",
            "008月团队月度目标表.xlsx",
            "八月个人期度目标表.xlsx",
            "2026年8月团队期度目标表.xlsx",
            "本月团队月度目标表.xlsx",
            "8月个人期度目标表.xls",
        ):
            with self.subTest(filename=filename):
                self.assertIsNone(
                    classify_source_message(registry, source_message(filename))
                )

    def test_market_period_architecture_accepts_daiban_alias(self) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")
        family = next(
            item
            for item in registry["families"]
            if item["id"] == "market_period_architecture"
        )
        self.assertEqual(family["source_sheet"], "$active")
        self.assertEqual(family["source_quality"]["row_count"]["min"], 100)

        def source_message(filename: str) -> dict[str, object]:
            return {
                "message_id": "om_daiban_alias",
                "chat_id": "oc_7b9873ee89b18d11cf60c8768c6eba9e",
                "sender": {"id": "ou_source", "name": "张君言"},
                "msg_type": "file",
                "content": f'<file key="file_daiban" name="{filename}"/>',
            }

        self.assertEqual(
            classify_source_message(registry, source_message("daiban.xlsx")),
            "market_period_architecture",
        )
        for filename in ("daiban.xlsm", "daiban.csv", "new_daiban.xlsx"):
            with self.subTest(filename=filename):
                self.assertIsNone(
                    classify_source_message(registry, source_message(filename))
                )

        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "daiban.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Sheet1"
            sheet.append(
                [
                    "xiaozu_z",
                    "employee_email_prefix",
                    "xiaozu",
                    "employee_email_name",
                    "department",
                    "zaizhi",
                    "qici",
                    "dept_2",
                    "jingli",
                ]
            )
            sheet.append(
                [
                    "group01",
                    "employee01",
                    "组一",
                    "员工01",
                    "郑州市场顾问部",
                    "1",
                    "20261016期",
                    "郑州顾问部",
                    "经理01",
                ]
            )
            workbook.save(source_path)
            workbook.close()

            records, metadata = read_records(
                source_path,
                family["source_sheet"],
                family["target_columns"],
                constants=family["constant_columns"],
                data_only=True,
            )

        self.assertEqual(metadata["sheet"], "Sheet1")
        self.assertEqual(records[0]["qici"], "20261016期")
        self.assertEqual(records[0]["dept_1"], "市场顾问部")

    def test_registry_rejects_duplicate_platform_temp_table_mapping(self) -> None:
        registry_path = SKILL_ROOT / "references" / "workflow_registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        mappings = registry["local_temp_table_inventories"]["market_consultant"][
            "mappings"
        ]
        mappings[1]["platform_temp_table"] = mappings[0]["platform_temp_table"]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(
                json.dumps(registry, ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                WorkflowError,
                "Duplicate platform temp-table target",
            ):
                load_registry(path)

    def test_registry_rejects_missing_required_source_quality_gate(self) -> None:
        registry = {
            "require_source_quality_gates": True,
            "domains": {
                "test": {
                    "business_name": "Test",
                    "chat": {
                        "name": "Test chat",
                        "expected_chat_id": "oc_test",
                    },
                }
            },
            "families": [
                {
                    "id": "a",
                    "domain": "test",
                    "source_filename_patterns": ["^a\\.xlsx$"],
                }
            ],
            "upload_order": ["a"],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaisesRegex(WorkflowError, "Source quality gate is required"):
                load_registry(path)

    def test_registry_rejects_broad_or_malformed_reviewed_exceptions(self) -> None:
        registry_path = SKILL_ROOT / "references" / "workflow_registry.json"
        original = json.loads(registry_path.read_text(encoding="utf-8"))
        for mutation, expected in (
            ("scope_wildcard", "Invalid reviewed source-slice scope"),
            ("ratio_missing_count", "Invalid reviewed relative-change exception"),
        ):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                registry = json.loads(json.dumps(original))
                families = {item["id"]: item for item in registry["families"]}
                if mutation == "scope_wildcard":
                    families["market_period_architecture"]["reviewed_source_slice_scope"]["source_sha256"] = "*"
                else:
                    exception = families["market_plan_id"]["source_quality"]["relative_change"]["reviewed_exceptions"][0]
                    exception.pop("source_count")
                path = Path(directory) / "registry.json"
                path.write_text(json.dumps(registry, ensure_ascii=False), encoding="utf-8")
                with self.assertRaisesRegex(WorkflowError, expected):
                    load_registry(path)

    @unittest.skipUnless(os.name == "nt", "Windows lark-cli resolver")
    def test_lark_cli_resolver_prefers_package_native_exe(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launcher = root / "lark-cli.cmd"
            native = (
                root
                / "node_modules"
                / "@larksuite"
                / "cli"
                / "bin"
                / "lark-cli.exe"
            )
            launcher.write_text("@echo off\r\n", encoding="utf-8")
            native.parent.mkdir(parents=True)
            native.write_bytes(b"native")
            with mock.patch(
                "governed_temp_table_sync._windows_lark_cli_launchers",
                return_value=[launcher],
            ):
                resolved = resolve_lark_cli()

        self.assertEqual(Path(resolved), native.resolve())

    @unittest.skipUnless(os.name == "nt", "Windows lark-cli resolver")
    def test_lark_cli_resolver_rejects_batch_only_installation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            launcher = Path(directory) / "lark-cli.cmd"
            launcher.write_text("@echo off\r\n", encoding="utf-8")
            with mock.patch(
                "governed_temp_table_sync._windows_lark_cli_launchers",
                return_value=[launcher],
            ):
                with self.assertRaisesRegex(
                    WorkflowError,
                    "no package-native lark-cli.exe",
                ):
                    resolve_lark_cli()

    @unittest.skipUnless(os.name == "nt", "Windows lark-cli resolver")
    def test_lark_cli_resolver_rejects_native_package_version_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launchers = []
            for label, version in (("old", "1.0.84"), ("new", "1.0.87")):
                launcher = root / label / "lark-cli.cmd"
                native = (
                    root
                    / label
                    / "node_modules"
                    / "@larksuite"
                    / "cli"
                    / "bin"
                    / "lark-cli.exe"
                )
                launcher.parent.mkdir(parents=True)
                launcher.write_text("@echo off\r\n", encoding="utf-8")
                native.parent.mkdir(parents=True)
                native.write_bytes(b"native")
                (native.parent.parent / "package.json").write_text(
                    json.dumps({"version": version}),
                    encoding="utf-8",
                )
                launchers.append(launcher)

            with mock.patch(
                "governed_temp_table_sync._windows_lark_cli_launchers",
                return_value=launchers,
            ):
                with self.assertRaisesRegex(
                    WorkflowError,
                    "package version drift",
                ):
                    resolve_lark_cli()

    def test_batch_launcher_is_rejected_before_json_arguments_reach_cmd(self) -> None:
        with self.assertRaisesRegex(WorkflowError, "Windows batch shim"):
            _command_argv(
                r"C:\tools\lark-cli.cmd",
                ["im", "+messages-reply", "--content", '{"text":"a | b"}'],
            )

    def test_bot_chat_message_listing_uses_explicit_pagination(self) -> None:
        responses = [
            {
                "data": {
                    "has_more": True,
                    "page_token": "next-page",
                    "messages": [{"message_id": "m1"}],
                }
            },
            {
                "data": {
                    "has_more": False,
                    "page_token": "",
                    "messages": [{"message_id": "m2"}],
                }
            },
        ]
        with mock.patch(
            "governed_temp_table_sync.run_json_command",
            side_effect=responses,
        ) as run:
            messages = list_chat_messages_bot("lark-cli", "oc_test")

        self.assertEqual(
            [message["message_id"] for message in messages],
            ["m1", "m2"],
        )
        commands = [call.args[1] for call in run.call_args_list]
        self.assertTrue(all("--page-all" not in command for command in commands))
        self.assertNotIn("--page-token", commands[0])
        self.assertEqual(
            commands[1][commands[1].index("--page-token") + 1],
            "next-page",
        )

    def test_overlapping_slice_is_replaced_instead_of_appended(self) -> None:
        family = {
            "target_columns": ["qici", "name", "goal"],
            "slice_column": "qici",
            "slice_order": "asc",
            "key_columns": ["qici", "name"],
        }
        target = [
            {"qici": "20260710期", "name": "A", "goal": 10},
            {"qici": "20260716期", "name": "A", "goal": 20},
        ]
        source = [{"qici": "20260716期", "name": "A", "goal": 25}]

        merged, effective, diff = merge_records(family, target, target, source, source)

        self.assertEqual(merged, effective)
        self.assertEqual([row["goal"] for row in effective], [10, 25])
        self.assertEqual(diff["replaced_slices"], ["20260716期"])
        self.assertEqual(diff["target_rows_after"], 2)

    def test_qingcheng_scope_replacement_preserves_market_rows(self) -> None:
        family = {
            "target_columns": ["qici", "employee_email_name", "dept_1"],
            "slice_column": "qici",
            "slice_order": "desc",
            "key_columns": ["qici", "employee_email_name"],
            "target_scope": {"column": "dept_1", "equals": "青橙项目部"},
        }
        target = [
            {"qici": "20260722期", "employee_email_name": "old", "dept_1": "青橙项目部"},
            {"qici": "20260722期", "employee_email_name": "market", "dept_1": "市场顾问部"},
        ]
        source = [{"qici": "20260722期", "employee_email_name": "new", "dept_1": "青橙项目部"}]

        _, effective, diff = merge_records(family, target, target, source, source)

        self.assertEqual([row["employee_email_name"] for row in effective], ["new", "market"])
        self.assertEqual(diff["scoped_rows_removed"], 1)
        self.assertEqual(diff["replaced_slices"], ["20260722期"])

    def test_same_effective_values_are_idempotent_even_if_formula_stream_differs(self) -> None:
        family = {
            "target_columns": ["qici", "name", "goal"],
            "slice_column": "qici",
            "slice_order": "asc",
            "key_columns": ["qici", "name"],
        }
        target_write = [{"qici": "20260716期", "name": "A", "goal": "=10+10"}]
        target_effective = [{"qici": "20260716期", "name": "A", "goal": 20}]
        source_write = [{"qici": "20260716期", "name": "A", "goal": 20}]
        source_effective = [{"qici": "20260716期", "name": "A", "goal": 20}]

        _, _, diff = merge_records(
            family, target_write, target_effective, source_write, source_effective
        )

        self.assertFalse(diff["changed"])
        self.assertEqual(diff["unchanged_slices"], ["20260716期"])

    def test_changed_slice_noop_preserves_original_row_order(self) -> None:
        family = {
            "target_columns": ["qici", "name"],
            "slice_column": "qici",
            "slice_order": "desc",
            "source_merge_mode": "changed_source_slices",
        }
        target = [
            {"qici": "20260101期", "name": "oldest"},
            {"qici": "20260728期", "name": "latest"},
        ]

        merged_write, merged_effective, diff = merge_records(
            family,
            target,
            target,
            [],
            [],
        )

        self.assertFalse(diff["changed"])
        self.assertEqual(merged_write, target)
        self.assertEqual(merged_effective, target)

    def test_identical_shared_slice_keeps_original_interleaving_and_formulas(self) -> None:
        family = {
            "target_columns": ["qici", "dept_1", "name", "value"],
            "slice_column": "qici",
            "slice_order": "asc",
            "source_merge_mode": "all_source_slices",
            "target_scope": {"column": "dept_1", "equals": "青橙项目部"},
        }
        write = [
            {"qici": "20261113期", "dept_1": "市场顾问部", "name": "M", "value": 3},
            {"qici": "20261113期", "dept_1": "青橙项目部", "name": "Q", "value": "=1+1"},
        ]
        effective = [dict(write[0]), dict(write[1], value=2)]
        merged_write, merged_effective, diff = merge_records(
            family, write, effective, [write[1]], [effective[1]],
        )
        self.assertFalse(diff["changed"])
        self.assertEqual(merged_write, write)
        self.assertEqual(merged_effective, effective)

        changed_formula = [dict(write[1], value="=2")]
        unchanged_write, _, diff = merge_records(family, write, effective, changed_formula, [effective[1]])
        self.assertFalse(diff["changed"])
        self.assertEqual(unchanged_write, write)

    def test_bootstrap_slices_are_one_time_pending_work(self) -> None:
        family = {
            "id": "market_plan_id",
            "target_columns": ["qici", "group_id"],
            "slice_column": "qici",
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_plan_id",
            "max_changed_slices": 2,
            "recent_slice_window": 1,
            "bootstrap_slices": ["0529期"],
            "reviewed_historical_slices": ["0529期"],
        }
        records = [{"qici": "0529期", "group_id": "1"}]
        snapshot = source_slice_snapshot(family, records)
        baseline = {
            "families": {
                "market_plan_id": {
                    "message_id": "om_seed",
                    **snapshot,
                    "bootstrap_pending": True,
                }
            }
        }

        selected, selection = select_source_records_for_merge(
            family,
            records,
            snapshot,
            baseline,
        )
        self.assertEqual(selected, records)
        self.assertEqual(selection["bootstrap_slices"], ["0529期"])

        baseline["families"]["market_plan_id"].pop(
            "bootstrap_pending"
        )
        selected, selection = select_source_records_for_merge(
            family,
            records,
            snapshot,
            baseline,
        )
        self.assertEqual(selected, [])
        self.assertEqual(selection["bootstrap_slices"], [])

    def test_unreviewed_added_historical_slice_is_blocking(self) -> None:
        family = {
            "id": "market_period_architecture",
            "target_columns": ["qici", "name"],
            "slice_column": "qici",
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_period_architecture",
            "max_changed_slices": 2,
            "recent_slice_window": 1,
        }
        baseline_records = [
            {"qici": "20260728期", "name": "A"},
        ]
        baseline_snapshot = source_slice_snapshot(
            family,
            baseline_records,
        )
        current_records = [
            {"qici": "20260101期", "name": "legacy"},
            *baseline_records,
        ]
        current_snapshot = source_slice_snapshot(
            family,
            current_records,
        )
        baselines = {
            "families": {
                "market_period_architecture": baseline_snapshot,
            }
        }

        with self.assertRaisesRegex(
            WorkflowError,
            "unreviewed historical slices",
        ):
            select_source_records_for_merge(
                family,
                current_records,
                current_snapshot,
                baselines,
            )

    def test_slice_subset_source_preserves_missing_history(self) -> None:
        family = {
            "id": "market_period_architecture",
            "target_columns": ["qici", "name"],
            "slice_column": "qici",
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_period_architecture",
            "max_changed_slices": 2,
            "recent_slice_window": 1,
            "slice_subset_filename_patterns": [r"^daiban\.xlsx$"],
        }
        baseline_records = [
            {"qici": "20260728期", "name": "A"},
            {"qici": "20260803期", "name": "B"},
        ]
        current_records = [{"qici": "20261016期", "name": "new"}]
        baselines = {
            "families": {
                "market_period_architecture": source_slice_snapshot(
                    family,
                    baseline_records,
                )
            }
        }

        selected, selection = select_source_records_for_merge(
            family,
            current_records,
            source_slice_snapshot(family, current_records),
            baselines,
            source_file_name="daiban.xlsx",
        )

        self.assertEqual(selected, current_records)
        self.assertEqual(selection["source_coverage"], "slice_subset")
        self.assertEqual(selection["removed_slices"], ["20260728期", "20260803期"])

    def test_slice_subset_baseline_update_preserves_existing_slices(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "state.json"
            seed_path = root / "seed.json"
            existing = {
                "schema_version": "1.0.0",
                "families": {
                    "market_period_architecture": {
                        "message_id": "om_old",
                        "create_time": "2026-10-01 12:00",
                        "source_sha256": "a" * 64,
                        "slices": {
                            "20261009期": {"row_count": 196, "sha256": "b" * 64}
                        },
                    },
                    "market_plan_id": {"slices": {"1016期": {"row_count": 1}}},
                },
            }
            state_path.write_text(json.dumps(existing), encoding="utf-8")
            seed_path.write_text(json.dumps(existing), encoding="utf-8")
            plan = {
                "source_baseline_context": {
                    "state_path": str(state_path),
                    "seed_path": str(seed_path),
                }
            }
            snapshot = {
                "slices": {
                    "20261016期": {"row_count": 195, "sha256": "c" * 64}
                },
                "row_count": 195,
            }
            result = update_source_baseline_state(
                plan,
                [
                    {
                        "family_id": "market_period_architecture",
                        "source_slice_snapshot": snapshot,
                        "source_selection": {
                            "mode": "changed_source_slices",
                            "baseline_id": "market_period_architecture",
                            "source_coverage": "slice_subset",
                        },
                        "source_message": {
                            "message_id": "om_new",
                            "create_time": "2026-10-08 18:58",
                            "source_sha256": "d" * 64,
                        },
                    }
                ],
            )
            updated = json.loads(state_path.read_text(encoding="utf-8"))

        self.assertIsNotNone(result)
        family = updated["families"]["market_period_architecture"]
        self.assertEqual(set(family["slices"]), {"20261009期", "20261016期"})
        self.assertEqual(family["row_count"], 391)
        self.assertIn("market_plan_id", updated["families"])

    def test_missing_baseline_with_recorded_update_does_not_revert_to_seed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "state" / "source_slice_baselines.json"
            seed_path = root / "seed.json"
            seed_path.write_text(json.dumps({"families": {"market_attendance_schedule": {}}}), encoding="utf-8")
            receipt_path = root / "earlier-run" / "upload_receipt.json"
            write_artifact(
                receipt_path,
                {
                    "artifact_type": "GovernedDepartmentTempTableUploadReceipt",
                    "status": "success",
                    "source_baseline_update": {
                        "path": str(state_path),
                        "updated_family_ids": ["market_attendance_schedule"],
                    },
                },
                "receipt_sha256",
            )
            with self.assertRaisesRegex(WorkflowError, "missing despite a prior recorded update"):
                _load_source_baselines(seed_path, state_path)

            altered = json.loads(receipt_path.read_text(encoding="utf-8"))
            altered["status"] = "tampered"
            receipt_path.write_text(json.dumps(altered), encoding="utf-8")
            with self.assertRaisesRegex(WorkflowError, "earlier upload receipt cannot be verified"):
                _load_source_baselines(seed_path, state_path)

            state_path.parent.mkdir()
            current = {"families": {"market_attendance_schedule": {"row_count": 10523}}}
            state_path.write_text(json.dumps(current), encoding="utf-8")
            state, context = _load_source_baselines(seed_path, state_path)
            self.assertEqual(state, current)
            self.assertEqual(context["kind"], "runtime_state")

    def test_fresh_baseline_can_use_seed_when_no_update_exists_for_its_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "state" / "source_slice_baselines.json"
            seed_path = root / "seed.json"
            seed = {"families": {"market_attendance_schedule": {}}}
            seed_path.write_text(json.dumps(seed), encoding="utf-8")
            write_artifact(
                root / "earlier-run" / "upload_receipt.json",
                {
                    "artifact_type": "GovernedDepartmentTempTableUploadReceipt",
                    "status": "success",
                    "source_baseline_update": {
                        "path": str(root / "other" / "state.json"),
                        "updated_family_ids": ["market_attendance_schedule"],
                    },
                },
                "receipt_sha256",
            )
            state, context = _load_source_baselines(seed_path, state_path)
            self.assertEqual(state, seed)
            self.assertEqual(context["kind"], "seed")

    def test_target_equivalent_backlog_keeps_change_limit_for_real_edits(self) -> None:
        family = {
            "id": "market_period_architecture",
            "target_columns": ["qici", "name", "dept"],
            "slice_column": "qici",
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_period_architecture",
            "max_changed_slices": 1,
            "recent_slice_window": 1,
            "target_scope": {"column": "dept", "equals": "market"},
        }
        baseline_records = [
            {"qici": "20260101期", "name": "old", "dept": "market"}
        ]
        current_records = [
            *baseline_records,
            {"qici": "20260201期", "name": "backfill", "dept": "market"},
            {"qici": "20260301期", "name": "latest", "dept": "market"},
        ]
        baselines = {
            "families": {
                family["id"]: source_slice_snapshot(family, baseline_records)
            }
        }
        target_records = [
            *baseline_records,
            {"qici": "20260201期", "name": "backfill", "dept": "market"},
        ]

        selected, selection = select_source_records_for_merge(
            family,
            current_records,
            source_slice_snapshot(family, current_records),
            baselines,
            target_records,
        )

        self.assertEqual(len(selected), 2)
        self.assertEqual(selection["target_equivalent_slices"], ["20260201期"])
        self.assertEqual(selection["target_pending_slices"], ["20260301期"])

    def test_target_equivalence_requires_exact_rows_and_department(self) -> None:
        family = {
            "id": "market_period_architecture",
            "target_columns": ["qici", "name", "dept"],
            "slice_column": "qici",
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_period_architecture",
            "max_changed_slices": 1,
            "recent_slice_window": 2,
            "target_scope": {"column": "dept", "equals": "market"},
        }
        baseline_records = [
            {"qici": "20260101期", "name": "old", "dept": "market"}
        ]
        current_records = [
            *baseline_records,
            {"qici": "20260201期", "name": "A", "dept": "market"},
            {"qici": "20260301期", "name": "B", "dept": "market"},
        ]
        baselines = {
            "families": {
                family["id"]: source_slice_snapshot(family, baseline_records)
            }
        }
        target_records = [
            *baseline_records,
            {"qici": "20260201期", "name": "different", "dept": "market"},
            {"qici": "20260301期", "name": "B", "dept": "qingcheng"},
        ]

        with self.assertRaisesRegex(WorkflowError, "target_pending"):
            select_source_records_for_merge(
                family,
                current_records,
                source_slice_snapshot(family, current_records),
                baselines,
                target_records,
            )

    def test_reviewed_source_scope_selects_only_exact_new_slice(self) -> None:
        family = {
            "id": "market_period_architecture",
            "target_columns": ["qici", "name", "dept"],
            "slice_column": "qici",
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_period_architecture",
            "max_changed_slices": 1,
            "recent_slice_window": 1,
            "target_scope": {"column": "dept", "equals": "market"},
            "reviewed_source_slice_scope": {
                "message_id": "om_approved",
                "source_sha256": "a" * 64,
                "selected_slices": ["20260925期"],
                "baseline_update": "preserve",
            },
        }
        baseline_records = [{"qici": "20260801期", "name": "old", "dept": "market"}]
        source_records = [
            {"qici": "20260801期", "name": "revised", "dept": "market"},
            {"qici": "20260925期", "name": "new", "dept": "market"},
        ]
        target_records = [
            *baseline_records,
            {"qici": "20260801期", "name": "other", "dept": "qingcheng"},
        ]
        baselines = {"families": {family["id"]: source_slice_snapshot(family, baseline_records)}}
        snapshot = source_slice_snapshot(family, source_records)

        selected, selection = select_source_records_for_merge(
            family, source_records, snapshot, baselines, target_records,
            source_message_id="om_approved", source_sha256="a" * 64,
        )
        self.assertEqual(selected, [source_records[1]])
        self.assertEqual(selection["target_pending_slices"], ["20260925期"])
        self.assertEqual(
            selection["reviewed_source_slice_scope"]["ignored_changed_slices"],
            ["20260801期"],
        )
        merged, _, diff = merge_records(family, target_records, target_records, selected, selected)
        self.assertEqual(diff["new_slices"], ["20260925期"])
        self.assertEqual(diff["replaced_slices"], [])
        self.assertIn(target_records[0], merged)
        self.assertIn(target_records[1], merged)
        self.assertIsNone(update_source_baseline_state(
            {}, [{"source_slice_snapshot": snapshot, "source_selection": selection}]
        ))

        for message_id, source_sha in (("om_other", "a" * 64), ("om_approved", "b" * 64)):
            with self.subTest(message_id=message_id, source_sha=source_sha):
                with self.assertRaisesRegex(WorkflowError, "target_pending"):
                    select_source_records_for_merge(
                        family, source_records, snapshot, baselines, target_records,
                        source_message_id=message_id, source_sha256=source_sha,
                    )

        with self.assertRaisesRegex(WorkflowError, "already exists with different target rows"):
            select_source_records_for_merge(
                family, source_records, snapshot, baselines,
                [*target_records, {"qici": "20260925期", "name": "different", "dept": "market"}],
                source_message_id="om_approved", source_sha256="a" * 64,
            )

    def test_reviewed_relative_change_is_exact_source_and_slice(self) -> None:
        exception = {
            "message_id": "om_approved",
            "source_sha256": "a" * 64,
            "slice": "0925期",
            "source_count": 5,
            "baseline_slice": "0918期",
            "baseline_count": 3,
        }
        family = {
            "id": "market_plan_id",
            "slice_column": "qici",
            "target_columns": ["qici", "group_id"],
            "source_quality": {
                "policy_version": "1.0.0",
                "max_age_hours": 48,
                "row_count": {"min": 1, "max": 10},
                "relative_change": {
                    "baseline": "same_slice_or_latest_target",
                    "max_ratio": 0.5,
                    "reviewed_exceptions": [exception],
                },
                "required_column_null_rate": {"qici": 0, "group_id": 0},
            },
        }
        now = datetime(2026, 9, 17, tzinfo=timezone.utc)
        source = [{"qici": "0925期", "group_id": str(i)} for i in range(5)]
        target = [{"qici": "0918期", "group_id": str(i)} for i in range(3)]

        for message_id, source_sha, expected in (
            ("om_approved", "a" * 64, "pass"),
            ("om_other", "a" * 64, "blocked"),
            ("om_approved", "b" * 64, "blocked"),
        ):
            with self.subTest(message_id=message_id, source_sha=source_sha):
                report = evaluate_source_quality(
                    family,
                    {"message_id": message_id, "source_sha256": source_sha, "create_time": now.isoformat()},
                    source, target, now=now,
                )
                self.assertEqual(report["status"], expected)
                self.assertEqual(
                    bool(report["relative_change"]["slices"][0].get("reviewed_exception")),
                    expected == "pass",
                )

        report = evaluate_source_quality(
            family,
            {"message_id": "om_approved", "source_sha256": "a" * 64, "create_time": now.isoformat()},
            [*source, {"qici": "0925期", "group_id": "extra"}], target, now=now,
        )
        self.assertEqual(report["status"], "blocked")

    def test_plan_group_name_prefix_checks_only_period_prefixed_names(
        self,
    ) -> None:
        family = {
            "target_columns": [
                "year",
                "qici",
                "group_id",
                "group_name",
            ],
            "key_columns": ["year", "qici", "group_id"],
            "validation_rules": [
                {
                    "type": "group_name_qici_prefix",
                    "qici_column": "qici",
                    "name_column": "group_name",
                }
            ],
        }
        accepted = [
            {
                "year": 2026,
                "qici": "0529期",
                "group_id": "1",
                "group_name": "0529期-市场-高中年级",
            },
            {
                "year": 2026,
                "qici": "0529期",
                "group_id": "2",
                "group_name": "2026年-短期班-抖音私信",
            },
        ]
        self.assertEqual(validate_source_records(family, accepted), [])

        rejected = [
            dict(
                accepted[0],
                group_name="0522期-市场-高中年级",
            )
        ]
        issues = validate_source_records(family, rejected)
        self.assertEqual(issues[0]["rule"], "group_name_qici_prefix")

    def test_required_reference_mapping_blocks_unknown_channel(
        self,
    ) -> None:
        family = {
            "id": "market_attendance_schedule",
            "target_columns": [
                "qici",
                "qudao",
                "grade",
                "begin_time",
                "dow",
                "ke_1",
                "channel",
            ],
            "source_record_transforms": [
                {
                    "type": "fill_from_reference_mapping",
                    "column": "channel",
                    "key_columns": [
                        "qici",
                        "qudao",
                        "grade",
                        "begin_time",
                        "dow",
                        "ke_1",
                    ],
                    "block_ambiguous_keys": True,
                }
            ],
        }
        source = [
            {
                "qici": "20260728期",
                "qudao": "A",
                "grade": "初一",
                "begin_time": "2026-07-28 10:00:00",
                "dow": "1",
                "ke_1": "1",
                "channel": "",
            }
        ]

        with self.assertRaisesRegex(
            WorkflowError,
            "Cannot fill required source column channel",
        ):
            transform_source_records(family, source, [])

        reference = [dict(source[0], channel="paid")]
        transformed, _, audit = transform_source_records(
            family,
            source,
            reference,
        )
        self.assertEqual(transformed[0]["channel"], "paid")
        self.assertEqual(audit["transforms"][0]["filled"], 1)

    def test_duplicate_source_key_is_blocking(self) -> None:
        family = {
            "key_columns": ["qici", "name"],
            "validation_rules": [{"type": "slice_format", "column": "qici", "pattern": "^\\d{8}期$"}],
        }
        rows = [
            {"qici": "20260716期", "name": "A"},
            {"qici": "20260716期", "name": "A"},
        ]

        issues = validate_source_records(family, rows)

        self.assertTrue(any(issue["rule"] == "unique_key" for issue in issues))

    def test_market_cost_short_period_requires_unambiguous_source_date(self) -> None:
        family = {
            "id": "market_cost",
            "source_record_transforms": [{"type": "expand_recent_mmdd_period"}],
        }
        for source_date, value, expected in (
            ("2026-11-14 13:57", "1113期", "20261113期"),
            ("2026-12-30 13:57", "0102期", "20270102期"),
            ("2026-11-14 13:57", "20261113期", "20261113期"),
        ):
            with self.subTest(value=value, source_date=source_date):
                output, snapshot, _ = transform_source_records(
                    family, [{"qici": value}], [], source_create_time=source_date,
                )
                self.assertEqual(output[0]["qici"], expected)
                self.assertEqual(snapshot[0]["qici"], expected)
        for value in ("0310期", "1332期"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(WorkflowError, "Cannot uniquely resolve short cost period"):
                    transform_source_records(
                        family, [{"qici": value}], [], source_create_time="2026-11-14 13:57",
                    )

    def test_market_lead_goal_dated_period_is_normalized_before_key_validation(self) -> None:
        family = {
            "id": "market_lead_goal",
            "source_record_transforms": [{"type": "shorten_dated_period"}],
            "key_columns": ["qici", "channel_2", "grade"],
            "validation_rules": [{"type": "slice_format", "column": "qici", "pattern": "^\\d{4}期$"}],
        }
        source = [
            {"qici": "20261127期", "channel_2": "A", "grade": "1"},
            {"qici": "1127期", "channel_2": "B", "grade": "1"},
            {"qici": "20240229期", "channel_2": "C", "grade": "1"},
        ]

        output, snapshot, audit = transform_source_records(family, source, [])

        self.assertEqual([row["qici"] for row in output], ["1127期", "1127期", "0229期"])
        self.assertEqual(snapshot, output)
        self.assertEqual(source[0]["qici"], "20261127期")
        self.assertEqual(audit["transforms"][0]["period_mapping"], {
            "20261127期": "1127期", "20240229期": "0229期",
        })
        self.assertEqual(validate_source_records(family, output), [])
        duplicate = [output[0], dict(output[0], qici="1127期")]
        self.assertTrue(any(issue["rule"] == "unique_key" for issue in validate_source_records(family, duplicate)))

    def test_market_lead_goal_rejects_invalid_dates_and_year_collisions(self) -> None:
        family = {
            "id": "market_lead_goal",
            "source_record_transforms": [{"type": "shorten_dated_period"}],
            "key_columns": ["qici"],
            "validation_rules": [{"type": "slice_format", "column": "qici", "pattern": "^\\d{4}期$"}],
        }
        for value in ("20260229期", "20261301期", "20260001期"):
            with self.subTest(value=value), self.assertRaisesRegex(WorkflowError, "Invalid dated period"):
                transform_source_records(family, [{"qici": value}], [])
        with self.assertRaisesRegex(WorkflowError, "map to the same period"):
            transform_source_records(family, [{"qici": "20251127期"}, {"qici": "20261127期"}], [])
        output, _, _ = transform_source_records(family, [{"qici": "2026112期"}], [])
        self.assertTrue(any(issue["rule"] == "slice_format" for issue in validate_source_records(family, output)))

    def test_source_quality_passes_all_four_gate_types(self) -> None:
        family = {
            "id": "quality",
            "slice_column": "qici",
            "target_columns": ["qici", "name", "goal"],
            "source_quality": {
                "policy_version": "1.0.0",
                "max_age_hours": 48,
                "row_count": {"min": 2, "max": 4},
                "relative_change": {
                    "baseline": "same_slice_or_latest_target",
                    "max_ratio": 0.5,
                },
                "required_column_null_rate": {
                    "qici": 0,
                    "name": 0,
                    "goal": 0,
                },
            },
        }
        now = datetime(2026, 7, 29, 0, 0, tzinfo=timezone.utc)
        source = [
            {"qici": "20260729期", "name": "A", "goal": 1},
            {"qici": "20260729期", "name": "B", "goal": 2},
        ]
        target = [
            {"qici": "20260722期", "name": "A", "goal": 1},
            {"qici": "20260722期", "name": "B", "goal": 2},
        ]

        report = evaluate_source_quality(
            family,
            {"create_time": (now - timedelta(hours=2)).isoformat()},
            source,
            target,
            now=now,
        )

        self.assertEqual(report["status"], "pass")
        self.assertTrue(report["row_count"]["ok"])
        self.assertEqual(
            report["relative_change"]["slices"][0]["baseline_kind"],
            "latest_target_slice",
        )
        self.assertFalse(report["issues"])

    def test_earliest_source_timestamp_preserves_utc_offset(self) -> None:
        source_inputs = [
            {"create_time": "2026-09-23 19:37"},
            {"create_time": "2026-10-08 18:18"},
        ]

        self.assertEqual(
            earliest_source_timestamp(source_inputs),
            "2026-09-23T11:37:00+00:00",
        )
        self.assertEqual(
            latest_source_timestamp(source_inputs),
            "2026-10-08T10:18:00+00:00",
        )

        family = {
            "slice_column": "qici",
            "target_columns": ["qici", "name"],
            "source_quality": {
                "policy_version": "1.0.0",
                "max_age_hours": 360,
                "row_count": {"min": 1, "max": 10},
                "relative_change": {
                    "baseline": "same_slice_or_latest_target",
                    "max_ratio": 0.5,
                },
                "required_column_null_rate": {"qici": 0, "name": 0},
            },
        }
        report = evaluate_source_quality(
            family,
            {"create_time": earliest_source_timestamp(source_inputs)},
            [{"qici": "20261016期", "name": "A"}],
            [{"qici": "20261009期", "name": "A"}],
            now=datetime(2026, 10, 8, 10, 33, tzinfo=timezone.utc),
        )

        self.assertEqual(report["status"], "pass")
        self.assertAlmostEqual(report["source_age_hours"], 358.933, places=3)

    def test_cumulative_row_limit_grows_from_accepted_slice_baseline(self) -> None:
        family = {
            "id": "market_attendance_schedule",
            "slice_column": "qici",
            "target_columns": ["qici", "name"],
            "source_merge_mode": "changed_source_slices",
            "source_baseline_id": "market_attendance_schedule",
            "max_changed_slices": 2,
            "source_quality": {
                "policy_version": "1.1.0",
                "max_age_hours": 48,
                "row_count": {"min": 2, "mode": "cumulative_baseline"},
                "relative_change": {"baseline": "same_slice_or_latest_target", "max_ratio": 0.5},
                "required_column_null_rate": {"qici": 0, "name": 0},
            },
        }
        now = datetime(2026, 11, 12, tzinfo=timezone.utc)
        target = [{"qici": "20261106期", "name": str(i)} for i in range(2)]
        added = [{"qici": "20261113期", "name": str(i)} for i in range(3)]
        baseline = {"message_id": "om_prior", **source_slice_snapshot(family, target)}

        report = evaluate_source_quality(
            family, {"create_time": now.isoformat()}, target + added, target,
            relative_source_records=added, source_baseline=baseline, now=now,
        )
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["row_count"]["baseline_rows"], 2)
        self.assertEqual(report["row_count"]["latest_baseline_slice"], "20261106期")
        self.assertEqual(report["row_count"]["max_growth_rows_per_slice"], 3)
        self.assertEqual(report["row_count"]["max"], 8)

        oversized = evaluate_source_quality(
            family, {"create_time": now.isoformat()}, target + added + added + added[:1], target,
            relative_source_records=added, source_baseline=baseline, now=now,
        )
        self.assertEqual(oversized["status"], "blocked")
        self.assertIn("source_row_count", {issue["rule"] for issue in oversized["issues"]})

        newer_baseline = source_slice_snapshot(family, target + added)
        next_slice = [{"qici": "20261120期", "name": str(i)} for i in range(4)]
        newer = evaluate_source_quality(
            family, {"create_time": now.isoformat()}, target + added + next_slice, target + added,
            relative_source_records=next_slice, source_baseline=newer_baseline, now=now,
        )
        self.assertEqual(newer["status"], "pass")
        self.assertEqual(newer["row_count"]["baseline_rows"], 5)
        self.assertEqual(newer["row_count"]["max"], 15)

        for invalid in (None, {"slices": {}}, {**baseline, "row_count": 999}):
            with self.subTest(baseline=invalid):
                with self.assertRaisesRegex(WorkflowError, "(?i)cumulative row-count baseline"):
                    evaluate_source_quality(
                        family, {"create_time": now.isoformat()}, target + added, target,
                        relative_source_records=added, source_baseline=invalid, now=now,
                    )

    def test_source_quality_blocks_age_rows_relative_change_and_null_rate(self) -> None:
        family = {
            "id": "quality",
            "slice_column": "qici",
            "target_columns": ["qici", "name", "goal"],
            "source_quality": {
                "policy_version": "1.0.0",
                "max_age_hours": 24,
                "row_count": {"min": 3, "max": 4},
                "relative_change": {
                    "baseline": "same_slice_or_latest_target",
                    "max_ratio": 0.25,
                },
                "required_column_null_rate": {
                    "qici": 0,
                    "name": 0,
                    "goal": 0,
                },
            },
        }
        now = datetime(2026, 7, 29, 0, 0, tzinfo=timezone.utc)
        source = [
            {"qici": "20260722期", "name": "A", "goal": None},
            {"qici": "20260722期", "name": "B", "goal": 2},
        ]
        target = [
            {"qici": "20260722期", "name": "A", "goal": 1},
            {"qici": "20260722期", "name": "B", "goal": 2},
            {"qici": "20260722期", "name": "C", "goal": 3},
            {"qici": "20260722期", "name": "D", "goal": 4},
        ]

        report = evaluate_source_quality(
            family,
            {"create_time": (now - timedelta(hours=25)).isoformat()},
            source,
            target,
            now=now,
        )

        self.assertEqual(report["status"], "blocked")
        self.assertEqual(
            {issue["rule"] for issue in report["issues"]},
            {
                "source_max_age",
                "source_row_count",
                "required_column_null_rate",
                "source_relative_change",
            },
        )

    def test_apply_and_upload_gate_rejects_expired_quality_report(self) -> None:
        now = datetime(2026, 7, 29, 0, 0, tzinfo=timezone.utc)
        registry = {"require_source_quality_gates": True}
        plan = {
            "selection": {"family_ids": ["a"]},
            "tables": [
                {
                    "family_id": "a",
                    "source_quality": {
                        "status": "pass",
                        "source_expires_at": (now - timedelta(seconds=1)).isoformat(),
                    },
                }
            ],
        }

        with self.assertRaisesRegex(WorkflowError, "expired"):
            assert_plan_source_quality_current(plan, registry, now=now)

    def test_subset_selection_uses_only_requested_families(self) -> None:
        registry = {
            "domains": {
                "test": {
                    "business_name": "Test",
                    "chat": {
                        "name": "Test chat",
                        "expected_chat_id": "oc_test",
                    },
                    "default_sender_open_id": "ou_source",
                }
            },
            "families": [
                {
                    "id": "a",
                    "domain": "test",
                    "source_filename_patterns": ["^a\\.xlsx$"],
                },
                {
                    "id": "b",
                    "domain": "test",
                    "source_filename_patterns": ["^b\\.xlsx$"],
                },
            ],
            "upload_order": ["a", "b"],
        }
        selection = build_selection_spec(registry, family_ids=["b"])
        messages = [
            {
                "message_id": "om_a",
                "file_name": "a.xlsx",
                "create_time": "1000",
                "chat_id": "oc_test",
                "sender_id": "ou_source",
            },
            {
                "message_id": "om_b",
                "file_name": "b.xlsx",
                "create_time": "2000",
                "chat_id": "oc_test",
                "sender_id": "ou_source",
            },
        ]

        selected, _, _ = select_messages(registry, messages, selection)

        self.assertEqual(selection["family_ids"], ["b"])
        self.assertEqual(selected["b"]["message_id"], "om_b")

    def test_explicit_message_binding_does_not_float_to_a_newer_message(self) -> None:
        registry = {
            "domains": {
                "test": {
                    "business_name": "Test",
                    "chat": {
                        "name": "Test chat",
                        "expected_chat_id": "oc_test",
                    },
                    "default_sender_open_id": "ou_source",
                }
            },
            "families": [
                {
                    "id": "a",
                    "domain": "test",
                    "source_filename_patterns": ["^a\\.xlsx$"],
                }
            ],
            "upload_order": ["a"],
        }
        selection = build_selection_spec(
            registry,
            family_ids=["a"],
            explicit_message_specs=["a=om_old"],
        )
        messages = [
            {
                "message_id": "om_old",
                "file_name": "a.xlsx",
                "create_time": "1000",
                "chat_id": "oc_test",
                "sender_id": "ou_source",
            },
            {
                "message_id": "om_new",
                "file_name": "a.xlsx",
                "create_time": "2000",
                "chat_id": "oc_test",
                "sender_id": "ou_source",
            },
        ]

        selected, _, _ = select_messages(registry, messages, selection)

        self.assertEqual(selected["a"]["message_id"], "om_old")

    def test_after_cutoff_is_strict(self) -> None:
        registry = {
            "domains": {
                "test": {
                    "business_name": "Test",
                    "chat": {
                        "name": "Test chat",
                        "expected_chat_id": "oc_test",
                    },
                    "default_sender_open_id": "ou_source",
                }
            },
            "families": [
                {
                    "id": "a",
                    "domain": "test",
                    "source_filename_patterns": ["^a\\.xlsx$"],
                }
            ],
            "upload_order": ["a"],
        }
        selection = build_selection_spec(registry, family_ids=["a"], after="1970-01-01T00:00:01Z")
        messages = [
            {
                "message_id": "om_equal",
                "file_name": "a.xlsx",
                "create_time": "1000",
                "chat_id": "oc_test",
                "sender_id": "ou_source",
            },
            {
                "message_id": "om_after",
                "file_name": "a.xlsx",
                "create_time": "2000",
                "chat_id": "oc_test",
                "sender_id": "ou_source",
            },
        ]

        selected, _, _ = select_messages(registry, messages, selection)

        self.assertEqual(selected["a"]["message_id"], "om_after")

    def test_course_schedule_attachment_accepts_semantic_filenames_with_strict_guards(
        self,
    ) -> None:
        registry = load_registry(SKILL_ROOT / "references" / "workflow_registry.json")

        def message(file_name: str) -> dict[str, object]:
            return {
                "message_id": "om_course",
                "chat_id": "oc_e604e064976c022ab4289fc2fb979332",
                "sender": {
                    "id": "ou_bf111effd2d71a52ee40c58c7cb4d105",
                    "name": "郅玲玉",
                },
                "content": (
                    f"最新到课表 <file key=\"file_v3_test\" name=\"{file_name}\"/>"
                ),
            }

        common_filenames = [
            "青橙行课--开课时间(1-6节课).xlsx",
            "到课表.xlsx",
            "本期到课表0928.xlsx",
            "开课时间.xlsx",
            "青橙行课安排.xlsx",
            "0728期课表.xlsx",
            "课程安排.xlsx",
            "daoke.xlsx",
            "daoke_0928.xlsx",
            "DaoKe_0928.xlsx",
            "DAOKE.xlsx",
            "kaike时间.xlsx",
            "kebiao.xlsx",
        ]
        for filename in common_filenames:
            with self.subTest(filename=filename):
                self.assertEqual(
                    classify_source_message(registry, message(filename)),
                    "course_schedule",
                )

        unrelated_names = [
            "个人期度目标表.xlsx",
            "9月团队月度目标表.xlsx",
            "全员结果数据架构.xlsx",
            "0904期带班架构.xlsx",
            "成本表.xlsx",
            "其他数据.xlsx",
        ]
        for filename in unrelated_names:
            with self.subTest(filename=filename):
                self.assertNotEqual(
                    classify_source_message(registry, message(filename)),
                    "course_schedule",
                )

        self.assertIsNone(
            classify_source_message(
                registry,
                {
                    "message_id": "om_link_only",
                    "chat_id": "oc_e604e064976c022ab4289fc2fb979332",
                    "sender": {
                        "id": "ou_bf111effd2d71a52ee40c58c7cb4d105",
                        "name": "郅玲玉",
                    },
                    "content": (
                        "辛苦上传上课时间：https://docs.baijia.com/sheet/abcd"
                    ),
                },
            ),
            "link-only messages must not classify after link-source retirement",
        )

        cuihao = message("到课表.xlsx")
        cuihao["sender"] = {
            "id": "ou_6ed2164f47fc0634ca45fd3cb02fa384",
            "name": "崔浩",
        }
        self.assertEqual(
            classify_source_message(registry, cuihao),
            "course_schedule",
            "the added Cuihao source sender must be accepted",
        )

        former_sender = message("到课表.xlsx")
        former_sender["sender"] = {
            "id": "ou_3168c83ffe93b49a192755c8e31e2bc5",
            "name": "李怡青",
        }
        self.assertIsNone(
            classify_source_message(registry, former_sender),
            "former LiyiQing sender must be rejected after removal",
        )

        other_member = message("到课表.xlsx")
        other_member["sender"] = {"id": "ou_unregistered", "name": "群内其他成员"}
        self.assertIsNone(
            classify_source_message(registry, other_member),
            "course schedule must reject senders outside its explicit whitelist",
        )

        wrong_chat = message("到课表.xlsx")
        wrong_chat["chat_id"] = "oc_unregistered"
        self.assertIsNone(classify_source_message(registry, wrong_chat))

        market_message = {
            "message_id": "om_market_sender",
            "chat_id": "oc_7b9873ee89b18d11cf60c8768c6eba9e",
            "sender": {"id": "ou_any_market_member", "name": "市场群其他成员"},
            "content": "<file key=\"file_v3_cost\" name=\"cost.xlsx\"/>",
        }
        self.assertEqual(
            classify_source_message(registry, market_message),
            "market_cost",
            "sender relaxation applies to every registered family",
        )

        family = next(
            item
            for item in registry["families"]
            if item["id"] == "course_schedule"
        )
        self.assertEqual(family["source_search_query"], "")

    def test_active_course_sheet_maps_and_normalizes_registered_columns(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "course.xlsx"
            workbook = Workbook()
            old = workbook.active
            old.title = "0722期"
            current = workbook.create_sheet("0728期")
            workbook.active = workbook.index(current)
            current.append(["渠道", "开课时间", "期次", "工作日-1", "年级", "课节数(第几节课)", "工作日"])
            current.append(["抖音", "2026-07-28  13:30:00", "20260728期", 2, "初一", 1, "周二"])
            workbook.save(path)
            workbook.close()

            records, metadata = read_records(
                path,
                "$active",
                ["qudao", "begin_time", "qici", "dow", "grade", "ke_1"],
                aliases={
                    "渠道": "qudao",
                    "开课时间": "begin_time",
                    "期次": "qici",
                    "工作日-1": "dow",
                    "年级": "grade",
                    "课节数(第几节课)": "ke_1",
                },
                ignored_columns=["工作日"],
                column_transforms={
                    "begin_time": ["collapse_whitespace"],
                    "ke_1": ["to_text"],
                },
                data_only=True,
            )

        self.assertEqual(metadata["sheet"], "0728期")
        self.assertEqual(records[0]["begin_time"], "2026-07-28 13:30:00")
        self.assertEqual(records[0]["ke_1"], "1")
        self.assertNotIn("工作日", records[0])

    def test_course_sheet_must_match_slice_suffix(self) -> None:
        family = {
            "key_columns": ["qici", "qudao"],
            "validation_rules": [{"type": "sheet_slice_suffix", "column": "qici"}],
        }

        issues = validate_source_records(
            family,
            [{"qici": "20260722期", "qudao": "抖音"}],
            {"sheet": "0728期"},
        )

        self.assertTrue(any(issue["rule"] == "sheet_slice_suffix" for issue in issues))

    @unittest.skipUnless(sys.platform == "win32", "requires Windows Excel COM")
    def test_result_architecture_windows_candidate_preserves_links_and_appends_117_rows(
        self,
    ) -> None:
        try:
            import pythoncom  # noqa: F401, PLC0415
            import win32com.client  # noqa: F401, PLC0415
        except ImportError:
            self.skipTest("pywin32 is unavailable")

        columns = [
            "employee_name",
            "employee_email_name",
            "email_prefix",
            "leader_employee_email_name",
            "leader_email_prefix",
            "dazu",
            "jingli",
            "xuebu",
            "qici",
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external_path = root / "external.xlsx"
            external_workbook = Workbook()
            external_workbook.active["A1"] = 7
            external_workbook.save(external_path)
            external_workbook.close()

            target_path = root / "qing_team_jg.xlsx"
            target_workbook = Workbook()
            target_sheet = target_workbook.active
            target_sheet.title = "data"
            target_sheet.append(columns)
            target_sheet.append(
                [
                    "=[1]Sheet1!$A$1",
                    "history01",
                    "history01",
                    "leader01",
                    "leader01",
                    "历史组",
                    "历史经理",
                    "一部",
                    "20260710期",
                ]
            )
            target_sheet.auto_filter.ref = "A1:I2"
            target_workbook.save(target_path)
            target_workbook.close()
            _inject_dual_external_link(target_path, external_path)
            self.assertTrue(inspect_external_link_integrity(target_path)["ok"])
            target_sha256 = sha256_file(target_path)

            source_path = root / "全员结果数据架构.xlsx"
            source_workbook = Workbook()
            source_sheet = source_workbook.active
            source_sheet.title = "data"
            source_sheet.append(columns)
            for index in range(1, 118):
                source_sheet.append(
                    [
                        f"员工{index:03}",
                        f"employee{index:03}",
                        f"employee{index:03}",
                        "主管001",
                        "leader001",
                        "一组",
                        "经理001",
                        "一部",
                        "20260728期",
                    ]
                )
            source_workbook.save(source_path)
            source_workbook.close()

            family = {
                "id": "result_architecture",
                "domain": "qingcheng",
                "business_name": "全员结果数据架构",
                "source_filename_patterns": ["^全员结果数据架构\\.xlsx$"],
                "source_sheet": "data",
                "target_workbook": str(target_path),
                "target_sheet": "data",
                "platform_temp_table": "dingxi01_qing_team_jg",
                "target_columns": columns,
                "column_aliases": {},
                "constant_columns": {},
                "preserve_external_links": True,
                "slice_column": "qici",
                "slice_order": "asc",
                "key_columns": ["qici", "employee_email_name"],
                "validation_rules": [
                    {
                        "type": "slice_format",
                        "column": "qici",
                        "pattern": "^\\d{8}期$",
                    },
                    {
                        "type": "lowercase_ascii_prefix",
                        "columns": ["email_prefix", "leader_email_prefix"],
                    },
                    {
                        "type": "disallow_values",
                        "column": "dazu",
                        "values": ["0"],
                    },
                ],
            }
            registry = {
                "version": 2,
                "domains": {
                    "qingcheng": {
                        "business_name": "青橙项目部",
                        "chat": {
                            "name": "青橙数据对接",
                            "expected_chat_id": "oc_test",
                        },
                        "default_sender_name": "郅玲玉",
                        "default_sender_open_id": "ou_source",
                    }
                },
                "families": [family],
                "upload_order": ["result_architecture"],
                "deferred_filename_patterns": [],
            }
            registry_path = root / "registry.json"
            registry_path.write_text(
                json.dumps(registry, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            runtime_root = root / "runtime"
            args = SimpleNamespace(
                registry=registry_path,
                runtime_root=runtime_root,
                family=["result_architecture"],
                after=None,
                message_id=[],
            )
            message = {
                "message_id": "om_result",
                "create_time": "2026-07-27 22:40",
                "message_position": "1517",
                "message_app_link": None,
                "message_type": "file",
                "content": (
                    '<file key="file_test" name="全员结果数据架构.xlsx"/>'
                ),
                "chat_id": "oc_test",
                "sender_id": "ou_source",
                "sender_name": "郅玲玉",
                "source_kind": "file_attachment",
                "file_key": "file_test",
                "file_name": "全员结果数据架构.xlsx",
            }
            validation = {"error_count": 0, "issues": []}
            captured_stdout = io.StringIO()

            with (
                mock.patch(
                    "governed_temp_table_sync.discover_live_messages",
                    return_value=(
                        {"name": "青橙数据对接", "chat_id": "oc_test"},
                        [message],
                    ),
                ),
                mock.patch(
                    "governed_temp_table_sync.download_message",
                    return_value=source_path,
                ),
                mock.patch(
                    "governed_temp_table_sync.operator_validation",
                    return_value=validation,
                ),
                mock.patch(
                    "governed_temp_table_sync.upload_production"
                ) as upload_production,
                redirect_stdout(captured_stdout),
            ):
                exit_code = plan_sync(args)

            self.assertEqual(exit_code, 0, captured_stdout.getvalue())
            upload_production.assert_not_called()
            self.assertEqual(sha256_file(target_path), target_sha256)

            plan_paths = list(runtime_root.glob("*/sync_plan.json"))
            self.assertEqual(len(plan_paths), 1)
            plan = json.loads(plan_paths[0].read_text(encoding="utf-8"))
            self.assertEqual(plan["status"], "ready")
            self.assertFalse(plan["production_upload_authorized"])
            self.assertFalse(list(runtime_root.glob("*/upload_receipt.json")))

            table = plan["tables"][0]
            self.assertEqual(table["diff"]["source_rows"], 117)
            self.assertEqual(table["diff"]["new_slices"], ["20260728期"])
            self.assertEqual(table["diff"]["target_rows_after"], 118)
            stage_metadata = table["stage_metadata"]
            self.assertTrue(
                stage_metadata["external_link_preservation"]["restored"]
            )
            self.assertFalse(
                stage_metadata["external_link_preservation"][
                    "stage_before_integrity"
                ]["ok"]
            )
            self.assertTrue(stage_metadata["external_link_integrity"]["ok"])
            self.assertEqual(
                stage_metadata["recalculation"]["backend"], "excel_com"
            )
            self.assertEqual(stage_metadata["recalculation"]["total_errors"], 0)

            stage_path = Path(table["stage_path"])
            self.assertTrue(inspect_external_link_integrity(stage_path)["ok"])
            staged_workbook = load_workbook(stage_path, data_only=True)
            staged_rows = list(
                staged_workbook["data"].iter_rows(min_row=2, values_only=True)
            )
            staged_workbook.close()
            self.assertEqual(
                sum(row[8] == "20260728期" for row in staged_rows), 117
            )
            self.assertEqual(len(staged_rows), 118)

            original_replace = os.replace
            target_replace_attempts = []

            def transient_target_lock(
                source_candidate: Path,
                destination: Path,
            ) -> None:
                if Path(destination).resolve() == target_path.resolve():
                    target_replace_attempts.append(
                        (Path(source_candidate), Path(destination))
                    )
                    if len(target_replace_attempts) == 1:
                        raise PermissionError(
                            errno.EACCES,
                            "simulated transient target lock",
                            str(destination),
                        )
                original_replace(source_candidate, destination)

            apply_args = SimpleNamespace(
                plan=plan_paths[0],
                expected_plan_sha256=plan["plan_sha256"],
                confirm_local_write=True,
            )
            apply_stdout = io.StringIO()
            with (
                mock.patch(
                    "governed_temp_table_sync.discover_live_messages",
                    return_value=(
                        {"name": "青橙数据对接", "chat_id": "oc_test"},
                        [message],
                    ),
                ),
                mock.patch(
                    "governed_temp_table_sync.operator_validation",
                    return_value=validation,
                ),
                mock.patch(
                    "governed_temp_table_sync.upload_production"
                ) as upload_production_after_apply,
                mock.patch(
                    "governed_temp_table_sync.os.replace",
                    side_effect=transient_target_lock,
                ),
                mock.patch("governed_temp_table_sync.time.sleep"),
                redirect_stdout(apply_stdout),
            ):
                apply_exit_code = apply_local(apply_args)

            self.assertEqual(
                apply_exit_code,
                0,
                apply_stdout.getvalue(),
            )
            upload_production_after_apply.assert_not_called()
            self.assertEqual(len(target_replace_attempts), 2)
            self.assertEqual(
                sha256_file(target_path),
                table["target_after_sha256"],
            )
            self.assertTrue(inspect_external_link_integrity(target_path)["ok"])

            local_receipt_path = plan_paths[0].parent / "local_apply_receipt.json"
            self.assertTrue(local_receipt_path.exists())
            self.assertFalse(
                (plan_paths[0].parent / "local_apply_failure_receipt.json").exists()
            )
            self.assertFalse(
                (plan_paths[0].parent / "upload_receipt.json").exists()
            )
            local_receipt = json.loads(
                local_receipt_path.read_text(encoding="utf-8")
            )
            self.assertEqual(local_receipt["status"], "success")
            self.assertEqual(local_receipt["replacements"][0]["attempts"], 2)
            self.assertEqual(local_receipt["replacements"][0]["retries"], 1)


if __name__ == "__main__":
    unittest.main()
