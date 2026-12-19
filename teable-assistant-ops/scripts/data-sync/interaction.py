"""Small scoped question formatter and answer resolver; never executes an action."""
import argparse
import hashlib
import json
import shlex
import sys
import os
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import harness_state as hs
import sync_telemetry as telemetry
import workflow as wf

DATE_KIND = 'filter_date'


def telemetry_context(state, base):
    source = wf.data(state, 'source')
    profile = wf.data(state, 'profile')
    meta_type = source.get('metaType')
    if not meta_type and type(profile.get('ontology')) is bool:
        meta_type = 'ontology' if profile['ontology'] else 'dataSet'
    source_id = source.get('id')
    return dict(baseId=base, sourceId=source_id if isinstance(source_id, str) else None,
                scene=state.get('scene'), metaType=meta_type, syncType=profile.get('syncType'))


def record_scene(state, base, previous, selection_source, **input_summary):
    version = state['sceneVersion']
    if version != previous or selection_source == 'user':
        telemetry.record('dsa_scene_selected', base, version, baseId=base, scene=state['scene'],
                         nodeVersion=version, selectionSource=selection_source, **input_summary)


def _record_base_result(result, revision, action, **input_summary):
    if not revision:
        return
    if result.get('action') == 'base_set':
        base = result['baseId']
        telemetry.node('base', base, revision, baseId=base, nodeVersion=revision, result='confirmed',
                       action=action, selectionSource='inherited' if action == 'base_confirm' else 'user',
                       **input_summary)
    elif result.get('action') == 'base_cancel':
        telemetry.record('dsa_flow_abandoned', 'base', revision, lastNode='base', reason='user_cancelled',
                         nodeVersion=revision)
    elif result.get('action') in ('base_reject', 'base_link_failed'):
        code = 'base_permission_unverified' if result['action'] == 'base_reject' else 'base_link_failed'
        telemetry.blocked('base', code, revision, nodeVersion=revision)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()[:16]


def card(kind, question, options, binding=None, header='同步配置'):
    """Options are (label, description, action); IDs stay outside tool arguments."""
    if not 2 <= len(options) <= 4:
        raise ValueError('结构化问题必须有2–4个选项')
    choices = {label: action for label, _, action in options}
    if len(choices) != len(options):
        raise ValueError('选项标签必须唯一')
    revision = fingerprint([kind, question, options, binding])
    question = f'{question}〔{revision}〕'
    return {'kind': kind, 'revision': revision, 'binding': binding,
            'payload': {'questions': [{'question': question, 'header': header,
                'multiSelect': False, 'options': [{'label': label, 'description': desc}
                                                for label, desc, _ in options]}]},
            'choices': choices}


def workflow_identity(state):
    """Bind even identical options/configuration to the actual workflow owner."""
    identity = {'source': state.get('source'), 'sourceScope': state.get('sourceScope'),
                'versions': wf.state_versions(state), 'plan': state.get('plan'),
                'queryRevision': (state.get('sourceQuery') or {}).get('revision'),
                'sqlPreview': (state.get('sql') or {}).get('previewInputFingerprint')}
    revision = (state.get('filterDraft') or {}).get('revision')
    if revision:
        identity['filterDraftRevision'] = revision
    return fingerprint(identity)


def save_card(state, value, base_id, key, hs_module=hs, state_dir=None):
    state.pop('estimateChoice', None)
    if value is None:
        state.pop('interaction', None)
    else:
        scope = {'baseId': base_id, 'isolationKey': key}
        identity = workflow_identity(state)
        revision = fingerprint([value['revision'], scope, identity, hs.version_stamp()])
        value['revision'] = revision
        value['payload']['questions'][0]['question'] += f'〔{revision}〕'
        value['workflowIdentity'] = identity
        state['interaction'] = dict(value, scope=scope)
    hs_module.save_state_for_key(key, state, state_dir)
    return value


def stale_clarification(state, card):
    kind = card.get('kind')
    revision = (state.get('sourceQuery') or {}).get('revision')
    return kind == 'top3' or (kind == 'refine' and card.get('binding') != revision)


MAPPING_KINDS = ('mapping', 'mapping_repair', 'mapping_exclude')
MAPPING_COLUMN_KEYS = ('sourceFieldName', 'targetFieldName', 'targetType', 'include', 'role', 'downgradedFrom')


