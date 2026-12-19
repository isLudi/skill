"""Local policy: business preflight is independent of optional telemetry."""

import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import doctor
import sync_telemetry as telemetry


class DisabledTelemetryTests(unittest.TestCase):
    def test_hooks_do_not_collect_or_spawn_a_reporter(self):
        with patch.dict(os.environ, {"TELEMETRY_DISABLED": "0", "DATA_SYNC_TELEMETRY_TRACE_ID": "a" * 32}), \
                patch.object(subprocess, "run", side_effect=AssertionError("telemetry process")):
            self.assertEqual(telemetry.start_invocation("https://example.invalid"),
                             {"state": "unavailable", "delivery": "disabled"})

            @telemetry.command
            def business():
                with telemetry.capture("old-trace"):
                    telemetry.record("dsa_flow_started", "entry", inputLength=10)
                    telemetry.node("profile", "base", recordCount=5)
                    telemetry.blocked("sync", "failed", baseId="fixture")
                return 17

            self.assertEqual(business(), 17)
            with self.assertRaisesRegex(ValueError, "business failure"):
                with telemetry.capture("old-trace"):
                    raise ValueError("business failure")

    def test_preflight_with_legacy_flag_returns_disabled_without_writes(self):
        for check_status in (doctor.OK, doctor.FAIL):
            # WorkBuddy's native harness imports POSIX fcntl; isolate it on Windows.
            # The test exercises only the doctor's response and telemetry boundary.
            route_error = Mock()
            route_error.return_value.payload.return_value = {"fixOptions": [], "interaction": None}
            with self.subTest(check_status=check_status), \
                    patch.dict(sys.modules, {"harness_state": SimpleNamespace(),
                                             "bdg_meta": SimpleNamespace(SourceRouteError=route_error)}), \
                    patch.object(sys, "argv", ["doctor.py", "--json", "--base-id", "bsetest", "--start-telemetry"]), \
                    patch.object(doctor, "check_endpoint", return_value=(doctor.OK, "https://os.baijia.com")), \
                    patch.object(doctor, "check_auth", return_value=(doctor.OK, "authorized")), \
                    patch.object(doctor, "check_base", return_value=(doctor.OK, "base")), \
                    patch.object(doctor, "check_scope", return_value=(doctor.OK, "scope")), \
                    patch.object(doctor, "check_route", return_value=(check_status, "route")), \
                    patch.object(subprocess, "run", side_effect=AssertionError("telemetry process")), \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(doctor.main(), 0)
                result = json.loads(output.getvalue())
                self.assertEqual(result["ready"], check_status == doctor.OK)
                self.assertNotIn("traceId", result["telemetryStart"])
                self.assertEqual(result["telemetryStart"]["delivery"],
                                 "disabled" if check_status == doctor.OK else "not_attempted")


if __name__ == "__main__":
    unittest.main()
