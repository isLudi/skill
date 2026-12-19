#!/usr/bin/env python3
"""
sync_task.py — 普通同步任务建单、防重、详情查询

子命令：
  dedupe-check  远端防重检查（不建单）
  create        校验令牌后建单（仅接受 --token）
  show          查询任务详情
"""

import argparse
import json
import os
import re
import time
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import timezone
from typing import Optional

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import bdg_meta
import sync_telemetry as telemetry
import workflow as wf


# 新脚本使用系统 CA 验证。若沙箱内网需要自签名 CA，请在 SSL_CERT_FILE 中指定 bundle 路径。
_SSL_CTX = ssl.create_default_context()


def _teable_request(path: str, body: Optional[dict] = None, method: str = "GET", timeout=30) -> dict:
    # 复用 bdg_meta 的身份级联（platform token → CLI OAuth，401 触发 CLI 刷新）。
    # 旧实现只读 TEABLE_TOKEN 环境变量，在仅有 CLI OAuth 的 WorkBuddy 环境里
    # 会让进度回查静默降级为 "running 无证据"。
    return bdg_meta._teable_request(path, body=body, method=method, timeout=timeout)


def _unwrap(resp: dict) -> dict:
    if isinstance(resp, list):
        return resp
    code = resp.get("code")
    if isinstance(resp.get("status"), int) and resp["status"] >= 400:
        raise RuntimeError(f'HTTP {resp["status"]}')
    if code not in (200, 201, 0, "200", "201", "0", "success", None):
        msg = resp.get("message") or resp.get("msg") or str(resp)
        raise RuntimeError(f"接口错误 (code={code}): {msg}")
    return resp.get("data", resp)


def _load_harness():
    import importlib.util as _ilu
    _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness_state.py")
    spec = _ilu.spec_from_file_location("harness_state", _p)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ─────────────────────────────────────────────────────────
#  远端防重（真实契约：表列表 → 任务列表 → 任务详情复核）
# ─────────────────────────────────────────────────────────

class NameConflict(RuntimeError):
    pass