def mapping_binding(state):
    """Fingerprint of the mapping a card asks about: filter version, every column, adjusted flag."""
    mapping = wf.data(state, 'mapping')
    columns = [{k: c.get(k) for k in MAPPING_COLUMN_KEYS} for c in mapping.get('columns') or []]
    return fingerprint([wf.data(state, 'filter').get('filterVersion'), columns, bool(mapping.get('adjusted'))])


def base_pick_card(candidates=None):
    """重出项目确认卡并落盘；不能只返回一张未保存的卡给用户点。"""
    import base_picker
    state = base_picker.load_pre_base_state()
    return base_picker.reissue_confirm(state)


def _binding_ok(state, current):
    kind = current.get('kind')
    if kind in ('base_pick', 'base_confirm', 'base_reselect', 'base_create'):
        snapshot = state.get('baseCandidates') or {}
        return current.get('binding') == snapshot.get('revision')
    if kind == DATE_KIND:
        import date_filter
        return date_filter.binding_matches(state, current)
    if kind == 'confirm':
        draft = state.get('draft') or {}
        binding = {k: draft.get(k) for k in ('kind', 'token', 'digest')}
        return draft.get('kind') == 'new_v2' and current.get('binding') == binding and hs.valid_digest(draft)
    if kind == 'filter_confirm':
        draft = wf.data(state, 'filterDraft')
        return bool(draft.get('estimate')) and current.get('binding') == draft.get('revision')
    if kind == 'preview':
        import preview_node
        return preview_node.binding_matches(state, current)
    if kind in ('permission', 'permission_reason'):
        return (current.get('binding') == state.get('source')
                and (state.get('permission') or {}).get('status') == 'denied')
    if kind in ('configuration', 'field', 'field_input'):
        return current.get('binding') == ((state.get('profile') or {}).get('profileVersion') or state.get('plan'))
    if kind == 'mapping':
        mapping = wf.data(state, 'mapping')
        if not mapping.get('valid') or mapping.get('filterVersion') != wf.data(state, 'filter').get('filterVersion'):
            return False
    if kind in MAPPING_KINDS:
        return current.get('binding') == mapping_binding(state)
    return True


def live_card(state, base_id, key):
    """The card the user may still answer in this scope, or None."""
    current = state.get('interaction') or {}
    if (not current or current.get('scope') != {'baseId': base_id, 'isolationKey': key}
            or stale_clarification(state, current)
            or current.get('workflowIdentity') != workflow_identity(state)
            or not _binding_ok(state, current)):
        return None
    return current


def matches_card(current, revision, question):
    return (current.get('revision') == revision
            and current.get('payload', {}).get('questions', [{}])[0].get('question') == question)


def recovery_command(state, base_id, key):
    """Where a rejected answer goes: the live card, the user's resume, or the next node."""
    if live_card(state, base_id, key):
        return {'nextCommand': wf.UI + 'show'}
    if wf.preview_wait(state):
        return {'nextCommand': wf.PREVIEW_WAIT, 'waitFor': 'user_resume', 'resumeCommand': wf.PREVIEW}
    if wf.mapping_wait(state):
        return {'nextCommand': wf.MAPPING_WAIT, 'waitFor': 'user_resume', 'resumeCommand': wf.MAPPING_RESUME}
    return {'nextCommand': wf.next_command(state)}


def resolve(state, base_id, key, revision, question, answer, cancelled=False):
    current = live_card(state, base_id, key)
    reject = {'action': 'clarify'}
    if not current or not matches_card(current, revision, question):
        return reject
    if cancelled and current.get('kind') != DATE_KIND:
        return reject
    if current.get('kind') == DATE_KIND:
        import date_filter
        return date_filter.resolve(current, answer, cancelled)
    if not isinstance(answer, str) or not answer:
        return reject
    if answer in current.get('choices', {}):
        return dict(current['choices'][answer])
    # A tool answer may be a button or an exact label submitted inside its card.
    # Other text must not become a choice or authorize a write.
    if current.get('kind') in ('confirm', 'scene', 'analytics_placeholder', 'filter_confirm', 'mapping', 'preview', 'mapping_exclude', 'base_confirm', 'base_reselect'):
        return reject
    return {'action': 'input', 'text': answer} if ' / ' not in answer else reject


def configuration_card(binding=None):
    return card('configuration', '使用推断出的字段和推荐调度配置吗？', [
        ('使用推荐配置', '保留已展示的字段与调度，可在最终草稿复核', {'action': 'defaults'}),
        ('调整配置', '选择需要修改的字段、主键、时间字段或调度', {'action': 'configure'}),
        ('取消', '不继续配置或创建任务', {'action': 'cancel'})], binding)


