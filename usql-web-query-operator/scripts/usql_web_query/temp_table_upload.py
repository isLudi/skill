"""Temporary-table upload workflow for the SQL page."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from _shared.config import QUERY_URL
from _shared.errors import UsageError

from usql_web_query.page_helpers import dismiss_nps_if_present


TEMP_TABLE_TEXT = "临时表"
BUILD_TABLE_WIZARD_TEXT = "建表向导"
NEXT_TEXT = "下一步"
PREVIOUS_TEXT = "上一步"
CLOSE_TEXT = "关闭"
START_IMPORT_TEXT = "开始导入"
IMPORT_HISTORY_TEXT = "导入历史"
SUCCESS_TEXT = "成功"
FAILED_TEXT = "失败"

FILE_TYPE_EXTENSIONS = {
    "excel": {".xls", ".xlsx"},
    "csv": {".csv"},
}


@dataclass
class TempTableUploadSummary:
    ok: bool
    status: str
    message: str
    artifacts_dir: str
    file_path: str
    file_name: str
    file_type: str
    target_table: str
    target_mode: str
    import_mode: str
    header_row: bool
    manual_table_entry: dict[str, Any] | None = None
    validation_result: dict[str, Any] | None = None
    import_history_row: dict[str, str] | None = None
    error_details: dict[str, Any] | None = None
    elapsed_seconds: float | None = None
    identity: dict[str, Any] | None = None
    file_sha256: str | None = None
    target_table_id: str | None = None

    def to_json(self) -> str:
        return json.dumps(
            {
                "ok": self.ok,
                "status": self.status,
                "message": self.message,
                "artifacts_dir": self.artifacts_dir,
                "file_path": self.file_path,
                "file_name": self.file_name,
                "file_type": self.file_type,
                "target_table": self.target_table,
                "target_mode": self.target_mode,
                "import_mode": self.import_mode,
                "header_row": self.header_row,
                "manual_table_entry": self.manual_table_entry,
                "validation_result": self.validation_result,
                "import_history_row": self.import_history_row,
                "error_details": self.error_details,
                "elapsed_seconds": self.elapsed_seconds,
                "identity": self.identity,
                "file_sha256": self.file_sha256,
                "target_table_id": self.target_table_id,
            },
            ensure_ascii=False,
            indent=2,
        )


def infer_file_type(path: Path) -> str:
    suffix = path.suffix.lower()
    for file_type, extensions in FILE_TYPE_EXTENSIONS.items():
        if suffix in extensions:
            return file_type
    raise UsageError(f"Unsupported temp-table upload file type: {path.suffix}")


def validate_upload_file(path: Path, file_type: str) -> None:
    if not path.exists():
        raise UsageError(f"Upload file does not exist: {path}")
    if not path.is_file():
        raise UsageError(f"Upload path is not a file: {path}")
    if path.suffix.lower() not in FILE_TYPE_EXTENSIONS[file_type]:
        expected = ", ".join(sorted(FILE_TYPE_EXTENSIONS[file_type]))
        raise UsageError(f"{file_type} upload expects one of: {expected}; got {path.suffix}")
    max_bytes = 50 * 1024 * 1024
    if path.stat().st_size > max_bytes:
        raise UsageError("Upload file exceeds the platform 50MB limit.")


def infer_target_table(file_path: Path, target_table: str | None) -> str:
    if target_table:
        return target_table.strip()
    stem = re.sub(r"[^0-9A-Za-z_]+", "_", file_path.stem).strip("_")
    if not stem:
        raise UsageError("Could not infer a target table name from the upload file.")
    return stem


def navigate_query_page(page: Any, args: Any, context: Any | None = None) -> None:
    """Open the SQL page with a tolerant load strategy.

    The query page can reset the connection while Playwright waits for
    domcontentloaded. Waiting for commit and then for the SQL iframe is more
    stable for this page.
    """
    page.goto(QUERY_URL, wait_until="commit", timeout=45_000)
    page.wait_for_timeout(3_000)
    if "cas.baijia.com" in page.url or "login" in page.url.lower():
        from _shared.auth import fill_login_if_present

        username, password = getattr(args, "username", None), getattr(args, "password", None)
        # A governed upload cannot answer input()/getpass() in the background.
        if getattr(args, "expected_account", None) and not (username and password):
            raise UsageError("USQL login required: missing configured credentials for unattended upload.")
        fill_login_if_present(page, username, password)
        page.wait_for_timeout(3_000)
        if context is not None:
            context.storage_state(path=str(args.state_path))
        page.goto(QUERY_URL, wait_until="commit", timeout=45_000)
        page.wait_for_timeout(3_000)
    if "cas.baijia.com" in page.url or "login" in page.url.lower():
        raise UsageError("Login failed or requires manual verification. Run the login command again.")


def wait_for_sql_frame(page: Any, timeout_ms: int = 45_000) -> Any:
    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        dismiss_nps_if_present(page)
        for frame in page.frames:
            if "/sql/" not in frame.url:
                continue
            try:
                frame.locator("body").wait_for(state="visible", timeout=2_000)
                return frame
            except Exception:
                pass
        page.wait_for_timeout(500)
    raise UsageError("Timed out waiting for the SQL iframe.")


def click_modal_button(frame: Any, text: str) -> None:
    modal = active_modal(frame)
    modal.get_by_text(text, exact=True).last.click(timeout=10_000)


def active_modal(frame: Any) -> Any:
    modal = frame.locator(".ant-modal").last
    modal.wait_for(state="visible", timeout=20_000)
    return modal


def click_radio(frame: Any, text: str) -> None:
    modal = active_modal(frame)
    modal.locator(".ant-radio-wrapper", has_text=text).first.click(timeout=10_000)


def set_header_row(frame: Any, header_row: bool) -> None:
    checkbox = active_modal(frame).locator("input[type=checkbox]").first
    checked = checkbox.is_checked(timeout=5_000)
    if checked != header_row:
        checkbox.click(timeout=5_000)


def open_temp_table_panel(frame: Any) -> None:
    """Open the temporary-table tab after the SQL shell has mounted.

    The SQL shell renders the tab asynchronously.  On slower loads the old
    exact-text click raced the tab mount and failed even though the tab was
    present a moment later.  Prefer the stable ARIA tab button and retry the
    click while the shell settles.
    """
    candidates = [
        frame.get_by_role("tab", name=TEMP_TABLE_TEXT, exact=True),
        frame.locator(".ant-tabs-tab-btn", has_text=TEMP_TABLE_TEXT).first,
        frame.get_by_text(TEMP_TABLE_TEXT, exact=True).last,
    ]
    deadline = time.monotonic() + 30
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        for candidate in candidates:
            try:
                candidate.wait_for(state="visible", timeout=2_000)
                candidate.click(timeout=5_000)
                frame.get_by_text("临时表默认库名", exact=False).wait_for(timeout=15_000)
                return
            except Exception as exc:  # noqa: BLE001
                last_error = exc
        frame.wait_for_timeout(500)
    if last_error is not None:
        raise last_error
    raise UsageError("Timed out waiting for the temporary-table tab.")


def open_upload_wizard(frame: Any) -> None:
    frame.locator(".anticon-cloud-upload").first.click(timeout=10_000)
    frame.get_by_text(BUILD_TABLE_WIZARD_TEXT, exact=True).click(timeout=10_000)
    active_modal(frame).get_by_text("类型选择", exact=False).wait_for(timeout=15_000)


def choose_file_type(frame: Any, file_type: str) -> None:
    click_radio(frame, file_type)
    click_modal_button(frame, NEXT_TEXT)
    active_modal(frame).get_by_text("源表信息", exact=False).wait_for(timeout=15_000)


def upload_source_file(frame: Any, file_path: Path, header_row: bool) -> None:
    set_header_row(frame, header_row)
    file_input = active_modal(frame).locator("input[type=file]").first
    file_input.set_input_files(str(file_path), timeout=30_000)
    active_modal(frame).get_by_text(file_path.name, exact=False).wait_for(timeout=60_000)
    frame.wait_for_timeout(1_000)


def advance_to_target_form(frame: Any, file_path: Path) -> None:
    click_modal_button(frame, NEXT_TEXT)
    modal = active_modal(frame)
    modal.get_by_text("源文件预览", exact=False).wait_for(timeout=60_000)
    modal.get_by_text("目标：", exact=True).wait_for(timeout=60_000)
    modal.get_by_text("方式：", exact=True).wait_for(timeout=60_000)


def configure_target_table(frame: Any, target_table: str, target_mode: str, import_mode: str) -> None:
    if target_mode == "new":
        click_radio(frame, "新建表")
        fill_new_table_name(frame, target_table)
    elif target_mode == "reuse":
        click_radio(frame, "复用现有表")
        select_existing_table(frame, target_table)
        choose_import_mode(frame, import_mode)
    else:
        raise UsageError(f"Unsupported target mode: {target_mode}")


def fill_new_table_name(frame: Any, target_table: str) -> None:
    modal = active_modal(frame)
    input_box = modal.locator("input.ant-input").first
    current_prefix = _visible_modal_text(frame)
    value = target_table
    match = re.search(r"表名：\s*([A-Za-z0-9]+_)", current_prefix)
    if match and target_table.startswith(match.group(1)):
        value = target_table[len(match.group(1)) :]
    input_box.fill(value, timeout=10_000)


def select_existing_table(frame: Any, target_table: str) -> None:
    modal = active_modal(frame)
    try:
        modal.locator(".ant-select-selector").first.click(timeout=10_000)
        click_exact_dropdown_option(frame, target_table)
        exact = re.compile(r"^\s*" + re.escape(target_table) + r"\s*$")
        modal.locator(".ant-select-selection-item", has_text=exact).first.wait_for(
            state="visible", timeout=10_000
        )
    except Exception:
        try:
            _save_dropdown_failure(frame, target_table)
        except Exception:
            pass  # Preserve the original selection error.
        raise


def _save_dropdown_failure(frame: Any, target: str) -> None:
    import hashlib
    import os

    out = Path(os.environ.get("USQL_SELECTION_ARTIFACTS", "selection-artifacts"))
    out.mkdir(parents=True, exist_ok=True)
    panel = frame.locator(".ant-select-dropdown:visible").last
    if not panel.count():
        panel = active_modal(frame).locator(".ant-select-selector").first
    names = panel.locator(".ant-select-item-option-content:visible").all_inner_texts()
    labels = [n if n == target else hashlib.sha256(n.encode()).hexdigest()[:12] for n in names]
    (out / "options.json").write_text(json.dumps(labels), encoding="utf-8")
    dom = panel.evaluate("""el => {
        const copy = el.cloneNode(true);
        for (const node of [copy, ...copy.querySelectorAll('*')]) {
            for (const attr of [...node.attributes])
                if (attr.name !== 'class') node.removeAttribute(attr.name);
            for (const child of [...node.childNodes])
                if (child.nodeType !== 1) child.remove();
        }
        return copy.outerHTML;
    }""")
    (out / "dropdown.html").write_text(dom, encoding="utf-8")
    panel.screenshot(path=str(out / "dropdown.png"), timeout=3000,
                     style="* { color: transparent !important; text-shadow: none !important; } img,svg {visibility:hidden!important}")


def choose_import_mode(frame: Any, import_mode: str) -> None:
    if import_mode == "overwrite":
        click_radio(frame, "覆盖")
    elif import_mode == "append":
        click_radio(frame, "追加")
    else:
        raise UsageError(f"Unsupported import mode: {import_mode}")


def click_exact_dropdown_option(frame: Any, text: str) -> None:
    dropdown = frame.locator(".ant-select-dropdown:not(.ant-select-dropdown-hidden)").last
    dropdown.wait_for(state="visible", timeout=10_000)
    options = dropdown.locator(".ant-select-item-option-content")
    options.first.wait_for(state="visible", timeout=10_000)
    match = options.filter(has_text=re.compile(r"^\s*" + re.escape(text) + r"\s*$"))
    holder = dropdown.locator(".rc-virtual-list-holder").first
    while True:
        if match.count():
            match.click(timeout=5_000)
            return
        if not holder.count() or not holder.evaluate("""async el => {
            const before = el.scrollTop;
            el.scrollTop += Math.max(1, Math.floor(el.clientHeight * 0.8));
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
            return el.scrollTop > before;
        }"""):
            break
    raise UsageError(f"Could not find target table in dropdown: {text}")


def advance_to_mapping(frame: Any, target_table: str) -> None:
    click_modal_button(frame, NEXT_TEXT)
    modal = active_modal(frame)
    modal.get_by_text("目标表信息", exact=False).wait_for(timeout=30_000)
    modal.get_by_text(START_IMPORT_TEXT, exact=True).wait_for(timeout=30_000)
    # The summary can render before the rows. The loaded mapping rows and live
    # reuse-table ID are verified before import instead of relying on summary text.


class MappingNotReady(UsageError):
    """The wizard has not populated all mapping rows yet."""


def _read_mapping_fields(
    frame: Any, target_table: str, *, verified_display_alias: str | None = None,
    check_source: bool = False,
) -> list[str]:
    rows = active_modal(frame).locator("tbody tr:not(.ant-table-measure-row):visible")
    fields = []
    permitted = {target_table.casefold()}
    if verified_display_alias:
        permitted.add(verified_display_alias.casefold())
    for index in range(rows.count()):
        cells = rows.nth(index).locator("td")
        if cells.count() < 5 or not cells.nth(1).inner_text().strip():
            continue
        checkbox = cells.nth(0).locator("input[type=checkbox]")
        if checkbox.count() and not checkbox.first.is_checked():
            raise UsageError("Temporary-table field mapping has an unselected source column.")
        actual_target = cells.nth(3).inner_text().strip()
        if not actual_target:
            raise MappingNotReady("Temporary-table field mapping target has not loaded.")
        if actual_target.casefold() not in permitted:
            raise UsageError(f"Temporary-table field mapping target differs: {actual_target!r} != {target_table!r}")
        target_cell = cells.nth(4)
        target_input = target_cell.locator("input[type=text]:visible")
        value = target_input.first.input_value() if target_input.count() else target_cell.inner_text()
        value = value.strip()
        if not value:
            raise MappingNotReady(f"Temporary-table field mapping row {index + 1} has an empty target field.")
        if '"' in value or "'" in value:
            raise UsageError(f"Temporary-table field mapping row {index + 1} contains quote characters.")
        if check_source:
            source = cells.nth(2).inner_text().strip()
            if not source:
                raise MappingNotReady(f"Temporary-table field mapping row {index + 1} has an empty source field.")
            if source.casefold() != value.casefold():
                raise UsageError(f"Temporary-table field mapping row {index + 1} has mismatched source and target fields.")
        fields.append(value)
    if not fields:
        raise MappingNotReady("Temporary-table field mapping has no loaded data rows.")
    if len(set(value.casefold() for value in fields)) != len(fields):
        raise UsageError("Temporary-table target field mapping contains duplicate names.")
    return fields


def validate_mapping_fields(
    frame: Any, target_table: str, *, verified_display_alias: str | None = None,
    expected_fields: list[str] | None = None, timeout_ms: int = 30_000,
) -> list[str]:
    deadline = time.monotonic() + max(timeout_ms, 0) / 1000
    previous: tuple[str, ...] | None = None
    last_error: Exception | None = None
    while True:
        try:
            fields = _read_mapping_fields(
                frame, target_table, verified_display_alias=verified_display_alias,
                check_source=bool(verified_display_alias and expected_fields),
            )
            if expected_fields and len(fields) < len(expected_fields) and (
                {v.casefold() for v in fields} <= {v.casefold() for v in expected_fields}
            ):
                raise MappingNotReady(
                    f"Temporary-table field mapping loaded {len(fields)} of {len(expected_fields)} columns."
                )
            if expected_fields is not None and (
                len(fields) != len(expected_fields)
                or {value.casefold() for value in fields} != {value.casefold() for value in expected_fields}
            ):
                raise UsageError("Temporary-table field mapping is incomplete or differs from the verified workbook columns.")
            last_error = None
            snapshot = tuple(fields)
            if snapshot == previous or timeout_ms <= 0:
                return fields
            previous = snapshot
        except Exception as exc:
            last_error = exc
            previous = None
        if time.monotonic() >= deadline:
            if last_error is not None:
                raise last_error
            raise UsageError("Temporary-table field mapping did not stabilize before import.")
        frame.wait_for_timeout(250)


def validate_reuse_mapping(
    frame: Any, target_table: str, *, verified_display_alias: str,
    expected_fields: list[str], import_mode: str,
) -> list[str]:
    """Refresh incomplete UI state once, before any import request can be issued."""
    try:
        return validate_mapping_fields(frame, target_table, verified_display_alias=verified_display_alias,
                                       expected_fields=expected_fields)
    except MappingNotReady:
        pass
    click_modal_button(frame, PREVIOUS_TEXT)
    modal = active_modal(frame)
    modal.get_by_text("源文件预览", exact=False).wait_for(timeout=15_000)
    selected = modal.locator(".ant-select-selection-item:visible")
    if selected.count() != 1 or selected.first.inner_text().strip() != target_table:
        raise UsageError("Temporary-table field mapping refresh changed the selected table.")
    mode_label = {"overwrite": "覆盖", "append": "追加"}.get(import_mode)
    checked = modal.locator(".ant-radio-wrapper-checked:visible").all_inner_texts()
    if not mode_label or {text.strip() for text in checked} != {"复用现有表", mode_label}:
        raise UsageError("Temporary-table field mapping refresh changed the reuse or import mode.")
    headers = modal.locator("thead th:visible").all_inner_texts()
    if [name.strip().casefold() for name in headers if name.strip()] != [name.casefold() for name in expected_fields]:
        raise UsageError("Temporary-table field mapping preview differs from the verified workbook columns.")
    advance_to_mapping(frame, target_table)
    return validate_mapping_fields(frame, target_table, verified_display_alias=verified_display_alias,
                                   expected_fields=expected_fields)


def matching_table_ids(payload: Any, target_table: str) -> set[str]:
    matches: set[str] = set()
    if isinstance(payload, dict):
        name = payload.get("name") or payload.get("tableName")
        identifier = payload.get("id") or payload.get("tableId")
        if isinstance(name, str) and name.casefold() == target_table.casefold() and identifier is not None:
            matches.add(str(identifier))
        for value in payload.values():
            matches.update(matching_table_ids(value, target_table))
    elif isinstance(payload, list):
        for value in payload:
            matches.update(matching_table_ids(value, target_table))
    return matches


def install_reuse_request_guard(context: Any, expected_table_id: str, import_mode: str) -> dict[str, Any]:
    state: dict[str, Any] = {"expected_table_id": expected_table_id, "attempts": 0, "error": None}

    def guard(route: Any, request: Any) -> None:
        path = urlparse(request.url).path
        if request.method == "GET" and path.endswith(("/getImportHistory", "/listTables")):
            route.continue_()
            return
        state["attempts"] += 1
        try:
            payload = request.post_data_json
            actual_id = str(payload.get("tableId")) if isinstance(payload, dict) else ""
            if (
                state["attempts"] != 1
                or not path.endswith("/reuseTable")
                or request.method != "POST"
                or actual_id != expected_table_id
                or (import_mode == "overwrite" and payload.get("type") != 1)
            ):
                raise UsageError("Reuse import request does not match the verified table ID or mode.")
        except Exception as exc:  # noqa: BLE001
            state["error"] = str(exc)
            route.abort()
            return
        route.continue_()

    context.route("**/uanalysis-sql/api/tempTable/**", guard)
    return state


def start_import_and_wait(frame: Any, file_stem: str, target_table: str, timeout_ms: int) -> dict[str, str]:
    started_at = datetime.now()
    click_modal_button(frame, START_IMPORT_TEXT)
    active_modal(frame).get_by_text(IMPORT_HISTORY_TEXT, exact=False).wait_for(timeout=30_000)
    return wait_for_import_history(frame, file_stem, target_table, timeout_ms, started_at=started_at)


def wait_for_import_history(
    frame: Any, file_stem: str, target_table: str, timeout_ms: int, *, started_at: datetime | None = None
) -> dict[str, str]:
    deadline = time.monotonic() + timeout_ms / 1000
    latest_matching_row: dict[str, str] | None = None
    while time.monotonic() < deadline:
        rows = extract_import_history_rows(frame)
        if rows:
            latest_matching_row = find_matching_history_row(rows, file_stem, target_table, started_at=started_at)
            if latest_matching_row:
                status = latest_matching_row.get("状态") or latest_matching_row.get("status") or ""
                if status.strip() == SUCCESS_TEXT:
                    return latest_matching_row
                if status.strip() == FAILED_TEXT:
                    raise UsageError(f"Temporary table import failed: {latest_matching_row}")
        frame.wait_for_timeout(2_000)
    raise UsageError(f"Timed out waiting for import success. Last matching row: {latest_matching_row}")


def extract_import_history_rows(frame: Any) -> list[dict[str, str]]:
    modal = active_modal(frame)
    table = modal.locator("table").first
    if table.count() == 0:
        return []
    headers = [
        normalize_cell_text(value)
        for value in table.locator("thead th").evaluate_all("els => els.map(e => e.innerText)")
    ]
    body_rows = table.locator("tbody tr")
    rows: list[dict[str, str]] = []
    for row_index in range(body_rows.count()):
        cells = [
            normalize_cell_text(value)
            for value in body_rows.nth(row_index).locator("td").evaluate_all("els => els.map(e => e.innerText)")
        ]
        if not any(cells):
            continue
        row: dict[str, str] = {}
        for cell_index, value in enumerate(cells):
            key = headers[cell_index] if cell_index < len(headers) and headers[cell_index] else f"col_{cell_index}"
            row[key] = value
        rows.append(row)
    return rows


def find_matching_history_row(
    rows: list[dict[str, str]], file_stem: str, target_table: str, *, started_at: datetime | None = None
) -> dict[str, str] | None:
    for row in rows:
        target = (row.get("临时表名") or row.get("target_table") or "").strip()
        source = (row.get("源文件") or row.get("source_file") or "").strip()
        if target.casefold() != target_table.casefold() or file_stem.casefold() not in source.casefold():
            continue
        if started_at is not None:
            text = (row.get("导入时间") or row.get("import_time") or "").strip()
            try:
                imported_at = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if imported_at < started_at - timedelta(seconds=5):
                continue
        return row
    return None


def close_import_history(frame: Any) -> None:
    modal = active_modal(frame)
    try:
        modal.get_by_text(CLOSE_TEXT, exact=True).click(timeout=5_000)
    except Exception:
        modal.locator(".ant-modal-close").first.click(timeout=5_000)


def normalize_cell_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\u00a0", " ")).strip()


def _visible_modal_text(frame: Any) -> str:
    return active_modal(frame).inner_text(timeout=10_000)
