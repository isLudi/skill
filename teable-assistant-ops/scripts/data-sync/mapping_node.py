"""Edit and validate target columns without writing target records or fields."""
import json
import re
import sys

import interaction as ui
import sync_telemetry as telemetry
import workflow as wf

INVALID_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')


class RoleConflict(ValueError):
    pass


def default_columns(profile, field_type, replace_types):
    mode = profile['syncType']
    columns = []
    for f in profile['fields']:
        name = f['name']
        kind = field_type(f)
        role = ('uniqueKey' if mode != 'replace' and name == profile['primaryKeyCandidate'] else
                'updateTime' if mode == 'scheduled' and name == profile['updateTimeCandidate'] else 'normal')
        col = dict(sourceFieldName=name, sourceFieldType=str(f.get('type') or ''),
                   targetFieldName=(f.get('showName') or name).strip(), targetType=kind, include=True, role=role)
        if mode == 'replace' and kind not in replace_types:
            col.update(targetType='singleLineText', downgradedFrom=kind, downgradeReason='覆盖更新仅支持四种类型')
        columns.append(col)
    return columns


def validate(cols, profile, supported, primary_types):
    kept = [c for c in cols if c['include']]
    names, seen = {}, set()
    for c in kept:
        name = c['targetFieldName'].strip()
        if not name or len(name) > 128 or INVALID_NAME.search(name):
            raise ValueError('目标列名不能为空、超长（128）或包含非法字符。')
        if name.casefold() in names:
            raise ValueError(f'目标列名 {name!r} 归一化后与已有列 {names[name.casefold()]!r} 重名。')
        if c['sourceFieldName'] in seen:
            raise ValueError('同一源字段不能重复映射。')
        if c['targetType'] not in supported:
            raise ValueError('目标字段类型不在当前方式的支持范围。')
        seen.add(c['sourceFieldName'])
        names[name.casefold()] = name
    by_source = {c['sourceFieldName']: c['targetType'] for c in kept}
    mode = profile['syncType']
    if mode != 'replace' and by_source.get(profile['primaryKeyCandidate']) not in primary_types:
        raise RoleConflict('唯一标识必须保留且可作为主列。')
    if mode == 'scheduled' and by_source.get(profile['updateTimeCandidate']) != 'date':
        raise RoleConflict('定时的更新时间必须保留为日期字段。')
    if not kept:
        raise ValueError('至少保留一个同步字段。')


def edit(args, cols, resolve_fields, hs, supported):
    by_source = {c['sourceFieldName']: c for c in cols}
    aliases = [dict(sourceFieldName=c['sourceFieldName'], teableFieldName=c['targetFieldName']) for c in cols]
    for attr, include in (('exclude_fields', False), ('include_fields', True)):
        value = getattr(args, attr, None)
        if value:
            for name in resolve_fields(value, aliases, hs):
                by_source[name]['include'] = include
    for opts, key in ((args.rename_field, 'targetFieldName'), (args.retype_field, 'targetType')):
        edited = set()
        for item in opts or []:
            field, sep, val = item.partition('=')
            if not sep or not field.strip() or ',' in field:
                raise ValueError('使用一个真实源字段名=目标值。')
            name, = resolve_fields(field, aliases, hs)
            if name in edited:
                raise ValueError('同一源字段不能重复映射。')
            edited.add(name)
            if key == 'targetType' and val.strip() not in supported:
                raise ValueError('目标字段类型不在当前方式的支持范围。')
            by_source[name][key] = val.strip()
            if key == 'targetType':
                by_source[name].pop('downgradedFrom', None)
                by_source[name].pop('downgradeReason', None)


def mapping_card(adjusted, binding):
    """卡片只承载交互；完整映射清单放在正文 summary，问句指向正文。"""
    return ui.card('mapping', '完整字段映射清单见上方内容，请确认是否需要排除字段？', [
        ('确认调整后字段' if adjusted else '使用推荐字段', '按上方清单确认，被排除的列不会写入目标表', {'action': 'confirm_mapping'}),
        ('排除字段', '从上方清单中选择不需要同步的源字段', {'action': 'mapping_exclude'}),
        ('恢复全部字段', '把本轮所有排除的列恢复为同步（角色/类型不变）', {'action': 'mapping_restore'}),
        ('返回筛选', '回到筛选，不确认当前映射', {'action': 'back', 'node': 'filter'})], binding, '目标字段映射')


def exclusion_card(cols, binding):
    """列出可排除字段，最多 3 个；超过时可继续翻页或返回。"""
    candidates = [c['sourceFieldName'] for c in cols if c.get('include') and c.get('role') != 'uniqueKey']
    options = [(f'排除 {name}', f'不再同步 {name}，对应目标列不会写入',
                {'action': 'mapping_exclude_field', 'field': name})
               for name in candidates[:3]]
    while len(options) < 3:
        options.append((f'选项 {len(options) + 1}', '当前没有更多可排除字段', {'action': 'mapping_noop'}))
    options.append(('返回映射', '不做排除，回到映射确认', {'action': 'mapping_back'}))
    return ui.card('mapping_exclude', '选择本轮不需要同步的字段：', options, binding, '排除字段')


