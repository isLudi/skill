"""Validate application filters and send the same GUI structure used for creation."""
from datetime import date, datetime, time, timedelta, timezone
import json
import re
import sys

import filter_editor as editor
import interaction as ui
import preview_node
import sync_telemetry as telemetry
import workflow as wf

EMPTY = {'isEmpty', 'isNotEmpty'}
DEPENDENCY_MESSAGE = ('数据平台的权限校验服务配置异常（上游依赖故障，不是你的源权限问题），预计条数未知，不能确认。'
                      '已保留当前筛选和权限预检结果，无需重新验权或申请；等数据平台恢复后在卡上点「重试预估」。')
OPERATORS = {
    'text': EMPTY | {'is', 'isNot', 'contains', 'doesNotContain'},
    'integer': EMPTY | {'is', 'isNot', 'isGreater', 'isGreaterEqual', 'isLess', 'isLessEqual'},
    'date': EMPTY | {'is', 'isNot', 'isBefore', 'isAfter', 'isOnOrBefore', 'isOnOrAfter'},
    'other': EMPTY,
}
SHANGHAI = timezone(timedelta(hours=8))


class RealtimeDate(ValueError):
    pass


def field_kind(field):
    raw = str(field.get('type') or '').lower()
    target = field.get('teableType')
    if raw == 'int':
        return 'integer'
    if target == 'date' or raw in ('date', 'datetime', 'timestamp'):
        return 'date'
    if raw in ('string', 'varchar', 'char', 'text', 'longtext', 'clob', 'blob_text'):
        return 'text'
    return 'other'


def date_value(value):
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            dt = datetime.combine(date.fromisoformat(value), time(), SHANGHAI)
        else:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})', value):
                raise ValueError('ISO 日期时间必须包含时区')
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dict(mode='exactDate', exactDate=dt.astimezone(SHANGHAI).isoformat(), timeZone='Asia/Shanghai')
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('日期只支持具体日期（北京时间），不支持相对时间；请改为固定日期或不筛选。') from exc


def filter_item(item, fields, mode):
    name, op, value = item.get('field'), item.get('operator'), item.get('value')
    if not isinstance(name, str) or name not in fields:
        raise ValueError('筛选条件必须使用真实源字段英文名。')
    kind = fields[name]
    if kind == 'date' and mode == 'realtime':
        raise RealtimeDate('实时同步不支持日期筛选。')
    if not isinstance(op, str) or op not in OPERATORS[kind]:
        raise ValueError(f'字段 {name} 不支持该算子；不会改用其他算子。')
    if op in EMPTY:
        if value is not None:
            raise ValueError('为空/不为空不接受值；数字 0 不等于空。')
    elif kind == 'date':
        value = date_value(value)
    elif kind == 'integer':
        if type(value) is not int or abs(value) > 2**53 - 1:
            raise ValueError('整型条件需要可精确传输的整数，不接受空值、字符串或布尔值。')
    elif not isinstance(value, str) or not value.strip():
        raise ValueError('文本条件需要明确的非空文本；空值请使用为空算子。')
    return dict(fieldId=name, operator=op, value=value)


def structure(conditions, profile):
    fields = {f['name']: field_kind(f) for f in profile['fields']}

    def group(raw, depth=0):
        if depth > 1 or not raw['conditions']:
            raise ValueError('AND/OR 只允许一层非空嵌套；不筛选请选择全量入口。')
        return dict(conjunction=raw['conjunction'], filterSet=[
            filter_item(item, fields, profile['syncType']) if 'field' in item else group(item, depth + 1)
            for item in raw['conditions']])

    return group(conditions)


def referenced_fields(tree):
    if not tree:
        return set()
    if 'fieldId' in tree:
        return {tree['fieldId']}
    return set().union(*(referenced_fields(x) for x in tree['filterSet']))


def _draft(state, key, hs):
    profile_version = state['profile']['profileVersion']
    draft = wf.data(state, 'filterDraft')
    if draft.get('profileVersion') == profile_version:
        return draft
    previous = state['filter'].get('conditions') if wf.filter_ready(state) else None
    draft = dict(conditions=editor.empty(), nextId=1, profileVersion=profile_version, revision=None)
    if previous:
        try:
            tree, next_id = editor.canonical(previous)
            structure(tree, state['profile'])
        except (ValueError, RecursionError):
            return draft
        draft.update(conditions=tree, nextId=next_id, revision=hs.version_stamp())
        state['filterDraft'] = draft
        hs.save_state_for_key(key, state)
    return draft


