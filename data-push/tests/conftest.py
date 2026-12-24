"""Test-time process boundary: a missed mock must never invoke a real CLI/API."""
from unittest.mock import patch
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.fixture(autouse=True)
def offline_process_boundary(monkeypatch, tmp_path, request):
    monkeypatch.setenv("CODEX_PUSH_COORDINATOR_ROOT", str(tmp_path / "push-coordinator"))
    if request.path.name != "test_p2a_completion_markers.py":
        import json
        from lark_delivery.common import base_snapshot
        live = json.loads(base_snapshot.MARKER_CONFIG.read_text(encoding="utf-8"))
        disabled = {k: dict(v, enabled=False) for k, v in live.items()}
        fake_cfg = tmp_path / "completion_markers_disabled.json"
        fake_cfg.write_text(json.dumps(disabled), encoding="utf-8")
        monkeypatch.setattr(base_snapshot, "MARKER_CONFIG", fake_cfg)
    with patch("subprocess.run", side_effect=AssertionError("Tests must mock external subprocess/API calls")):
        yield
