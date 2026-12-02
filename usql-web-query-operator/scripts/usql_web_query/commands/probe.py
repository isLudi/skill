"""Exact Data Map schema and date-bounded exploratory SQL templates."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid
from datetime import date
from pathlib import Path

from _shared.browser import import_playwright, launch_context
from _shared.config import RUNTIME_DIR
from _shared.errors import UsageError
from ..data_map import DataMapClient
from ..gateway_auth import account_digest, expected_account
from ..query_auth import query_credentials
from ..query_receipt import operation_lock, read_receipt, runtime_output
from ..query_contract import exact_sql_sha256, load_query_plan_contract
from .resume import cmd_resume
from .run import execute_run

FACTS = RUNTIME_DIR / "probe-facts"
FACT_TTL = 3600


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True).encode()).hexdigest()


def cached(key):
    try:
        record = json.loads((FACTS / (digest(key) + ".json")).read_text(encoding="utf-8"))
        if (record["key"] == key and record["sha256"] == digest(record["fact"])
                and 0 <= time.time() - record["observed"] < FACT_TTL):
            return record
    except (OSError, KeyError, TypeError, ValueError):
        pass
    return None


def remember(key, fact):
    FACTS.mkdir(parents=True, exist_ok=True)
    target = FACTS / (digest(key) + ".json")
    record = {"key": key, "observed": time.time(), "sha256": digest(fact), "fact": fact}
    tmp = target.with_suffix("." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return record


def identifier(value):
    if not isinstance(value, str) or len(value) > 128 or not value.isidentifier():
        raise UsageError("A named physical table or column identifier is required.")
    return '"' + value + '"'


def qualified(table):
    names = table.split(".")
    if len(names) != 2:
        raise UsageError("Supply one fully qualified database.table.")
    return ".".join(identifier(name) for name in names)


def filters(args):
    items = []
    for setting in args.scope_filter:
        field, sep, val = setting.partition("=")
        identifier(field)
        if not sep or not val or len(val) > 256 or any(ord(c) < 32 for c in val):
            raise UsageError("Use --scope-filter FIELD=VALUE.")
        items.append((field, val))
    return sorted(items)


def probe_sql(args):
    table = qualified(args.table)
    partition = identifier(args.partition_field)
    selected = partition if args.kind == "partitions" else identifier(args.field)
    if not 1 <= args.limit <= 10:
        raise UsageError("Bounded probe previews support 1 to 10 distinct values.")
    values = [args.start, args.end]
    fmt = r"\d{8}" if args.partition_type in {"integer", "yyyymmdd"} else r"\d{4}-\d{2}-\d{2}"
    if any(not v or not re.fullmatch(fmt, v) for v in values):
        raise UsageError("Use both date bounds in the selected partition format.")
    try:
        start, end = [date.fromisoformat(v if "-" in v else f"{v[:4]}-{v[4:6]}-{v[6:]}") for v in values]
    except ValueError:
        raise UsageError("Invalid calendar date.") from None
    if not 0 <= (end - start).days < 31:
        raise UsageError("Choose an inclusive window from 1 to 31 days for this probe.")
    if args.partition_type != "integer":
        prefix = "DATE " if args.partition_type == "date" else ""
        values = [prefix + "'" + v + "'" for v in values]
    where = [f"{partition} BETWEEN {values[0]} AND {values[1]}"]
    for field, val in filters(args):
        where.append(f"CAST({identifier(field)} AS VARCHAR) = '" + val.replace("'", "''") + "'")
    return (f"SELECT DISTINCT {selected} AS probe_value\nFROM {table}\nWHERE " + "\n  AND ".join(where)
            + f"\nORDER BY 1\nLIMIT {args.limit}\n")


def schema(args, account, key):
    api, _ = import_playwright(include_timeout_error=True)
    with api() as pw:
        browser, context = launch_context(pw, args.datamap_state_path, args.headed, args.browser_channel, args.executable_path)
        try:
            client = DataMapClient(context.new_page(), args.datamap_state_path)
            if not client.verify_actor(account, allow_signed_out=True):
                user, password = query_credentials(args.env_file)
                if not user or user.casefold() != account.casefold():
                    user, password = None, None
                client.ensure_authenticated(user, password, expected=account)
                client.verify_actor(account)
            record = None if args.fresh else cached(key)
            if record:
                return record, True
            data = client.fetch_table(args.table, exact=True)
            if not data.get("found"):
                raise UsageError("Exact Data Map table not found.")
            fields = [{k: c[k] for k in ("name", "type", "isPartition")} for c in
                      data["normalColumns"] + data["partitionColumns"]]
            fact = {"table": args.table, "table_id": str(data["tableId"]), "fields": fields,
                    "ddl_sha256": exact_sql_sha256(data["ddl"]) if data.get("ddl") else None}
            return remember(key, fact), False
        finally:
            browser.close()


def verify_fields(args, fact):
    columns = {f["name"].casefold(): f for f in fact["fields"]}
    part = columns.get(args.partition_field.casefold())
    if not part or not part["isPartition"]:
        raise UsageError("The chosen field is not a verified physical partition.")
    typ = str(part["type"]).lower().split("(")[0].strip()
    permitted = {"integer": {"int", "integer", "bigint"}, "date": {"date"},
                 "yyyymmdd": {"string", "char", "varchar"}, "iso-string": {"string", "char", "varchar"}}
    if typ not in permitted[args.partition_type]:
        raise UsageError("Partition type does not match the selected literal format.")
    required = [name for name, _ in filters(args)]
    if args.kind == "enum":
        required.append(args.field)
    if any(n.casefold() not in columns for n in required):
        raise UsageError("A requested field is absent from the verified table schema.")


def cmd_probe(args):
    qualified(args.table)
    if args.kind == "schema" and (args.prepare_only or args.query_plan or args.field or args.save_sql):
        raise UsageError("SQL options apply to partitions and enum probes.")
    if args.download or args.sql_file or args.password:
        raise UsageError("Probe accepts fixed templates and preview only.")
    sql = None
    contract = None
    if args.kind != "schema":
        if args.domain == "unresolved":
            raise UsageError("Data-valued probes require a resolved domain.")
        sql = probe_sql(args)
        if args.prepare_only:
            if args.save_sql:
                path = runtime_output(args.save_sql)
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with path.open("x", encoding="utf-8", newline="\n") as out:
                        out.write(sql)
                except FileExistsError:
                    raise UsageError("Choose a fresh path for the prepared SQL.") from None
                if path.read_text(encoding="utf-8") != sql:
                    raise UsageError("Prepared SQL readback mismatch.")
            print(json.dumps({"sql": sql, "sql_sha256": exact_sql_sha256(sql)}, ensure_ascii=False))
            return 0
        if args.save_sql or not args.query_plan:
            raise UsageError("Live data probes require the exact exploratory QueryPlan.")
        contract = load_query_plan_contract(args.query_plan, sql)
        if contract.domain != args.domain or contract.execution_policy["execution_mode"] != "exploratory":
            raise UsageError("Probe requires a matching domain and exploratory plan.")

    runtime_output(args.artifacts_dir)
    account = expected_account(args)
    key = {"actor": account_digest(account), "platform": "production-datamap", "domain": args.domain, "table": args.table}
    record, reused = schema(args, account, key)
    if sql is None:
        print(json.dumps({"kind": "schema", "cache_hit": reused, "observed_at_epoch": record["observed"],
                          **record["fact"]}, ensure_ascii=False))
        return 0
    verify_fields(args, record["fact"])
    key = {**key, "schema_sha256": record["sha256"], "plan_sha256": contract.source_sha256,
           "sql_sha256": contract.sql_sha256, "transport": args.transport, "engine": args.engine, "kind": args.kind}
    with operation_lock("probe:" + digest(key)):
        previous = None if args.fresh else cached(key)
        if previous:
            args.receipt = Path(previous["fact"]["receipt"])
            bound, _ = read_receipt(args.receipt)
            binding_keys = ("domain", "actor", "sql_sha256", "plan_sha256", "transport", "engine")
            if any(bound.get(k) != key[k] for k in binding_keys):
                raise UsageError("Cached receipt belongs to a different probe scope.")
            return cmd_resume(args)
        args.probe_expected_account = account
        args.preview_rows = args.limit
        args.required_partition_field = [args.partition_field]
        outcome = execute_run(args, supplied_sql=sql, emit_summary=True)
        if outcome.summary.receipt_path and outcome.summary.status != "Rejected":
            remember(key, {"receipt": str(Path(outcome.summary.receipt_path).resolve())})
        return outcome.exit_code
