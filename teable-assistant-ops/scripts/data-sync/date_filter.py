"""Native fixed-date questions; partial values live only on the current card."""
from calendar import monthrange
from datetime import date, datetime, timedelta
import re

import filter_editor as editor
import filter_node as node
import interaction as ui
import workflow as wf


RETURN = ('返回', '放弃本次日期输入，保留已存筛选', {'action': 'filter_date_exit'})
CUSTOM = ('自定义日期', '用卡片的自定义输入填写 YYYY-MM-DD', {'action': 'filter_date_custom'})
PRESETS = ('重新选择固定日期', '返回本次日期的固定选项', {'action': 'filter_date_presets'})
FORMAT = '请输入真实的固定日期（北京时间 YYYY-MM-DD），不支持相对时间。'


def _date_field(profile, field):
    return (profile.get('syncType') in ('scheduled', 'replace')
            and any(f['name'] == field and node.field_kind(f) == 'date' for f in profile.get('fields', [])))


def _draft_revision(state):
    draft = wf.data(state, 'filterDraft')
    return draft.get('revision') if draft.get('profileVersion') == state['profile']['profileVersion'] else None


def binding_matches(state, card):
    binding = card['binding']
    profile = wf.data(state, 'profile')
    return (wf.mode_ready(state) and wf.preview_passed(state) and wf.hs.permission_ready(state)
            and not state.get('unreadableState')
            and state.get('scene') == 'app' and wf.data(state, 'source').get('id')
            and binding['profileVersion'] == profile['profileVersion']
            and binding['draftRevision'] == _draft_revision(state) and _date_field(profile, binding['field']))


def active(state, base, key, card):
    return (card.get('kind') == ui.DATE_KIND and card.get('scope') == wf.hs.scope_for(base, key)
            and card.get('workflowIdentity') == ui.workflow_identity(state) and binding_matches(state, card))


def _parse(value):
    if value is None:
        return None
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError(FORMAT)
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(FORMAT) from exc


def _bounds(start, end):
    start, end = _parse(start), _parse(end)
    if start is None and end is None:
        raise ValueError('至少需要一个明确日期。')
    if start is not None and end is not None and end < start:
        raise ValueError('截止日期不能早于起始日期，请重新选择截止日期。')
    if end == date.max:
        raise ValueError('该截止日期的下一天超出支持范围，请选择更早的日期。')
    return start, end


def _month_end(day):
    return day.replace(day=monthrange(day.year, day.month)[1])


def _boundary_options(edge, start):
    if start:
        options = [(start, '与起始日期相同'), (_month_end(start), '起始日期所在月份的最后一天')]
    else:
        month = datetime.now(node.SHANGHAI).date().replace(day=1)
        last = month - timedelta(days=1)
        options = ([(month, '本月第一天'), (last.replace(day=1), '上月第一天')] if edge == '起始'
                   else [(_month_end(month), '本月最后一天'), (last, '上月最后一天')])
    fixed = {}
    for day, label in options:
        if day != date.max:
            value = day.isoformat()
            fixed.setdefault(value, (value, label, {'action': 'filter_date_value', 'text': value}))
    return list(fixed.values())


def _prompt(state, base, key, hs, draft, binding, error=None):
    name = editor.field_names(state['profile'])[binding['field']]
    mode, start = binding['mode'], binding['start']
    if mode is None:
        question = f'按「{name}」保留哪些日期？（北京时间）'
        choices = [
            ('选择日期区间', '包含起始和截止当天，分两步选择', {'action': 'filter_date_mode', 'mode': 'range'}),
            ('只选起始日期', '包含起始当天，之后不限', {'action': 'filter_date_mode', 'mode': 'start'}),
            ('只选截止日期', '包含截止当天，之前不限', {'action': 'filter_date_mode', 'mode': 'end'}), RETURN]
    else:
        edge = '截止' if mode == 'end' or start else '起始'
        known = f'（起始 {start}）' if start else ''
        question = f'「{name}」的{edge}日期{known}？请在卡内选择或输入 YYYY-MM-DD（北京时间）。'
        options = [PRESETS] if binding['custom'] else _boundary_options(edge, _parse(start)) + [CUSTOM]
        choices = [*options, RETURN]
    card = ui.card(ui.DATE_KIND, question, choices, binding, header='业务日期')
    message = f'{error}\n{question}' if error else question
    return node._result(state, base, key, hs, message, card, draft,
                        action='filter_date_prompt', field=binding['field'], valid=not error)


