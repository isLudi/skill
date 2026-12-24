"""Fetch one Qingcheng process period with complete, same-revision Base pages."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
import re
import shutil
from pathlib import Path
from zoneinfo import ZoneInfo

from lark_delivery.common.runtime import run_lark
from lark_delivery.integrations.push_platform import shared_ndjson_snapshot


SKILL = Path(__file__).resolve().parents[1]
WORKSPACE = SKILL.parents[1]
BASE_TOKEN = "QOVib6QCXaUvJ2s2PsbcnMmsnGg"
TABLE_ID = "tblXU4tla3bY36DE"
PRIMARY = {"public_pool": "公海", "private": "私域", "douyin_dm": "抖音私信",
           "sec_public": "公域", "sec_order_reuse": "公海",
           "special_books": "图书", "special_public_pool": "公海",
           "partner_books": "图书", "partner_local": "本地化", "internal_books": "图书",
           "partner_shandong_live": "付费", "partner_jiangsu_live": "付费"}
LIVE_CHANNELS = {"partner_shandong_live": "山东直播间", "partner_jiangsu_live": "江苏直播间"}
PRIVATE_CHANNELS = ("私域表单", "私域品效", "表单浙江", "表单江苏", "表单本地化")
PUBLIC_POOL_CHANNELS = ("顾问未加好友", "0元信息流")
SEC_POOL_EXCLUDED_CHANNELS = (*PUBLIC_POOL_CHANNELS, "SEC进校复用", "SEC一对一复用")
SEC_REPORT_SECONDARY_CHANNELS = frozenset({"SEC未加好友", "SEC首期掉海", "SEC进校复用", "SEC一对一复用"})
MERGED_POOL_CHANNELS = (*PUBLIC_POOL_CHANNELS, "SEC未加好友", "SEC首期掉海", "SEC招生退费", "SEC内部复用",
                        "SEC一对一复用", "SECAI提效复用", "SEC进校复用")
LOCAL_PRIMARY_CHANNELS = ("本地化", "APP")
PAGE_SIZE = 2000
SLOT_DIR_RE = re.compile(r"^\d{8}-\d{4}$")
DEFAULT_SLOT_RETENTION_DAYS = 7


def _remove_page_artifacts(page_files: list[Path]) -> None:
    """Remove intermediate paginated ndjson files and their sidecar manifests after merge."""
    for page_file in page_files:
        for candidate in (page_file, page_file.with_suffix(".manifest.json")):
            try:
                if candidate.exists():
                    candidate.unlink()
            except OSError:
                pass


def prune_old_slot_dirs(
    slots_dir: Path,
    *,
    keep_days: int = DEFAULT_SLOT_RETENTION_DAYS,
    current_slot_dir: Path | None = None,
    now: datetime | None = None,
) -> list[str]:
    """Best-effort rolling cleanup of YYYYMMDD-HHMM slot directories older than keep_days."""
    if keep_days <= 0 or not slots_dir.exists() or not slots_dir.is_dir():
        return []
    ref = (now or datetime.now(ZoneInfo("Asia/Shanghai"))).replace(tzinfo=None)
    cutoff = ref - timedelta(days=keep_days)
    protected = current_slot_dir.resolve() if current_slot_dir is not None else None
    removed: list[str] = []
    try:
        children = list(slots_dir.iterdir())
    except OSError:
        return []
    for child in children:
        if not SLOT_DIR_RE.fullmatch(child.name):
            continue
        try:
            if child.is_symlink() or not child.is_dir():
                continue
            if protected is not None and child.resolve() == protected:
                continue
            slot_dt = datetime.strptime(child.name, "%Y%m%d-%H%M")
        except (OSError, ValueError):
            continue
        if slot_dt < cutoff:
            shutil.rmtree(child, ignore_errors=True)
            if not child.exists():
                removed.append(child.name)
    return sorted(removed)


def fetch(channel: str, period: str, output: Path, *, secondary_channel: str | None = None,
          allow_empty: bool = False, allow_empty_pool: bool = False, excluded_secondary_channels: tuple[str, ...] = ()) -> dict:
    if channel not in PRIMARY or not re.fullmatch(r"20\d{6}期", period):
        raise ValueError("Channel or period is invalid")
    output.parent.mkdir(parents=True, exist_ok=True)
    condition = [["一级渠道", "==", PRIMARY[channel]], ["期次", "==", period]]
    if excluded_secondary_channels:
        if (channel != "sec_order_reuse" or secondary_channel is not None
                or tuple(excluded_secondary_channels) != SEC_POOL_EXCLUDED_CHANNELS):
            raise ValueError("Unreviewed SEC report secondary exclusions")
        condition.extend(["渠道", "!=", name] for name in excluded_secondary_channels)
    if secondary_channel is not None:
        if channel != "sec_order_reuse" or secondary_channel not in SEC_REPORT_SECONDARY_CHANNELS:
            raise ValueError("Unreviewed SEC report secondary channel")
        condition.append(["渠道", "==", secondary_channel])
    if channel == "douyin_dm":
        condition.append(["渠道", "==", "抖音私信"])
    elif channel == "sec_public":
        condition.append(["渠道", "==", "公域学霸"])
    elif channel == "internal_books":
        condition.append(["渠道", "==", "内部图书"])
    elif channel in LIVE_CHANNELS:
        condition.append(["渠道", "==", LIVE_CHANNELS[channel]])
    filtered = json.dumps({"logic": "and", "conditions": condition}, ensure_ascii=True)
    if channel == "partner_local":
        # The table contains two periods. Read both reviewed primary aliases in
        # one revision, then retain the requested period locally; tuple filters
        # do not support a nested (primary A OR primary B) AND period group.
        filtered = json.dumps({"logic": "or", "conditions": [
            ["一级渠道", "==", name] for name in LOCAL_PRIMARY_CHANNELS]}, ensure_ascii=True)
    rows = []
    page_files: list[Path] = []
    revision = None
    snapshot = None
    offset = 0
    for page in range(50):
        page_file = output.with_name(f"{output.stem}.page{page + 1}.ndjson")
        page_files.append(page_file)
        args = ["base", "+record-list", "--base-token", BASE_TOKEN, "--table-id", TABLE_ID,
                "--filter-json", filtered, "--offset", str(offset), "--limit", str(PAGE_SIZE),
                "--format", "ndjson", "--output", str(page_file), "--as", "user", "--overwrite"]
        run_lark(args, cwd=WORKSPACE, timeout=240)
        manifest = json.loads(page_file.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        page_rows = [json.loads(line) for line in page_file.read_text(encoding="utf-8").splitlines() if line]
        if (manifest.get("base_token"), manifest.get("table_id"), manifest.get("records_count")) != (BASE_TOKEN, TABLE_ID, len(page_rows)):
            raise ValueError("Base page identity or row count changed")
        if not isinstance(manifest.get("rev"), int) or (revision is not None and revision != manifest["rev"]):
            raise ValueError("Base revision changed during pagination")
        revision = manifest["rev"]
        for row in page_rows:
            allowed_primary = LOCAL_PRIMARY_CHANNELS if channel == "partner_local" else (PRIMARY[channel],)
            if (row.get("一级渠道") not in allowed_primary
                    or (channel != "partner_local" and row.get("期次") != period)):
                raise ValueError("Server filter returned another channel or period")
            if channel in {"public_pool", "special_public_pool"} and row.get("渠道") not in MERGED_POOL_CHANNELS:
                raise ValueError("Public-pool secondary channel changed")
            if channel == "douyin_dm" and row.get("渠道") != "抖音私信":
                raise ValueError("Douyin secondary channel changed")
            if channel == "sec_public" and row.get("渠道") != "公域学霸":
                raise ValueError("SEC public secondary channel changed")
            if channel == "internal_books" and row.get("渠道") != "内部图书":
                raise ValueError("Internal-books secondary channel changed")
            if channel in LIVE_CHANNELS and row.get("渠道") != LIVE_CHANNELS[channel]:
                raise ValueError("Livestream secondary channel changed")
            if secondary_channel is not None and row.get("渠道") != secondary_channel:
                raise ValueError("SEC report secondary channel changed")
            if row.get("渠道") in excluded_secondary_channels:
                raise ValueError("SEC report source contains an excluded secondary channel")
            if channel == "sec_order_reuse" and (not isinstance(row.get("渠道"), str) or not row["渠道"].strip()):
                raise ValueError("SEC order-reuse secondary channel is missing")
            if channel == "private" and not row.get("渠道"):
                raise ValueError("Private secondary channel is missing")
            point = (row.get("分区日期"), row.get("分区小时"))
            if snapshot is not None and point != snapshot:
                raise ValueError("Raw Base rows span multiple snapshots")
            snapshot = point
        rows.extend(row for row in page_rows if row.get("期次") == period)
        if manifest.get("has_more") is False:
            break
        if not page_rows or manifest.get("has_more") is not True:
            raise ValueError("Base pagination is incomplete")
        offset += len(page_rows)
    else:
        raise ValueError("Base pagination exceeded the reviewed bound")
    empty_scope_verified = False
    pool = channel == "public_pool" and allow_empty_pool
    if not rows and (pool or (allow_empty and channel in {"partner_books", *LIVE_CHANNELS})):
        # An empty channel still needs a current-period snapshot at the same
        # Base revision. Never infer freshness from an old period or a clock.
        witness = output.with_name(output.stem + ".period_snapshot.ndjson")
        period_filter = json.dumps({"logic": "and", "conditions": [["期次", "==", period]]}, ensure_ascii=True)
        run_lark(["base", "+record-list", "--base-token", BASE_TOKEN, "--table-id", TABLE_ID,
                  "--filter-json", period_filter, "--limit", "1", "--format", "ndjson",
                  "--output", str(witness), "--as", "user", "--overwrite"], cwd=WORKSPACE, timeout=120)
        proof = json.loads(witness.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        sample = [json.loads(line) for line in witness.read_text(encoding="utf-8").splitlines() if line]
        if ((proof.get("base_token"), proof.get("table_id"), proof.get("rev"), proof.get("records_count"))
                != (BASE_TOKEN, TABLE_ID, revision, 1) or len(sample) != 1 or sample[0].get("期次") != period):
            raise ValueError("Empty channel snapshot witness is missing or changed revision")
        if pool and (not sample[0].get("一级渠道") or not sample[0].get("渠道")
                     or sample[0]["一级渠道"] == PRIMARY[channel]):
            raise ValueError("No independent current-period channel evidence for empty public pool")
        snapshot = (sample[0].get("分区日期"), sample[0].get("分区小时"))
        if (not re.fullmatch(r"20\d{6}", str(snapshot[0]))
                or not re.fullmatch(r"\d{1,2}", str(snapshot[1])) or not 0 <= int(snapshot[1]) <= 23):
            raise ValueError("Empty channel snapshot witness is invalid")
        empty_scope_verified = True
    if (not rows and not empty_scope_verified) or len({row.get("record_id") for row in rows}) != len(rows) or len({row.get("记录键") for row in rows}) != len(rows):
        raise ValueError("Missing or duplicate Qingcheng process source rows")
    exported_count = len(rows)
    excluded_channels = Counter()
    if channel in {"public_pool", "special_public_pool"}:
        excluded_channels = Counter(row["渠道"] for row in rows if row["渠道"] not in PUBLIC_POOL_CHANNELS)
        rows = [row for row in rows if row["渠道"] in PUBLIC_POOL_CHANNELS]
        if not rows and pool:
            # The original slice was nonempty or the same-revision witness passed.
            empty_scope_verified = True
        elif not rows:
            raise ValueError("No rows match this public-pool report's secondary channels")
    if channel == "private":
        excluded_channels = Counter(row["渠道"] for row in rows if row["渠道"] not in PRIVATE_CHANNELS)
        rows = [row for row in rows if row["渠道"] in PRIVATE_CHANNELS]
        if not rows:
            raise ValueError("No rows match the reviewed private secondary channels")
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    combined = {"manifest_version": "v1", "format": "ndjson", "base_token": BASE_TOKEN,
                "table_id": TABLE_ID, "rev": revision, "records_count": len(rows),
                "page_count": page + 1, "has_more": False, "channel": channel, "period": period,
                "snapshot": list(snapshot)}
    if empty_scope_verified:
        combined["empty_scope_verified"] = True
        if pool:
            combined["status"] = "skipped_no_source_rows"
    if secondary_channel is not None:
        combined["secondary_channel"] = secondary_channel
    if excluded_secondary_channels:
        combined["excluded_secondary_channels"] = list(excluded_secondary_channels)
    if channel in {"private", "public_pool", "special_public_pool"}:
        combined.update(export_records_count=exported_count,
                        excluded_secondary_channel_counts=dict(sorted(excluded_channels.items())))
    output.with_suffix(".manifest.json").write_text(json.dumps(combined, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _remove_page_artifacts(page_files)
    return combined


def shared_fetch(channel: str, period: str, output: Path, *, secondary_channel: str | None = None,
                 allow_empty: bool = False, allow_empty_pool: bool = False, excluded_secondary_channels: tuple[str, ...] = (), fetcher=None) -> dict:
    """Scheduled consumers reuse one complete period. Keep standalone exports compatible."""
    from lark_delivery.common.push_policy import current
    if current() and "config" in current().cache and fetcher in (None, fetch):
        from qingcheng_snapshot import process_slice
        return process_slice(channel, period, output, secondary_channel=secondary_channel,
                             allow_empty=allow_empty, allow_empty_pool=allow_empty_pool,
                             excluded_secondary_channels=excluded_secondary_channels)
    options = {"secondary_channel": secondary_channel, "allow_empty": allow_empty,
               "excluded_secondary_channels": tuple(excluded_secondary_channels)}
    if allow_empty_pool:
        options["allow_empty_pool"] = True
    cache_channel = channel
    if channel in {"public_pool", "special_public_pool"}:
        cache_channel = "public_pool"
    elif channel in {"partner_books", "special_books"} and not allow_empty:
        cache_channel = "partner_books"
    scope = {"domain": "qingcheng", "kind": "process", "base_token": BASE_TOKEN, "table_id": TABLE_ID,
             "identity": "user", "channel": cache_channel, "options": options}
    evidence = {"period": period, "contract_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    # Preserve the original call contract for injected fetchers and existing tests.
    kwargs = {}
    if allow_empty_pool:
        kwargs["allow_empty_pool"] = True
    if secondary_channel is not None:
        kwargs["secondary_channel"] = secondary_channel
    if allow_empty:
        kwargs["allow_empty"] = True
    if excluded_secondary_channels:
        kwargs["excluded_secondary_channels"] = tuple(excluded_secondary_channels)
    manifest = shared_ndjson_snapshot(scope, evidence, output, lambda: (fetcher or fetch)(channel, period, output, **kwargs))
    if manifest.get("channel") != channel:
        manifest = {**manifest, "channel": channel}
        output.with_suffix(".manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                         encoding="utf-8")
    return manifest


def probe_revision(channel: str, period: str, output: Path, *, secondary_channel: str | None = None,
                   allow_empty: bool = False, excluded_secondary_channels: tuple[str, ...] = ()) -> int:
    if channel not in PRIMARY or not re.fullmatch(r"20\d{6}期", period):
        raise ValueError("Channel or period is invalid")
    conditions = [["一级渠道", "==", PRIMARY[channel]], ["期次", "==", period]]
    if channel == "partner_local":
        # This probe verifies the whole table revision; the complete source read
        # separately proves the requested primary aliases and business period.
        conditions = [["期次", "==", period]]
    if excluded_secondary_channels:
        if (channel != "sec_order_reuse" or secondary_channel is not None
                or tuple(excluded_secondary_channels) != SEC_POOL_EXCLUDED_CHANNELS):
            raise ValueError("Unreviewed SEC report secondary exclusions")
        conditions.extend(["渠道", "!=", name] for name in excluded_secondary_channels)
    if secondary_channel is not None:
        if channel != "sec_order_reuse" or secondary_channel not in SEC_REPORT_SECONDARY_CHANNELS:
            raise ValueError("Unreviewed SEC report secondary channel")
        conditions.append(["渠道", "==", secondary_channel])
    if channel == "douyin_dm":
        conditions.append(["渠道", "==", "抖音私信"])
    elif channel == "sec_public":
        conditions.append(["渠道", "==", "公域学霸"])
    elif channel == "internal_books":
        conditions.append(["渠道", "==", "内部图书"])
    elif channel in LIVE_CHANNELS:
        conditions.append(["渠道", "==", LIVE_CHANNELS[channel]])
    output.parent.mkdir(parents=True, exist_ok=True)
    run_lark(["base", "+record-list", "--base-token", BASE_TOKEN, "--table-id", TABLE_ID,
              "--filter-json", json.dumps({"logic": "and", "conditions": conditions}, ensure_ascii=True),
              "--limit", "1", "--format", "ndjson", "--output", str(output),
              "--as", "user", "--overwrite"], cwd=WORKSPACE, timeout=120)
    manifest = json.loads(output.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    count = manifest.get("records_count")
    verified_empty = allow_empty and channel in {"partner_books", *LIVE_CHANNELS} and count == 0 and manifest.get("has_more") is False
    if ((manifest.get("base_token"), manifest.get("table_id")) != (BASE_TOKEN, TABLE_ID)
            or (count != 1 and not verified_empty) or not isinstance(manifest.get("rev"), int)):
        raise ValueError("Raw Base revision probe failed")
    return manifest["rev"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", choices=tuple(PRIMARY), required=True)
    parser.add_argument("--period-date", required=True, help="Business Friday in YYYYMMDD format")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"20\d{6}", args.period_date):
        raise ValueError("Period date must be YYYYMMDD")
    result = fetch(args.channel, args.period_date + "期", args.output)
    print(json.dumps({key: result[key] for key in ("channel", "period", "rev", "records_count", "page_count", "snapshot")}, ensure_ascii=True))


if __name__ == "__main__":
    main()