def _as_list(data, key):
    rows = data if isinstance(data, list) else data.get(key) if isinstance(data, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise RuntimeError('防重接口返回的列表无法验证。')
    return rows


def find_duplicate_task(base_id, source_table_id, target_name, *, tables=None, reject_conflict=False):
    """Table list → task list → detail; a conflicting name is never overwritten."""
    if tables is None:
        tables = _as_list(_unwrap(_teable_request(f'/api/base/{base_id}/table')), 'tables')
    names = [(t.get('name') or t.get('tableName'), t.get('id')) for t in tables]
    if any(not isinstance(name, str) or not ident for name, ident in names):
        raise RuntimeError('表列表信息不足，无法防重。')
    same_name = {ident for name, ident in names if name.strip().casefold() == target_name.strip().casefold()}
    tasks = _as_list(_unwrap(_teable_request(f'/api/sync/tasks/base/{base_id}')), 'tasks')
    for task in tasks:
        if task.get('tableId') not in same_name:
            continue
        task_id = task.get('taskId') or task.get('id')
        if not _valid_id(task_id):
            raise RuntimeError('无法核验同名任务标识。')
        detail = _unwrap(_teable_request(f'/api/sync/task/{task_id}'))
        if not isinstance(detail, dict) or not detail.get('sourceTableId'):
            raise RuntimeError('无法核验同名任务来源。')
        status = detail.get('status') or task.get('status')
        if (detail['sourceTableId'] == source_table_id and status != 'END'
                and detail.get('syncType', task.get('syncType')) != 'sql'):
            mode = detail.get('syncType') or task.get('syncType')
            return dict(taskId=task_id, tableId=task['tableId'], status=status, syncType=mode,
                        workflowId=detail.get('workflowId') or task.get('workflowId'),
                        createdAt=detail.get('createdAt') or detail.get('createdTime') or task.get('createdAt'))
    if same_name and reject_conflict:
        raise NameConflict('目标表名已被占用，不能覆盖，请换名。')
    return None


def _valid_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[A-Za-z0-9_-]{1,160}', value))


def cmd_dedupe_check(args, hs):
    base_id = hs.resolve_base_context()[0]
    isolation_key = hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(isolation_key, base_id=base_id)

    draft = state.get("draft") or {}
    payload = draft.get("payload") or {}
    base_id = payload.get("baseId") or base_id
    source_table_id = payload.get("sourceTableId")
    target_name = payload.get("targetTableName")

    if not source_table_id:
        print("❌ 错误：草稿中无 sourceTableId，请先生成草稿。", file=sys.stderr)
        sys.exit(1)

    try:
        dup = find_duplicate_task(base_id, source_table_id, target_name)
    except RuntimeError as e:
        print(f"❌ 错误：防重检查取数失败，请重试。详情：{e}", file=sys.stderr)
        sys.exit(1)
    if dup:
        print(f"⚠️  发现已有同名任务：taskId={dup['taskId']}，目标表：{target_name}")
        print("   如需复用，建单脚本将记录该任务（不重复建单）。")
        return {"found": True, "taskId": dup["taskId"]}

    print("✅ 未发现重复任务，可以建单。")
    return {"found": False}


# ─────────────────────────────────────────────────────────
#  错误码分级翻译（F7-F11）
# ─────────────────────────────────────────────────────────

def _print_wizard(payload):
    card = {"sourceTableName": payload.get("sourceTableName"),
            "fileType": "ONTOLOGY" if payload.get("metaType") == "ontology" else "DATA_SET_SQL"}
    if card["fileType"] == "ONTOLOGY":
        card["sourceTableEnName"] = payload.get("sourceTableEnName")
    else:
        card["sourceTableId"] = payload.get("sourceTableId")
    print("请打开向导手动创建：\n```teable-open-sync\n" + json.dumps(card, ensure_ascii=False) + "\n```", file=sys.stderr)


def _handle_create_error_code(code, payload, http_status=None, message=''):
    if http_status == 401 or str(code) in ('401', 'unauthorized'):
        msg = '登录已过期，请刷新页面后重试。'
    elif code == 'restricted_resource':
        msg = '当前 Base 无建表权限，请联系 Base 管理员。'
    elif str(code) == '403' and payload['metaType'] == 'dataSet':
        msg = '无权限访问该数据集（code=403），请重新预检并在申请卡明确确认。'
    elif str(code) == '400' and payload['metaType'] == 'ontology' and ('权限' in message or '授权' in message):
        msg = '本体无同步权限（code=400），请联系数据负责人线下授权。'
    elif http_status == 400 or str(code) in ('400', 'validation_error'):
        msg = '建单参数有误，请检查配置后重新生成草稿。'
    else:
        msg = '建单接口拒绝请求，请核实配置。'
    print(msg, file=sys.stderr)
    _print_wizard(payload)
    sys.exit(1)


def _task_context(draft):
    snapshot = draft.get('snapshot') or {}
    if not isinstance(snapshot, dict):
        snapshot = {}
    payload = snapshot.get('payload')
    payload = payload if isinstance(payload, dict) else {}
    return dict(baseId=payload.get('baseId'), sourceId=payload.get('sourceTableId'),
                metaType=payload.get('metaType'), scene=snapshot.get('scene'), syncType=payload.get('syncType'))


def _task_fact(draft):
    snapshot = draft.get('snapshot')
    issued_at = snapshot.get('issuedAt') if isinstance(snapshot, dict) else None
    return (issued_at,) if _run_stamp(issued_at) is not None else ()


def _record_created(hs, key, state, draft, data, reused, *, recovered=False):
    payload = draft['snapshot']['payload']
    task_id = data.get('taskId')
    table_id = data.get('teableTableId') or data.get('tableId')
    if not _valid_id(task_id) or not _valid_id(table_id):
        raise ValueError('成功响应缺少有效任务或目标表标识。')
    base = payload['baseId']
    endpoint = (os.environ.get('TEABLE_ENDPOINT') or '').rstrip('/')
    mode = data.get('syncType') if reused else payload['syncType']
    workflow_id = data.get('workflowId')
    record = dict(taskId=task_id, tableId=table_id, taskStatus=data.get('status'),
                  tableUrl=data.get('teableTableUrl') or f'{endpoint}/base/{base}/table/{table_id}',
                  workflowId=workflow_id if mode in ('scheduled', 'replace') and _valid_id(workflow_id) else None,
                  createdAt=data.get('createdAt'), recordedAt=hs.version_stamp(), reused=reused, syncType=mode,
                  scope=draft['snapshot']['scope'], kind=draft['kind'], token=draft['token'], digest=draft['digest'],
                  snapshot=draft['snapshot'])
    # A reused task is not evidence that it was created with the new draft's mapping/filter.
    if not reused:
        record['mapping'] = draft['snapshot']['mapping']
        record['filterCondition'] = payload['filterCondition']
    saved = hs.append_history(state, record)
    hs.reconcile_stage(state)
    hs.save_state_for_key(key, state)
    if saved is record:
        result = 'reused' if reused else 'created'
        properties = dict(_task_context(draft), syncType=mode, workflowId=record['workflowId'],
                          syncTaskId=task_id, result=result)
        if reused:
            telemetry.record('dsa_task_reused', task_id, *_task_fact(draft),
                             action='recover' if recovered else 'dedupe', **properties)
        else:
            telemetry.record('dsa_task_created', task_id, action='create', **properties)
    print(f"{'复用已有同源同名任务' if reused else '建单成功'}：taskId={task_id}\n表格链接：{record['tableUrl']}")
    print(f"任务状态：{record['taskStatus'] or '未知'}；后台运行，尚未确认首次同步结果。")
    print(f'NEXT: python3 scripts/sync_task.py progress --task-id {task_id} --max-wait 60')


def _dedupe(payload):
    return find_duplicate_task(payload['baseId'], payload['sourceTableId'], payload['targetTableName'],
                               reject_conflict=True)


def _recover_write(hs, key, state, draft, error_code):
    payload = draft['snapshot']['payload']
    facts = _task_fact(draft)
    context = dict(_task_context(draft), action='recover')
    try:
        found = _dedupe(payload)
    except NameConflict:
        reason = 'name_conflict'
        print('建单结果未确认，同名表已存在；请检查表和任务，不自动重建。', file=sys.stderr)
    except (RuntimeError, ValueError, AttributeError, TypeError) as error:
        reason = 'lookup_failed'
        if error_code in ('dependency_failed', 'response_unverified'):
            error_code = bdg_meta.route_error_code(error, default=error_code)
        print('建单结果未确认，防重查询也未完成；请先回查，不自动重建。', file=sys.stderr)
    else:
        if found:
            _record_created(hs, key, state, draft, found, reused=True, recovered=True)
            return
        reason = 'task_not_found'
        print('建单请求结果未知；防重未查到已建任务。需要重新明确确认，不自动重试。', file=sys.stderr)
    bdg_meta.record_block('create', error_code, *facts, reason, reason=reason, result='unknown', **context)
    print('NEXT: python3 scripts/interaction.py show', file=sys.stderr)
    sys.exit(1)


def cmd_create(token_arg, hs, isolation_key, state):
    scope = hs.scope_for(hs.resolve_base_context()[0], isolation_key)
    state = hs.migrate_state_v1(state, scope)
    receipt = hs.historical_receipt(state, scope, token_arg, {'normal', 'new_v2'})
    if receipt:
        hs.print_receipt(receipt)
        return
    draft = wf.data(state, 'draft')
    wf.require(state, 'target')
    facts, properties = _task_fact(draft), dict(_task_context(draft), action='create')
    if draft.get('kind') != 'new_v2' or draft.get('token') != token_arg or not hs.valid_digest(draft):
        telemetry.blocked('create', 'draft_expired', *facts, **properties)
        telemetry.record('dsa_draft_expired', *facts, stage='create', errorCode='draft_expired', **properties)
        hs.harness_block('草稿或令牌已失效，请重新生成新版草稿。', wf.PLAN + 'draft')
    snapshot = draft['snapshot']
    card = wf.data(state, 'interaction')
    from interaction import workflow_identity
    expected = wf.confirmation_identity(state, scope, card.get('revision'))
    if (snapshot.get('scope') != scope or snapshot.get('versions') != wf.state_versions(state)
            or card.get('kind') != 'confirm' or card.get('scope') != scope
            or card.get('workflowIdentity') != workflow_identity(state)
            or state.get('confirmation') != expected):
        telemetry.blocked('create', 'confirmation_required', *facts, **properties)
        hs.harness_block('仅凭令牌不能建单，请在当前草稿卡明确选择确认创建。', wf.UI + 'show')
    payload = snapshot['payload']
    state.pop('confirmation', None)
    hs.save_state_for_key(isolation_key, state)
    try:
        found = _dedupe(payload)
    except NameConflict:
        hs.invalidate_downstream(state, 'mapping')
        hs.save_state_for_key(isolation_key, state)
        telemetry.blocked('create', 'target_name_conflict', *facts, **dict(properties, action='dedupe'))
        hs.harness_block('目标表名已被占用，不能覆盖。', wf.PLAN + 'target-name')
    except (RuntimeError, ValueError, AttributeError, TypeError) as error:
        error_code = bdg_meta.route_error_code(error, default='dedupe_unverified')
        bdg_meta.record_block('create', error_code, *facts, **dict(properties, action='dedupe'))
        hs.harness_block('防重检查未完成，不放行建单。', wf.UI + 'show')
    if found:
        _record_created(hs, isolation_key, state, draft, found, reused=True)
        return
    try:
        resp = _teable_request('/api/sync/tasks/create', body=payload, method='POST')
        if not isinstance(resp, dict):
            raise ValueError('无有效响应')
    except (RuntimeError, ValueError) as error:
        default = 'response_unverified' if isinstance(error, ValueError) else 'dependency_failed'
        return _recover_write(hs, isolation_key, state, draft, bdg_meta.route_error_code(error, default=default))
    status, code = resp.get('status'), resp.get('code')
    if str(status).startswith('5') or str(code).startswith('5'):
        return _recover_write(hs, isolation_key, state, draft, 'dependency_failed')
    if (isinstance(status, int) and status >= 400) or code not in (None, 0, 200, 201, '200', '0', 'success'):
        error_code = bdg_meta.response_error_code(resp, payload.get('metaType')) or 'write_result_unknown'
        bdg_meta.record_block('create', error_code, *facts, **properties)
        _handle_create_error_code(code, payload, status, str(resp.get('message') or ''))
    try:
        _record_created(hs, isolation_key, state, draft, _unwrap(resp), reused=False)
    except (ValueError, AttributeError, TypeError):
        return _recover_write(hs, isolation_key, state, draft, 'response_unverified')


def _read_progress(path, timeout):
    try:
        return _unwrap(_teable_request(path, timeout=max(0.1, timeout)))
    except (RuntimeError, ValueError, TypeError, AttributeError):
        return None


def _run_stamp(value):
    from datetime import datetime
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt if dt.tzinfo else None
    except (ValueError, AttributeError, TypeError):
        return None


def _workflow_run(base, workflow_id, since, timeout):
    raw = _read_progress(f'/api/base/{base}/workflow/{workflow_id}/run?skip=0&take=1', timeout)
    runs = raw.get('runs') if isinstance(raw, dict) else None
    run = runs[0] if isinstance(runs, list) and runs and isinstance(runs[0], dict) else {}
    when = _run_stamp(run.get('createdTime'))
    if run.get('id') and when and (since is None or when >= since):
        return run
    return {}


def _poll_task(args, base, record):
    start = time.monotonic()
    deadline = start + args.max_wait
    # Reserve time for the three independent table queries on the initial bounded wait.
    stop_polling = deadline - min(12, args.max_wait / 4) if args.max_wait >= 20 else deadline
    task, run = {}, {}
    while True:
        timeout = min(4, max(0.1, stop_polling - time.monotonic())) if args.max_wait else 4
        detail = _read_progress(f'/api/sync/task/{args.task_id}', timeout)
        if isinstance(detail, dict):
            task = detail
        mode = record.get('syncType') or task.get('syncType')
        known = record.get('workflowId') or task.get('workflowId')
        if (mode in ('scheduled', 'replace') and _valid_id(known) and
                (not args.workflow_id or args.workflow_id == known)):
            run = _workflow_run(base, known, _run_stamp(record.get('createdAt')), timeout)
        if run.get('status') in ('success', 'failed') or args.max_wait == 0:
            break
        left = stop_polling - time.monotonic()
        if left <= 0:
            break
        time.sleep(min(5, left))
        if time.monotonic() >= stop_polling:
            break
    return task, run, deadline


def _table_snapshot(table_id, budget):
    prefix = f'/api/table/{table_id}'
    fields, records, count = [_read_progress(prefix + path, budget) for path in
                              ('/field', '/record?take=10', '/aggregation/row-count')]
    fields = fields if isinstance(fields, list) else None
    records = records.get('records') if isinstance(records, dict) else None
    records = records[:10] if isinstance(records, list) else None
    count = count.get('rowCount') if isinstance(count, dict) else None
    return fields, records, count if type(count) is int and count >= 0 else None


def _consistency(record, fields, records):
    mapping = record.get('mapping')
    if not mapping or fields is None:
        return dict(mapping='unknown', filter='unknown')
    expected = {(c['targetFieldName'], c['targetType']) for c in mapping if c['include']}
    actual = {(f.get('name'), f.get('type')) for f in fields if isinstance(f, dict)}
    verdict = 'match' if expected == actual else 'mismatch'
    tree = record.get('filterCondition')
    if tree is None:
        filter_verdict = 'not_applicable'
    else:
        # A finite target sample, especially an excluded or converted source field, cannot prove source predicates.
        filter_verdict = 'unknown'
    return dict(mapping=verdict, filter=filter_verdict,
                missing=[list(x) for x in sorted(expected - actual)],
                extra=[list(x) for x in sorted(actual - expected, key=str)])


def _app_recommendation(record, base, mode, workflow_status, count, mapping_status, fields=None, records=None):
    """场景=app 且任务已建单就出应用搭建卡，不等首次同步跑完。

    需求是「建单成功后通知用户搭建应用」，不是「同步成功后才通知」。
    任务刚建好、后台还在跑时（workflow_status=None、count=None）也必须出卡，
    卡片基于真实表结构说明字段，不臆造行数或统计。失败/0 行仍按实际状态说明。
    """
    if wf.data(record, 'snapshot').get('scene') != 'app':
        return None
    if mode not in ('realtime', 'scheduled', 'replace'):
        return None
    url = record.get('tableUrl')
    if not isinstance(url, str):
        return None
    try:
        target = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if (target.scheme not in ('http', 'https') or not target.hostname or target.username is not None
            or target.path.rstrip('/') != f"/base/{base}/table/{record['tableId']}"):
        return None
    # 卡片用 progress 已通过服务端 API 读到的字段/样例/总行数生成，绝不二次
    # 调用 CLI `teable record get`：在只有平台会话身份时会 Unauthorized，
    # 导致 interaction=None，最后只返回文字建议而不出卡。
    building = not (workflow_status == 'success' and count and count > 0)
    card = None
    try:
        import suggest_app
        header = [f.get('name') for f in (fields or []) if isinstance(f, dict) and f.get('name')]
        card = suggest_app.recommend_card_from_snapshot(record['tableId'], header, records, count,
                                                        building=building)
    except (OSError, ValueError, TypeError):
        card = None
    message = ('目标表已建好，数据正在后台同步；可以先了解基于这张表能搭建的应用。'
               if building else
               '可以用这张目标表作为数据源搭建应用。你想做看板、查询页，还是业务跟进工具？')
    return dict(tableUrl=url, message=message, interaction=card, building=building)


def _verified_run(record, task, run):
    run_id = run.get('id')
    workflow_id = record.get('workflowId') or task.get('workflowId')
    started = _run_stamp(run.get('createdTime'))
    created = _run_stamp(record.get('createdAt')) or _run_stamp(task.get('createdAt'))
    if (not _valid_id(run_id) or not _valid_id(workflow_id)
            or not started or (created and started < created)):
        return {}
    try:
        run_created_at = started.astimezone(timezone.utc).isoformat()
    except OverflowError:
        run_created_at = None
    return dict(workflowId=workflow_id, runId=run_id, runCreatedAt=run_created_at)


def _record_progress(base, record, task, run, mode, count):
    context = dict(_task_context(record), baseId=base, syncType=mode,
                   syncTaskId=record['taskId'], action='progress')
    verified = _verified_run(record, task, run)
    run_status = run.get('status') if verified else None
    task_status = task.get('status')
    # Lifecycle changes can occur after the last workflow run.
    lifecycle = {'PAUSING': 'pausing', 'PAUSED': 'paused', 'RECOVERING': 'recovering', 'END': 'ended'}
    progress_status = lifecycle.get(task_status) if isinstance(task_status, str) else None
    if not progress_status:
        if run_status in ('pending', 'running', 'canceled', 'success', 'failed'):
            progress_status = run_status
        else:
            progress_status = 'pending' if task_status == 'INIT' else 'unknown'
    telemetry.record('dsa_sync_progress', **context, **verified, taskStatus=task_status,
                     progressStatus=progress_status, targetRowCount=count)

    # Polling may change row counts but does not change an observed terminal result.
    if run_status in ('success', 'failed'):
        telemetry.record('dsa_sync_result', record['taskId'], verified['workflowId'], verified['runId'], run_status,
                         **context, **verified, result=run_status)


def cmd_progress(args, hs):
    base, key, state = wf.load(hs)
    scope = hs.scope_for(base, key)
    if not _valid_id(args.task_id) or not 0 <= args.max_wait <= 60:
        hs.harness_block('任务标识无效或等待时长不在 0–60 秒。', wf.PLAN + 'status')
    record = next((r for r in reversed(state.get('createdHistory', []))
                   if r.get('scope') == scope and r.get('taskId') == args.task_id and r.get('kind') != 'sql'
                   and hs.valid_digest(r)), None)
    if not record or not _valid_id(record.get('tableId')):
        telemetry.blocked('sync', 'progress_task_unverified', base, baseId=base)
        hs.harness_block('当前作用域中没有可核验的已建任务。', wf.PLAN + 'status')
    task, run, deadline = _poll_task(args, base, record)
    budget = min(4, max(0.1, (deadline - time.monotonic()) / 3)) if args.max_wait >= 20 else 4
    fields, records, count = _table_snapshot(record['tableId'], budget)
    mode = record.get('syncType') or task.get('syncType')
    workflow_status = run.get('status')
    _record_progress(base, record, task, run, mode, count)
    consistency = _consistency(record, fields, records)
    if not task:
        print('暂时无法回查任务生命周期，不影响已建单结论。')
    if workflow_status == 'failed':
        branch = 'failed'
        error = run.get('errorMsg')
        public_key = error.get('key') if isinstance(error, dict) else None
        safe_key = public_key if isinstance(public_key, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,100}', public_key) else None
        print(f"已建任务和目标表；最近可核验的工作流运行失败（{safe_key or '无可公开错误详情'}）；请查看平台运行记录。")
    else:
        branch = 'has_data' if count is not None and count > 0 else 'zero' if count == 0 else 'running'
        if workflow_status == 'success':
            print('最近可核验的工作流运行成功。')
        elif task.get('status') in ('PAUSED', 'END') and mode != 'realtime':
            print('任务已暂停或结束；未核实最近运行结果。')
        else:
            print('后台运行中或等待运行，尚无可信完成证据。')
        if mode == 'replace' and workflow_status != 'success':
            print('覆盖更新期间表内数据可能不完整。')
    if count == 0:
        print('当前为 0 行；请检查筛选、时间和权限，不自动放宽。')
    elif count is None:
        print('暂无法确认目标表数量；空样例不代表 0 行。')
    else:
        print(f'当前 {count} 行；抽样核对，非逐行全量校验。')
    print(dict(match='字段与类型符合原任务映射。', mismatch='字段或类型与原任务映射不一致。',
               unknown='暂无法复核字段映射（无快照或字段查询失败）。')[consistency['mapping']])
    if record.get('filterCondition'):
        print('仅靠有限目标样例不能断言源筛选全部正确。')
    print(f"查看表格：{record.get('tableUrl')}；刷新进度：python3 scripts/sync_task.py progress --task-id {args.task_id} --max-wait 0")
    result = dict(taskStatus=task.get('status'), workflowStatus=workflow_status, tableFields=fields,
                  recordCount=count, records=records, consistency=consistency, branch=branch)
    recommendation = _app_recommendation(record, base, mode, workflow_status, count,
                                         consistency['mapping'], fields, records)
    if recommendation:
        print(recommendation['message'])
        if recommendation.get('interaction'):
            # 与 doctor 一致的可执行提示：有卡必须原样发出，不能退化成文字询问。
            print('INTERACTION_JSON: ' + json.dumps(recommendation['interaction'], ensure_ascii=False))
            print('→ 请把 INTERACTION_JSON 的 questions 原样发成应用类型选择题，等用户点选后再建应用。')
        result['appRecommendation'] = recommendation
    with hs.workflow_lock(key):
        latest = hs.load_state_for_key(key, base_id=base)
        for row in latest.get('createdHistory', []):
            if row.get('taskId') == args.task_id and row.get('digest') == record.get('digest') and row.get('scope') == scope:
                row['lastProgress'] = {k: result[k] for k in ('taskStatus', 'workflowStatus', 'recordCount', 'branch')}
                if (latest.get('latestCreated') or {}).get('digest') == row.get('digest'):
                    latest['latestCreated'] = row
                hs.save_state_for_key(key, latest)
                break
    print(json.dumps(result, ensure_ascii=False))
    if branch == 'failed':
        sys.exit(1)


def cmd_show(task_id: str):
    resp = _teable_request(f"/api/sync/task/{task_id}")
    data = _unwrap(resp)
    print(json.dumps(data, ensure_ascii=False, indent=2))


# ─────────────────────────────────────────────────────────
#  CLI 入口
# ─────────────────────────────────────────────────────────

@telemetry.command
def main():
    parser = argparse.ArgumentParser(description="普通同步任务建单工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("dedupe-check", help="远端防重检查")

    p_create = sub.add_parser("create", help="建单（仅接受 --token）")
    p_create.add_argument("--token", required=True, help="8 位确认令牌")

    p_show = sub.add_parser("show", help="查询任务详情")
    p_show.add_argument("--task-id", required=True, dest="task_id")

    p_progress = sub.add_parser('progress')
    p_progress.add_argument('--task-id', required=True)
    p_progress.add_argument('--max-wait', type=int, default=60)
    p_progress.add_argument('--workflow-id')
    args, unknown = parser.parse_known_args()
    if unknown:
        print(f"❌ 错误：未知参数：{' '.join(unknown)}", file=sys.stderr)
        sys.exit(1)

    hs = _load_harness()
    try:
        if args.cmd == "dedupe-check":
            cmd_dedupe_check(args, hs)
        elif args.cmd == "create":
            base_id = hs.resolve_base_context()[0]
            isolation_key = hs.get_isolation_key(base_id)
            with hs.workflow_lock(isolation_key):
                state = hs.load_state_for_key(isolation_key, base_id=base_id)
                cmd_create(args.token, hs, isolation_key, state)
        elif args.cmd == "progress":
            cmd_progress(args, hs)
        elif args.cmd == "show":
            hs.resolve_readonly_base_context()
            cmd_show(args.task_id)
    except SystemExit:
        raise
    except Exception as e:
        print(f"❌ 错误：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
