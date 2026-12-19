"""Editable filter tree and card navigation; no network or workflow writes."""
from collections import Counter
from copy import deepcopy
import json
import re

import interaction as ui

# Labels describe the actual predicate, not the GUI operator or field ID.
LABELS = {
    'is': '等于', 'isNot': '不等于', 'contains': '包含', 'doesNotContain': '不包含',
    'isGreater': '大于', 'isGreaterEqual': '不小于', 'isLess': '小于', 'isLessEqual': '不大于',
    'isBefore': '早于', 'isAfter': '晚于', 'isOnOrBefore': '不晚于', 'isOnOrAfter': '不早于',
    'isEmpty': '为空', 'isNotEmpty': '不为空',
}


def empty():
    return {'conjunction': 'and', 'conditions': []}


def walk(tree):
    if 'field' in tree:
        yield tree
    else:
        for child in tree['conditions']:
            yield from walk(child)


def _leaf(raw, ident):
    if not isinstance(raw, dict) or not {'field', 'operator'} <= raw.keys():
        raise ValueError('请提供具体的源字段和条件。')
    if raw.keys() - {'field', 'operator', 'value'}:
        raise ValueError('条件内不能附加逻辑或其他属性。')
    return dict(id=ident, field=raw['field'], operator=raw['operator'], value=raw.get('value'))


def canonical(raw, first_id=1):
    """Canonicalize old conditions without changing conjunctions or their order."""
    next_id = first_id

    def visit(node, depth):
        nonlocal next_id
        if depth > 2:
            raise ValueError('AND/OR 只允许一层嵌套，不会自动改变条件含义。')
        if isinstance(node, dict) and 'field' in node:
            row = _leaf({k: v for k, v in node.items() if k not in ('id', 'conjunction')}, f'c{next_id}')
            next_id += 1
            return row
        if isinstance(node, list):
            conj, children = None, node
        elif isinstance(node, dict):
            child_keys = node.keys() & {'conditions', 'filterSet'}
            if len(child_keys) != 1 or node.keys() - child_keys - {'conjunction', 'source'}:
                raise ValueError('条件组只能有一个条件列表和明确的 AND/OR 关系。')
            conj, children = str(node.get('conjunction', 'and')).lower(), node[next(iter(child_keys))]
        else:
            raise ValueError('请提供有效条件或逻辑组。')
        if depth > 1 or not isinstance(children, list) or not children:
            raise ValueError('AND/OR 只允许一层非空嵌套；空条件不是全量授权。')
        links = {str(item['conjunction']).lower() for item in children
                 if isinstance(item, dict) and 'field' in item and item.get('conjunction')}
        if conj is not None:
            links.add(conj)
        if len(links) > 1 or links - {'and', 'or'}:
            raise ValueError('同组内 AND/OR 存在歧义，请先确认含义。')
        return {'conjunction': next(iter(links), 'and'), 'conditions': [visit(child, depth + 1) for child in children]}

    result = visit(raw, 0)
    if 'field' in result:
        raise ValueError('请用条件列表或条件组。')
    return result, next_id


def _replace(tree, ident, change):
    for index, child in enumerate(tree['conditions']):
        if 'field' in child:
            if child['id'] != ident:
                continue
            replacement = change(child, tree)
            if replacement is None:
                tree['conditions'].pop(index)
            else:
                tree['conditions'][index] = replacement
            return True
        if _replace(child, ident, change):
            if not child['conditions']:
                tree['conditions'].pop(index)
            elif len(child['conditions']) == 1:
                tree['conditions'][index] = child['conditions'][0]
            return True
    return False


EDIT_KEYS = {'set': {'conditions'}, 'add': {'condition'}, 'replace': {'id', 'condition'},
             'remove': {'id'}, 'extend': {'id', 'condition'}}