def confirmation_card(draft):
    binding = {k: draft[k] for k in ('kind', 'token', 'digest')}
    return card('confirm', '确认按本次草稿创建新表和同步任务吗？', [
        ('确认创建', '只创建当前已展示并校验的草稿', {'action': 'create', **binding}),
        ('修改配置', '修改后重新生成草稿并再次确认', {'action': 'configure'}),
        ('取消', '不发起创建请求', {'action': 'cancel'})], binding, '确认建单')


def permission_card(source):
    return card('permission', '该数据集无权限，是否申请同步权限？', [
        ('使用默认理由申请', '理由：业务分析需要同步到 teable',
         {'action': 'apply', 'reason': '业务分析需要同步到 teable'}),
        ('修改申请理由', '输入业务用途后再次确认提交', {'action': 'reason'}),
        ('暂不申请', '不提交审批申请', {'action': 'cancel'})], source, '申请权限')


def name_card(names, binding=None):
    available = list(dict.fromkeys(x['name'] for x in names
                                  if not x.get('is_duplicate', x.get('exists', False))))[:3]
    options = [(f'{i}. {name[:28]}', name, {'action': 'name', 'name': name})
               for i, name in enumerate(available, 1)]
    # These are workflow actions, not fabricated table names or an "Other" option.
    if len(options) < 4:
        options.append(('输入自定义表名', '也可直接使用卡片的自定义输入', {'action': 'name_input'}))
    if len(options) < 2:
        options.append(('取消', '不继续创建', {'action': 'cancel'}))
    return card('name', '选择目标表名，或直接输入自定义名称？', options, binding, '目标表名')


def mode_card(available, profile_version=None):
    if len(available) < 2:
        return None
    return card('mode', '请选择同步方式（创建后不可修改）？', [
        (item['label'] + ('（推荐）' if i == 0 else ''), item['desc'],
         {'action': 'mode', 'syncType': item['key']}) for i, item in enumerate(available)],
        profile_version, '同步方式')


def adjustment_card():
    return card('adjust', '需要调整哪项配置？', [
        ('主键或更新时间', '只选择合法字段，候选多时补充字段名称', {'action': 'fields'}),
        ('同步字段', '补充要保留或排除的字段名称', {'action': 'mapping'}),
        ('调度周期', '选择常用周期或自定义合法时间', {'action': 'schedule'}),
        ('返回配置汇总', '查看当前配置，不直接创建', {'action': 'summary'})])


def field_card(state, field_kind, keyword=None):
    import sync_plan
    profile = state.get('profile') or {}
    fields = [dict(sourceFieldName=f['name'], teableFieldName=f.get('showName') or f['name'],
                   teableFieldType=sync_plan._field_type(f)) for f in profile.get('fields', [])]
    if not profile:
        fields = (state.get('plan') or {}).get('fields') or []
    allowed = sync_plan.PRIMARY_SUPPORTED_TYPES if field_kind == 'primary' else {'date'}
    candidates = [f for f in fields if f.get('teableFieldType') in allowed]
    if keyword:
        candidates = [f for f in candidates if keyword.casefold() in
                      (f.get('sourceFieldName', '') + ' ' + f.get('teableFieldName', '')).casefold()]
    binding = profile.get('profileVersion') or state.get('plan')
    # 候选 >4 时不再只给「手动输入」：把脚本推断的候选排第一，其余按短名优先
    # 补足 4 个选项卡，让用户直接点选（不替用户自动确认）。候选为 0 才走手输。
    inferred = (profile.get('primaryKeyCandidate') if field_kind == 'primary'
                else profile.get('updateTimeCandidate'))
    if len(candidates) > 4:
        inferred_set = {inferred} if inferred else set()
        head = [f for f in candidates if f['sourceFieldName'] in inferred_set]
        rest = [f for f in candidates if f['sourceFieldName'] not in inferred_set]
        rest.sort(key=lambda f: (len(f['sourceFieldName']), f['sourceFieldName']))
        top = head + rest[:3 - len(head)]
        options = []
        for i, f in enumerate(top, 1):
            mark = '（脚本推断）' if f['sourceFieldName'] == inferred else ''
            options.append((f"{i}. {f['teableFieldName'][:20]}{mark}", f['sourceFieldName'],
                            {'action': 'field', 'fieldKind': field_kind, 'field': f['sourceFieldName']}))
        options.append(('补充字段名', f'还有 {len(candidates) - len(top)} 个候选未列出，可输入名称片段',
                        {'action': 'field_keyword', 'fieldKind': field_kind}))
        return card('field', f'合法字段有 {len(candidates)} 个，先列出推断值与常用候选，请选择？',
                    options, binding, '选择字段')
    if not candidates:
        return card('field_input', '当前没有合法候选字段，请补充字段名或返回重新画像？', [
            ('补充字段名称', '直接输入英文或中文名称片段', {'action': 'field_keyword', 'fieldKind': field_kind}),
            ('返回配置汇总', '保持现有字段选择', {'action': 'summary'})], binding)
    options = [(f"{i}. {f['teableFieldName'][:24]}", f['sourceFieldName'],
                {'action': 'field', 'fieldKind': field_kind, 'field': f['sourceFieldName']})
               for i, f in enumerate(candidates, 1)]
    if len(options) == 1:
        options.append(('保留原配置', '不变更字段', {'action': 'summary'}))
    return card('field', '请选择合法的主键字段？' if field_kind == 'primary' else '请选择更新时间字段？',
                options, binding, '选择字段')