def begin(state, base, key, hs, draft, field):
    wf.require_new_or_open(state)
    binding = dict(field=field, profileVersion=state['profile']['profileVersion'], draftRevision=draft['revision'],
                   mode=None, start=None, custom=False)
    return _prompt(state, base, key, hs, draft, binding)


def _save_range(state, base, key, hs, draft, field, start, end):
    tree, next_id = draft['conditions'], draft['nextId']
    for day, operator in [(start, 'isOnOrAfter'), (end + timedelta(days=1) if end else None, 'isBefore')]:
        if day is not None:
            predicate = dict(field=field, operator=operator, value=day.isoformat())
            tree, next_id = editor.apply(tree, next_id, {'op': 'add', 'condition': predicate})
    try:
        node.structure(tree, state['profile'])
    except ValueError:
        return _repair(state, base, key, hs, draft)
    name = editor.field_names(state['profile'])[field]
    if start is not None and end is not None:
        note = f'「{name}」：{start} 至 {end}，含截止当天'
    elif start is not None:
        note = f'「{name}」：从 {start} 起，含起始当天'
    else:
        note = f'「{name}」：截至 {end}，含截止当天'
    summary = f'{note}（北京时间）。\n{editor.summary(tree, state["profile"])}'
    draft = node._save_edit(state, tree, next_id, hs, key)
    return node._result(state, base, key, hs, summary, editor.draft_card(True), draft, action='filter_date_saved')


def resolve(card, answer, cancelled):
    if cancelled:
        return {'action': 'filter_date_cancelled'}
    if isinstance(answer, str) and answer:
        if answer in card['choices']:
            return dict(card['choices'][answer])
        if card['binding']['mode']:
            return dict(action='filter_date_value', text=answer)
    return {'action': 'clarify'}


def apply_answer(state, base, key, hs, current, value):
    wf.require_new_or_open(state)
    draft = node._draft(state, key, hs)
    binding = current['binding']
    action = value['action']
    if action == 'filter_date_cancelled':
        ui.save_card(state, None, base, key, hs)
        return node._result(state, base, key, hs, '已取消日期输入，保留已存筛选。', None, draft, action=action)
    if action == 'filter_date_exit':
        result = node.entry(state, base, key, hs)
        return dict(result, action=action, summary='已放弃本次日期输入。\n' + result['summary'])
    if action == 'filter_date_mode':
        binding = dict(binding, mode=value['mode'])
    elif action in ('filter_date_custom', 'filter_date_presets'):
        binding = dict(binding, custom=action == 'filter_date_custom')
    else:
        start = binding['start']
        try:
            if binding['mode'] == 'range' and start is None:
                day = _parse(value['text'])
                if day == date.max:
                    raise ValueError('该起始日期没有可用的截止日期，请选择更早的日期。')
                return _prompt(state, base, key, hs, draft, dict(binding, start=day.isoformat(), custom=False))
            if binding['mode'] == 'start':
                start, end = _bounds(value['text'], None)
            else:
                start, end = _bounds(start, value['text'])
        except ValueError as exc:
            return _prompt(state, base, key, hs, draft, binding, error=str(exc))
        return _save_range(state, base, key, hs, draft, binding['field'], start, end)
    return _prompt(state, base, key, hs, draft, binding)


def _repair(state, base, key, hs, draft):
    message = '现有条件的且/或结构不能直接追加日期；不会改写原条件，请先调整组合。'
    card = ui.card('filter_edit', '如何调整已有筛选？', [editor.ADJUST, editor.RETURN], header='调整筛选')
    return node._result(state, base, key, hs, message + '\n' + node._summary(state, draft['conditions']),
                        card, draft, action='filter_date_repair', valid=False)


def explicit(state, base, key, hs, field, start, end):
    wf.require(state, 'preview')
    wf.require_new_or_open(state)
    if active(state, base, key, wf.data(state, 'interaction')):
        hs.harness_block('当前日期卡仍有效，请先在卡中提交日期或返回。', wf.UI + 'show')
    try:
        if not _date_field(state['profile'], field):
            raise ValueError('当前同步方式没有这个可用日期筛选字段。')
        start, end = _bounds(start, end)
    except ValueError as exc:
        hs.harness_block(str(exc), wf.PLAN + 'filter-entry')
    return _save_range(state, base, key, hs, node._draft(state, key, hs), field, start, end)