def columns_text(cols):
    """完整映射清单的可读文本，供正文展示与 summary 使用。"""
    lines = ['目标字段映射（排除的列不会写入目标表）：',
             '| 源字段 | 类型 | 目标字段 | 类型 | 状态 | 角色 | 降级说明 |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    for c in cols:
        lines.append(f"| {c['sourceFieldName']} | {c.get('sourceFieldType', '')} | "
                     f"{c['targetFieldName']} | {c.get('targetType', '')} | "
                     f"{'同步' if c.get('include') else '排除'} | {c.get('role', 'normal')} | "
                     f"{c.get('downgradeReason', '无降级')} |")
    return '\n'.join(lines)


def print_columns(cols):
    text = columns_text(cols)
    print(text)
    return text


def resume_summary(state):
    confirmed = wf.data(state, 'filter')
    scope = '全部行' if confirmed.get('noFilter') else f"预计 {confirmed.get('recordCount')} 条"
    return f'筛选已确认（{scope}），以下为上次保存的映射（含已保存调整），尚未确认。'


def _kept_count(mapping):
    return sum(1 for col in mapping['columns'] if col.get('include'))


def record_edit(state, base, revision, action, input_kind):
    telemetry.node('mapping_edit', base, revision, action, nodeVersion=revision, action=action, result='saved',
                   inputKind=input_kind, fieldCount=_kept_count(state['mapping']), **ui.telemetry_context(state, base))


def record_confirmation(state, base, previous):
    mapping = state['mapping']
    version = mapping.get('mappingVersion')
    if version and version != previous:
        telemetry.node('mapping', base, version, nodeVersion=version, result='confirmed', inputKind='card',
                       fieldCount=_kept_count(mapping), **ui.telemetry_context(state, base))


def _adjustment_action(args):
    actions = [action for attr, action in (('exclude_fields', 'exclude'), ('include_fields', 'include'),
                                          ('rename_field', 'rename'), ('retype_field', 'retype'))
               if getattr(args, attr, None)]
    return actions[0] if len(actions) == 1 else 'adjust'


def run(args, hs, field_type, resolve_fields, sync_types, replace_types, primary_types):
    base, key, state = wf.load(hs)
    wf.require(state, 'filter')
    if args.cmd == 'mapping-confirm':
        if not wf.mapping_ready(state):
            hs.harness_block('请通过当前映射卡明确确认；不能跳过复核。',
                             ui.recovery_command(state, base, key)['nextCommand'])
        print(json.dumps({k: state['mapping'][k] for k in ('mappingVersion', 'mappingConfirmed')}))
        return
    profile = state['profile']
    if not profile.get('fields'):
        hs.harness_block('源字段列表为空，请重取字段或换源。', wf.PLAN + 'profile')
    current = wf.data(state, 'mapping')
    if args.cmd == 'mapping-show' and wf.mapping_ready(state):
        # Already confirmed: show it, never open a second confirmation entry.
        print_columns(current['columns'])
        print(json.dumps(dict(mappings=current['columns'], interaction=None, resumed=False,
                              summary='字段映射已确认，无需再次确认', nextCommand=wf.next_command(state)),
                         ensure_ascii=False))
        return
    # Only an explicit mapping-show is a resume; mapping-adjust is a fresh user edit (plan §3.5/§3.6).
    resumed = args.cmd == 'mapping-show' and bool(wf.mapping_wait(state))
    state.pop('mappingWait', None)
    same_filter = current.get('filterVersion') == state['filter']['filterVersion']
    cols = [dict(c) for c in current['columns']] if same_filter else default_columns(profile, field_type, replace_types)
    supported = replace_types if profile['syncType'] == 'replace' else sync_types
    adjusting = args.cmd == 'mapping-adjust'
    before = [dict(c) for c in cols] if adjusting else None
    if adjusting:
        # Even an invalid change invalidates the last confirmation; keep the prior columns as editable input.
        wf.change(state, 'mapping', dict(current, columns=[dict(c) for c in cols], valid=False,
                                        filterVersion=state['filter']['filterVersion'], mappingConfirmed=False,
                                        mappingVersion=None))
        hs.save_state_for_key(key, state)
    try:
        if adjusting:
            edit(args, cols, resolve_fields, hs, supported)
        validate(cols, profile, supported, primary_types)
    except RoleConflict as e:
        card = ui.card('mapping_repair', str(e), [
            ('保留该字段', '恢复上一份映射并重新确认', {'action': 'mapping_show'}),
            ('重选唯一标识/更新时间', '回到字段画像选择合法字段', {'action': 'back', 'node': 'profile'}),
            ('改同步方式', '按当前源的实际能力重新选择', {'action': 'back', 'node': 'profile'})],
            ui.mapping_binding(state))
        saved = ui.save_card(state, card, base, key, hs)
        print(json.dumps({'interaction': saved}, ensure_ascii=False))
        revision = saved['revision']
        telemetry.blocked('mapping', 'mapping_role_conflict', base, revision, nodeVersion=revision,
                          **ui.telemetry_context(state, base))
        # Re-read this repair card; mapping-show here would silently pick 「保留该字段」 for the user.
        hs.harness_block(str(e), wf.UI + 'show')
    except ValueError as e:
        version = state['filter']['filterVersion']
        telemetry.blocked('mapping', 'invalid_mapping', base, version, nodeVersion=version,
                          **ui.telemetry_context(state, base))
        print(f'映射校验失败：{e}', file=sys.stderr)
        sys.exit(1)
    if adjusting or not same_filter or not current.get('valid'):
        wf.change(state, 'mapping', dict(columns=cols, valid=True, adjusted=adjusting or current.get('adjusted', False),
                                        filterVersion=state['filter']['filterVersion'], mappingConfirmed=False))
    downgraded = [c for c in cols if c['include'] and c.get('downgradedFrom')]
    table = print_columns(cols)
    card = mapping_card(state['mapping'].get('adjusted'), ui.mapping_binding(state))
    summary = (resume_summary(state) + '\n\n' if resumed else '') + table
    result = dict(mappings=cols, downgradeList=downgraded, resumed=resumed,
                  summary=summary, interaction=ui.save_card(state, card, base, key, hs))
    if adjusting and cols != before:
        record_edit(state, base, result['interaction']['revision'], _adjustment_action(args), 'mapping')
    print(json.dumps(result, ensure_ascii=False))
