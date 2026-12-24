"""Offline checks for training reads. No credentials or live services required."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import xunji_open_api as api


DAY = "2026-01-01"
NEXT = "2026-01-02"
RANGE = ["--start-date", DAY, "--end-date", NEXT]


def daily(day=DAY, rows=None, **flags):
    return {"res": {"datestr": day, "trains": rows or [], "truncated": False, **flags}}


class HistoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        network = patch.object(api, "_post_json", side_effect=AssertionError("Unexpected network call"))
        self.post = network.start()
        self.addCleanup(network.stop)

    def save(self, day, data, full=False):
        api._save_cache(api._training_cache_path(self.root, day, full), data, {}, "fixture")

    def run_cli(self, *args, code=0):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = api.main([*args, "--cache-dir", str(self.root)])
        self.assertEqual(status, code, err.getvalue())
        return json.loads(out.getvalue()) if status == 0 else err.getvalue()

    def test_offline_distinguishes_empty_missing_full(self):
        self.save(DAY, daily())
        result = self.run_cli("history", *RANGE, "--records")
        self.assertEqual(result["empty_dates"], [DAY])
        self.assertEqual(result["missing_dates"], [NEXT])
        self.assertEqual(self.run_cli("history", *RANGE, "--full")["cached_days"], 0)
        self.post.assert_not_called()

    def test_filter_preserves_sets_counts_sessions_and_reports_nested_truncation(self):
        move = {"name": "Bench press", "sets": [{"weight": "8", "done": True}]}
        rows = [{"movements": [move, {"name": "Row", "truncated": True}]}, {"movements": [move]}]
        self.save(DAY, daily(rows=rows), full=True)
        result = self.run_cli("history", *RANGE, "--movement", "PRESS", "--records")
        self.assertEqual((result["training_days"], result["sessions"]), (1, 2))
        self.assertEqual(result["trains"][0]["movements"], [move])
        self.assertEqual(result["truncated_dates"], [DAY])
        self.assertEqual(result["modes"], {"full": 1})
        self.assertEqual(self.run_cli("history", *RANGE, "--movement", "other")["empty_days"], 0)

    def test_v3_only_fetches_missing_and_resumes(self):
        self.save(DAY, daily())
        self.post.side_effect = [daily(NEXT, truncated=True)]
        for _ in range(2):
            result = self.run_cli("history", *RANGE, "--fetch-missing")
            self.assertEqual(result["truncated_dates"], [NEXT])
            self.assertEqual(result["missing_dates"], [])
        self.post.assert_called_once_with("https://trains.xunjiapp.cn/open/v3/train/query",
                                          {"datestr": NEXT, "include_full_data": False})

    @patch.object(api.time, "sleep")
    def test_read_retry_waits_and_preserves_request(self, sleep):
        self.post.side_effect = [api.UserError("HTTP 429: retry_after_ms=2000"), daily()]
        self.run_cli("read-training", "--datestr", DAY)
        sleep.assert_called_once_with(2)
        self.assertEqual(self.post.call_args_list[0], self.post.call_args_list[1])

    def test_validation_before_replacing_good_cache(self):
        self.save(DAY, daily(), full=True)
        self.post.side_effect = [daily(NEXT), {"res": {}}, daily(include_full_data=False)]
        for _ in range(3):
            self.run_cli("read-training", "--datestr", DAY, "--full", "--refresh", code=2)
        self.assertEqual(self.run_cli("read-training", "--datestr", DAY), daily())

    def test_bounds_and_private_output(self):
        self.run_cli("history", "--fetch-missing", code=2)
        self.run_cli("history", "--start-date", NEXT, "--end-date", DAY, code=2)
        self.run_cli("history", *RANGE, "--output", str(self.root / "other.json"), code=2)
        target = self.root / "history" / "test.json"
        self.run_cli("history", *RANGE, "--output", str(target))
        self.assertEqual(api._read_json(target)["missing_dates"], [DAY, NEXT])
        (self.root / ".git").mkdir()
        self.run_cli("history", *RANGE, code=2)
        self.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
