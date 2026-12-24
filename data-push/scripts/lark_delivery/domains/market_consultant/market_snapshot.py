"""Market Base sources with report-specific period selection."""
from collections import Counter
from datetime import datetime, timedelta
from ...common import base_snapshot
from ...common.base_snapshot import completion_marker, snapshot, require_fields
from ...common.push_policy import current, RevisionDrift, RetryBudget, SourcePending
from ...integrations.push_platform import shared_base_snapshot
from .channels.grade_compact import business_period, next_business_period


def leads(definition, at, *, following=False):
    spec = definition["source"]
    volume = definition.get("volume_report", {})
    if "base_token" not in spec and volume.get("lead_table_id") != spec["raw_table_id"]:
        raise ValueError("Market lead table differs from registered source")
    coords = dict(base_token=spec.get("base_token") or volume["base_token"], table_id=spec["raw_table_id"])
    period = business_period(at)
    periods = [period, next_business_period(period)] if following else [period]
    marker = completion_marker("market_consultant.leads", spec.get("completion_marker"))
    rows, audits, counts = [], {}, {}
    for name in periods:
        part, audit = snapshot("market_consultant", coords, definition["base_identity"], name, at=at,
                               max_age=timedelta(hours=spec.get("max_snapshot_age_hours", 7)),
                               marker=marker)
        require_fields(part, ("渠道",))
        if any(not isinstance(row["渠道"], str) or not row["渠道"].strip() for row in part):
            raise ValueError("Missing market channel")
        if audits and (audit["rev"] != audits[period]["rev"] or audit["snapshot"] != audits[period]["snapshot"]):
            raise RevisionDrift("Market periods span two Base revisions or partitions")
        rows.extend(part)
        audits[name] = audit
        counts[name] = {"channel_counts": dict(Counter(row["渠道"] for row in part)), "row_count": len(part)}
        if current():
            current().cache[("leads", coords["table_id"], definition["base_identity"], name)] = (coords, part, audit)
    day, hour = audits[period]["snapshot"]
    evidence = dict(mode="base_first", periods=counts, dt=day, hour=int(hour), total=len(rows),
                    rev=audits[period]["rev"])
    return rows, dict(period=period, evidence=evidence, snapshot=[day, int(hour)],
                      read_audit=audits[period], period_audits=audits)


class EmptyVolume(ValueError):
    """Target channel has no rows in a complete, nonempty period."""


def _volume_markers(marker, identity):
    if marker is None or marker.get("enabled") is False:
        return {}
    filters = {"logic": "and", "conditions": [["source_key", "==", marker["source_key"]]]}
    rows, audit = base_snapshot._read(marker, identity, filters,
                        ("source_key", "period", "status", "row_count", "partition", "batch_id", "updated_at"))
    if not rows:
        raise SourcePending("Waiting for volume completion markers")
    proofs = {}
    for row in rows:
        period = row["period"]
        if (row["source_key"] != marker["source_key"] or period in proofs
                or datetime.strptime(period, "%Y%m%d期").strftime("%Y%m%d期") != period):
            raise ValueError("Invalid or duplicate volume completion marker")
        if row["status"] == "WRITING":
            raise SourcePending("Volume writer is active")
        if row["status"] != "READY":
            raise ValueError("Volume writer failed or unknown marker status")
        count = row["row_count"]
        if type(count) not in (int, float) or count < 0 or int(count) != count:
            raise ValueError("Invalid volume completion marker count")
        proofs[period] = {"rev": audit["rev"], "count": int(count),
                          **{key: row.get(key) for key in ("partition", "batch_id", "updated_at")}}
    return proofs


def _latest_volume_rows(coords, identity, at, fields, marker, timeout):
    budget = current() or RetryBudget()
    scope = dict(domain="market_consultant", coords=coords, identity=identity, fields=fields,
                 selection="latest_available", marker=marker)

    def attempt():
        proofs = _volume_markers(marker, identity)

        def validate(rows):
            require_fields(rows, ("期次", "渠道", "年级"))
            counts = Counter(row["期次"] for row in rows)
            if proofs and (set(counts) - set(proofs)
                           or any(counts[period] != proof["count"] for period, proof in proofs.items())):
                raise SourcePending("Volume completion marker counts differ from Base")
            if not rows:
                raise SourcePending("No volume Base rows")
            if any(datetime.strptime(period, "%Y%m%d期").strftime("%Y%m%d期") != period for period in counts):
                raise ValueError("Invalid volume period")

        def load():
            options = {} if timeout == 120 else {"timeout": timeout}
            rows, audit = base_snapshot._read(coords, identity, None, fields, **options)
            validate(rows)
            if proofs and _volume_markers(marker, identity) != proofs:
                raise RevisionDrift("Volume completion markers changed during Base read")
            return rows, audit

        evidence = {"markers": proofs, "slot": (budget.slot or at).strftime("%Y%m%d%H")}
        rows, audit = shared_base_snapshot(scope, evidence, load, max_age=1200)
        validate(rows)
        return rows, audit, proofs

    return budget.run(attempt)


def volume_snapshot(spec, identity, at, fields, *, timeout=120):
    coords = dict(base_token=spec["base_token"], table_id=spec["volume_table_id"])
    marker = completion_marker("market_consultant.volume", spec.get("completion_marker"))
    from .volume_report import eligible_channel
    if spec.get("period_rule") == "latest_available":
        all_rows, audit, proofs = _latest_volume_rows(coords, identity, at, fields, marker, timeout)
        included = spec.get("included_grades")
        eligible_periods = {row["期次"] for row in all_rows
                            if eligible_channel(row["渠道"], spec["channel_rule"])
                            and (not included or row["年级"] in included)}
        if not eligible_periods:
            raise EmptyVolume("No volume rows for the requested channel")
        period = max(eligible_periods)
        rows = [row for row in all_rows if row["期次"] == period]
        audit = {**audit, "source_records_count": len(all_rows), "records_count": len(rows),
                 "period_selection": "latest_available", "selected_period": period}
        if proofs:
            audit["completion_marker"] = proofs[period]
    else:
        period = business_period(at)
        rows, audit = snapshot("market_consultant", coords, identity, period, at=at, fields=fields,
                               marker=marker, timeout=timeout)
    require_fields(rows, ("渠道",))
    selected = [row for row in rows if eligible_channel(row["渠道"], spec["channel_rule"])]
    if not selected:
        raise EmptyVolume("No volume rows for the requested channel")
    require_fields(selected, fields, fields[3:])
    if any(not isinstance(row[k], str) or not row[k].strip() for row in selected for k in ("渠道", "年级")):
        raise ValueError("Invalid volume channel or grade")
    return period, rows, audit