def schedule_card(kind):
    if kind == 'sql':
        options = [('按小时', '使用后端校验的首次调度时间窗口', {'action': 'schedule', 'unit': 'hour'}),
                   ('按天', '默认次日02:00，可在草稿前调整', {'action': 'schedule', 'unit': 'day'}),
                   ('自定义首次时间', '直接输入明确时间，仍须窗口校验', {'action': 'first_run_input'})]
    else:
        options = [('每天06:00', '每天全量覆盖更新', {'action': 'schedule', 'intervalDays': 1, 'hour': 6}),
                   ('每7天06:00', '每七天全量覆盖更新', {'action': 'schedule', 'intervalDays': 7, 'hour': 6}),
                   ('自定义周期', '输入天数与整点时间，原草稿仍校验合法边界', {'action': 'schedule_input'})]
    return card('schedule', '请选择调度周期？', options, kind, '调度周期')


def reason_card(state, text):
    source = state.get('source') or {}
    if (not text.strip() or source.get('metaType') != 'dataSet'
            or (state.get('permission') or {}).get('status') != 'denied'):
        raise ValueError('仅已锁定且无权限的大航海源可确认非空申请理由')
    return card('permission_reason', '确认提交该申请理由吗？', [
        ('提交申请', text.strip(), {'action': 'apply', 'reason': text.strip()}),
        ('取消', '不提交审批', {'action': 'cancel'})], source, '申请确认')


def scene_card():
    return card('scene', '这次同步主要用于什么？', [
        ('搭建应用', '把已有数据集或本体同步成应用数据表；能力取决于同步方式', {'action': 'scene', 'scene': 'app'}),
        ('数据分析', '用于统计、报表和多表取数；本期对话内暂未开放 SQL 同步', {'action': 'scene', 'scene': 'analytics'})], header='使用场景')


def analytics_placeholder_card(enabled):
    option = {True: '当前 Base 已开放 SQL 同步，可以到平台向导手动配置。',
              False: '当前 Base 尚未开放 SQL 同步，可查看其他向导能力。',
              None: '无法确认当前 Base 是否开放 SQL 同步，请在向导中查看。'}[enabled]
    return card('analytics_placeholder', '数据分析对话链路本期未开放，接下来怎么处理？', [
        ('改走搭建应用', '仅同步已有数据集或本体，不替代多表分析', {'action': 'scene', 'scene': 'app'}),
        ('使用平台向导自行配置', option, {'action': 'wizard'}),
        ('暂不继续', '不发起同步、审批或建单', {'action': 'cancel'})], header='数据分析')


ESTIMATE_ACTIONS = ('filter_count', 'filter_estimate')
CARD_CONFIRMS = ('confirm_filter', 'confirm_mapping')
PREVIEW_ACTIONS = ('preview_accept', 'preview_retry', 'preview_recheck')
TEXT_REJECTED = '普通聊天文本不能确认筛选或字段映射，请在当前卡中选择'
ADJUST_PROMPT = '请说明要排除、恢复、改名或改类型的源字段；映射尚未确认'


def estimate_choice(state, base, key, action):
    return dict(action=action, scope=hs.scope_for(base, key),
                revision=(state.get('interaction') or {}).get('revision'), identity=workflow_identity(state))


