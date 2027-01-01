"""CLI entrypoint for dashboard scanning and profiling."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from _shared.config import DEFAULT_ARTIFACTS, DEFAULT_BROWSER_CHANNEL, DEFAULT_ENV_FILE, DEFAULT_STATE
from _shared.errors import UsageError

from .commands.capture_dashboard import cmd_capture_dashboard
from .commands.capture_dashboard_build_evidence import cmd_capture_dashboard_build_evidence
from .commands.check_dashboard_values import cmd_check_dashboard_values
from .commands.check_pivot_tabs import cmd_check_pivot_tabs
from .commands.capture_write_evidence import cmd_capture_write_evidence
from .commands.conversion_ratio_draft import cmd_conversion_ratio_draft
from .commands.dataset_rebind_draft import cmd_dataset_rebind_draft
from .commands.advisor_rate import cmd_advisor_rate
from .commands.outbound_2h import cmd_outbound_2h
from .commands.outbound_stages import cmd_outbound_stages
from .commands.pace_rates import cmd_pace_rates
from .commands.qingcheng_ops_course_pivot import cmd_qingcheng_course_pivot
from .commands.qingcheng_process_channel_tabs import cmd_qingcheng_process_channel_tabs
from .commands.apply_dashboard_change import cmd_apply_dashboard_change
from .commands.apply_dashboard_build import cmd_apply_dashboard_build
from .commands.append_pivot_draft import SELECTION_KEYS, cmd_append_pivot_draft
from .commands.dataset_pivots import cmd_dataset_pivots
from .commands.pivot_tabs import cmd_pivot_tabs
from .commands.channel_tabs import cmd_channel_tabs
from .commands.sec_columns import cmd_sec_columns
from .commands.sec_daily_tabs import cmd_sec_daily_tabs
from .commands.sec_process_display import cmd_sec_process_display
from .commands.sec_calls import cmd_sec_calls
from .commands.qingcheng_rates import (
    cmd_qingcheng_ops_advisor_rate,
    cmd_qingcheng_sec_3791_call_rate,
    cmd_qingcheng_order_rate_titles,
)
from .commands.sec_process_period import cmd_sec_period
from .commands.design_dashboard import cmd_design_dashboard
from .commands.edit_public_filters import cmd_edit_public_filters
from .commands.plan_dashboard_change import cmd_plan_dashboard_change
from .commands.plan_dashboard_build import cmd_plan_dashboard_build
from .commands.period_date_rebind import cmd_period_date_rebind
from .commands.pivot_ratio_draft import cmd_pivot_ratio_draft
from .commands.profile_all import cmd_profile_all
from .commands.profile_dashboard import cmd_profile_dashboard
from .commands.profile_edit_dashboard import cmd_profile_edit_dashboard
from .commands.profile_edit_batch import cmd_profile_edit_all, cmd_profile_edit_folder
from .commands.profile_folder import cmd_profile_folder
from .commands.publish_dashboard_change import cmd_publish_dashboard_change
from .commands.publish_dashboard_build import cmd_publish_dashboard_build
from .commands.rebind_pivot_fields_sandbox import cmd_rebind_pivot_fields_sandbox
from .commands.scan_folder import cmd_scan_folder
from .commands.inspect_write_capabilities import cmd_inspect_write_capabilities
from .commands.verify_sandbox_write_adapters import cmd_verify_sandbox_write_adapters
from .commands.verify_sandbox_dashboard_build import cmd_verify_sandbox_dashboard_build
from .constants import DEFAULT_PROFILE_ALL_FOLDERS
from .dashboard_build_evidence import BUILD_EVIDENCE_OPERATIONS
from .write_capabilities import DEFAULT_REGISTRY, MANUAL_PROBE_OPERATIONS


def _add_value_probe_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--value-request-timeout-ms", type=int, default=15_000)
    parser.add_argument("--value-max-attempts", type=int, default=2)
    parser.add_argument("--value-retry-backoff-ms", type=int, default=500)
    parser.add_argument("--value-dashboard-timeout-ms", type=int, default=90_000)
    parser.add_argument(
        "--value-failure-cache",
        type=Path,
        default=DEFAULT_ARTIFACTS / "dashboard_value_failures.json",
    )
    parser.add_argument("--value-failure-cache-ttl-seconds", type=int, default=900)
    parser.add_argument("--no-value-failure-cache", action="store_true")


def _add_edit_batch_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--domain", choices=["auto", "market_consultant", "qingcheng"], default="auto")
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--version-id", default="draft")
    parser.add_argument("--max-workers", type=int, default=2, help="Bounded worker count; clamped to 1..4.")
    parser.add_argument("--worker-timeout-seconds", type=int, default=300)
    parser.add_argument("--resume-max-age-seconds", type=int, default=86_400)
    resume = parser.add_mutually_exclusive_group()
    resume.add_argument("--resume", dest="resume", action="store_true")
    resume.add_argument("--no-resume", dest="resume", action="store_false")
    parser.set_defaults(resume=True)
    parser.add_argument("--skip-dataset-fields", action="store_true")
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    parser.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    parser.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    parser.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    parser.add_argument("--executable-path", default=None)
    parser.add_argument("--scan-wait-ms", type=int, default=3_000)
    parser.add_argument("--wait-ms", type=int, default=2_000)
    parser.add_argument("--debug-artifacts", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan-folder", help="Scan dashboard names and IDs under a dashboard folder.")
    scan.add_argument("--folder", default="市场顾问数据")
    scan.add_argument("--output", type=Path, default=None)
    scan.add_argument("--headed", action="store_true", help="Show browser window.")
    scan.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    scan.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    scan.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    scan.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    scan.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    scan.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    scan.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    scan.add_argument("--wait-ms", type=int, default=3_000, help="Extra wait for lazy BI page refresh.")
    scan.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under the runtime artifacts directory.")
    scan.set_defaults(func=cmd_scan_folder)

    capture = subparsers.add_parser("capture-dashboard", help="Apply a period filter to one dashboard and save a focused screenshot.")
    capture.add_argument("--dashboard-id", required=True)
    capture.add_argument("--dashboard-name", default=None)
    capture.add_argument("--folder", default=None)
    capture.add_argument("--period", required=True, help="Target period, for example 20260612 or 20260612期.")
    capture.add_argument("--output-dir", type=Path, default=None)
    capture.add_argument("--headed", action="store_true", help="Show browser window.")
    capture.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    capture.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    capture.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    capture.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    capture.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    capture.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    capture.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    capture.add_argument("--wait-ms", type=int, default=12_000, help="Wait after opening the dashboard before interacting with filters.")
    capture.add_argument("--apply-wait-ms", type=int, default=12_000, help="Wait after changing the period filter before capturing.")
    capture.add_argument("--viewport-width", type=int, default=1_600, help="Browser viewport width used for the dashboard capture.")
    capture.add_argument("--viewport-height", type=int, default=1_000, help="Browser viewport height used for the dashboard capture.")
    capture.add_argument("--device-scale-factor", type=float, default=2.0, help="Device scale factor used for sharper screenshots.")
    capture.add_argument("--debug-artifacts", action="store_true", help="Save before/after full-page screenshots and HTML under the runtime artifacts directory.")
    capture.set_defaults(func=cmd_capture_dashboard)

    profile = subparsers.add_parser("profile-dashboard", help="Open one dashboard and store its component/filter/value structure.")
    profile.add_argument("--dashboard-id", required=True)
    profile.add_argument("--dashboard-name", default=None)
    profile.add_argument("--folder", default=None)
    profile.add_argument("--output", type=Path, default=None)
    profile.add_argument("--headed", action="store_true", help="Show browser window.")
    profile.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    profile.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    profile.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    profile.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    profile.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    profile.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    profile.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    profile.add_argument("--wait-ms", type=int, default=5_000, help="Wait after opening the dashboard before reading config.")
    profile.add_argument("--profile-mode", choices=["config", "full"], default="config")
    _add_value_probe_args(profile)
    profile.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under the runtime artifacts directory.")
    profile.set_defaults(func=cmd_profile_dashboard)

    value_health = subparsers.add_parser(
        "check-dashboard-values",
        help="Run bounded value/unit health checks from a cached dashboard config profile.",
    )
    value_health.add_argument("--profile", type=Path, required=True)
    value_health.add_argument("--output", type=Path, default=None)
    value_health.add_argument("--headed", action="store_true")
    value_health.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    value_health.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    value_health.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    value_health.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    value_health.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    value_health.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    value_health.add_argument("--executable-path", default=None)
    value_health.add_argument("--wait-ms", type=int, default=3_000)
    _add_value_probe_args(value_health)
    value_health.set_defaults(func=cmd_check_dashboard_values)

    check_tabs = subparsers.add_parser(
        "check-pivot-tabs", help="Verify ordered pivot tabs and unit bindings in a local edit profile without network access.",
    )
    check_tabs.add_argument("--profile", type=Path, required=True)
    check_tabs.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    check_tabs.add_argument("--dashboard-id", required=True)
    check_tabs.add_argument("--container-id", required=True)
    check_tabs.add_argument("--title", required=True)
    check_tabs.add_argument("--tab", nargs=2, action="append", required=True, metavar=("LABEL", "UNIT_ID"),
                            help="Repeat once per tab in expected display order.")
    check_tabs.set_defaults(func=cmd_check_pivot_tabs)

    profile_edit = subparsers.add_parser(
        "profile-edit-dashboard",
        help="Read metric meanings and formulas from a Taitan dashboard edit page without modifying the dashboard.",
    )
    profile_edit.add_argument("--edit-url", default=None, help="Taitan edit URL containing dashboardId and optional htmlId.")
    profile_edit.add_argument("--dashboard-id", default=None, help="Dashboard ID. Required when --edit-url is omitted.")
    profile_edit.add_argument("--html-id", default=None, help="Optional htmlId used to build the edit URL.")
    profile_edit.add_argument("--version-id", default="draft", help="Dashboard version id to read; defaults to draft.")
    profile_edit.add_argument(
        "--domain",
        choices=["market_consultant", "qingcheng", "unresolved"],
        default="unresolved",
        help="Bind the profile to a business domain; unresolved profiles cannot enter apply or publish.",
    )
    profile_edit.add_argument("--output", type=Path, default=None)
    profile_edit.add_argument(
        "--normalized-output",
        type=Path,
        default=None,
        help="Optionally write the pure DashboardProfile artifact beside the backward-compatible rich profile.",
    )
    profile_edit.add_argument("--headed", action="store_true", help="Show browser window.")
    profile_edit.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    profile_edit.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    profile_edit.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    profile_edit.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    profile_edit.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    profile_edit.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    profile_edit.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    profile_edit.add_argument("--wait-ms", type=int, default=3_000, help="Wait after opening the edit page before reading APIs.")
    profile_edit.add_argument("--skip-dataset-fields", action="store_true", help="Skip the optional model field tree snapshot.")
    profile_edit.add_argument("--debug-artifacts", action="store_true", help="Save screenshot and HTML under the runtime artifacts directory.")
    profile_edit.set_defaults(func=cmd_profile_edit_dashboard)

    profile_edit_folder = subparsers.add_parser(
        "profile-edit-folder",
        help="Profile edit pages under one folder with bounded subprocess concurrency and resume cache.",
    )
    profile_edit_folder.add_argument("--folder", required=True)
    profile_edit_folder.add_argument("--names", action="append")
    _add_edit_batch_args(profile_edit_folder)
    profile_edit_folder.set_defaults(func=cmd_profile_edit_folder)

    profile_edit_all = subparsers.add_parser(
        "profile-edit-all",
        help="Profile governed market and Qingcheng edit pages with bounded concurrency and resume cache.",
    )
    profile_edit_all.add_argument("--folders", action="append")
    _add_edit_batch_args(profile_edit_all)
    profile_edit_all.set_defaults(func=cmd_profile_edit_all)

    design = subparsers.add_parser(
        "design-dashboard",
        help="Build a domain-bound DashboardDesignSpec locally; never writes to Taitan.",
    )
    design.add_argument("--profile", type=Path, required=True, help="DashboardProfile JSON from profile-edit-dashboard.")
    design.add_argument("--dataset-spec", type=Path, required=True, help="Domain-bound DashboardDatasetSpec JSON.")
    design.add_argument("--desired-state", type=Path, default=None, help="Optional JSON containing desired components/layout/formulas/public_filters.")
    design.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    design.add_argument("--query-plan-sha256", default=None, help="Optional exact upstream QueryPlan SHA-256 binding.")
    design.add_argument("--design-intent", default="preserve_current", help="Auditable design intent label.")
    design.add_argument("--output", type=Path, required=True)
    design.set_defaults(func=cmd_design_dashboard)

    plan_change = subparsers.add_parser(
        "plan-dashboard-change",
        help="Diff a DashboardProfile and DashboardDesignSpec into a zero-write dry-run plan.",
    )
    plan_change.add_argument("--profile", type=Path, required=True)
    plan_change.add_argument("--design-spec", type=Path, required=True)
    plan_change.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    plan_change.add_argument("--output", type=Path, required=True)
    plan_change.set_defaults(func=cmd_plan_dashboard_change)

    plan_build = subparsers.add_parser(
        "plan-dashboard-build",
        help="Resolve a declarative P4C DashboardBuildSpec into a zero-write hash-bound plan.",
    )
    plan_build.add_argument("--build-spec", type=Path, required=True)
    plan_build.add_argument(
        "--dataset-resolutions",
        type=Path,
        default=None,
        help="Read-only model/subject field-binding evidence keyed by dataset_ref.",
    )
    plan_build.add_argument("--folder-snapshot-sha256", default=None)
    name_state = plan_build.add_mutually_exclusive_group()
    name_state.add_argument("--dashboard-name-available", action="store_true")
    name_state.add_argument("--dashboard-name-conflict", action="store_true")
    plan_build.add_argument("--output", type=Path, required=True)
    plan_build.set_defaults(func=cmd_plan_dashboard_build)

    apply_change = subparsers.add_parser(
        "apply-dashboard-change",
        help="Apply one exact P4B allowlisted ChangePlan to draft with reverse recovery; never publishes.",
    )
    apply_change.add_argument("--change-plan", type=Path, required=True)
    apply_change.add_argument("--change-plan-sha256", required=True, help="Exact SHA-256 printed by plan-dashboard-change.")
    apply_change.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    apply_change.add_argument("--output", type=Path, default=None)
    apply_change.add_argument("--headed", action="store_true", help="Show browser window.")
    apply_change.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    apply_change.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    apply_change.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    apply_change.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    apply_change.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    apply_change.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    apply_change.add_argument("--executable-path", default=None)
    apply_change.add_argument("--wait-ms", type=int, default=3_000)
    apply_change.add_argument("--debug-artifacts", action="store_true")
    apply_change.set_defaults(func=cmd_apply_dashboard_change)

    apply_build = subparsers.add_parser(
        "apply-dashboard-build",
        help="Create one new unpublished dashboard draft from an exact production-allowlisted P4C plan.",
    )
    apply_build.add_argument("--build-plan", type=Path, required=True)
    apply_build.add_argument("--build-plan-sha256", required=True)
    apply_build.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    apply_build.add_argument("--confirm-production-write", action="store_true", required=True)
    apply_build.add_argument("--resume-receipt", type=Path, default=None)
    apply_build.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    apply_build.add_argument("--output", type=Path, default=None)
    apply_build.add_argument("--headed", action="store_true")
    apply_build.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    apply_build.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    apply_build.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    apply_build.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    apply_build.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    apply_build.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    apply_build.add_argument("--executable-path", default=None)
    apply_build.add_argument("--wait-ms", type=int, default=3_000)
    apply_build.add_argument("--debug-artifacts", action="store_true")
    apply_build.set_defaults(func=cmd_apply_dashboard_build)

    publish_change = subparsers.add_parser(
        "publish-dashboard-change",
        help="Publish a verified ApplyReceipt in a separate explicitly confirmed command.",
    )
    publish_change.add_argument("--change-plan", type=Path, required=True)
    publish_change.add_argument("--change-plan-sha256", required=True)
    publish_change.add_argument("--apply-receipt", type=Path, required=True)
    publish_change.add_argument("--apply-receipt-sha256", required=True)
    publish_change.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    publish_change.add_argument("--confirm-publish", action="store_true", required=True)
    publish_change.add_argument("--version-description", required=True)
    publish_change.add_argument("--output", type=Path, default=None)
    publish_change.add_argument("--headed", action="store_true", help="Show browser window.")
    publish_change.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    publish_change.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    publish_change.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    publish_change.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    publish_change.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    publish_change.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    publish_change.add_argument("--executable-path", default=None)
    publish_change.add_argument("--wait-ms", type=int, default=3_000)
    publish_change.add_argument("--debug-artifacts", action="store_true")
    publish_change.set_defaults(func=cmd_publish_dashboard_change)

    publish_build = subparsers.add_parser(
        "publish-dashboard-build",
        help="Publish a successful P4C BuildReceipt in a separate explicitly confirmed command.",
    )
    publish_build.add_argument("--build-plan", type=Path, required=True)
    publish_build.add_argument("--build-plan-sha256", required=True)
    publish_build.add_argument("--build-receipt", type=Path, required=True)
    publish_build.add_argument("--build-receipt-sha256", required=True)
    publish_build.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    publish_build.add_argument("--confirm-publish", action="store_true", required=True)
    publish_build.add_argument("--version-description", required=True)
    publish_build.add_argument("--output", type=Path, default=None)
    publish_build.add_argument("--headed", action="store_true")
    publish_build.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    publish_build.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    publish_build.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    publish_build.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    publish_build.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    publish_build.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    publish_build.add_argument("--executable-path", default=None)
    publish_build.add_argument("--wait-ms", type=int, default=3_000)
    publish_build.add_argument("--debug-artifacts", action="store_true")
    publish_build.set_defaults(func=cmd_publish_dashboard_build)

    inspect_write = subparsers.add_parser(
        "inspect-write-capabilities",
        help="Validate and summarize the P4A/P4B dashboard write capability registry without browser access.",
    )
    inspect_write.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    inspect_write.add_argument("--output", type=Path, default=None)
    inspect_write.set_defaults(func=cmd_inspect_write_capabilities)

    capture_write = subparsers.add_parser(
        "capture-write-evidence",
        help="Capture redacted request-shape evidence for exactly one manual action in an explicit sandbox dashboard.",
    )
    capture_write.add_argument("--operation", choices=sorted(MANUAL_PROBE_OPERATIONS), required=True)
    capture_write.add_argument("--sandbox-dashboard-id", required=True)
    capture_write.add_argument("--expected-dashboard-name", required=True, help="Exact live name; must contain P4A/sandbox/test/沙箱/测试.")
    capture_write.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    capture_write.add_argument("--confirm-sandbox-write", action="store_true", required=True)
    capture_write.add_argument("--capture-seconds", type=int, default=45, help="Visible manual capture window, 10..300 seconds.")
    capture_write.add_argument("--formula-probe-plan", type=Path, default=None, help="Optional hash-bound existing-formula probe in the exact confirmed sandbox; no production authority.")
    capture_write.add_argument("--formula-probe-plan-sha256", default=None)
    capture_write.add_argument("--html-id", default=None)
    capture_write.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    capture_write.add_argument("--output", type=Path, default=None)
    capture_write.add_argument("--headed", action="store_true", required=True)
    capture_write.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    capture_write.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    capture_write.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    capture_write.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    capture_write.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    capture_write.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    capture_write.add_argument("--executable-path", default=None)
    capture_write.add_argument("--wait-ms", type=int, default=3_000)
    capture_write.add_argument("--debug-artifacts", action="store_true")
    capture_write.set_defaults(func=cmd_capture_write_evidence)

    capture_build = subparsers.add_parser(
        "capture-dashboard-build-evidence",
        help="Capture one redacted P4C create request and menu/profile readback in an explicit sandbox.",
    )
    capture_build.add_argument("--operation", choices=sorted(BUILD_EVIDENCE_OPERATIONS), required=True)
    capture_build.add_argument("--scope", choices=["dashboard", "folder"], required=True)
    capture_build.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    capture_build.add_argument("--sandbox-dashboard-id", default=None)
    capture_build.add_argument("--expected-dashboard-name", default=None)
    capture_build.add_argument("--sandbox-subject-id", default=None)
    capture_build.add_argument("--sandbox-subject-name", default=None)
    capture_build.add_argument("--html-id", default=None)
    capture_build.add_argument("--folder-id", default=None)
    capture_build.add_argument("--folder-path", default=None)
    capture_build.add_argument("--folder-name", default=None)
    capture_build.add_argument("--expected-new-dashboard-name", default=None)
    capture_build.add_argument(
        "--automate-sandbox-ui",
        action="store_true",
        help=(
            "Drive the single confirmed sandbox UI action through operator-owned selectors. "
            "This is evidence capture only and never bypasses the sandbox or dangerous-request gates."
        ),
    )
    capture_build.add_argument(
        "--sandbox-action-manifest",
        type=Path,
        default=None,
        help=(
            "Exact JSON manifest for operator-owned sandbox UI automation. The manifest operation, "
            "dashboard identity, dataset identity, and requested logical resource must match the CLI target."
        ),
    )
    capture_build.add_argument("--confirm-sandbox-write", action="store_true", required=True)
    capture_build.add_argument("--capture-seconds", type=int, default=45)
    capture_build.add_argument("--output", type=Path, default=None)
    capture_build.add_argument("--headed", action="store_true", required=True)
    capture_build.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    capture_build.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    capture_build.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    capture_build.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    capture_build.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    capture_build.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    capture_build.add_argument("--executable-path", default=None)
    capture_build.add_argument("--wait-ms", type=int, default=3_000)
    capture_build.add_argument("--debug-artifacts", action="store_true")
    capture_build.set_defaults(func=cmd_capture_dashboard_build_evidence)

    verify_build = subparsers.add_parser(
        "verify-sandbox-dashboard-build",
        help="Verify immutable P4C evidence coverage offline; does not promote production capabilities.",
    )
    verify_build.add_argument("--evidence-manifest", type=Path, required=True)
    verify_build.add_argument("--output", type=Path, default=None)
    verify_build.set_defaults(func=cmd_verify_sandbox_dashboard_build)

    verify_adapters = subparsers.add_parser(
        "verify-sandbox-write-adapters",
        help="Run reversible P4B adapters and a forward/reverse transaction in an exact sandbox, requiring a full-profile recovery match.",
    )
    verify_adapters.add_argument("--target-manifest", type=Path, required=True)
    verify_adapters.add_argument("--sandbox-dashboard-id", required=True)
    verify_adapters.add_argument("--expected-dashboard-name", required=True)
    verify_adapters.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    verify_adapters.add_argument("--confirm-sandbox-write", action="store_true", required=True)
    verify_adapters.add_argument("--output", type=Path, default=None)
    verify_adapters.add_argument("--headed", action="store_true")
    verify_adapters.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    verify_adapters.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    verify_adapters.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    verify_adapters.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    verify_adapters.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    verify_adapters.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    verify_adapters.add_argument("--executable-path", default=None)
    verify_adapters.add_argument("--wait-ms", type=int, default=3_000)
    verify_adapters.add_argument("--debug-artifacts", action="store_true")
    verify_adapters.set_defaults(func=cmd_verify_sandbox_write_adapters)

    rebind_pivot = subparsers.add_parser(
        "rebind-pivot-fields-sandbox",
        help="Rebuild existing pivot field bindings in an explicit sandbox after full config backups; never publishes.",
    )
    rebind_pivot.add_argument("--target-manifest", type=Path, required=True)
    rebind_pivot.add_argument("--sandbox-dashboard-id", required=True)
    rebind_pivot.add_argument("--expected-dashboard-name", required=True)
    rebind_pivot.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    rebind_pivot.add_argument("--confirm-sandbox-write", action="store_true", required=True)
    rebind_pivot.add_argument(
        "--restore-after-apply",
        action="store_true",
        help="Restore changed units after a successful sandbox write, useful for adapter drills.",
    )
    rebind_pivot.add_argument("--output", type=Path, default=None)
    rebind_pivot.add_argument("--headed", action="store_true")
    rebind_pivot.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    rebind_pivot.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    rebind_pivot.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    rebind_pivot.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    rebind_pivot.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    rebind_pivot.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    rebind_pivot.add_argument("--executable-path", default=None)
    rebind_pivot.add_argument("--wait-ms", type=int, default=3_000)
    rebind_pivot.add_argument("--touch-wait-ms", type=int, default=1_000)
    rebind_pivot.add_argument("--debug-artifacts", action="store_true")
    rebind_pivot.set_defaults(func=cmd_rebind_pivot_fields_sandbox)

    sync_pivot = subparsers.add_parser(
        "sync-pivot-fields-draft",
        help="Synchronize one existing pivot from a reviewed same-model source into a production draft; never publishes.",
    )
    sync_pivot.add_argument("--target-manifest", type=Path, required=True)
    sync_pivot.add_argument("--dashboard-id", required=True)
    sync_pivot.add_argument("--expected-dashboard-name", required=True)
    sync_pivot.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
    sync_pivot.add_argument("--confirm-production-write", action="store_true", required=True)
    sync_pivot.add_argument("--manifest-sha256", required=True)
    sync_pivot.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    sync_pivot.add_argument("--restore-after-apply", action="store_true")
    sync_pivot.add_argument("--output", type=Path, default=None)
    sync_pivot.add_argument("--headed", action="store_true")
    sync_pivot.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    sync_pivot.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    sync_pivot.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    sync_pivot.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    sync_pivot.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    sync_pivot.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
    sync_pivot.add_argument("--executable-path", default=None)
    sync_pivot.add_argument("--wait-ms", type=int, default=3_000)
    sync_pivot.add_argument("--touch-wait-ms", type=int, default=1_000)
    sync_pivot.add_argument("--debug-artifacts", action="store_true")
    sync_pivot.set_defaults(func=cmd_rebind_pivot_fields_sandbox, confirm_sandbox_write=False)

    append_plan = subparsers.add_parser(
        "plan-pivot-append",
        help="Review one same-model pivot, local filter, formula mapping and bottom layout for an existing draft.",
    )
    append_apply = subparsers.add_parser(
        "apply-pivot-append",
        help="Append one reviewed pivot and its local filter to an existing draft and verify the saved result.",
    )
    dataset_plan = subparsers.add_parser(
        "plan-dataset-pivots", help="Check new SQL dataset, source pivots, formulas and draft append grid."
    )
    dataset_apply = subparsers.add_parser(
        "apply-dataset-pivots", help="Append reviewed new-dataset pivots to an existing draft without publishing."
    )
    tabs_plan = subparsers.add_parser("plan-pivot-tabs", help="Review a native tab layout for three previously appended pivots.")
    tabs_apply = subparsers.add_parser("apply-pivot-tabs", help="Group the verified pivots without changing units or publishing.")
    sec_plan = subparsers.add_parser("plan-sec-columns", help="Review the four SEC pivot headers, formulas and filters.")
    sec_apply = subparsers.add_parser("apply-sec-columns", help="Align the four SEC draft pivots with the reviewed field sheet.")
    channel_plan = subparsers.add_parser("plan-channel-tabs", help="Review two fixed channel tabs and their shared filter targets.")
    channel_apply = subparsers.add_parser("apply-channel-tabs", help="Verify in the named sandbox or save the exact market draft.")
    channels = (channel_plan, channel_apply)
    daily_plan = subparsers.add_parser("plan-sec-daily-tabs", help="Review the daily SEC advisor and supervisor tab layout.")
    daily_apply = subparsers.add_parser("apply-sec-daily-tabs", help="Create the SEC daily supervisor pivot and save the isolated tab layout to draft.")
    process_plan = subparsers.add_parser("plan-sec-process-display", help="Review the SEC process measure selection, numeric display and pivot download buttons.")
    process_apply = subparsers.add_parser("apply-sec-process-display", help="Apply the exact SEC presentation plan to draft and compare filtered values.")
    calls = {mode: subparsers.add_parser(f"{mode}-sec-calls", help="Align and verify the two shared SEC process call measures.")
             for mode in ("plan", "apply", "publish", "verify")}
    periods = {mode: subparsers.add_parser(f"{mode}-sec-process-period", help="SEC process tabs only: share the period filter and use connected calls per outbound call.")
               for mode in calls}
    for append_parser in (append_plan, append_apply, dataset_plan, dataset_apply, tabs_plan, tabs_apply, sec_plan, sec_apply,
                          daily_plan, daily_apply, process_plan, process_apply, *channels, *calls.values(), *periods.values()):
        append_parser.add_argument("--dashboard-id", required=True)
        append_parser.add_argument("--expected-dashboard-name", required=True)
        domains = ["market_consultant", "qingcheng"] if append_parser in (append_plan, append_apply) else ["qingcheng"]
        if append_parser in channels:
            domains = ["market_consultant"]
        append_parser.add_argument("--domain", choices=domains, required=True)
        append_parser.add_argument("--output", type=Path, required=True)
        append_parser.add_argument("--headed", action="store_true")
        append_parser.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        append_parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        append_parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        append_parser.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
        append_parser.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
        append_parser.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        append_parser.add_argument("--executable-path", default=None)
        append_parser.add_argument("--wait-ms", type=int, default=3_000)
        append_parser.set_defaults(func=cmd_append_pivot_draft)
    for key in SELECTION_KEYS:
        if key not in {"dashboard_id", "expected_dashboard_name"}:
            append_plan.add_argument("--" + key.replace("_", "-"), required=True)
    for mode, command in (*calls.items(), *periods.items()):
        command.set_defaults(func=cmd_sec_calls if command in calls.values() else cmd_sec_period, mode=mode)
        if mode == "plan":
            command.add_argument("--period", action="append", required=True, help="Repeat for two populated periods.")
        if mode in ("publish", "verify"):
            if command in calls.values():
                command.add_argument("--draft-registry", type=Path, help="Archived registry for the reviewed first SEC draft.")
            command.add_argument("--release-registry-sha256", required=True)
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--plan-sha256", required=True)
            command.add_argument("--apply-receipt", type=Path, required=True)
            command.add_argument("--receipt-sha256", required=True)
        if mode == "publish":
            command.add_argument("--confirm-publish", action="store_true", required=True)
    for command in (append_apply, tabs_apply, sec_apply, daily_apply, process_apply, calls["apply"], periods["apply"]):
        command.add_argument("--plan", type=Path, required=True)
        command.add_argument("--plan-sha256", required=True)
        command.add_argument("--confirm-production-write", action="store_true", required=True)
    for command in channels:
        command.add_argument("--sandbox-receipt", type=Path)
        command.add_argument("--check-period", required=True)
        command.set_defaults(func=cmd_channel_tabs)
    for command in (daily_plan, daily_apply):
        command.add_argument("--day", action="append", required=True, help="Repeat for two populated comparison dates.")
        command.set_defaults(func=cmd_sec_daily_tabs)
    for command in (process_plan, process_apply):
        command.add_argument("--headers", type=Path, required=True)
        command.add_argument("--day", required=True)
        command.add_argument("--period", required=True)
        command.set_defaults(func=cmd_sec_process_display)
    channel_apply.add_argument("--plan", type=Path, required=True)
    channel_apply.add_argument("--plan-sha256", required=True)
    confirm_channel = channel_apply.add_mutually_exclusive_group(required=True)
    confirm_channel.add_argument("--confirm-sandbox-write", action="store_true")
    confirm_channel.add_argument("--confirm-production-write", action="store_true")
    for command in (sec_plan, sec_apply):
        command.add_argument("--headers", type=Path, required=True)
        command.add_argument("--extraction", type=Path, required=True)
        command.add_argument("--staged-plan-sha256", help="Bind an unused grade filter from a verified restored SEC attempt.")
        command.add_argument("--day", required=True)
        command.add_argument("--period", required=True)
        command.set_defaults(func=cmd_sec_columns)
    for command in (tabs_plan, tabs_apply):
        command.add_argument("--append-plan-sha256", required=True)
        command.add_argument("--reference-tab-id", required=True)
        command.add_argument("--title", required=True)
        command.add_argument("--check-period", required=True)
        command.add_argument("--expected-leads", type=int, required=True)
        command.set_defaults(func=cmd_pivot_tabs)
    for command in (dataset_plan, dataset_apply):
        command.add_argument("--input", type=Path, required=True)
        command.add_argument("--creation-plan", type=Path, required=True)
        command.add_argument("--creation-receipt", type=Path, required=True)
        command.add_argument("--staged-plan-sha256", help="Reconcile one proven pre-save allocation without a subject.")
        command.set_defaults(func=cmd_dataset_pivots)
    dataset_apply.add_argument("--plan-sha256", required=True)
    dataset_apply.add_argument("--confirm-production-write", action="store_true", required=True)

    rebind_plan = subparsers.add_parser(
        "plan-period-date-rebind", help="Review one period filter and its charts' row dimensions without writes."
    )
    rebind_apply = subparsers.add_parser(
        "apply-period-date-rebind", help="Apply an exact draft rebind or verify and restore an authorized sandbox."
    )
    for rebind in (rebind_plan, rebind_apply):
        rebind.add_argument("--input", type=Path, required=True, help="Selection JSON for planning, exact Plan JSON for Apply.")
        rebind.add_argument("--output", type=Path, required=True)
        rebind.add_argument("--domain", choices=["market_consultant"], required=True)
        rebind.add_argument("--sandbox", action="store_true")
        rebind.add_argument("--headed", action="store_true")
        rebind.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        rebind.add_argument("--existing-session-only", action="store_true", help="Use the supplied authenticated state without attempting login.")
        rebind.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        rebind.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        rebind.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
        rebind.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
        rebind.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        rebind.add_argument("--executable-path", default=None)
        rebind.add_argument("--wait-ms", type=int, default=3_000)
        rebind.set_defaults(func=cmd_period_date_rebind)
    rebind_plan.set_defaults(mode="plan")
    rebind_apply.set_defaults(mode="apply")
    rebind_apply.add_argument("--plan-sha256", required=True)
    rebind_apply.add_argument("--confirm-sandbox-write", action="store_true")
    rebind_apply.add_argument("--confirm-production-write", action="store_true")

    ratio_plan = subparsers.add_parser(
        "plan-pivot-ratio-draft", help="Review an existing pivot's physical-metric ratios and column order."
    )
    ratio_apply = subparsers.add_parser(
        "apply-pivot-ratio-draft", help="Save exact calculated ratio columns to one existing pivot draft."
    )
    for ratio in (ratio_plan, ratio_apply):
        ratio.add_argument("--input", type=Path, required=True, help="Selection and controls for planning, exact Plan for Apply.")
        ratio.add_argument("--output", type=Path, required=True)
        ratio.add_argument("--domain", choices=["market_consultant"], required=True)
        ratio.add_argument("--sandbox", action="store_true")
        ratio.add_argument("--headed", action="store_true")
        ratio.add_argument("--state-path", type=Path, required=True)
        ratio.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        ratio.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        ratio.set_defaults(func=cmd_pivot_ratio_draft)
    ratio_plan.set_defaults(mode="plan")
    ratio_apply.set_defaults(mode="apply")
    ratio_apply.add_argument("--plan-sha256", required=True)
    ratio_apply.add_argument("--confirm-sandbox-write", action="store_true")
    ratio_apply.add_argument("--confirm-production-write", action="store_true")

    conversion_plan = subparsers.add_parser(
        "plan-conversion-ratio-draft", help="Review isolated draft conversion formula denominators and their exact pivots."
    )
    conversion_apply = subparsers.add_parser(
        "apply-conversion-ratio-draft", help="Update reviewed conversion denominators and save only the isolated draft."
    )
    for conversion in (conversion_plan, conversion_apply):
        conversion.add_argument("--input", type=Path, required=True)
        conversion.add_argument("--output", type=Path, required=True)
        conversion.add_argument("--domain", choices=["market_consultant"], required=True)
        conversion.add_argument("--sandbox", action="store_true")
        conversion.add_argument("--headed", action="store_true")
        conversion.add_argument("--state-path", type=Path, required=True)
        conversion.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        conversion.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        conversion.set_defaults(func=cmd_conversion_ratio_draft)
    conversion_plan.set_defaults(mode="plan")
    conversion_apply.set_defaults(mode="apply")
    conversion_apply.add_argument("--plan-sha256", required=True)
    conversion_apply.add_argument("--confirm-sandbox-write", action="store_true")
    conversion_apply.add_argument("--confirm-production-write", action="store_true")

    def add_rate_command(pace_mode, rates_name, rates_func, rates_help):
        pace = subparsers.add_parser(f"{pace_mode}-{rates_name}", help=rates_help)
        pace.add_argument("--domain", choices=["market_consultant"], required=True)
        pace.add_argument("--dataset-receipt", type=Path, required=True)
        pace.add_argument("--controls", type=Path, required=True)
        pace.add_argument("--output", type=Path, required=True)
        pace.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        pace.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        pace.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        pace.set_defaults(func=rates_func, mode=pace_mode)
        if pace_mode == "apply":
            pace.add_argument("--plan", type=Path, required=True)
            pace.add_argument("--plan-sha256", required=True)
            pace.add_argument("--confirm-production-write", action="store_true", required=True)

    for mode in ("plan", "apply"):
        add_rate_command(mode, "market-pace-rates", cmd_pace_rates,
                         "Verify or append the two market allocation-day ratios in the operations dashboard draft.")
    for mode in ("plan", "apply"):
        add_rate_command(mode, "outbound-stages", cmd_outbound_stages,
                         "Verify or append three service stage rates to the three market outbound pivot drafts.")

    for outbound_mode in ("plan", "apply"):
        outbound = subparsers.add_parser(f"{outbound_mode}-outbound-2h-draft", help="Append the approved Market Consultant 2h outbound ratio to the overall pivot draft; never publishes.")
        outbound.add_argument("--input", type=Path, required=True)
        outbound.add_argument("--output", type=Path, required=True)
        outbound.add_argument("--domain", choices=["market_consultant"], required=True)
        outbound.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        outbound.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        outbound.add_argument("--headed", action="store_true")
        outbound.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        outbound.set_defaults(func=cmd_outbound_2h, mode=outbound_mode)
        if outbound_mode == "apply":
            outbound.add_argument("--plan-sha256", required=True)
            outbound.add_argument("--confirm-production-write", action="store_true")

    for course_mode in ("verify", "plan", "apply", "publish"):
        course_name = "verify-qingcheng-course-pivot-sandbox" if course_mode == "verify" else f"{course_mode}-qingcheng-course-pivot"
        course = subparsers.add_parser(course_name, help="Govern the exact Qingcheng operations course pivot and shared receiving headcount; sandbox, draft and publish are separate phases.")
        course.add_argument("--domain", choices=["qingcheng"], required=True)
        course.add_argument("--output", type=Path, required=True)
        course.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        course.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        course.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        course.add_argument("--headed", action="store_true")
        course.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        course.set_defaults(func=cmd_qingcheng_course_pivot, course_mode=course_mode)
        if course_mode == "verify":
            course.add_argument("--sandbox-dashboard-id")
            course.add_argument("--expected-dashboard-name")
            course.add_argument("--bootstrap-in-folder-id")
            course.add_argument("--bootstrap-dashboard-name")
            course.add_argument("--confirm-sandbox-write", action="store_true", required=True)
        if course_mode in ("apply", "publish"):
            course.add_argument("--plan", type=Path, required=True)
            course.add_argument("--plan-sha256", required=True)
        if course_mode == "apply":
            course.add_argument("--confirm-production-write", action="store_true", required=True)
        if course_mode == "publish":
            course.add_argument("--apply-receipt", type=Path, required=True)
            course.add_argument("--apply-receipt-sha256", required=True)
            course.add_argument("--version-description", required=True)
            course.add_argument("--confirm-publish", action="store_true", required=True)

    for mode in ("plan", "sandbox", "apply", "publish", "verify"):
        suffix = "qingcheng-process-channel-tabs"
        name = f"verify-{suffix}-sandbox" if mode == "sandbox" else f"{mode}-{suffix}"
        descriptions = {
            "plan": "Read-only plan for Qingcheng 过程数据 or its isolated 2B sandbox.",
            "sandbox": "Rehearse six writes, eight filter cases and reverse recovery on an unpublished sandbox.",
            "apply": "Apply the exact reviewed channel plan to the production draft only.",
            "publish": "Separately confirm publication of the verified draft.",
            "verify": "Read-only verification of the accepted full release.",
        }
        command = subparsers.add_parser(name, help=descriptions[mode], description=descriptions[mode],
                                       allow_abbrev=False)
        command.set_defaults(func=cmd_qingcheng_process_channel_tabs, mode=mode)
        command.add_argument("--domain", choices=["qingcheng"], required=True)
        command.add_argument("--output", type=Path, required=True, help="New path under runtime/qingcheng-process-channel-tabs.")
        command.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        command.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        command.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        command.add_argument("--headed", action="store_true", required=mode == "sandbox")
        command.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser (default: msedge).")
        command.add_argument("--executable-path", help="Explicit browser binary, overrides --browser-channel.")
        if mode == "plan":
            command.add_argument("--sandbox", action="store_true", help="Use exactly one sandbox identity group.")
        if mode in ("plan", "sandbox"):
            identity = command.add_mutually_exclusive_group(required=True)
            if mode == "plan":
                identity.add_argument("--dashboard-id", help="Production dashboard_4198763863865757697.")
            identity.add_argument("--bootstrap-in-folder-id", help="2B menu_dashboard_3733927286941265921.")
            identity.add_argument("--sandbox-dashboard-id", help="Existing unpublished sandbox, requires --build-receipt.")
            command.add_argument("--bootstrap-dashboard-name", help="Approved unique 2B name, bootstrap only.")
            command.add_argument("--build-receipt", type=Path, help="Original successful construction receipt, existing sandbox only.")
        else:
            command.add_argument("--dashboard-id", required=True)
        command.add_argument("--expected-dashboard-name", required=mode not in ("plan", "sandbox"),
                             help="过程数据 for production, exact name for an existing sandbox.")
        if mode != "plan":
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--plan-sha256", required=True)
        if mode == "sandbox":
            command.add_argument("--confirm-sandbox-write", action="store_true", required=True)
        if mode == "apply":
            command.add_argument("--confirm-production-write", action="store_true", required=True)
        if mode in ("publish", "verify"):
            command.add_argument("--apply-receipt", type=Path, required=True)
            command.add_argument("--receipt-sha256", required=True)
            command.add_argument("--release-registry-sha256", required=True)
        if mode == "publish":
            command.add_argument("--version-description", required=True)
            command.add_argument("--confirm-publish", action="store_true", required=True)
        if mode == "verify":
            command.add_argument("--publish-receipt", type=Path, required=True)
            command.add_argument("--publish-receipt-sha256", required=True)

    for rate_mode in ("plan", "apply", "publish", "verify"):
        rate = subparsers.add_parser(f"{rate_mode}-qingcheng-advisor-rate", help="Governed shared adviser breakthrough rate on the registered Qingcheng conversion board.")
        rate.add_argument("--input", type=Path, required=True)
        rate.add_argument("--output", type=Path, required=True)
        rate.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        rate.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        rate.add_argument("--headed", action="store_true")
        rate.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        rate.set_defaults(func=cmd_advisor_rate, mode=rate_mode)
        if rate_mode != "plan":
            rate.add_argument("--plan-sha256", required=True)
            rate.add_argument("--confirm-production-write", action="store_true")
        if rate_mode in {"publish", "verify"}:
            rate.add_argument("--apply-receipt", type=Path, required=True)
            rate.add_argument("--receipt-sha256", required=True)
            rate.add_argument("--confirm-publish", action="store_true")
            rate.add_argument("--version-description", required=True)

    qingcheng_rate_commands = (
        ("qingcheng-ops-advisor-rate", cmd_qingcheng_ops_advisor_rate, "Qingcheng operations advisor order rate and nine column titles"),
        ("qingcheng-sec-3791-call-rate", cmd_qingcheng_sec_3791_call_rate, "Qingcheng SEC 3791 shared call rate"),
        ("qingcheng-order-rate-titles", cmd_qingcheng_order_rate_titles, "Qingcheng conversion or team completion rate titles"),
    )
    for suffix, handler, description in qingcheng_rate_commands:
        for mode in ("plan", "apply", "publish", "verify"):
            command = subparsers.add_parser(f"{mode}-{suffix}", help=f"{mode.capitalize()} the exact {description}.")
            command.set_defaults(func=handler, mode=mode)
            command.add_argument("--dashboard-id", required=True)
            command.add_argument("--expected-dashboard-name", required=True)
            command.add_argument("--domain", choices=["qingcheng"], required=True)
            command.add_argument("--output", type=Path, required=True)
            command.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
            command.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
            command.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
            command.add_argument("--username", default=None)
            command.add_argument("--password", default=None)
            command.add_argument("--headed", action="store_true")
            command.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
            command.add_argument("--executable-path", default=None)
            command.add_argument("--wait-ms", type=int, default=3_000)
            if handler is cmd_qingcheng_order_rate_titles:
                command.add_argument("--target", choices=["conversion", "team_completion"], required=True)
            if mode == "plan":
                command.add_argument("--period", help="Optional explicit qici for native result checks.")
                command.set_defaults(month=None)
                if handler is cmd_qingcheng_order_rate_titles:
                    command.add_argument("--month", help="Optional explicit month for team completion.")
            else:
                command.add_argument("--plan", type=Path, required=True)
                command.add_argument("--plan-sha256", required=True)
            if mode == "apply":
                command.add_argument("--confirm-production-write", action="store_true", required=True)
            if mode in ("publish", "verify"):
                command.add_argument("--apply-receipt", type=Path, required=True)
                command.add_argument("--receipt-sha256", required=True)
                command.add_argument("--release-registry-sha256", required=True)
            if mode == "publish":
                command.add_argument("--confirm-publish", action="store_true", required=True)
                command.add_argument("--version-description", required=True)

    from .commands.partner_filters import cmd_partner_filters
    for verb, mode, sandbox in (
        ("plan-partner-filters-sandbox", "plan", True),
        ("verify-partner-filters-sandbox", "test", True),
        ("plan-partner-filters", "plan", False),
        ("apply-partner-filters", "apply", False),
        ("publish-partner-filters", "publish", False),
        ("verify-partner-filters", "verify", False),
    ):
        command = subparsers.add_parser(verb, help=f"{verb} for the fixed Qingcheng process pivot.")
        command.set_defaults(func=cmd_partner_filters, mode=mode, sandbox=sandbox)
        command.add_argument("--dashboard-id", required=True)
        command.add_argument("--expected-dashboard-name", required=True)
        command.add_argument("--domain", choices=["qingcheng"], required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        command.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        command.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        command.add_argument("--headed", action="store_true", required=mode == "test")
        command.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        command.add_argument("--executable-path", default=None)
        command.add_argument("--wait-ms", type=int, default=3_000)
        if sandbox:
            command.add_argument("--build-plan", type=Path, required=True)
            command.add_argument("--build-receipt", type=Path, required=True)
        if mode != "plan":
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--plan-sha256", required=True)
        if mode == "test":
            command.add_argument("--confirm-sandbox-write", action="store_true", required=True)
        if mode == "apply":
            command.add_argument("--confirm-production-write", action="store_true", required=True)
        if mode in ("publish", "verify"):
            command.add_argument("--apply-receipt", type=Path, required=True)
            command.add_argument("--receipt-sha256", required=True)
            command.add_argument("--release-registry-sha256", required=True)
        if mode == "publish":
            command.add_argument("--confirm-publish", action="store_true", required=True)

    from .commands.qingcheng_conversion_tabs import cmd_qingcheng_conversion_tabs
    for mode, sandbox in (
        ("bootstrap", True), ("plan", True), ("verify", True),
        ("plan", False), ("apply", False), ("publish", False), ("verify", False),
    ):
        verb = f"{mode}-qingcheng-conversion-tabs" + ("-sandbox" if sandbox else "")
        command = subparsers.add_parser(verb, help=f"{verb} for the Qingcheng conversion pivots.")
        command.set_defaults(func=cmd_qingcheng_conversion_tabs, mode=mode, sandbox=sandbox)
        command.add_argument("--domain", choices=["qingcheng"], required=True)
        if mode != "bootstrap":
            command.add_argument("--dashboard-id", required=True)
        command.add_argument("--expected-dashboard-name", required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        command.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        command.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        sandbox_write = sandbox and mode != "plan"
        command.add_argument("--headed", action="store_true", required=sandbox_write)
        command.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        command.add_argument("--executable-path", default=None)
        command.add_argument("--wait-ms", type=int, default=3_000)
        if sandbox and mode != "bootstrap":
            command.add_argument("--bootstrap-receipt", type=Path, required=True)
            command.add_argument("--bootstrap-receipt-sha256", required=True)
        if sandbox_write:
            command.add_argument("--confirm-sandbox-write", action="store_true", required=True)
        if mode not in ("bootstrap", "plan"):
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--plan-sha256", required=True)
        if mode == "apply":
            command.add_argument("--confirm-production-write", action="store_true", required=True)
        if not sandbox and mode in ("publish", "verify"):
            command.add_argument("--apply-receipt", type=Path, required=True)
            command.add_argument("--receipt-sha256", required=True)
            command.add_argument("--release-registry-sha256", required=True)
        if mode == "publish":
            command.add_argument("--confirm-publish", action="store_true", required=True)

    for rebind_mode in ("plan", "verify", "apply"):
        rebind_cmd = (
            "verify-dataset-rebind-sandbox"
            if rebind_mode == "verify"
            else f"{rebind_mode}-dataset-rebind"
        )
        rebind_help = {
            "plan": "Plan a lossless SQL dataset rebind on an existing draft dashboard without writes.",
            "verify": "Verify forward SQL dataset rebind, live values, drift rejection, and full baseline restoration in an explicit sandbox.",
            "apply": "Apply an exact hash-bound SQL dataset rebind Plan to an existing draft dashboard with compensating restore; never publishes.",
        }[rebind_mode]
        dr = subparsers.add_parser(rebind_cmd, help=rebind_help)
        dr.add_argument("--domain", choices=["market_consultant", "qingcheng"], required=True)
        dr.add_argument("--output", type=Path, required=True)
        dr.add_argument("--headed", action="store_true")
        dr.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
        dr.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
        dr.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
        dr.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
        dr.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
        dr.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL)
        dr.add_argument("--executable-path", default=None)
        dr.add_argument("--wait-ms", type=int, default=3_000)
        dr.set_defaults(func=cmd_dataset_rebind_draft, rebind_mode=rebind_mode)
        if rebind_mode == "plan":
            dr.add_argument("--input", type=Path, required=True, help="Dataset rebind selection JSON.")
            dr.add_argument("--sandbox", action="store_true", help="Plan against an explicit named sandbox dashboard.")
        elif rebind_mode == "verify":
            dr.add_argument("--input", type=Path, required=True, help="Sandbox dataset rebind selection JSON.")
            dr.add_argument("--confirm-sandbox-write", action="store_true", required=True)
        else:
            dr.add_argument("--plan", type=Path, required=True, help="Exact DashboardDatasetRebindPlan JSON.")
            dr.add_argument("--plan-sha256", required=True, help="Exact SHA-256 printed by plan-dataset-rebind.")
            dr.add_argument("--sandbox", action="store_true", help="Apply to an explicit named sandbox dashboard.")
            dr.add_argument("--confirm-sandbox-write", action="store_true")
            dr.add_argument("--confirm-production-write", action="store_true")
            dr.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)

    edit_filters = subparsers.add_parser(
        "edit-public-filters",
        help="Legacy ordinal dry-run inspection only; all write/publish flags are rejected.",
    )
    edit_filters.add_argument("--folder", default="青橙播报")
    edit_filters.add_argument(
        "--target-set",
        choices=["qingcheng-required"],
        default=None,
        help="Built-in dashboard target set. qingcheng-required covers the six requested Qingcheng broadcast dashboards.",
    )
    edit_filters.add_argument("--name", action="append", help="Dashboard name. Repeat or separate with | or comma.")
    edit_filters.add_argument("--dashboard-id", action="append", help="Dashboard ID. Repeat or separate with | or comma.")
    edit_filters.add_argument("--html-id", default=None, help="Optional htmlId used to build edit URLs.")
    edit_filters.add_argument("--first-value", default="1", help="Dynamic filter value for the first public filter.")
    edit_filters.add_argument("--second-value", default="2", help="Dynamic filter value for the second public filter.")
    edit_filters.add_argument("--version-description", default="legacy dry-run only", help="Deprecated compatibility option; legacy publication is disabled.")
    edit_filters.add_argument("--output", type=Path, default=None)
    edit_filters.add_argument("--headed", action="store_true", help="Show browser window.")
    edit_filters.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    edit_filters.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    edit_filters.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    edit_filters.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    edit_filters.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    edit_filters.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    edit_filters.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    edit_filters.add_argument("--scan-wait-ms", type=int, default=3_000, help="Wait after opening the BI dashboard list.")
    edit_filters.add_argument("--wait-ms", type=int, default=3_000, help="Wait after opening each edit page before calling edit APIs.")
    edit_mode = edit_filters.add_mutually_exclusive_group()
    edit_mode.add_argument(
        "--apply",
        dest="dry_run",
        action="store_false",
        help="Deprecated and rejected. Use apply-dashboard-change with a reviewed stable-ID plan.",
    )
    edit_mode.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Read and plan changes without calling update or publish APIs. This is the default.",
    )
    edit_filters.add_argument("--publish", action="store_true", default=False, help="Deprecated and rejected. Use publish-dashboard-change.")
    edit_filters.add_argument(
        "--confirm-publish",
        action="store_true",
        help="Deprecated and rejected for the legacy command.",
    )
    edit_filters.add_argument("--strict-filter-count", action="store_true", help="Fail when a requested filter index is missing.")
    edit_filters.set_defaults(func=cmd_edit_public_filters, dry_run=True)

    profile_folder = subparsers.add_parser("profile-folder", help="Profile selected dashboards under a folder.")
    profile_folder.add_argument("--folder", default="市场顾问数据")
    profile_folder.add_argument("--names", action="append", help="Dashboard names to profile. Repeat or separate with | or comma. Omit to profile all.")
    profile_folder.add_argument("--output-dir", type=Path, default=None)
    profile_folder.add_argument("--headed", action="store_true", help="Show browser window.")
    profile_folder.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    profile_folder.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    profile_folder.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    profile_folder.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    profile_folder.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    profile_folder.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    profile_folder.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    profile_folder.add_argument("--wait-ms", type=int, default=5_000, help="Wait after opening the BI page before scanning the folder.")
    profile_folder.add_argument("--dashboard-wait-ms", type=int, default=5_000, help="Wait after opening each dashboard before reading config.")
    profile_folder.add_argument("--profile-mode", choices=["config", "full"], default="config")
    _add_value_probe_args(profile_folder)
    profile_folder.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under each dashboard profile directory.")
    profile_folder.set_defaults(func=cmd_profile_folder)

    profile_all = subparsers.add_parser(
        "profile-all",
        help="Scan configured folders into runtime; Skill knowledge writes require two explicit maintenance flags.",
    )
    profile_all.add_argument("--folders", action="append", help="Folder names to scan. Repeat or separate with | or comma. Defaults to 市场顾问数据 and 青橙项目部.")
    profile_all.add_argument("--output-dir", type=Path, default=None)
    profile_all.add_argument(
        "--write-knowledge",
        action="store_true",
        help="Request writes to the fixed domain-isolated Skill knowledge targets.",
    )
    profile_all.add_argument(
        "--confirm-skill-maintenance",
        action="store_true",
        help="Confirm that this run is authorized Skill knowledge-base maintenance; requires --write-knowledge.",
    )
    profile_all.add_argument("--headed", action="store_true", help="Show browser window.")
    profile_all.add_argument("--state-path", type=Path, default=DEFAULT_STATE)
    profile_all.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS)
    profile_all.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    profile_all.add_argument("--username", default=os.environ.get("BAIJIA_USERNAME"))
    profile_all.add_argument("--password", default=os.environ.get("BAIJIA_PASSWORD"))
    profile_all.add_argument("--browser-channel", default=DEFAULT_BROWSER_CHANNEL, help="Installed browser channel, e.g. msedge or chrome.")
    profile_all.add_argument("--executable-path", default=None, help="Explicit browser executable path; overrides --browser-channel.")
    profile_all.add_argument("--wait-ms", type=int, default=5_000, help="Wait after opening the BI page before scanning a folder.")
    profile_all.add_argument("--dashboard-wait-ms", type=int, default=5_000, help="Wait after opening each dashboard before reading config.")
    profile_all.add_argument("--profile-mode", choices=["config", "full"], default="config")
    _add_value_probe_args(profile_all)
    profile_all.add_argument("--debug-artifacts", action="store_true", help="Save screenshots and HTML under each dashboard profile directory.")
    profile_all.add_argument("--skip-dashboards-readme", action="store_true", help="Do not update knowledge/dashboards/README.md.")
    profile_all.add_argument("--skip-changelog", action="store_true", help="Do not append a knowledge changelog entry.")
    profile_all.set_defaults(func=cmd_profile_all, default_folders=list(DEFAULT_PROFILE_ALL_FOLDERS))

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
