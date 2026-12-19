"""Scoped progressive AND filtering. Only small result sets are probed for samples."""
import copy
import json
import interaction as ui
from explore_formatter import type_counts
import content_clarification as content

MAX_CHOICES = 4
KEYWORD_OPTION = ('补充内容关键词', '说出已知的业务内容、指标或字段名，保留当前候选', {'action': 'keyword'})
# 一个分组选项的描述里最多列多少个真实表名，避免卡片过长；超出用「等 N 项」。
MAX_NAMES_IN_OPTION = 6


def source_display_name(source):
    """候选在澄清卡上的完整可读名：中文名 + 英文名（都有时）。"""
    name = str(source.get('name') or '').strip()
    en = str(source.get('enName') or source.get('name') or '').strip()
    if name and en and name != en:
        return f'{name}（{en}）'
    return name or en or '未命名源'


def group_names(ids, by_id, limit=MAX_NAMES_IN_OPTION):
    """把一组候选的真实表名拼成可读描述，超出的用「等 N 项」收尾。"""
    names = [source_display_name(by_id[i]) for i in ids if i in by_id]
    if not names:
        return '（候选名称暂不可用）'
    shown = names[:limit]
    text = '、'.join(shown)
    if len(names) > len(shown):
        text += f' 等 {len(names)} 项'
    return text


def input_card(query, message):
    return ui.card('refine_input', message + '，请补充更具体的关键词或调整条件？', [
        KEYWORD_OPTION,
        ('调整已有条件', '先查看原条件，明确需要撤销哪条', {'action': 'adjust_filters'}),
        ('暂不继续', '不选择源，不申请权限或建单', {'action': 'cancel'})], query, '缩小范围')


def clarification(matches, query):
    cache = query['fieldMetadata']
    parts = content.groups(matches, cache)
    if not parts:
        options = [KEYWORD_OPTION,
                   ('补充表名或字段名', '提供完整表名、字段名或业务术语，不猜测表内容', {'action': 'keyword'})]
        if query['filters']:
            options.append(('撤销上一条筛选', '查看撤销后保留下来的候选', {'action': 'adjust_filters'}))
        options.append(('暂不继续', '保留全部当前候选，不选源', {'action': 'cancel'}))
        return ui.card('refine_input', f"还有 {len(matches)} 项，现有名称和字段说明不足以可靠区分。想找什么业务内容？",
                       options, query['revision'], '按内容澄清')
    # 关键：选项里必须列出该组的真实表名，不能只给线索词——
    # 否则「教室/校区/课节详情」因共有 campus_name 被归进「校区名称」组后，
    # 用户只看得到线索词，会误以为没搜到想要的表。
    by_id = {s['id']: s for s in matches}
    options = []
    for term, ids in parts:
        names_text = group_names(ids, by_id)
        label = f'包含「{term}」线索（{len(ids)}项）' if term else f'其他或内容未明确（{len(ids)}项）'
        description = (
            f'表名/字段里出现「{term}」的候选：{names_text}。选它=只看这几张表。'
            if term else f'未归入上方线索的候选：{names_text}。'
        )
        options.append((label, description,
                        {'action': 'filter', 'field': 'candidateIds', 'value': ids, 'count': len(ids)}))
    options.append(KEYWORD_OPTION)
    return ui.card('refine', f'还有 {len(matches)} 项，已按内容分成 {len(parts)} 组，每组列出了具体表名。你想先看哪一类？',
                   options, query['revision'], '按内容澄清')


def apply_filter(source, condition, cache):
    field, value = condition['field'], condition['value']
    if field == 'candidateIds':
        return source['id'] in value
    if field == 'keyword':
        return (content.matches_content(source, cache.get(source['id']), value)
                or value.casefold() in str(source.get('path') or '').casefold())
    # Previously accepted source-type/owner conditions remain explicit user choices.
    return (source.get(field) or '') == value


def pending_results(matches):
    return {'candidates': [], 'datasets': [], 'totalMatches': len(matches), 'displayedCount': 0,
            'truncated': False, 'typeCounts': type_counts(matches), 'displayedTypeCounts': type_counts([]),
            'selectionPages': []}