def apply(tree, next_id, action):
    if not isinstance(action, dict) or not isinstance(op := action.get('op'), str) or op not in EDIT_KEYS:
        raise ValueError('未知筛选编辑动作。')
    if action.keys() != EDIT_KEYS[op] | {'op'}:
        raise ValueError('缺少编辑参数或包含额外参数。')
    if op == 'set':
        return canonical(action['conditions'], next_id)
    result = deepcopy(tree)
    ident = action.get('id')
    if 'id' in action and not isinstance(ident, str):
        raise ValueError('请用当前清单里的条件 ID。')
    new = None if op == 'remove' else _leaf(action['condition'], f'c{next_id}')
    if op == 'add':
        if result['conjunction'] != 'and' and result['conditions']:
            result = {'conjunction': 'and', 'conditions': [result, new]}
        else:
            result['conditions'].append(new)
    else:
        def change(old, parent):
            if op == 'remove':
                return None
            if op == 'replace':
                return dict(new, id=old['id'])
            if old['field'] != new['field'] or old['operator'] != 'is' or new['operator'] != 'is':
                raise ValueError('只有明确扩充同一字段的等值范围才能用此动作。')
            if parent['conjunction'] == 'or':
                parent['conditions'].append(new)
                return old
            return {'conjunction': 'or', 'conditions': [old, new]}
        if not _replace(result, ident, change):
            raise ValueError('没有唯一定位到当前条件，未修改。')
    return (result if result['conditions'] else empty()), next_id + (op in ('add', 'extend'))


def field_names(profile):
    fields = profile.get('fields', [])
    names = [(f.get('showName') or f['name']).strip() or f['name'] for f in fields]
    counts = Counter(names)
    return {f['name']: f"{n}（{f['name']}）" if counts[n] > 1 else n for f, n in zip(fields, names)}


def sentence(row, names):
    label = LABELS[row['operator']]
    value = row['value']
    name = names.get(row['field'], row['field'])
    return f'{name}{label}' if value is None else f'{name}{label}{json.dumps(value, ensure_ascii=False)}'


def summary(tree, profile):
    if not tree or not tree['conditions']:
        return '还没有筛选条件，尚未选择全量同步。'
    names = field_names(profile)
    rows = list(walk(tree))
    def render(node, nested=False):
        if 'field' in node:
            return sentence(node, names)
        sep = '，且' if node['conjunction'] == 'and' else '，或'
        expr = sep.join(render(child, nested=True) for child in node['conditions'])
        return f'（{expr}）' if nested and len(node['conditions']) > 1 else expr

    if any('conditions' in node for node in tree['conditions']):
        heading = f'保留范围：{render(tree)}。'
    else:
        match = '同时满足以下条件' if tree['conjunction'] == 'and' else '满足以下任一条件'
        heading = f'保留{match}的行：'
    return '\n'.join([heading, *(f'{i}. {sentence(row, names)}' for i, row in enumerate(rows, 1))])


KEYWORD = ('描述想保留的行', '直接说业务范围，按真实字段解释', {'action': 'filter_input'})
FULL = ('不筛选，使用全部行', '先预估全部行，再明确确认', {'action': 'filter_count'})
RETURN = ('返回同步方式', '不自动应用新的筛选', {'action': 'back', 'node': 'profile'})
ADD = ('再加一个条件', '只追加用户明确的条件', {'action': 'filter_input'})
ADJUST = ('调整已有条件', '查看完整清单，找到要改的一条', {'action': 'filter_adjust'})
ESTIMATE = ('查看预计条数', '仅预估当前筛选，还不会确认', {'action': 'filter_estimate'})