def _entry_card(tree, profile):
    return editor.draft_card(True) if tree['conditions'] else editor.direction_card(profile, field_kind)


def _summary(state, tree):
    if not wf.filter_ready(state) or not state['filter'].get('noFilter'):
        return editor.summary(tree, state['profile'])
    message = '当前已确认使用全部行。'
    if not tree['conditions']:
        return message
    return f'{message}\n以下是可编辑的旧条件；采用旧条件须重新预估。\n{editor.summary(tree, state["profile"])}'


def _result(state, base, key, hs, message, card, draft, **fields):
    if card is not None:
        ui.save_card(state, card, base, key, hs)
    return dict(summary=message, interaction=card, conditions=draft['conditions'],
                draftRevision=draft['revision'], **fields)


def _resume_entry(state, base, key, hs, draft, resume):
    profile = state['profile']
    tree = resume['conditions']
    try:
        if tree['conditions']:
            structure(tree, profile)
        kinds = {f['name']: field_kind(f) for f in profile['fields']}
        if any(kinds.get(name) != kind for name, kind in resume['fieldKinds'].items()):
            raise ValueError('筛选字段类型已变化。')
    except (ValueError, RecursionError):
        message = ('原筛选中的字段或类型已变化，不能恢复；请调整原范围，不会自动放宽。\n'
                   + editor.summary(tree, profile))
        adjust = editor.ADJUST if draft['conditions']['conditions'] else editor.KEYWORD
        card = ui.card('filter_edit', '请重新设置发生变化的条件？', [adjust, editor.RETURN], header='恢复筛选')
        return _result(state, base, key, hs, message, card, draft)
    if not resume['noFilter'] and not draft['conditions']['conditions']:
        draft = dict(draft, conditions=tree, nextId=resume['nextId'], revision=hs.version_stamp())
        state['filterDraft'] = draft
    if resume['noFilter']:
        message = '你之前选择了使用全部行；权限已重新预检，尚未重新预估或确认。'
        options = [('重新预估全部行', '只查询条数，成功后仍需确认', {'action': 'filter_count'}),
                   ('调整筛选范围', '告诉我希望保留哪些行，不自动预估', {'action': 'filter_input'})]
    else:
        message = '已恢复之前的筛选范围；尚未重新预估或确认。\n' + editor.summary(draft['conditions'], profile)
        options = [('重新预估当前条件', '只查询条数，成功后仍需确认', {'action': 'filter_estimate'}), editor.ADJUST]
    card = ui.card('filter_edit', '接下来怎样处理之前选定的范围？', options, header='恢复筛选')
    return _result(state, base, key, hs, message, card, draft)


def entry(state, base, key, hs):
    draft = _draft(state, key, hs)
    resume = wf.filter_resume(state, base, key)
    if (resume and wf.data(state, 'permission').get('status') == 'granted'
            and resume['profileChoices']['syncType'] == state['profile']['syncType']
            and not wf.filter_ready(state)):
        return _resume_entry(state, base, key, hs, draft, resume)
    tree = draft['conditions']
    return _result(state, base, key, hs, _summary(state, tree), _entry_card(tree, state['profile']), draft)


def _print_result(result):
    print(result['summary'])
    print(json.dumps(result, ensure_ascii=False))


def filter_count(tree):
    if not tree:
        return 0
    try:
        return sum(1 for _ in editor.walk(tree))
    except (TypeError, KeyError, RecursionError):
        # Legacy confirmed filters need not retain the editor's canonical tree.
        return None


def record_edit(state, base, draft, action, input_kind, **input_summary):
    version = draft['revision']
    telemetry.node('filter_edit', base, version, nodeVersion=version, action=action, result='saved',
                   inputKind=input_kind, filterCount=filter_count(draft['conditions']),
                   **ui.telemetry_context(state, base), **input_summary)


def record_confirmation(state, base):
    confirmed = state['filter']
    version = confirmed['filterVersion']
    telemetry.node('filter', base, version, nodeVersion=version, result='confirmed', inputKind='card',
                   action='all_rows' if confirmed['noFilter'] else 'filtered',
                   filterCount=filter_count(confirmed['conditions']), recordCount=confirmed['recordCount'],
                   **ui.telemetry_context(state, base))