def pause_mapping(state, base, key, current, reason):
    """Keep the confirmed filter and saved columns; wait for the user to ask to continue."""
    for name in ('interaction', 'confirmation', 'approval', 'estimateChoice'):
        state.pop(name, None)
    state['mappingWait'] = dict(scope=hs.scope_for(base, key),
                                filterVersion=wf.data(state, 'filter').get('filterVersion'),
                                mappingBinding=current.get('binding'), reason=reason, pausedAt=hs.version_stamp())
    hs.save_state_for_key(key, state)
    revision = current['revision']
    telemetry.blocked('mapping', 'user_paused', base, revision, nodeVersion=revision,
                      result='paused', lastNode='mapping', reason=reason, **telemetry_context(state, base))


def mapping_paused(state, base, key, current, cancelled):
    reason = 'cancelled' if cancelled else 'empty'
    pause_mapping(state, base, key, current, reason)
    return dict(action='mapping_paused', reason=reason,
                summary=f'筛选已确认，字段映射尚未确认。本次映射卡已结束，未重新计数、未自动重发；'
                        f'需要继续时请在本会话说「{wf.RESUME_PHRASE}」。',
                waitFor='user_resume', resumePhrase=wf.RESUME_PHRASE, resumeCommand=wf.MAPPING_RESUME)


def _filter_summary(state):
    return f"筛选已确认，预计 {wf.data(state, 'filter').get('recordCount')} 条；字段映射尚未确认"


def _mapping_summary(state):
    columns = wf.data(state, 'mapping').get('columns') or []
    kept = sum(1 for c in columns if c.get('include'))
    return f'字段映射已确认：同步 {kept} 列、排除 {len(columns) - kept} 列'


