"""One complete, period-scoped read per source, shared across local runners."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from types import SimpleNamespace

from . import base
from .push_policy import RetryBudget, SourcePending, current
from ..integrations.push_platform import shared_base_snapshot
from ..paths import SKILL_ROOT


MARKER_CONFIG = SKILL_ROOT / "config" / "completion_markers.json"


def completion_marker(source_key, override=None):
    """Resolve on demand so each producer can be enabled independently."""
    if override is not None:
        return override
    config = json.loads(MARKER_CONFIG.read_text(encoding="utf-8"))[source_key]
    if config.get("source_key") != source_key or type(config.get("enabled")) is not bool:
        raise ValueError("Invalid completion marker registration")
    return config if config["enabled"] else None


def require_fields(rows, names, numeric=()):
    for row in rows:
        for name in names:
            if name not in row or row[name] is None:
                raise ValueError(f"Missing required field: {name}")
        for name in numeric:
            if isinstance(row[name], bool) or not math.isfinite(float(row[name])):
                raise ValueError(f"Invalid Base number: {name}")


def partition(rows, at, max_age):
    require_fields(rows, ("分区日期", "分区小时"))
    points = {(str(row["分区日期"]), str(row["分区小时"])) for row in rows}
    if len(points) != 1:
        raise SourcePending("Inconsistent source partitions")
    day, hour = points.pop()
    if len(day) != 8 or not hour.isdigit() or len(hour) > 2 or not 0 <= int(hour) <= 23:
        raise ValueError("Invalid Base partition")
    stamp = datetime.strptime(day, "%Y%m%d").replace(hour=int(hour), tzinfo=at.tzinfo)
    if not timedelta() <= at - stamp <= max_age:
        raise SourcePending("Stale or future source partition")
    return [day, hour]


def _read(coords, identity, filters, fields, *, timeout=120):
    audit = {}
    rows = base._fetch_view_records(
        coords, SimpleNamespace(base_as=identity, timeout=timeout, max_pages=100), fields,
        temp_prefix="push-period-", filter_json=filters, audit=audit)
    if (audit.get("has_more") is not False or type(audit.get("rev")) is not int
            or audit.get("records_count") != len(rows)):
        raise ValueError("Incomplete Base read")
    return rows, audit


def _marker(config, identity, period):
    if config is None or (isinstance(config, dict) and config.get("enabled") is False):
        return None
    if not isinstance(config, dict) or config.get("enabled", True) is not True or any(not isinstance(config.get(k), str) or not config[k].strip()
                                         for k in ("base_token", "table_id", "source_key")):
        raise ValueError("Invalid completion_marker configuration")
    filters = {"logic": "and", "conditions": [
        ["source_key", "==", config["source_key"]], ["period", "==", period]]}
    optional = ("partition", "batch_id", "updated_at")
    rows, audit = _read(config, identity, filters, ("source_key", "period", "status", "row_count", *optional))
    if not rows:
        raise SourcePending("Waiting for completion marker")
    if len(rows) != 1 or rows[0].get("source_key") != config["source_key"]:
        raise ValueError("Ambiguous completion marker")
    row = rows[0]
    if row.get("status") == "WRITING":
        raise SourcePending("Base writer is active")
    if row.get("status") != "READY":
        raise ValueError("Base writer failed or unknown marker status")
    if row.get("period") != period:
        raise SourcePending("Waiting for current business period")
    count = row.get("row_count")
    if type(count) not in (int, float) or count < 0 or (isinstance(count, float) and not count.is_integer()):
        raise ValueError("Invalid completion marker count")
    return {"rev": audit["rev"], "count": int(count), **{k: row.get(k) for k in optional}}


def snapshot(domain, coords, identity, period, *, at, max_age=None, marker=None,
             fields=(), key_field=None, budget=None, timeout=120):
    """No projection means a schema-tolerant superset. Validate metrics in the consumer."""
    budget = budget or current() or RetryBudget()
    filters = {"logic": "and", "conditions": [["期次", "==", period]]}
    scope = dict(domain=domain, coords=coords, identity=identity, fields=fields, filter=filters,
                 marker=marker, key_field=key_field)
    key = sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    # Only complete, matching source reads cross child scopes. Never share
    # report caches, member lookups, persisted claims or delivery failures.
    shared_key = (key, max_age)
    if shared_key in budget.snapshots:
        if key in budget.failed:
            raise ValueError("Terminal operation failure in this slot: " + budget.failed[key])
        saved = budget.snapshots[shared_key]
        if saved is None:
            raise ValueError("Source wait budget already exhausted for this batch")
        rows, audit = saved
        if max_age is not None:
            partition(rows, at, max_age)
        return rows, audit

    def attempt():
        proof = _marker(marker, identity, period)

        def validate(rows, audit):
            if proof and len(rows) != proof["count"]:
                raise SourcePending("Completion marker count mismatch")
            if not rows:
                raise SourcePending("No current-period Base rows")
            if any(row["期次"] != period for row in rows):
                raise ValueError("Base filter returned another period")
            if key_field:
                keys = {row[key_field] for row in rows}
                if len(keys) != len(rows) or any(not isinstance(k, str) or not k.strip() for k in keys):
                    raise ValueError("Missing or duplicate business keys")
            if max_age is not None:
                audit["snapshot"] = partition(rows, at, max_age)

        def load():
            options = {} if timeout == 120 else {"timeout": timeout}
            rows, audit = _read(coords, identity, filters, fields, **options)
            validate(rows, audit)
            if proof:
                # A same-size replacement can start during pagination.
                if proof["batch_id"] and _marker(marker, identity, period) != proof:
                    raise SourcePending("Completion marker changed during Base read")
                audit["completion_marker"] = proof
            return rows, audit

        evidence = {"marker": proof, "max_age": max_age.total_seconds() if max_age else None, "slot": (budget.slot or at).strftime("%Y%m%d%H")}
        rows, audit = shared_base_snapshot(scope, evidence, load, max_age=1200)
        validate(rows, audit)
        return rows, audit

    try:
        result = budget.run(attempt, key=key)
    except SourcePending:
        budget.snapshots[shared_key] = None
        raise
    budget.snapshots[shared_key] = result
    return result