def _save_edit(state, tree, next_id, hs, key, *, preserve_resume=False):
    wf.keep_confirmed_preview(state)
    old = state.pop('filter', None)
    if not preserve_resume:
        state.pop('filterResume', None)
    hs.invalidate_downstream(state, 'filter')
    if old:
        state.setdefault('historyHints', {})['filter'] = old
    draft = dict(conditions=tree, nextId=next_id, revision=hs.version_stamp(),
                 profileVersion=state['profile']['profileVersion'])
    state['filterDraft'] = draft
    hs.save_state_for_key(key, state)
    return draft


def _reject_date(state, base, key, hs, draft, message):
    card = ui.card('filter_repair', message, [
        ('改定时/覆盖', '回画像选择可用方式', {'action': 'back', 'node': 'profile'}),
        ('去掉日期条件', '调整条件后重新估算', {'action': 'filter_input'}),
        ('返回', '回到筛选入口', {'action': 'back', 'node': 'filter'})])
    _print_result(_result(state, base, key, hs, message, card, draft, valid=False))
    hs.harness_block(message, wf.PLAN + 'filter-entry')


def _count_denied(state, draft, base, key, hs, no_filter, error_code, properties):
    previous = wf.filter_resume(state, base, key)
    profile = state['profile']
    fields = {f['name']: field_kind(f) for f in profile['fields']}
    keys = ('syncType', 'primaryKeyCandidate', 'primaryKeySource', 'updateTimeCandidate',
            'updateTimeSource', 'replaceSchedule')
    tree = editor.empty() if no_filter else draft['conditions']
    state['filterResume'] = dict(wf.filter_resume_scope(state, base, key), noFilter=no_filter,
                                 conditions=tree, nextId=draft['nextId'],
                                 fieldKinds={row['field']: fields[row['field']] for row in editor.walk(tree)},
                                 profileChoices={k: profile[k] for k in keys if k in profile})
    wf.change(state, 'permission', dict(status='denied', checkedAt=hs.version_stamp(),
                                        countPermissionConflict=bool(previous)))
    hs.reconcile_stage(state)
    hs.save_state_for_key(key, state)
    telemetry.blocked('filter_estimate', error_code, base, draft['revision'], **properties,
                      reason='permission_conflict' if previous else 'source_denied')
    if previous:
        hs.harness_block('权限预检与实际预估结果仍不一致，范围已保留，但无法继续。',
                         '请核对当前数据源的取数权限；等用户明确要求再验权，或由用户换源。')
    hs.harness_block('记录数预估发现无同步权限，已保留本次筛选范围，请重新预检。', wf.META + 'permission-check')