def apply_answer(state, base, key, revision, value):
    action = value.get('action')
    current = state.get('interaction') or {}
    previous_scene = state.get('sceneVersion')
    previous_mapping = None
    draft_closed = False
    if current.get('kind') == 'base_confirm' and action in (
            'base_confirm', 'base_reselect', 'base_create_start', 'base_reread', 'base_relink'):
        import base_picker
        return base_picker.settle(state, base, key, action, value, hs)
    if current.get('kind') == 'base_reselect' and action in (
            'base_reselect_pick', 'base_create_start', 'base_back_reselect', 'base_cancel',
            'input', 'base_reread', 'base_relink'):
        import base_picker
        return base_picker.settle(state, base, key, action, value, hs)
    if current.get('kind') == 'base_create' and action in (
            'input', 'base_create_input', 'base_back_reselect', 'base_cancel'):
        import base_picker
        return base_picker.settle(state, base, key, action, value, hs)
    elif action == 'scene':
        hs.set_scene(state, value['scene'])
        state['workflowScope'] = hs.scope_for(base, key)
        if value['scene'] == 'app':
            value = dict(value, nextCommand=wf.next_command(state))
    elif action == 'mode' and current.get('kind') == 'mode':
        import sync_plan
        return sync_plan.select_mode(state, base, key, value['syncType'])
    elif action == 'back':
        value = dict(value, **wf.reset(state, value['node']))
    elif action in ESTIMATE_ACTIONS and hs.managed_chat_runtime():
        state['estimateChoice'] = estimate_choice(state, base, key, action)
    elif action in PREVIEW_ACTIONS:
        import preview_node
        value = preview_node.settle(state, base, key, value)
        if value['action'] == 'clarify':
            return value
    elif action == 'confirm_filter':
        wf.confirm_filter(state, current['binding'])
        value = dict(value, summary=_filter_summary(state), nextCommand=wf.MAPPING_RESUME)
    elif action == 'confirm_mapping':
        previous_mapping = wf.data(state, 'mapping').get('mappingVersion')
        wf.confirm_mapping(state)
        value = dict(value, summary=_mapping_summary(state), nextCommand=wf.next_command(state))
    elif action == 'mapping_input':
        pause_mapping(state, base, key, current, 'adjust_input')
        return dict(value, summary=ADJUST_PROMPT, waitFor='user_text',
                    adjustCommand=wf.PLAN + 'mapping-adjust', resumeCommand=wf.MAPPING_RESUME)
    elif action == 'mapping_exclude':
        import mapping_node
        mapping = wf.data(state, 'mapping')
        card = mapping_node.exclusion_card(mapping.get('columns') or [], mapping_binding(state))
        value = save_card(state, card, base, key)
        return dict(value, action='mapping_exclude_shown', nextCommand=wf.UI + 'show')
    elif action in ('mapping_exclude_field', 'mapping_restore', 'mapping_back', 'mapping_noop'):
        import mapping_node
        mapping = wf.data(state, 'mapping')
        cols = [dict(c) for c in mapping.get('columns') or []]
        if action == 'mapping_exclude_field':
            target = value.get('field')
            for col in cols:
                if col['sourceFieldName'] == target and col.get('role') != 'uniqueKey':
                    col['include'] = False
        elif action == 'mapping_restore':
            for col in cols:
                if col.get('role') != 'uniqueKey':
                    col['include'] = True
        # mapping_back/noop 保持现状；唯一标识永远不排除，至少保留一列。
        if not any(c.get('include') for c in cols):
            cols = [dict(c, include=True) for c in (mapping.get('columns') or [])]
        changed = dict(mapping, columns=cols, valid=True, mappingConfirmed=False, mappingVersion=None)
        wf.change(state, 'mapping', changed)
        card = mapping_node.mapping_card(mapping.get('adjusted'), mapping_binding(state))
        value = save_card(state, card, base, key)
        if action in ('mapping_exclude_field', 'mapping_restore') and cols != mapping.get('columns'):
            mapping_node.record_edit(state, base, value['revision'], action, 'card')
        return dict(value, action='mapping_revised',
                    summary=mapping_node.columns_text(cols), nextCommand=wf.UI + 'show')
    elif action == 'mapping_show':
        state.pop('interaction', None)
        value = dict(value, nextCommand=wf.MAPPING_RESUME)
    elif action == 'name':
        return dict(value, nextCommand=wf.PLAN + 'target-name --name ' + shlex.quote(value['name']))
    elif action == 'name_input':
        return dict(value, summary='请直接输入目标表名', waitFor='user_text')
    elif action in ('create', 'apply'):
        scope = hs.scope_for(base, key)
        if action == 'create':
            wf.require(state, 'target')
            state['confirmation'] = wf.confirmation_identity(state, scope, revision)
            value = dict(value, nextCommand=f"python3 scripts/sync_task.py create --token {state['draft']['token']}")
        elif state.get('scene') == 'app':
            state['approval'] = dict(scope=scope, sourceId=state['source']['id'], reason=value['reason'],
                                     revision=revision, identity=current['workflowIdentity'])
    elif action == 'cancel' and current.get('kind') == 'preview':
        import preview_node
        return preview_node.pause(state, base, key, cancelled=True)
    elif action == 'cancel' and current.get('kind') in ('permission', 'permission_reason'):
        state.pop('approval', None)
        state.pop('interaction', None)
    elif action in ('select', 'source') and state.get('scene') == 'app':
        import bdg_meta
        bdg_meta.select_source(table_id=value.get('id') or value.get('sourceId'), selection_source='interaction')
        return dict(value, nextCommand=wf.META + 'permission-check')
    elif action == 'cancel' and current.get('kind') == 'analytics_placeholder':
        telemetry.record('dsa_flow_abandoned', 'scene', base, revision, nodeVersion=revision,
                         lastNode='scene', reason='user_cancelled', **telemetry_context(state, base))
        return value
    elif current.get('kind') == 'confirm' and action != 'create':
        state.pop('confirmation', None)
        state.pop('interaction', None)
    else:
        return value
    if action in ('cancel', 'configure') and current.get('kind') == 'confirm':
        draft_closed = state.pop('draft', None) is not None
        hs.reconcile_stage(state)
        value = (dict(value, summary='草稿已作废，未创建；请说明要改的配置', waitFor='user_text')
                 if action == 'configure' else
                 dict(value, summary='未创建，已确认配置保留', waitFor='user_resume', resumeCommand=wf.PLAN + 'draft'))
    hs.save_state_for_key(key, state)
    if action == 'scene':
        record_scene(state, base, previous_scene, 'user', inputKind='card')
    elif action == 'preview_accept':
        preview_node.record_acceptance(state, base)
    elif action == 'confirm_filter':
        import filter_node
        filter_node.record_confirmation(state, base)
    elif action == 'confirm_mapping':
        import mapping_node
        mapping_node.record_confirmation(state, base, previous_mapping)
    elif action == 'create':
        draft_version = (wf.data(state, 'draft').get('snapshot') or {}).get('issuedAt') or revision
        telemetry.node('confirmation', base, draft_version, nodeVersion=draft_version, result='confirmed',
                       action='create', inputKind='card', **telemetry_context(state, base))
    elif action == 'cancel' and draft_closed:
        telemetry.blocked('confirmation', 'user_paused', base, revision, nodeVersion=revision, lastNode='draft',
                          result='paused', reason='cancelled', **telemetry_context(state, base))
    return value


