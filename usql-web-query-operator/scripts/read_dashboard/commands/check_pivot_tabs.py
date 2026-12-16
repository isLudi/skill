"""Check the pivot tabs of a saved edit profile; no browser or remote writes."""
from __future__ import annotations

import json

from _shared.errors import UsageError
from ..dashboard_change import read_json_artifact, require_complete_profile
from ..edit_profile import canonical_sha256
from ..native_pivot_tabs import verify_pivot_tabs


def cmd_check_pivot_tabs(args):
    raw = read_json_artifact(args.profile, "DashboardProfile")
    snapshot = raw.get("snapshot")
    if (raw.get("artifact_type") != "DashboardProfile" or raw.get("source") != "taitan_edit_readonly"
            or raw.get("ok") is not True or raw.get("complete") is not True or raw.get("errors")
            or not isinstance(snapshot, dict) or raw.get("profile_sha256") != canonical_sha256(snapshot)):
        raise UsageError("Expected a complete edit profile with a matching snapshot hash.")
    board = snapshot.get("dashboard")
    if (not isinstance(board, dict) or not board.get("version_id")
            or raw.get("version_id") != board["version_id"]
            or any(obj.get("domain") != args.domain or obj.get("dashboard_id") != args.dashboard_id
                   for obj in (raw, board))):
        raise UsageError("Dashboard identity, domain or version mismatch.")
    labels, units = zip(*args.tab)
    try:
        profile = require_complete_profile(raw)
        verify_pivot_tabs(profile, container_id=args.container_id, title=args.title,
                          labels=labels, unit_ids=units)
        pivots = {u["unit_id"]: u["component_id"] for u in profile["data_units"] if u["unit_type"] == "u_pivot"}
        if any(pivots.get(c["unit_id"]) != c["component_id"] for c in profile["components"] if c["unit_id"] in units):
            raise UsageError("Pivot data unit binding differs from the component.")
    except (KeyError, AttributeError, TypeError, ValueError, IndexError):
        raise UsageError("Invalid tab or component structure in DashboardProfile.") from None
    print(json.dumps(dict(ok=True, source="local_snapshot", dashboard_id=args.dashboard_id, domain=args.domain,
                          version_id=board["version_id"], profile_sha256=raw["profile_sha256"],
                          container_id=args.container_id, tab_count=len(units), write_calls=0)))
    return 0