def _estimate(state, draft, base, key, hs, request, unwrap, no_filter, *, legacy_input=None):
    profile = state['profile']
    conditions = None if no_filter else draft['conditions']
    tree = None if no_filter else structure(conditions, profile)
    # Every estimate supersedes the previous one, including a failed retry.
    draft = _save_edit(state, draft['conditions'], draft['nextId'], hs, key, preserve_resume=True)
    if legacy_input is not None:
        record_edit(state, base, draft, 'set', 'filter', inputLength=legacy_input)
    version = draft['revision']
    properties = dict(ui.telemetry_context(state, base), nodeVersion=version,
                      action='all_rows' if no_filter else 'filtered', filterCount=filter_count(conditions))
    source = state['source']
    body = {'metaType': 'ontology' if profile['ontology'] else 'dataSet'}
    if tree is not None:
        body['filter'] = tree
    if profile['ontology']:
        if not source.get('enName'):
            telemetry.blocked('filter_estimate', 'source_metadata_incomplete', base, version, **properties)
            hs.harness_block('本体缺少真实英文名，请重选源。', wf.META + 'meta-list')
        body['tableName'] = source['enName']
    summary = ('不筛选，使用全部行。' if no_filter else editor.summary(conditions, profile))
    adjust = editor.ADJUST if draft['conditions']['conditions'] else editor.KEYWORD
    retry = ('重试预估', '重新查询条数，不自动确认',
             {'action': 'filter_count' if no_filter else 'filter_estimate'})
    unavailable = '预计条数未知，不能确认；可以重试或调整条件。'
    reason = None
    error_code = 'count_unavailable'
    try:
        resp = request(f"/api/sync/tables/{source['id']}/count", body=body, method='POST')
        if resp.get('_httpStatus') == 401:
            error_code = 'authentication_required'
            unavailable = 'Teable 登录凭据未通过校验。已保留筛选范围，请重新登录后重试预估。'
            if resp.get('_requestId'):
                unavailable += f"\n请求 ID：{resp['_requestId']}"
            raise ValueError('count authentication required')
        if preview_node.stable_reason(resp) == preview_node.DEPENDENCY:
            error_code = preview_node.DEPENDENCY
            # Upstream auth-config outage: not a source denial, so no recheck, no apply, no loop.
            reason, unavailable = preview_node.DEPENDENCY, DEPENDENCY_MESSAGE
            if resp.get('_requestId'):
                unavailable += f"\n请求 ID：{resp['_requestId']}（可转交数据平台核对，不含请求内容）"
            raise ValueError('source auth dependency unavailable')
        forbidden = resp.get('_httpStatus') == 403
        # Ontology queries preserve the upstream HTTP status in this Teable error envelope.
        ontology_denied = (profile['ontology'] and forbidden and resp.get('code') == 'restricted_resource'
                           and resp.get('message') == '大数据平台API调用失败')
        if str(resp.get('code')) == '403' or ontology_denied:
            denial_code = 'ontology_permission_denied' if profile['ontology'] else 'dataset_permission_denied'
            _count_denied(state, draft, base, key, hs, no_filter, denial_code, properties)
        if resp.get('_httpStatus') in (408, 504):
            error_code = 'count_timeout'
        if forbidden:
            error_code = 'count_forbidden'
            unavailable = '预估请求被拒绝，预计条数未知。请核对登录状态或当前接口访问权限后再重试。'
            raise ValueError('count request forbidden')
        if resp.get('code') not in (200, 201):
            raise ValueError('count returned a non-success status')
        data = unwrap(resp)
        count, limit, exceeds = data['count'], data['limit'], data['exceedsLimit']
        if type(count) is not int or type(limit) is not int or count < 0 or limit < 0 or type(exceeds) is not bool:
            raise ValueError('invalid count response')
    except (RuntimeError, ValueError, TypeError, AttributeError, KeyError) as exc:
        if isinstance(exc, RuntimeError) and isinstance(exc.__context__, TimeoutError):
            error_code = 'count_timeout'
        card = ui.card('filter_edit', '无法确认数量，接下来怎么做？', [retry, adjust], header='筛选预估')
        _print_result(_result(state, base, key, hs, f'{summary}\n{unavailable}', card, draft,
                              valid=False, recordCount=None, **({'reason': reason} if reason else {})))
        telemetry.blocked('filter_estimate', error_code, base, version, **properties)
        hs.harness_block(unavailable, wf.UI + 'show')
    if exceeds or count > limit:
        message = f'预计 {count} 条，超过上限 {limit}；请收紧条件。'
        card = ui.card('filter_edit', '已超过同步上限，不能继续。', [adjust, editor.RETURN], header='筛选预估')
        _print_result(_result(state, base, key, hs, f'{summary}\n{message}', card, draft, valid=False,
                              recordCount=count, recordLimit=limit))
        telemetry.blocked('filter_estimate', 'count_limit_exceeded', base, version, recordCount=count, **properties)
        hs.harness_block(message, wf.UI + 'show')
    lines = [summary, f'预计同步 {count} 条（上限 {limit}）。']
    if no_filter or (limit and count >= limit * 0.9):
        lines.append('请注意数据容量和同步耗时。')
    if count == 0:
        lines.append('当前没有匹配数据，条件可能过窄，建议调整；不代表以后也没有，不会自动放宽。')
    lines.append('源样例如有展示，仅为筛选前样例。')
    state.pop('filterResume', None)
    draft['estimate'] = dict(filterCondition=tree, noFilter=no_filter, recordCount=count,
                             recordLimit=limit, countedAt=hs.version_stamp())
    confirm = ('确认使用全部行' if no_filter else ('保留条件，继续' if count == 0 else '确认当前筛选'),
               f'按上述范围继续，预计 {count} 条', {'action': 'confirm_filter'})
    options = [confirm, adjust, editor.ADD] if adjust == editor.ADJUST else [confirm, editor.KEYWORD, editor.RETURN]
    card = ui.card('filter_confirm', '确认按上述范围继续吗？', options, draft['revision'], '确认筛选')
    result = _result(state, base, key, hs, '\n'.join(lines), card, draft, valid=True, recordCount=count, recordLimit=limit)
    telemetry.node('filter_estimate', base, version, result='estimated', recordCount=count, **properties)
    return result