def direction_card(profile, kind_of):
    names = field_names(profile)
    fields = []
    for field in profile.get('fields', []):
        name = field['name']
        label = names[name]
        kind = kind_of(field)
        technical = (field.get('isPrimaryKey') or field.get('isUpdateTime')
                     or name in ('id', 'updated_at')
                     or name in (profile.get('primaryKeyCandidate'), profile.get('updateTimeCandidate')))
        if technical or kind == 'other' or (profile.get('syncType') == 'realtime' and kind == 'date'):
            continue
        preferred = kind == 'date' or bool(re.search(
            r'状态|名称|日期|时间|学段|地区|渠道|金额|学校|校区|班级|课程|status|region|date|channel|name|school|campus',
            label, re.I))
        # 有业务语义的字段都给选项；纯技术字段（主键/更新时间/id/无语义英文列名）才排除。
        # 旧逻辑要求「中文名或描述」才给选项，导致学校名称等字段进不了卡，用户被迫手输。
        if not preferred and (label == name or not field.get('description')):
            continue
        option = (f'按{label[:23]}筛选', f'只设置「{label}」的范围，不预设值', {'action': 'filter_field', 'field': name})
        fields.append((not preferred, option))
    # 先给「按字段筛选」的可点选项（最多 3 个），再给全量；
    # 手动描述（KEYWORD）放最后，避免用户第一眼就去手输——用户要的是选项。
    choices = []
    for _, option in sorted(fields, key=lambda pair: pair[0]):
        if option[0] not in {x[0] for x in choices}:
            choices.append(option)
        if len(choices) == 3:
            break
    choices.append(FULL)
    if len(choices) < 4:
        choices.append(RETURN)
    if len(choices) < 4:
        choices.append(KEYWORD)   # 只有字段不足时才需要手输兜底
    return ui.card('filter_entry', '你想保留哪些数据？', choices, header='业务筛选')


def draft_card(has_conditions):
    options = [ESTIMATE, ADD, ADJUST, FULL] if has_conditions else [KEYWORD, FULL, RETURN]
    return ui.card('filter_edit', '接下来怎么处理筛选条件？', options, header='编辑筛选')


BUSINESS_GROUPS = (
    ('交易状态', r'支付|退款|订单状态|交易|pay|refund|order.?status'),
    ('日期范围', r'日期|时间|date|time|_at\b'),
    ('学段或地区', r'学段|地区|地域|grade|region'),
)
OTHER = ('其他条件', r'.*')


def navigation_card(tree, profile, group=None):
    rows = list(walk(tree))
    names = field_names(profile)
    numbered = list(enumerate(rows, 1))
    groups = {}
    for i, row in numbered:
        label = names[row['field']]
        key = next(title for title, pattern in (*BUSINESS_GROUPS, OTHER)
                   if re.search(pattern, label + ' ' + row['field'], re.I))
        groups.setdefault(key, []).append((i, row))
    if group is not None:
        if group not in groups:
            raise ValueError('该条件分组已失效，请查看当前清单。')
        visible = groups[group]
    else:
        visible = numbered
    if len(visible) <= 4:
        # Inside a group the return/adjust entry is mandatory, so it keeps one of the four slots.
        shown = visible[:3] if group and len(visible) == 4 else visible
        options = [(f'改第 {i} 条：{names[row["field"]][:17]}', sentence(row, names),
                    {'action': 'filter_item', 'id': row['id']}) for i, row in shown]
        if len(options) < 4:
            options.append(ADJUST if group else ADD)
    elif group is None and len(groups) > 1:
        options = [(f'{key}（{len(items)} 条）', '仅定位，不更改筛选条件', {'action': 'filter_group', 'group': key})
                   for key, items in groups.items()]
        if len(options) < 4:
            options.append(ADD)
    else:
        options = [('指出要改的字段或编号', '按正文完整清单定位；不分页、不默认第一条', {'action': 'filter_find'}),
                   ADJUST if group else ADD]
    return ui.card('filter_edit', '你要调整哪条条件？', options, header='调整条件')


def field_prompt(profile, field, operators):
    names = field_names(profile)
    operators_text = '、'.join(LABELS[op] for op in LABELS if op in operators)
    # The existing source fields endpoint does not supply a trusted value enum.
    return f'想保留「{names[field]}」的哪些值？支持：{operators_text}。请描述你要的值或范围。'