@telemetry.command
def main():
    p = argparse.ArgumentParser(description='解析并记录当前卡片的选择；不直接执行远端写请求')
    sub = p.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('answer')
    a.add_argument('--revision', required=True)
    a.add_argument('--question', required=True)
    a.add_argument('--answer', default='')
    a.add_argument('--cancelled', action='store_true')
    a.add_argument('--answer-source', choices=('tool', 'text'), default='text')
    dates = sub.add_parser('date-range', help='按已明确给出的固定日期追加未确认筛选草稿')
    dates.add_argument('--field', required=True)
    create = sub.add_parser('base-create', help='提交用户在输入框填写的新项目名称')
    create.add_argument('--name', required=True)
    dates.add_argument('--start')
    dates.add_argument('--end')
    for name in ('show', 'adjust', 'names', 'scene', 'analytics-placeholder', 'filter-entry'):
        sub.add_parser(name)
    fields = sub.add_parser('fields')
    fields.add_argument('--kind', required=True, choices=('primary', 'update'))
    fields.add_argument('--keyword', default=None)
    schedule = sub.add_parser('schedule')
    schedule.add_argument('--kind', choices=('normal', 'sql'), default='normal')
    reason = sub.add_parser('reason')
    reason.add_argument('--text', required=True)
    args = p.parse_args()

    # 项目确认/新增在 resolve_base_context() 之前处理（环境可能没有 baseId）
    if args.cmd == 'base-create':
        import base_picker
        pre_state = base_picker.load_pre_base_state()
        if not pre_state.get('pendingBaseCreate'):
            try:
                card = base_pick_card()
            except Exception:
                card = None
            print(json.dumps({'action': 'clarify', 'interaction': card,
                              'summary': '当前没有待提交的新增项目输入，请先从项目确认卡选择「新增项目」。'},
                             ensure_ascii=False))
            return
        pending = pre_state['pendingBaseCreate']
        revision = pending.get('revision') if isinstance(pending, dict) else None
        value = base_picker.settle(pre_state, base_picker.PRE_BASE_KEY, base_picker.PRE_BASE_KEY,
                                   'input', {'action': 'input', 'text': args.name}, hs)
        _record_base_result(value, revision, 'base_create', inputKind='text', inputLength=len(args.name))
        print(json.dumps(value, ensure_ascii=False))
        return

    if args.cmd == 'answer':
        import base_picker
        pre_state = base_picker.load_pre_base_state()
        pre_card = pre_state.get('interaction') or {}
        if pre_card.get('kind') in ('base_pick', 'base_confirm', 'base_reselect', 'base_create'):
            # 用 pre-base 上下文结算，不调 resolve_base_context
            q_in_state = (pre_card.get('payload') or {}).get('questions', [{}])[0].get('question', '')
            if args.question == q_in_state and pre_card.get('revision') == args.revision:
                value = resolve(pre_state, base_picker.PRE_BASE_KEY, base_picker.PRE_BASE_KEY,
                                args.revision, args.question, args.answer, args.cancelled)
                if value.get('action') not in ('clarify',):
                    result = apply_answer(pre_state, base_picker.PRE_BASE_KEY,
                                          base_picker.PRE_BASE_KEY, args.revision, value)
                    action = value['action']
                    if action in ('input', 'base_create_input'):
                        _record_base_result(result, args.revision, 'base_create', inputKind='text',
                                            inputLength=len(args.answer))
                    else:
                        _record_base_result(result, args.revision, action, inputKind='card')
                    print(json.dumps(result, ensure_ascii=False))
                    return
            # 卡片不匹配或 clarify：重新出继承确认卡
            try:
                card = base_pick_card()
                print(json.dumps({'action': 'clarify', 'interaction': card}, ensure_ascii=False))
            except Exception:
                print(json.dumps({'action': 'clarify',
                                  'summary': '请先用 teable link bseXXXX 绑定项目，再执行 python3 scripts/data-sync/sync_plan.py base-pick'},
                                 ensure_ascii=False))
            return

    base = hs.resolve_base_context()[0]
    key = hs.get_isolation_key(base)
    with hs.workflow_lock(key):
        state = hs.load_state_for_key(key, base_id=base)
        value = dispatch(args, state, base, key)
    if args.cmd in ('scene', 'analytics-placeholder'):
        value = {'interaction': value}
    print(json.dumps(value, ensure_ascii=False))


def _record_date_edit(state, base, result):
    if result.get('action') == 'filter_date_saved':
        import filter_node
        filter_node.record_edit(state, base, state['filterDraft'], 'add', 'date')