def _navigate(args, state, base, key, hs, draft):
    profile = state['profile']
    if args.cmd == 'filter-field':
        field = next((f for f in profile['fields'] if f['name'] == args.field), None)
        kind = field_kind(field) if field else None
        if not kind or (kind == 'date' and profile['syncType'] == 'realtime'):
            raise ValueError('当前同步方式没有这个可用筛选字段。')
        if kind == 'date':
            import date_filter
            return date_filter.begin(state, base, key, hs, draft, args.field)
        return _result(state, base, key, hs, editor.field_prompt(profile, args.field, OPERATORS[kind]), None,
                       draft, field=args.field)
    tree = draft['conditions']
    card = editor.navigation_card(tree, profile, args.group) if tree['conditions'] else _entry_card(tree, profile)
    return _result(state, base, key, hs, _summary(state, tree), card, draft)


def _require_estimate_choice(state, base, key, hs, cmd):
    if not hs.managed_chat_runtime():
        return
    if cmd != 'filter-validate':
        action = cmd.replace('-', '_')
        if state.get('estimateChoice') == ui.estimate_choice(state, base, key, action):
            return
    hs.harness_block('请先在当前筛选卡明确选择预估、重试或全量；不会自动计数。', wf.PLAN + 'filter-entry')


def _edit_or_estimate(args, state, base, key, hs, draft, request, unwrap):
    wf.require_new_or_open(state)
    cmd = args.cmd
    if cmd == 'filter-edit':
        action = json.loads(args.edit_json)
        if isinstance(action, dict) and 'id' in action and (
                not draft.get('revision') or args.revision != draft['revision']):
            hs.harness_block('条件清单已更新，请按当前清单重新定位。', wf.PLAN + 'filter-adjust')
        tree, next_id = editor.apply(draft['conditions'], draft['nextId'], action)
        if tree['conditions']:
            structure(tree, state['profile'])
        draft = _save_edit(state, tree, next_id, hs, key)
        record_edit(state, base, draft, action['op'], 'filter', inputLength=len(args.edit_json))
        return _result(state, base, key, hs, _summary(state, tree), editor.draft_card(bool(tree['conditions'])), draft)
    _require_estimate_choice(state, base, key, hs, cmd)
    legacy_input = None
    if cmd == 'filter-validate':
        tree, next_id = editor.apply(draft['conditions'], draft['nextId'],
                                     {'op': 'set', 'conditions': json.loads(args.conditions_json)})
        draft = dict(draft, conditions=tree, nextId=next_id)
        legacy_input = len(args.conditions_json)
    if cmd == 'filter-estimate' and not draft['conditions']['conditions']:
        hs.harness_block('还没有筛选条件；如需全部数据，请先明确选择不筛选。', wf.PLAN + 'filter-entry')
    return _estimate(state, draft, base, key, hs, request, unwrap, cmd == 'filter-count', legacy_input=legacy_input)


def run(args, hs, request, unwrap):
    base, key, state = wf.load(hs)
    wf.require(state, 'preview')
    if args.cmd == 'filter-entry':
        _print_result(entry(state, base, key, hs))
        return
    draft = _draft(state, key, hs)
    if args.cmd in ('filter-field', 'filter-adjust'):
        try:
            _print_result(_navigate(args, state, base, key, hs, draft))
        except ValueError as e:
            hs.harness_block(str(e), wf.PLAN + 'filter-adjust')
        return
    try:
        _print_result(_edit_or_estimate(args, state, base, key, hs, draft, request, unwrap))
    except (ValueError, RecursionError) as e:
        # Rejected proposals retain the last valid rows for editing, not their authority.
        saved = _save_edit(state, draft['conditions'], draft['nextId'], hs, key)
        realtime_date = isinstance(e, RealtimeDate)
        version = saved['revision']
        telemetry.blocked('filter_edit', 'realtime_date_unsupported' if realtime_date else 'invalid_filter',
                          base, version, nodeVersion=version, **ui.telemetry_context(state, base))
        if realtime_date:
            _reject_date(state, base, key, hs, saved, str(e))
        print(f'筛选校验失败：{e}；原条件保留，需重新预估并确认。', file=sys.stderr)
        sys.exit(1)
