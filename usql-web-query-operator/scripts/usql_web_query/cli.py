"""Operate the Baijia SQL取数 web UI through Playwright.

The script intentionally keeps credentials and browser storage outside the
skill directory. It is a POC automation surface: selectors are conservative and
artifacts are stored under the local Codex runtime folder by default.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from _shared.config import (
    DATA_CENTER_RUNTIME_DIR,
    DEFAULT_ARTIFACTS,
    DEFAULT_BROWSER_CHANNEL,
    DEFAULT_DATAMAP_CACHE,
    DEFAULT_DATAMAP_STATE,
    DEFAULT_ENV_FILE,
    DEFAULT_STATE,
    TEMPLATE_QUERY_RUNTIME_DIR,
)
from _shared.errors import UsageError

from .commands.check_manual_table import cmd_check_manual_table
from .commands.doctor import cmd_doctor
from .commands.fetch_market_template_sql import cmd_fetch_market_template_sql
from .commands.fetch_template_sql import cmd_fetch_template_sql
from .commands.login import cmd_login
from .commands.resume import cmd_resume
from .commands.probe import cmd_probe
from .query_contract import ALLOWED_QUERY_PLAN_DOMAINS
from .commands.prepare_sql import cmd_prepare_sql
from .commands.apply_template_creation import cmd_apply_template_creation
from .commands.apply_data_center_dataset_creation import cmd_apply_data_center_dataset_creation
from .commands.apply_data_center_sql_replacement import cmd_apply_data_center_sql_replacement
from .commands.plan_template_creation import cmd_plan_template_creation
from .commands.plan_template_update import cmd_plan_template_update
from .commands.plan_data_center_dataset_creation import cmd_plan_data_center_dataset_creation
from .commands.plan_data_center_sql_replacement import cmd_plan_data_center_sql_replacement
from .commands.publish_template import cmd_publish_template
from .commands.run import cmd_run
from .commands.run_with_fallback import cmd_run_with_fallback
from .commands.sync_data_center_sql import cmd_sync_data_center_sql
from .commands.sync_template_sql import cmd_sync_template_sql
from .commands.sync_datamap_fields import cmd_sync_datamap_fields
from .commands.template_download import cmd_template_download
from .commands.upload_temp_table import cmd_upload_temp_table
from .commands.temp_table_knowledge import cmd_temp_table_knowledge
from .commands.data_center_schedule import (
    cmd_plan_data_center_schedule_renewal, cmd_apply_data_center_schedule_renewal,
)
from .commands.data_center_period_renewal import (
    cmd_plan_data_center_period_renewal, cmd_apply_data_center_period_renewal,
)
from .config import DEFAULT_QUERY_ENGINE
from .engine import QUERY_ENGINE_CHOICES
from .data_center import DEFAULT_MARKET_START_DATASET
from .data_center_creation import DEFAULT_DATA_SOURCE_ID, DEFAULT_DATA_SOURCE_NAME
from .template_permanent import DEFAULT_INSTANCE_KEY


def _add_query_run_arguments(
    command: argparse.ArgumentParser,
    *,
    include_single_attempt_paths: bool,
) -> None:
    command.add_argument("--sql-file", type=Path, required=True)
    command.add_argument("--query-plan", type=Path, default=None, help="Optional QueryPlan JSON execution contract for this exact SQL file.")
    command.add_argument("--headed", action="store_true", help="Show browser window.")
    command.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    command.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    command.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    command.add_argument("--username", default=None)
    command.add_argument("--password", default=None)
    command.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    command.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    command.add_argument(
        "--engine",
        choices=list(QUERY_ENGINE_CHOICES),
        default=DEFAULT_QUERY_ENGINE,
        help=(
            "Primary query engine to select and verify. "
            f"Default: {DEFAULT_QUERY_ENGINE}."
        ),
    )
    command.add_argument("--timeout-ms", type=int, default=10 * 60 * 1000)
    command.add_argument("--engine-ready-timeout-ms", type=int, default=10_000, help="Maximum deterministic wait for a stable selected-engine label.")
    command.add_argument("--editor-ready-timeout-ms", type=int, default=10_000, help="Maximum deterministic wait for exact stable editor SQL readback.")
    command.add_argument("--submission-ack-timeout-ms", type=int, default=15_000, help="Maximum wait for one submitted query to return a unique query ID; no automatic resubmit.")
    command.add_argument("--result-api-timeout-ms", type=int, default=30_000, help="Maximum wait for exact-query result API metadata after execution success.")
    command.add_argument("--result-ui-timeout-ms", type=int, default=60_000, help="Fallback wait for the exact-query UI result panel when API evidence is unavailable.")
    command.add_argument("--new-tab", action=argparse.BooleanOptionalAction, default=True)
    command.add_argument("--download", action="store_true", help="Download the result when local row-limit policy allows it.")
    command.add_argument("--no-download", action="store_false", dest="download")
    command.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under the runtime artifacts directory.")
    command.add_argument("--policy-mode", choices=["audit", "enforce"], default="enforce", help="Audit complexity or enforce all SQL policy diagnostics; unsafe statement types are always blocked.")
    command.add_argument("--required-partition-field", action="append", default=[], help="Require this field in a WHERE clause. Repeatable; no business fields are inferred.")
    command.add_argument("--require-limit", action="store_true", help="Require an explicit LIMIT before browser launch.")
    if include_single_attempt_paths:
        command.add_argument("--policy-report", type=Path, default=None, help="Optional SQL policy report path. Defaults to the run artifact directory.")
        command.add_argument("--trace-file", type=Path, default=None, help="Continue an existing QueryTrace or create one at this path. Defaults to the run artifact directory.")
        command.add_argument("--result-artifact", type=Path, default=None, help="Optional ResultArtifact path. Defaults to the run artifact directory.")


def _add_gateway_options(command):
    command.add_argument("--transport", choices=["web", "agent-gateway"], default="web")
    command.add_argument("--username", help="Expected platform account.")
    command.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    command.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    command.add_argument("--engine", choices=QUERY_ENGINE_CHOICES, default=DEFAULT_QUERY_ENGINE)
    command.add_argument("--timeout-ms", type=int, default=600_000)
    command.add_argument("--submission-ack-timeout-ms", type=int, default=15_000)
    command.add_argument("--result-api-timeout-ms", type=int, default=30_000)
    command.set_defaults(download=False, password=None, sql_file=None)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    for recovery_apply in (False, True):
        recovery = subparsers.add_parser(
            'apply-data-center-period-renewal' if recovery_apply else 'plan-data-center-period-renewal',
            help='Apply reviewed forward date/period bounds and expired schedule renewal.' if recovery_apply
                 else 'Plan strictly forward date/period bounds plus expired schedule renewal.',
        )
        if recovery_apply:
            recovery.add_argument('--plan-file',type=Path,required=True)
            recovery.add_argument('--expected-plan-sha256',required=True)
            recovery.add_argument('--confirm-production-write',action='store_true')
            recovery.add_argument('--refresh-timeout-ms',type=int,default=600_000)
        else:
            recovery.add_argument('--domain',choices=['market','qingcheng'],required=True)
            recovery.add_argument('--dataset-id',required=True)
            recovery.add_argument('--baseline-file',type=Path,required=True)
            recovery.add_argument('--sql-file',type=Path,required=True)
            recovery.add_argument('--schedule-start',default=None)
            recovery.add_argument('--schedule-end',default=None)
            recovery.add_argument('--refresh-after-save',action='store_true',help='Bind one post-save refresh and new SUCCESS to this recovery plan.')
        recovery.add_argument('--output-file',type=Path,default=None)
        recovery.add_argument('--artifacts-dir',type=Path,default=DATA_CENTER_RUNTIME_DIR/'period-renewal')
        recovery.add_argument('--state-path',type=Path,default=DEFAULT_STATE)
        recovery.add_argument('--env-file',type=Path,default=DEFAULT_ENV_FILE)
        recovery.add_argument('--username',default=os.environ.get('BAIJIA_USERNAME'))
        recovery.add_argument('--password',default=os.environ.get('BAIJIA_PASSWORD'))
        recovery.add_argument('--headed',action='store_true')
        recovery.add_argument('--browser-channel',default=DEFAULT_BROWSER_CHANNEL)
        recovery.add_argument('--executable-path',default=None)
        recovery.set_defaults(func=cmd_apply_data_center_period_renewal if recovery_apply else cmd_plan_data_center_period_renewal)

    for renewal_apply in (False, True):
        renewal = subparsers.add_parser(
            "apply-data-center-schedule-renewal" if renewal_apply else "plan-data-center-schedule-renewal",
            help="Renew only the date range of one enabled expired dataset schedule."
                 if renewal_apply else "Plan a hash-bound date-only renewal of one expired dataset schedule.",
        )
        if renewal_apply:
            renewal.add_argument("--plan-file", type=Path, required=True)
            renewal.add_argument("--expected-plan-sha256", required=True)
            renewal.add_argument("--confirm-production-write", action="store_true")
        else:
            renewal.add_argument("--domain", choices=["market", "qingcheng"], required=True)
            renewal.add_argument("--dataset-id", required=True)
            renewal.add_argument("--schedule-start", default=None)
            renewal.add_argument("--schedule-end", default=None)
        renewal.add_argument("--output-file", type=Path, default=None)
        renewal.add_argument("--artifacts-dir", type=Path, default=DATA_CENTER_RUNTIME_DIR / "schedule-renewal")
        renewal.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        renewal.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        renewal.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
        renewal.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
        renewal.add_argument("--headed", action="store_true")
        renewal.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        renewal.add_argument("--executable-path", default=None)
        renewal.set_defaults(func=cmd_apply_data_center_schedule_renewal if renewal_apply else cmd_plan_data_center_schedule_renewal)

    doctor = subparsers.add_parser("doctor", help="Check local Playwright availability.")
    _add_gateway_options(doctor)
    doctor.add_argument("--verify-account", action="store_true", help="Check the platform account and exact driver.")
    doctor.add_argument("--smoke", action="store_true", help="Explicitly run the fixed, table-free SELECT 1 diagnostic.")
    doctor.set_defaults(func=cmd_doctor)

    login = subparsers.add_parser("login", help="Authenticate and save browser storage state.")
    login.add_argument("--headed", action="store_true", help="Show browser window.")
    login.add_argument("--manual", action="store_true", help="Let the user complete login manually.")
    login.add_argument("--username", default=None)
    login.add_argument("--password", default=None)
    login.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    login.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    login.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    login.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    login.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    login.add_argument("--transport", choices=["web", "agent-gateway"], default="web")
    login.set_defaults(func=cmd_login)

    prepare = subparsers.add_parser("prepare-sql", help="Write a separate query copy without leading comments; does not execute or rebind QueryPlan.")
    prepare.add_argument("--sql-file", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    prepare.set_defaults(func=cmd_prepare_sql)

    run = subparsers.add_parser("run", help="Run one governed SQL attempt; Web is the default.")
    _add_query_run_arguments(run, include_single_attempt_paths=True)
    run.add_argument("--transport", choices=["web", "agent-gateway", "auto"], default="web")
    run.add_argument("--explain-route", action="store_true", help="Validate and explain routing locally, without submitting SQL.")
    run.set_defaults(func=cmd_run)

    probe = subparsers.add_parser("probe", help="Inspect exact schema or run a bounded, plan-bound partition/enum probe.")
    _add_gateway_options(probe)
    probe.add_argument("--kind", choices=["schema", "partitions", "enum"], required=True)
    probe.add_argument("--domain", choices=["unresolved", *sorted(ALLOWED_QUERY_PLAN_DOMAINS)], default="unresolved")
    probe.add_argument("--table", required=True)
    probe.add_argument("--field")
    probe.add_argument("--partition-field")
    probe.add_argument("--partition-type", choices=["yyyymmdd", "iso-string", "date", "integer"], default="yyyymmdd")
    probe.add_argument("--start")
    probe.add_argument("--end")
    probe.add_argument("--scope-filter", action="append", default=[], metavar="FIELD=VALUE")
    probe.add_argument("--limit", type=int, default=10)
    probe.add_argument("--query-plan", type=Path)
    probe.add_argument("--prepare-only", action="store_true")
    probe.add_argument("--save-sql", type=Path, help="Write a new UTF-8 SQL file when preparing the plan.")
    probe.add_argument("--fresh", action="store_true", help="Refresh metadata and run a new bounded probe.")
    probe.add_argument("--datamap-state-path", type=Path, default=DEFAULT_DATAMAP_STATE)
    probe.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    probe.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    probe.add_argument("--executable-path")
    probe.add_argument("--headed", action="store_true")
    probe.set_defaults(func=cmd_probe, new_tab=True, debug_artifacts=False, engine_ready_timeout_ms=10_000,
                       editor_ready_timeout_ms=10_000, result_ui_timeout_ms=60_000)

    for name in ("resume", "read-result"):
        resume = subparsers.add_parser(name, help="Read a bound query task; read-result enforces the original output requirement.")
        if name == "read-result":
            resume.add_argument("--download", action="store_true", help="Write the authorized file on complete readback.")
        resume.add_argument("--receipt", type=Path, required=True)
        resume.add_argument("--username")
        resume.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        resume.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        resume.add_argument("--timeout-ms", type=int, default=600_000)
        resume.add_argument("--result-api-timeout-ms", type=int, default=30_000)
        resume.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        resume.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        resume.add_argument("--executable-path")
        resume.add_argument("--headed", action="store_true")
        resume.set_defaults(func=cmd_resume)

    run_with_fallback = subparsers.add_parser(
        "run-with-fallback",
        help="Run fallback_once: one primary SQL attempt and, only when eligible, one fallback attempt.",
    )
    _add_query_run_arguments(run_with_fallback, include_single_attempt_paths=False)
    run_with_fallback.add_argument(
        "--fallback-engine",
        choices=list(QUERY_ENGINE_CHOICES),
        default=None,
        help=(
            "Explicit fallback engine. When omitted, resolve the registered equivalent "
            "for the selected primary engine."
        ),
    )
    run_with_fallback.add_argument(
        "--empty-result-policy",
        choices=["stop", "crosscheck-only"],
        default="stop",
        help="Verified empty results stop by default; crosscheck-only runs the alternate without adopting it.",
    )
    run_with_fallback.add_argument(
        "--group-artifact",
        type=Path,
        default=None,
        help="Optional QueryExecutionGroupArtifact path. Defaults to the fallback group runtime directory.",
    )
    run_with_fallback.set_defaults(func=cmd_run_with_fallback)

    upload = subparsers.add_parser("upload-temp-table", help="Upload a local CSV/Excel file as a SQL temporary table.")
    upload.add_argument("--file", type=Path, required=True, help="Local .csv/.xls/.xlsx file to upload.")
    upload.add_argument("--file-type", choices=["csv", "excel"], default=None, help="Override file type inference from extension.")
    upload.add_argument("--target-table", default=None, help="Temporary table name. Defaults to the sanitized file stem.")
    upload.add_argument("--target-mode", choices=["new", "reuse"], default="reuse", help="Create a new table or reuse an existing table.")
    upload.add_argument("--import-mode", choices=["overwrite", "append"], default="overwrite", help="Import mode when reusing an existing table.")
    upload.add_argument("--expected-account", default=None, help="Require this exact live USQL account before import.")
    upload.add_argument("--expected-file-sha256", default=None, help="Require this exact input file SHA-256 before import.")
    upload.add_argument("--expected-data-rows", type=int, default=None, help="Require the import history to report this exact data-row count.")
    upload.add_argument("--header-row", action=argparse.BooleanOptionalAction, default=True, help="Treat the first row as field names.")
    upload.add_argument("--registry-path", type=Path, default=None, help="Manual temp-table registry JSON path.")
    upload.add_argument("--validate-manual-table", action=argparse.BooleanOptionalAction, default=True, help="Validate registered manual-table rules before upload.")
    upload.add_argument("--strict-validation", action="store_true", help="Stop before upload when manual-table validation reports errors.")
    upload.add_argument("--timeout-ms", type=int, default=10 * 60 * 1000, help="Maximum wait for import success.")
    upload.add_argument("--keep-history-open", action="store_true", help="Leave the import-history modal open after completion.")
    upload.add_argument("--headed", action="store_true", help="Show browser window.")
    upload.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    upload.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    upload.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    upload.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    upload.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    upload.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    upload.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    upload.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under the runtime artifacts directory.")
    upload.set_defaults(func=cmd_upload_temp_table)

    check_manual = subparsers.add_parser(
        "check-manual-table",
        help="Check local manual Excel files against the temp-table registry without opening the browser.",
    )
    check_manual.add_argument("--file", type=Path, action="append", help="Specific local manual table file to check. Repeatable.")
    check_manual.add_argument("--registry-path", type=Path, default=None, help="Manual temp-table registry JSON path.")
    check_manual.add_argument("--strict", action="store_true", help="Return non-zero when validation errors or review-required mappings exist.")
    check_manual.set_defaults(func=cmd_check_manual_table)

    sync_datamap = subparsers.add_parser(
        "sync-datamap-fields",
        help="Refresh business skill table fields from Data Map.",
    )
    sync_datamap.add_argument("--target-skill", choices=["all", "market", "qingcheng"], default="all", help="Built-in business skill target.")
    sync_datamap.add_argument("--skill-root", type=Path, action="append", help="Custom skill root to update. Repeatable.")
    sync_datamap.add_argument("--row-style", choices=["market", "qingcheng"], default=None, help="Markdown field-table style for custom --skill-root targets.")
    sync_datamap.add_argument("--table", action="append", help="Specific full table name to sync. Repeatable; defaults to all physical table docs.")
    sync_datamap.add_argument("--write", action="store_true", help="Write markdown changes. Default is dry-run.")
    sync_datamap.add_argument("--run-date", default=None, help="Override changelog/supplement date, format YYYY-MM-DD.")
    sync_datamap.add_argument("--refresh-datamap", action=argparse.BooleanOptionalAction, default=True, help="Fetch current schema from Data Map before syncing.")
    sync_datamap.add_argument("--only-missing-cache", action="store_true", help="When refreshing, skip tables already present in the cache.")
    sync_datamap.add_argument("--cache-file", type=Path, default=DEFAULT_DATAMAP_CACHE, help="Runtime Data Map table schema cache.")
    sync_datamap.add_argument("--datamap-state-path", type=Path, default=DEFAULT_DATAMAP_STATE, help="Data Map browser storage state path.")
    sync_datamap.add_argument("--headed", action="store_true", help="Show browser window while authenticating/fetching Data Map.")
    sync_datamap.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    sync_datamap.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    sync_datamap.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    sync_datamap.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    sync_datamap.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    sync_datamap.add_argument("--update-changelog", action=argparse.BooleanOptionalAction, default=True, help="Append changelog entry when writing field changes.")
    sync_datamap.add_argument("--rebuild-indexes", action=argparse.BooleanOptionalAction, default=True, help="Run target skill build_reverse_indexes.py after writes.")
    sync_datamap.add_argument("--build-catalog", action=argparse.BooleanOptionalAction, default=True, help="Rebuild shared Text2SQL manifests and physical catalog after writes.")
    sync_datamap.add_argument("--check-integrity", action=argparse.BooleanOptionalAction, default=True, help="Run target skill check_skill_integrity.py after writes.")
    sync_datamap.add_argument("--validate-stack", action=argparse.BooleanOptionalAction, default=True, help="Run the complete Text2SQL stack validation after writes.")
    sync_datamap.set_defaults(func=cmd_sync_datamap_fields)

    sync_data_center = subparsers.add_parser(
        "sync-data-center-sql",
        help="Refresh business skill raw SQL from Data Center datasets.",
    )
    sync_data_center.add_argument("--target-skill", choices=["all", "market", "qingcheng"], default="all", help="Built-in business skill target.")
    sync_data_center.add_argument("--dataset-name", action="append", help="Specific Data Center dataset name to sync. Repeatable; defaults to the configured scope.")
    sync_data_center.add_argument("--retire-model-id", action="append", help="Explicit current model retirement. With target=all use market:<id> or qingcheng:<id>.")
    sync_data_center.add_argument("--slot-binding", action="append", help="Reviewed semantic slot replacement in the form <slot_id>=<model_id>.")
    sync_data_center.add_argument("--market-start-name", default=DEFAULT_MARKET_START_DATASET, help="First market-consultant dataset to include.")
    sync_data_center.add_argument("--write", action="store_true", help="Write raw SQL and markdown changes. Default is dry-run.")
    sync_data_center.add_argument("--expected-plan-sha256", default=None, help="Exact hash emitted by a reviewed dry-run; required with --write.")
    sync_data_center.add_argument("--run-date", default=None, help="Override changelog/snapshot date, format YYYY-MM-DD.")
    sync_data_center.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    sync_data_center.add_argument("--artifacts-dir", type=Path, default=DATA_CENTER_RUNTIME_DIR, help="Runtime summary output directory.")
    sync_data_center.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    sync_data_center.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    sync_data_center.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    sync_data_center.add_argument("--headed", action="store_true", help="Show browser window while authenticating/fetching Data Center.")
    sync_data_center.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    sync_data_center.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    sync_data_center.add_argument("--update-changelog", action=argparse.BooleanOptionalAction, default=True, help="Append changelog entry when writing SQL snapshots.")
    sync_data_center.add_argument("--rebuild-indexes", action=argparse.BooleanOptionalAction, default=True, help="Run target skill build_reverse_indexes.py after writes.")
    sync_data_center.add_argument("--check-integrity", action=argparse.BooleanOptionalAction, default=True, help="Run target skill check_skill_integrity.py after writes.")
    sync_data_center.add_argument("--validate-stack", action=argparse.BooleanOptionalAction, default=True, help="Run the complete Text2SQL stack after writes; disabling is rejected for Apply.")
    sync_data_center.set_defaults(func=cmd_sync_data_center_sql)

    sync_template = subparsers.add_parser(
        "sync-template-sql",
        help="Refresh one published Template Query SQL into a stable Skill canonical file.",
    )
    sync_template.add_argument("--target-skill", choices=["market", "qingcheng"], required=True, help="Registered business Skill target.")
    sync_template.add_argument("--template-id", type=int, required=True, help="Exact published Template Query id.")
    sync_template.add_argument("--template-name", required=True, help="Exact published Template Query name.")
    sync_template.add_argument("--canonical-file", type=Path, required=True, help="Stable path relative to the target Skill, e.g. resources/raw_sql/template_query_market_wide.sql.")
    sync_template.add_argument("--write", action="store_true", help="Atomically overwrite the stable file, remove dated copies, and run all knowledge gates.")
    sync_template.add_argument("--expected-plan-sha256", default=None, help="Exact hash emitted by a reviewed dry-run; required with --write.")
    sync_template.add_argument("--run-date", default=None, help="Override changelog/plan date, format YYYY-MM-DD.")
    sync_template.add_argument("--page-size", type=int, default=100, help="API page size for published-template discovery.")
    sync_template.add_argument("--max-pages", type=int, default=20, help="Maximum pages to scan when needed.")
    sync_template.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    sync_template.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "knowledge-sync", help="Runtime plan/receipt directory.")
    sync_template.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    sync_template.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    sync_template.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    sync_template.add_argument("--headed", action="store_true", help="Show browser window while authenticating/fetching the published template.")
    sync_template.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    sync_template.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    sync_template.add_argument("--update-changelog", action=argparse.BooleanOptionalAction, default=True, help="Append a stable canonical SQL knowledge entry when writing.")
    sync_template.add_argument("--rebuild-indexes", action=argparse.BooleanOptionalAction, default=True, help="Run reverse-index maintenance after writing; disabling is rejected for Apply.")
    sync_template.add_argument("--check-integrity", action=argparse.BooleanOptionalAction, default=True, help="Run domain integrity after writing; disabling is rejected for Apply.")
    sync_template.add_argument("--validate-stack", action=argparse.BooleanOptionalAction, default=True, help="Run the complete Text2SQL stack after writing; disabling is rejected for Apply.")
    sync_template.set_defaults(func=cmd_sync_template_sql)

    plan_data_center_replacement = subparsers.add_parser(
        "plan-data-center-sql-replacement",
        help="Read one Data Center dataset and create a hash-bound remote replacement plan.",
    )
    plan_data_center_replacement.add_argument(
        "--domain",
        choices=["market", "qingcheng"],
        required=True,
        help="Department boundary used to resolve the dataset identity.",
    )
    replacement_identity = plan_data_center_replacement.add_mutually_exclusive_group(required=True)
    replacement_identity.add_argument("--dataset-name", help="Exact Data Center dataset name.")
    replacement_identity.add_argument("--dataset-id", help="Exact menu_set_* dataset identity.")
    plan_data_center_replacement.add_argument("--sql-file", type=Path, required=True, help="UTF-8 without BOM replacement SQL file.")
    plan_data_center_replacement.add_argument("--allow-noop", action="store_true", help="Allow an unchanged SQL hash only for an explicit refresh rehearsal.")
    plan_data_center_replacement.add_argument(
        "--refresh-task-id", help="With --allow-noop and unchanged SQL, bind one schedule member that already succeeded today.",
    )
    plan_data_center_replacement.add_argument("--output-file", type=Path, default=None, help="Exact plan artifact path. Defaults to the Data Center runtime directory.")
    plan_data_center_replacement.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    plan_data_center_replacement.add_argument("--artifacts-dir", type=Path, default=DATA_CENTER_RUNTIME_DIR / "replacement", help="Runtime directory for plan artifacts.")
    plan_data_center_replacement.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    plan_data_center_replacement.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    plan_data_center_replacement.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    plan_data_center_replacement.add_argument("--headed", action="store_true", help="Show browser while reading the current dataset state.")
    plan_data_center_replacement.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    plan_data_center_replacement.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    plan_data_center_replacement.set_defaults(func=cmd_plan_data_center_sql_replacement)

    apply_data_center_replacement = subparsers.add_parser(
        "apply-data-center-sql-replacement",
        help="Apply one reviewed SQL replacement, save it, trigger refresh, and verify SUCCESS.",
    )
    apply_data_center_replacement.add_argument("--plan-file", type=Path, required=True, help="Reviewed Data Center replacement plan artifact.")
    apply_data_center_replacement.add_argument("--expected-plan-sha256", required=True, help="Exact plan hash shown by the read-only planning command.")
    apply_data_center_replacement.add_argument("--confirm-production-write", action="store_true", help="Explicitly authorize the remote production write and refresh chain.")
    apply_data_center_replacement.add_argument("--preview-timeout-ms", type=int, default=10 * 60 * 1000, help="Maximum wait for replacement SQL preview execution.")
    apply_data_center_replacement.add_argument("--refresh-timeout-ms", type=int, default=20 * 60 * 1000, help="Maximum wait for a new synchronization record to reach SUCCESS.")
    apply_data_center_replacement.add_argument("--poll-interval-ms", type=int, default=3000, help="Synchronization-history polling interval.")
    apply_data_center_replacement.add_argument("--output-file", type=Path, default=None, help="Exact receipt path. Defaults to the Data Center runtime directory.")
    apply_data_center_replacement.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    apply_data_center_replacement.add_argument("--artifacts-dir", type=Path, default=DATA_CENTER_RUNTIME_DIR / "replacement", help="Runtime directory for apply receipts.")
    apply_data_center_replacement.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    apply_data_center_replacement.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    apply_data_center_replacement.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    apply_data_center_replacement.add_argument("--headed", action="store_true", help="Show the browser during the production write chain.")
    apply_data_center_replacement.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    apply_data_center_replacement.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    apply_data_center_replacement.add_argument("--debug-artifacts", action="store_true", help="Capture a failure screenshot under the receipt path.")
    apply_data_center_replacement.set_defaults(func=cmd_apply_data_center_sql_replacement)

    plan_data_center_creation = subparsers.add_parser(
        "plan-data-center-dataset-creation",
        help="Read a target folder and create a hash-bound Data Center dataset creation plan.",
    )
    plan_data_center_creation.add_argument(
        "--domain",
        choices=["market", "qingcheng"],
        required=True,
        help="Department boundary used to resolve the folder identity.",
    )
    creation_folder = plan_data_center_creation.add_mutually_exclusive_group(required=True)
    creation_folder.add_argument(
        "--folder-path",
        help="Exact full path or unique domain-local suffix of the target folder.",
    )
    creation_folder.add_argument("--folder-id", help="Exact menu_set_* folder identity.")
    plan_data_center_creation.add_argument(
        "--dataset-name",
        required=True,
        help="New dataset name; must be unique in the target folder.",
    )
    plan_data_center_creation.add_argument(
        "--sql-file",
        type=Path,
        required=True,
        help="UTF-8 without BOM concrete SQL file.",
    )
    plan_data_center_creation.add_argument(
        "--data-source-name",
        default=DEFAULT_DATA_SOURCE_NAME,
        help="Exact visible Data Center data source name.",
    )
    plan_data_center_creation.add_argument(
        "--data-source-id",
        default=DEFAULT_DATA_SOURCE_ID,
        help="Exact Data Center data source identity bound into the plan.",
    )
    plan_data_center_creation.add_argument(
        "--schedule-start",
        default=None,
        help="Schedule start date YYYY-MM-DD; defaults to today.",
    )
    plan_data_center_creation.add_argument(
        "--schedule-end",
        default=None,
        help="Schedule end date YYYY-MM-DD; defaults to start + 90 days.",
    )
    plan_data_center_creation.add_argument(
        "--schedule-hour",
        action="append",
        help="Hourly execution time such as 0:00. Repeatable; defaults to all 24 hours.",
    )
    plan_data_center_creation.add_argument(
        "--output-file",
        type=Path,
        default=None,
        help="Exact plan artifact path. Defaults to the Data Center runtime directory.",
    )
    plan_data_center_creation.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    plan_data_center_creation.add_argument(
        "--artifacts-dir",
        type=Path,
        default=DATA_CENTER_RUNTIME_DIR / "creation",
    )
    plan_data_center_creation.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    plan_data_center_creation.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    plan_data_center_creation.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    plan_data_center_creation.add_argument("--headed", action="store_true")
    plan_data_center_creation.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    plan_data_center_creation.add_argument("--executable-path", default=None)
    plan_data_center_creation.set_defaults(func=cmd_plan_data_center_dataset_creation)

    apply_data_center_creation = subparsers.add_parser(
        "apply-data-center-dataset-creation",
        help="Create one reviewed dataset, save it, trigger extraction, and verify SUCCESS.",
    )
    apply_data_center_creation.add_argument(
        "--plan-file",
        type=Path,
        required=True,
        help="Reviewed Data Center creation plan artifact.",
    )
    apply_data_center_creation.add_argument(
        "--expected-plan-sha256",
        required=True,
        help="Exact plan hash shown by the read-only planning command.",
    )
    apply_data_center_creation.add_argument(
        "--confirm-production-write",
        action="store_true",
        help="Explicitly authorize the remote creation and extraction chain.",
    )
    apply_data_center_creation.add_argument(
        "--preview-timeout-ms",
        type=int,
        default=10 * 60 * 1000,
    )
    apply_data_center_creation.add_argument(
        "--refresh-timeout-ms",
        type=int,
        default=20 * 60 * 1000,
    )
    apply_data_center_creation.add_argument(
        "--poll-interval-ms",
        type=int,
        default=3000,
    )
    apply_data_center_creation.add_argument("--output-file", type=Path, default=None)
    apply_data_center_creation.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    apply_data_center_creation.add_argument(
        "--artifacts-dir",
        type=Path,
        default=DATA_CENTER_RUNTIME_DIR / "creation",
    )
    apply_data_center_creation.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    apply_data_center_creation.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    apply_data_center_creation.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    apply_data_center_creation.add_argument("--headed", action="store_true")
    apply_data_center_creation.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    apply_data_center_creation.add_argument("--executable-path", default=None)
    apply_data_center_creation.add_argument("--debug-artifacts", action="store_true")
    apply_data_center_creation.set_defaults(func=cmd_apply_data_center_dataset_creation)

    plan_template_creation = subparsers.add_parser(
        "plan-template-creation",
        help="Read and hash a permanent parameterized Template Query creation plan.",
    )
    plan_template_creation.add_argument("--template-name", required=True, help="Exact new template name; 20 characters or fewer.")
    plan_template_creation.add_argument("--template-description", default="", help="Permanent template description.")
    plan_template_creation.add_argument("--sql-file", type=Path, required=True, help="UTF-8 without BOM parameterized SQL file.")
    plan_template_creation.add_argument("--parameter-config", type=Path, required=True, help="Reviewed UTF-8 JSON config keyed by every ${name} parameter.")
    plan_template_creation.add_argument("--variable-display-name", action="append", default=[], help="Override one parser output label as parser_name=display_name. Repeatable.")
    plan_template_creation.add_argument("--owner", default="", help="Optional owner value saved with the template.")
    plan_template_creation.add_argument("--instance-key", default=DEFAULT_INSTANCE_KEY, help="Exact Template Query data-source instanceKey.")
    plan_template_creation.add_argument("--output-file", type=Path, default=None, help="Exact plan artifact path.")
    plan_template_creation.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    plan_template_creation.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "permanent")
    plan_template_creation.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    plan_template_creation.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    plan_template_creation.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    plan_template_creation.add_argument("--headed", action="store_true")
    plan_template_creation.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    plan_template_creation.add_argument("--executable-path", default=None)
    plan_template_creation.set_defaults(func=cmd_plan_template_creation)

    plan_template_update = subparsers.add_parser(
        "plan-template-update",
        help="Read and hash an in-place update plan for one permanent parameterized Template Query.",
    )
    plan_template_update.add_argument("--template-id", type=int, required=True, help="Exact existing template id to update.")
    plan_template_update.add_argument("--template-name", required=True, help="Exact existing template name; 20 characters or fewer.")
    plan_template_update.add_argument("--template-description", default="", help="Permanent template description.")
    plan_template_update.add_argument("--sql-file", type=Path, required=True, help="UTF-8 without BOM parameterized SQL file.")
    plan_template_update.add_argument("--parameter-config", type=Path, required=True, help="Reviewed UTF-8 JSON config keyed by every ${name} parameter.")
    plan_template_update.add_argument("--variable-display-name", action="append", default=[], help="Override one parser output label as parser_name=display_name. Repeatable.")
    plan_template_update.add_argument("--owner", default="", help="Optional owner value saved with the template.")
    plan_template_update.add_argument("--instance-key", default=DEFAULT_INSTANCE_KEY, help="Exact Template Query data-source instanceKey.")
    plan_template_update.add_argument("--output-file", type=Path, default=None, help="Exact plan artifact path.")
    plan_template_update.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    plan_template_update.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "permanent")
    plan_template_update.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    plan_template_update.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    plan_template_update.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    plan_template_update.add_argument("--headed", action="store_true")
    plan_template_update.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    plan_template_update.add_argument("--executable-path", default=None)
    plan_template_update.set_defaults(func=cmd_plan_template_update)

    apply_template_creation = subparsers.add_parser(
        "apply-template-creation",
        help="Create one reviewed permanent template as an unpublished draft and read it back.",
    )
    apply_template_creation.add_argument("--plan-file", type=Path, required=True, help="Reviewed permanent-template creation plan.")
    apply_template_creation.add_argument("--expected-plan-sha256", required=True, help="Exact plan hash emitted by plan-template-creation.")
    apply_template_creation.add_argument("--confirm-production-write", action="store_true", help="Explicitly authorize creation of the remote unpublished template.")
    apply_template_creation.add_argument("--output-file", type=Path, default=None, help="Exact creation receipt path.")
    apply_template_creation.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    apply_template_creation.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "permanent")
    apply_template_creation.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    apply_template_creation.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    apply_template_creation.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    apply_template_creation.add_argument("--headed", action="store_true")
    apply_template_creation.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    apply_template_creation.add_argument("--executable-path", default=None)
    apply_template_creation.add_argument("--debug-artifacts", action="store_true")
    apply_template_creation.set_defaults(func=cmd_apply_template_creation)

    apply_template_update = subparsers.add_parser(
        "apply-template-update",
        help="Apply one reviewed in-place permanent-template update as an unpublished draft and read it back.",
    )
    apply_template_update.add_argument("--plan-file", type=Path, required=True, help="Reviewed permanent-template update plan.")
    apply_template_update.add_argument("--expected-plan-sha256", required=True, help="Exact plan hash emitted by plan-template-update.")
    apply_template_update.add_argument("--confirm-production-write", action="store_true", help="Explicitly authorize the remote in-place template update.")
    apply_template_update.add_argument("--output-file", type=Path, default=None, help="Exact update receipt path.")
    apply_template_update.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    apply_template_update.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "permanent")
    apply_template_update.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    apply_template_update.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    apply_template_update.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    apply_template_update.add_argument("--headed", action="store_true")
    apply_template_update.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    apply_template_update.add_argument("--executable-path", default=None)
    apply_template_update.add_argument("--debug-artifacts", action="store_true")
    apply_template_update.set_defaults(func=cmd_apply_template_creation)

    publish_template = subparsers.add_parser(
        "publish-template",
        help="Publish one exact verified permanent-template creation/update receipt and read it back.",
    )
    publish_template.add_argument("--receipt-file", type=Path, required=True, help="Successful permanent-template creation/update receipt.")
    publish_template.add_argument("--expected-receipt-sha256", required=True, help="Exact hash embedded in the creation/update receipt.")
    publish_template.add_argument("--confirm-publish", action="store_true", help="Separately authorize publication of the exact created template.")
    publish_template.add_argument("--output-file", type=Path, default=None, help="Exact publication receipt path.")
    publish_template.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    publish_template.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "permanent")
    publish_template.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    publish_template.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    publish_template.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    publish_template.add_argument("--headed", action="store_true")
    publish_template.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    publish_template.add_argument("--executable-path", default=None)
    publish_template.add_argument("--debug-artifacts", action="store_true")
    publish_template.set_defaults(func=cmd_publish_template)

    fetch_template = subparsers.add_parser(
        "fetch-template-sql",
        help="Fetch stored SQL for a template in Template Query > My created templates.",
    )
    fetch_template.add_argument("--template-name", required=True, help="Template name to search in my created templates.")
    fetch_template.add_argument("--match", choices=["exact", "contains"], default="exact", help="Name match mode. Default: exact.")
    fetch_template.add_argument("--status", choices=["unpublished", "published", "offline", "1", "2", "3"], default=None, help="Optional template status filter.")
    fetch_template.add_argument("--output-file", type=Path, default=None, help="Where to save the fetched SQL. Defaults to the runtime template-query directory.")
    fetch_template.add_argument("--include-sql", action="store_true", help="Also include the full SQL text in the JSON summary.")
    fetch_template.add_argument("--page-size", type=int, default=100, help="API page size for template discovery.")
    fetch_template.add_argument("--max-pages", type=int, default=20, help="Maximum pages to scan when needed.")
    fetch_template.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    fetch_template.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR, help="Runtime output directory for fetched template SQL.")
    fetch_template.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    fetch_template.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    fetch_template.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    fetch_template.add_argument("--headed", action="store_true", help="Show browser window while authenticating/fetching templates.")
    fetch_template.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    fetch_template.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    fetch_template.set_defaults(func=cmd_fetch_template_sql)

    fetch_market_template = subparsers.add_parser(
        "fetch-market-template-sql",
        help="Fetch stored SQL for a template in Template Query > Template Market.",
    )
    fetch_market_template.add_argument("--template-name", required=True, help="Template name to search in Template Market.")
    fetch_market_template.add_argument("--match", choices=["exact", "contains"], default="exact", help="Name match mode. Default: exact.")
    fetch_market_template.add_argument("--creator", default=None, help="Optional exact creator filter after market search.")
    fetch_market_template.add_argument("--output-file", type=Path, default=None, help="Where to save the fetched SQL. Defaults to the runtime template-query directory.")
    fetch_market_template.add_argument("--include-sql", action="store_true", help="Also include the full SQL text in the JSON summary.")
    fetch_market_template.add_argument("--page-size", type=int, default=100, help="API page size for template discovery.")
    fetch_market_template.add_argument("--max-pages", type=int, default=20, help="Maximum pages to scan when needed.")
    fetch_market_template.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    fetch_market_template.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR, help="Runtime output directory for fetched template SQL.")
    fetch_market_template.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    fetch_market_template.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    fetch_market_template.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    fetch_market_template.add_argument("--headed", action="store_true", help="Show browser window while authenticating/fetching templates.")
    fetch_market_template.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    fetch_market_template.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    fetch_market_template.set_defaults(func=cmd_fetch_market_template_sql)

    template_download = subparsers.add_parser(
        "template-download",
        help="Create a temporary Template Query, run it, download the result, and clean up the template.",
    )
    template_download.add_argument("--sql-file", type=Path, required=True, help="Concrete SQL file to run through Template Query.")
    template_download.add_argument("--template-name", default=None, help="Temporary template name. Must be 20 characters or fewer.")
    template_download.add_argument("--template-description", default=None, help="Temporary template description.")
    template_download.add_argument("--query-name", default=None, help="Override the generated Template Query query name.")
    template_download.add_argument("--download-format", choices=["csv", "xls"], default="csv", help="Download format exposed by Template Query. Default: csv.")
    template_download.add_argument("--output-file", type=Path, default=None, help="Where to save the downloaded result. Defaults to the runtime template-query directory.")
    template_download.add_argument("--timeout-ms", type=int, default=20 * 60 * 1000, help="Maximum wait for query completion.")
    template_download.add_argument("--poll-interval-ms", type=int, default=2000, help="Polling interval for Template Query status checks.")
    template_download.add_argument("--include-preview", action="store_true", help="Include a small query-result preview in the JSON summary.")
    template_download.add_argument("--headed", action="store_true", help="Show browser window while authenticating.")
    template_download.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under a timestamped runtime directory.")
    template_download.add_argument("--state-path", type=Path, default=DEFAULT_STATE, help="Shared Baijia browser storage state path.")
    template_download.add_argument("--artifacts-dir", type=Path, default=TEMPLATE_QUERY_RUNTIME_DIR / "downloads", help="Runtime output directory for downloads and optional debug artifacts.")
    template_download.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    template_download.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    template_download.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    template_download.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    template_download.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    template_download.set_defaults(func=cmd_template_download)

    for mode in ("plan", "apply"):
        migration = subparsers.add_parser(
            f"{mode}-temp-table-knowledge-migration", help="Migrate confirmed temporary-table owner knowledge locally; never changes remote tables or SQL.")
        migration.add_argument("--input", type=Path, required=True)
        migration.add_argument("--output", type=Path, required=True)
        migration.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        migration.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        migration.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        migration.add_argument("--headed", action="store_true")
        migration.set_defaults(mode=mode, func=cmd_temp_table_knowledge)
        if mode == "apply":
            migration.add_argument("--plan-sha256", required=True)
            migration.add_argument("--artifacts-dir", type=Path, required=True)
            migration.add_argument("--confirm-skill-maintenance", action="store_true")

    return parser

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