def dispatch(args, state, base, key):
    if args.cmd == 'date-range':
        import date_filter
        result = date_filter.explicit(state, base, key, hs, args.field, args.start, args.end)
        _record_date_edit(state, base, result)
        return result
    if args.cmd == 'answer':
        current = state.get('interaction') or {}
        value = resolve(state, base, key, args.revision, args.question, args.answer, args.cancelled)
        if current.get('kind') == DATE_KIND:
            import date_filter
            active = date_filter.active(state, base, key, current)
            if not active or value['action'] == 'clarify' or (hs.managed_chat_runtime() and args.answer_source != 'tool'):
                return {'action': 'clarify', 'nextCommand': wf.UI + 'show' if active else wf.next_command(state)}
            result = date_filter.apply_answer(state, base, key, hs, current, value)
            _record_date_edit(state, base, result)
            return result
        if current.get('kind') in MAPPING_KINDS and (args.cancelled or args.answer == ''):
            # Timeout, cancel, skip and empty receipts pause the mapping; only the live card can do that.
            if live_card(state, base, key) and matches_card(current, args.revision, args.question):
                return mapping_paused(state, base, key, current, args.cancelled)
            return dict({'action': 'clarify'}, **recovery_command(state, base, key))
        if current.get('kind') == 'preview' and (args.cancelled or args.answer == ''):
            # Timeout, cancel, skip and empty receipts pause the preview; nothing re-reads until the user resumes.
            if live_card(state, base, key) and matches_card(current, args.revision, args.question):
                import preview_node
                return preview_node.pause(state, base, key, args.cancelled)
            return dict({'action': 'clarify'}, **recovery_command(state, base, key))
        if args.cancelled and current.get('revision') == args.revision:
            state.pop('confirmation', None)
            state.pop('approval', None)
            state.pop('estimateChoice', None)
            state.pop('interaction', None)
            hs.save_state_for_key(key, state)
        requires_tool = value['action'] in ('create', 'apply') or (
            hs.managed_chat_runtime() and value['action'] in ESTIMATE_ACTIONS + CARD_CONFIRMS + PREVIEW_ACTIONS)
        if requires_tool and args.answer_source != 'tool':
            value = ({'action': 'clarify', 'summary': TEXT_REJECTED} if value['action'] in CARD_CONFIRMS
                     else {'action': 'clarify'})
        if value['action'] == 'clarify':
            return dict(value, **recovery_command(state, base, key))
        return apply_answer(state, base, key, args.revision, value)
    if args.cmd == 'show':
        current = state.get('interaction') or {}
        if stale_clarification(state, current):
            hs.harness_block('旧澄清卡已失效，请按当前候选重新生成内容澄清。', wf.META + 'refine-source')
        return state.get('interaction')
    if args.cmd == 'scene':
        return save_card(state, scene_card(), base, key)
    if args.cmd == 'analytics-placeholder':
        import sql_sync
        if state.get('scene') != 'analytics':
            hs.harness_block('请先明确选择数据分析场景。', wf.UI + 'scene')
        print('本期对话内暂未开放数据分析→SQL→同步结果链路。')
        if state.get('legacySqlDraft'):
            print('旧 SQL 草稿保留备查，旧令牌不能用于建单。')
        try:
            enabled = sql_sync._unwrap(sql_sync._teable_request(f'/api/sql-sync/enabled?baseId={base}')).get('enabled')
            enabled = enabled if type(enabled) is bool else None
        except (RuntimeError, ValueError, AttributeError):
            enabled = None
        return save_card(state, analytics_placeholder_card(enabled), base, key)
    if args.cmd == 'names' or (args.cmd == 'schedule' and args.kind == 'sql'):
        hs.harness_block('分析场景本期未开放 SQL 配置。', wf.UI + 'analytics-placeholder')
    if args.cmd == 'filter-entry':
        import filter_node
        wf.require(state, 'preview')
        return filter_node.entry(state, base, key, hs)
    required = {'fields': 'permission', 'reason': 'source', 'adjust': 'permission', 'schedule': 'profile'}
    wf.require(state, required[args.cmd])
    builders = {'adjust': adjustment_card, 'fields': lambda: field_card(state, args.kind, args.keyword),
                'schedule': lambda: schedule_card(args.kind), 'reason': lambda: reason_card(state, args.text)}
    return save_card(state, builders[args.cmd](), base, key)


if __name__ == '__main__':
    main()
