"""Registry and lock boundaries shared by independently scoped dashboard commands."""
from __future__ import annotations

import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _shared.errors import UsageError
from read_dashboard import draft_guard
from read_dashboard.commands import (
    channel_tabs, dataset_pivots, outbound_stages, pace_rates, pivot_tabs, sec_calls, sec_columns,
    sec_daily_tabs, sec_process_display,
)


class DraftGuardTests(unittest.TestCase):
    def test_registered_adapters_and_dependencies(self):
        registry = draft_guard.load_capability_registry()
        for check in (dataset_pivots.registry_hash, outbound_stages.registry_hash, pace_rates.check_registry,
                      pivot_tabs.checked_registry, sec_calls.require_registry, sec_columns.cap_hash,
                      sec_daily_tabs.registry_hash, sec_process_display.registry_hash,
                      lambda: channel_tabs.registry_hash(False), lambda: channel_tabs.registry_hash(True)):
            with self.subTest(check=check):
                self.assertEqual(check(), registry["registry_sha256"])

    def test_registered_scope_must_match_before_writing(self):
        original = draft_guard.load_capability_registry()
        for key, value in (("phase", "publish"), ("adapter", "other"), ("write_policy", "sandbox_only"),
                           ("maturity", "unverified"), ("readback_coverage", "partial"),
                           ("write_endpoints", ["config/update/unit"]), ("transaction_class", "creation_saga"),
                           ("recovery_policy", "creation_saga_no_auto_delete")):
            changed = deepcopy(original)
            cap = next(c for c in changed["capabilities"] if c["operation"] == pivot_tabs.OP)
            cap[key] = value
            with self.subTest(key=key), patch.object(draft_guard, "load_capability_registry", return_value=changed), \
                    self.assertRaises(UsageError):
                pivot_tabs.checked_registry()
        dep = next(c for c in original["capabilities"] if c["operation"] == "create_formula")
        dep["write_policy"] = "blocked"
        with patch.object(draft_guard, "load_capability_registry", return_value=original), self.assertRaises(UsageError):
            dataset_pivots.registry_hash()

    def test_same_board_excluded_other_board_independent_and_exception_releases(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                draft_guard, "load_capability_registry", return_value={"registry_sha256": "current"}):
            root = Path(tmp)
            lock = root / "draft-rebind-locks" / "dashboard_1.lock"
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                with draft_guard.dashboard_write_lock(root, "dashboard_1", "a"*64, "current"):
                    with self.assertRaises(UsageError):
                        with draft_guard.dashboard_write_lock(root, "dashboard_1", "b"*64, "current"):
                            self.fail("Overlapping attempt entered the critical section")
                    with draft_guard.dashboard_write_lock(root, "dashboard_2", "c"*64, "current"):
                        self.assertEqual(lock.read_text(encoding="utf-8"), "a"*64)
                    raise RuntimeError("interrupted")
            self.assertFalse(lock.exists())

    def test_drift_or_invalid_identity_never_enters_write_section(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                draft_guard, "load_capability_registry", return_value={"registry_sha256": "new"}):
            root = Path(tmp)
            for board, plan in (("dashboard_1", "a"*64), ("../other", "a"*64), ("dashboard_1", "bad")):
                with self.subTest(board=board, plan=plan), self.assertRaises(UsageError):
                    with draft_guard.dashboard_write_lock(root, board, plan, "previous"):
                        self.fail("Unverified request entered the critical section")
            self.assertEqual(list(root.rglob("*.lock")), [])
