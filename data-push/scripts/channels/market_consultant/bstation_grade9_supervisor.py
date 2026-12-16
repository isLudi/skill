"""Registered B-station grade-nine supervisor entry."""
import os
from pathlib import Path
import sys

os.environ.update(PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lark_delivery.cli import main
from lark_delivery.common.runtime import ensure_console_streams

if __name__ == '__main__':
    ensure_console_streams()
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    raise SystemExit(main(bound_channel="market_consultant/bstation_grade9_supervisor"))
