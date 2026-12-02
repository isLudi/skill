"""Caller-declared output purpose. This contract conveys no platform identity or write grant."""

from __future__ import annotations

import re

TYPES = {"any", "text", "integer", "number", "boolean", "date", "timestamp"}


def output_requirement(value):
    if value is None:
        return None
    allowed = {"caller", "purpose", "columns", "grain_keys", "max_rows", "format", "single_row"}
    if not isinstance(value, dict) or set(value) - allowed:
        raise ValueError("Invalid output_requirement fields.")
    caller = value.get("caller")
    if not isinstance(caller, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}", caller):
        raise ValueError("A stable caller ID is required.")
    purpose = value.get("purpose")
    if purpose not in ("preview", "rows", "file"):
        raise ValueError("Output purpose must be preview, rows or file.")
    cols = value.get("columns")
    if not isinstance(cols, dict) or not cols or any(
            not isinstance(k, str) or not k.strip() or not isinstance(v, str) or v not in TYPES for k, v in cols.items()):
        raise ValueError("Declare required output columns and their types.")
    if len({k.casefold() for k in cols}) != len(cols):
        raise ValueError("Output aliases must be unambiguous.")
    keys = value.get("grain_keys", [])
    if not isinstance(keys, list) or any(not isinstance(k, str) or k not in cols for k in keys) or len(set(keys)) != len(keys):
        raise ValueError("Grain keys must reference distinct required columns.")
    cap = value.get("max_rows", 1000)
    if type(cap) is not int or not 1 <= cap <= 1000:
        raise ValueError("Output max_rows must be between 1 and 1000.")
    fmt = value.get("format")
    if (purpose == "file" and fmt not in ("csv", "xlsx")) or (purpose != "file" and fmt is not None):
        raise ValueError("Declare csv or xlsx only for file output.")
    single = value.get("single_row", False)
    if type(single) is not bool or (single and keys):
        raise ValueError("Use either a single-row contract or group keys.")
    return {"caller": caller, "purpose": purpose, "columns": dict(cols), "grain_keys": list(keys),
            "max_rows": cap, "single_row": single, **({"format": fmt} if fmt else {})}
