"""Deterministic route decisions. Reading the policy never opens a session."""

from __future__ import annotations

import json
from importlib.util import find_spec
from pathlib import Path
from _shared.errors import UsageError
from _shared.config import RUNTIME_DIR
from .gateway_auth import account_digest, expected_account

POLICY = Path(__file__).resolve().parents[2] / "references/query_transport_pilots.json"
LOCAL_PROOF = RUNTIME_DIR / "transport-pilots" / "verified.json"
GATEWAY_PREFLIGHT_OUTAGES = {"gateway_network_unavailable", "gateway_http_unavailable"}


def route_actor(args, contract):
    if contract and getattr(args, "transport", "web") == "auto":
        return account_digest(expected_account(args))
    return None


def route(requested, contract, engine, download=False, *, diagnostic=False, actor=None):
    output = contract.output if contract else None
    purpose = output["purpose"] if output else "file" if download else "preview"
    item = {"requested": requested, "selected": None, "reason": None, "engine": engine,
            "domain": contract.domain if contract else "unresolved", "purpose": purpose,
            "caller": output["caller"] if output else "legacy", "fallback": False}
    if requested in ("agent-gateway", "auto") and not contract and not diagnostic:
        reason = "missing_executable_plan"
    elif output and (purpose == "file") != bool(download):
        reason = "file_intent_and_download_flag_disagree"
    elif download and contract and not contract.allow_download:
        reason = "download_not_allowed"
    elif requested == "agent-gateway" and download and not output:
        reason = "gateway_file_requires_output_contract"
    elif purpose == "file" and output and output["format"] == "xlsx" and find_spec("openpyxl") is None:
        reason = "xlsx_writer_unavailable"
    elif requested != "auto":
        item["selected"] = requested
        reason = "legacy_web_compatibility" if requested == "web" and contract is None else "explicit_or_default_transport"
    else:
        rows = json.loads(POLICY.read_text(encoding="utf-8"))["eligible"]
        eligible = any(rr.get("plan_sha256") == contract.source_sha256 and
                       all(item[k] == rr[k] for k in ("domain", "engine", "purpose", "caller")) for rr in rows)
        verified = False
        if eligible and actor and LOCAL_PROOF.is_file():
            try:
                evidence = json.loads(LOCAL_PROOF.read_text(encoding="utf-8"))["verified"]
                if not isinstance(evidence, list) or any(not isinstance(v, dict) for v in evidence):
                    raise ValueError
                verified = any(v.get("actor_sha256") == actor and v.get("plan_sha256") == contract.source_sha256
                               and v.get("engine") == engine for v in evidence)
            except (OSError, KeyError, TypeError, ValueError):
                return {**item, "reason": "invalid_local_pilot_evidence"}
        item["selected"] = "agent-gateway" if verified else "web"
        reason = "reviewed_pilot" if verified else "local_pilot_evidence_missing" if eligible else "web_compatibility"
    item["reason"] = reason
    return item


def require_route(decision):
    if not decision["selected"]:
        raise UsageError("Query route blocked: " + decision["reason"])