def run(args, bdg, hs, *, initial_matches=None, browsing=None):
    base = hs.resolve_base_context()[0]; key = hs.get_isolation_key(base)
    state = hs.load_state_for_key(key, base_id=base)
    scope = {'baseId': base, 'isolationKey': key}
    old = state.get('sourceQuery') or {}
    start = initial_matches is not None or args.keyword is not None
    if not start and any(old.get(k) != v for k, v in scope.items()):
        hs.harness_block('当前空间/会话没有可续接的检索，请先重新输入检索条件。',
                         hs.scoped_command('bdg_meta.py', 'refine-source', '--keyword', '<关键词>',
                                           base_id=base, isolation_key=key))
    query = (dict(scope, query={'keyword': args.keyword, 'matchMode': args.match_mode}, filters=[],
                  matches=[], browsing=state.get('scene') != 'app' if browsing is None else browsing,
                  excludedIds=getattr(args, 'excluded_ids', []))
             if start else copy.deepcopy(old))
    browsing = query.get('browsing', False)
    previous = len(old.get('matches') or []) if not start else None
    filters = list(query['filters'])
    cache = query.setdefault('fieldMetadata', {})
    cleared_attempt = False
    if args.choice is not None:
        current = state.get('interaction') or {}
        answer = ui.resolve(state, base, key, args.revision, current.get('payload', {}).get('questions', [{}])[0].get('question'), args.choice)
        if current.get('kind') in ('refine', 'refine_input') and answer.get('action') == 'keyword':
            return {'action': 'keyword', 'message': '请补充已知数据域、表名或其他特征。'}
        if answer.get('action') != 'filter' or current.get('kind') != 'refine':
            hs.harness_block('澄清选项已失效或不是筛选条件，请查看当前问题。',
                             hs.scoped_command('interaction.py', 'show', base_id=base, isolation_key=key))
        filters.append({k: answer[k] for k in ('field', 'value')})
    if not start and query.get('lastAttempt') and not args.undo:
        hs.harness_block('上次新增条件尚未确认，请先撤销该失败条件或重新开始检索。',
                         hs.scoped_command('bdg_meta.py', 'refine-source', '--undo',
                                           base_id=base, isolation_key=key))
    if args.add_keyword is not None:
        value = args.add_keyword.strip()
        if not value:
            raise RuntimeError('补充关键词不能为空')
        filters.append({'field': 'keyword', 'value': value})
    if args.undo:
        if query.get('lastAttempt'):
            query.pop('lastAttempt')
            cleared_attempt = True
        elif filters:
            filters.pop()
        else:
            raise RuntimeError('没有可撤销的筛选条件')
    initial = query['query']
    excluded = set(query.get('excludedIds', []))
    pool = initial_matches if initial_matches is not None else [
        s for s in bdg._collect_leaves(bdg.fetch_tables())
        if s.get('id') not in excluded and bdg._matches(s, initial['keyword'], initial['matchMode'])]
    if args.add_keyword is not None:
        # A failed read is not a negative content match; allow a retry when the
        # user supplies a clue, while keeping successfully read schemas cached.
        for source in old.get('matches', []):
            if cache.get(source['id']) is None:
                cache.pop(source['id'], None)
        content.enrich(old.get('matches', []), cache, bdg.fetch_fields)
    matches = [s for s in pool if all(apply_filter(s, condition, cache) for condition in filters)]
    if len(matches) > MAX_CHOICES:
        content.enrich(matches, cache, bdg.fetch_fields)
    outcome = 'narrowed'
    changed = filters != query['filters']
    if changed and not args.undo and (not matches or (previous is not None and len(matches) >= previous)):
        outcome = 'empty' if not matches else 'unchanged'
        query['lastAttempt'] = {'filters': filters, 'count': len(matches), 'status': outcome}
        # Failed additions do not silently replace the last accepted query.
    else:
        query['filters'] = filters
        query['matches'] = matches
        query.pop('lastAttempt', None)
    query.pop('top3Fallback', None)
    query['revision'] = ui.fingerprint([query['query'], query['filters'], query.get('lastAttempt'), matches])
    state['sourceQuery'] = query
    state.pop('recentCandidates', None)
    hs.save_state_for_key(key, state)
    result = pending_results(matches)
    if outcome in ('empty', 'unchanged'):
        question = input_card(query, '新增条件没有匹配结果' if outcome == 'empty' else '新增条件没有缩小范围，请换一种特征')
    elif len(matches) > MAX_CHOICES:
        question = (input_card(query, '请补充与原条件不同的特征') if cleared_attempt
                    else clarification(matches, query))
    elif not matches:
        question = input_card(query, '没有匹配的数据源，请修改原检索条件')
    else:
        # 不自动锁源：候选卡必须展示并由用户点选，即使唯一精确命中也一样。
        result = bdg.explore_candidates(matches, initial['keyword'], initial['matchMode'])
        formatter = bdg._load_sibling('explore_formatter')
        question = None if browsing else formatter.source_card(result['candidates'], query)
        if browsing:
            result['selectionPages'] = []
    state = hs.load_state_for_key(key)
    ui.save_card(state, question, base, key, hs)
    result.update(previousCount=previous, outcome=outcome, filters=query['filters'],
                  matchMode=initial['matchMode'], originalQuery=initial,
                  needsClarification=bool(question and question['kind'] != 'source'), interaction=question)
    if result['needsClarification']:
        result['candidateSummary'] = f"当前有 {len(matches)} 个匹配项，请先处理澄清卡。"
    return result
