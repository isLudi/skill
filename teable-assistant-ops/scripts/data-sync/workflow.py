"""Shared application workflow gates and recovery routing. No network I/O."""
import hashlib
import json

import harness_state as hs

PLAN = 'python3 scripts/sync_plan.py '
META = 'python3 scripts/bdg_meta.py '
UI = 'python3 scripts/interaction.py '
SOURCE_SEARCH = META + 'refine-source --keyword <关键词>'
PREVIEW = PLAN + 'preview'
PREVIEW_PHRASE = '继续预览'
# Not a command: a paused preview waits for the user, never re-reads rows on its own.
PREVIEW_WAIT = (f'字段与样例预览尚未完成，尚未进入筛选；等用户在本会话明确说「{PREVIEW_PHRASE}」后再执行 '
                f'{PREVIEW}，不要自动重读样例或进入筛选。')
MAPPING_RESUME = PLAN + 'mapping-show'
RESUME_PHRASE = '继续字段映射'
# Deliberately not a command: a paused mapping waits for the user, never for the model.
MAPPING_WAIT = (f'筛选已确认，字段映射尚未确认；等用户在本会话明确说「{RESUME_PHRASE}」后再执行 '
                f'{MAPPING_RESUME}，不要自动重发卡片或进入表名。')


PLAN_BASE = 'python3 scripts/data-sync/sync_plan.py '


def next_command(state):
    if not (state.get('base') or {}).get('baseVersion'):
        return PLAN_BASE + 'base-pick'
    if not state.get('scene'):
        return UI + 'scene'
    if state['scene'] == 'analytics':
        return UI + 'analytics-placeholder'
    if not (state.get('source') or {}).get('id'):
        return SOURCE_SEARCH
    if not hs.permission_ready(state):
        if data(state, 'permission').get('countPermissionConflict'):
            return '权限预检与取数授权不一致，请先核对取数权限，或由用户明确选择换源。'
        return META + 'permission-check'
    if not mode_ready(state):
        return PLAN + 'profile'
    if not preview_passed(state):
        return PREVIEW_WAIT if preview_wait(state) else PREVIEW
    if not filter_ready(state):
        return PLAN + 'filter-entry'
    if not mapping_ready(state):
        return MAPPING_WAIT if mapping_wait(state) else MAPPING_RESUME
    if not target_ready(state):
        return PLAN + 'target-name'
    if not state.get('draft'):
        return PLAN + 'draft'
    created = state.get('latestCreated') or {}
    if created.get('digest') == state['draft'].get('digest') and created.get('taskId'):
        return f"python3 scripts/sync_task.py progress --task-id {created['taskId']} --max-wait 0"
    return UI + 'show'


def data(state, node):
    return state.get(node) or {}


def mode_ready(state):
    p = data(state, 'profile')
    return bool(p.get('profileVersion') and p.get('syncType') and p.get('ready'))


def filter_ready(state):
    f = data(state, 'filter')
    return bool(mode_ready(state) and f.get('filterVersion') and f.get('confirmedAt')
                and f.get('profileVersion') == data(state, 'profile').get('profileVersion'))


def _runtime_scope():
    """当前运行时的 (baseId, isolationKey)；预览门禁对 WorkBuddy 与托管聊天一视同仁。"""
    if hs.managed_chat_runtime():
        return hs.platform_chat_scope()
    base = hs.resolve_base_context()[0]
    return base, hs.get_isolation_key(base)


def preview_identity(state, base, key):
    """What an accepted preview vouches for: this chat, scene, source, precheck and field schema.

    The sync mode is deliberately absent: switching mode does not change what the user saw.
    """
    perm = data(state, 'permission')
    fields = [[f.get(k) for k in ('name', 'type', 'teableType', 'showName', 'description')]
              for f in data(state, 'profile').get('fields') or []]
    digest = hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    src = data(state, 'source')
    return dict(scope=hs.scope_for(base, key), sceneVersion=state.get('sceneVersion'), sourceId=src.get('id'),
                fileType=src.get('fileType'), permission=[perm.get('status'), perm.get('checkedAt')], fields=digest)


def preview_record(state, base, key):
    record = data(state, 'preview')
    return record if record.get('identity') == preview_identity(state, base, key) else {}


def preview_passed(state):
    """Every app-sync runtime must accept a current preview before filtering.

    WorkBuddy is not a managed chat runtime, but it runs the same harness chain; it must see
    the field table and the pre-filter sample too. A filter confirmed before this gate existed
    stays valid, while a current explicit source denial is never overridden by an old filter.
    """
    base, key = _runtime_scope()
    record = preview_record(state, base, key)
    source = data(state, 'source')
    denial = dict(scope=hs.scope_for(base, key), sourceId=source.get('id'))
    if record.get('outcome') == 'denied' or state.get('previewDenial') == denial:
        return False
    return filter_ready(state) or bool(record.get('acceptedAt'))


def preview_wait(state):
    """The pause marker only counts for the unaccepted preview it paused, in this chat."""
    wait = data(state, 'previewWait')
    if not wait or preview_passed(state):
        return {}
    base, key = _runtime_scope()
    record = preview_record(state, base, key)
    if not record or wait.get('scope') != hs.scope_for(base, key) or wait.get('fetchedAt') != record.get('fetchedAt'):
        return {}
    return wait


def keep_confirmed_preview(state):
    """Editing a filter confirmed before the preview gate must not demand a new preview.

    Only for a still-valid confirmed filter with no preview attempt or denial on this source.
    """
    if not filter_ready(state):
        return
    base, key = _runtime_scope()
    denial = data(state, 'previewDenial')
    if preview_record(state, base, key) or (denial and denial.get('sourceId') == data(state, 'source').get('id')):
        return
    stamp = hs.version_stamp()
    state['preview'] = dict(identity=preview_identity(state, base, key), outcome='confirmed_filter',
                            mode='confirmed_filter', fetchedAt=stamp, acceptedAt=stamp)


def mapping_ready(state):
    m = data(state, 'mapping')
    return bool(filter_ready(state) and m.get('mappingVersion') and m.get('mappingConfirmed') is True
                and m.get('filterVersion') == data(state, 'filter').get('filterVersion'))


def mapping_wait(state):
    """The pause marker only counts for the still-confirmed filter of this workflow."""
    wait = data(state, 'mappingWait')
    scope = state.get('workflowScope')
    if (not wait or not filter_ready(state) or mapping_ready(state)
            or wait.get('filterVersion') != data(state, 'filter').get('filterVersion')
            or (scope and wait.get('scope') != scope)):
        return {}
    return wait


def target_ready(state):
    t = data(state, 'target')
    return bool(mapping_ready(state) and t.get('targetVersion') and t.get('basePermissionCheckedAt')
                and t.get('targetTableName') and t.get('mappingVersion') == data(state, 'mapping').get('mappingVersion'))


def require(state, through):
    checks = (('base', bool((state.get('base') or {}).get('baseVersion')), '请先选择目标项目。'),
              ('scene', state.get('scene') == 'app', '请先确认搭建应用场景。'),
              ('source', data(state, 'source').get('id'), '请先选择并锁定真实同步源。'),
              ('permission', hs.permission_ready(state), '请先重新执行源权限预检。'),
              ('profile', mode_ready(state), '请先完成字段画像并确定同步方式。'),
              ('preview', preview_passed(state), '请先查看源字段与筛选前样例，并在当前预览卡明确进入筛选。'),
              ('filter', filter_ready(state), '请先完成记录数预估并确认筛选（或全量）。'),
              ('mapping', mapping_ready(state), '请先确认有效字段映射。'),
              ('target', target_ready(state), '请先确认当前 Base 和目标表名。'))
    for node, ready, reason in checks:
        if not ready or state.get('unreadableState'):
            hs.harness_block(reason, next_command(state))
        if node == through:
            return


def load(harness=hs):
    base = harness.resolve_base_context()[0]
    key = harness.get_isolation_key(base)
    return base, key, harness.load_state_for_key(key, base_id=base)


def state_versions(state):
    return dict(scene=state.get('sceneVersion'), source=data(state, 'source').get('id'),
                permission=data(state, 'permission').get('status'),
                profile=data(state, 'profile').get('profileVersion'),
                filter=data(state, 'filter').get('filterVersion'),
                mapping=data(state, 'mapping').get('mappingVersion'),
                target=data(state, 'target').get('targetVersion'))


def change(state, node, value):
    hs.invalidate_downstream(state, node)
    state[node] = value


def filter_resume_scope(state, base, key):
    src = data(state, 'source')
    return dict(scope=hs.scope_for(base, key), sceneVersion=state.get('sceneVersion'),
                sourceId=src.get('id'), fileType=src.get('fileType'))


def filter_resume(state, base, key):
    resume = data(state, 'filterResume')
    return resume if all(resume.get(k) == v for k, v in filter_resume_scope(state, base, key).items()) else {}


def reset(state, node, new_task=False):
    if not new_task:
        require_new_or_open(state)
    state.pop('filterResume', None)
    state.pop('mappingWait', None)
    state.pop('previewWait', None)
    before = {n for n in hs.NODES if state.get(n)}
    hs.invalidate_downstream(state, 'mapping' if new_task and node in ('target', 'draft') else node)
    if node in ('scene', 'source'):
        if state.get(node):
            state.setdefault('historyHints', {})[node] = state[node]
        for key in (*hs.NODE_KEYS[node], 'recentCandidates', 'sourceQuery'):
            state.pop(key, None)
    elif node == 'permission' and state.get('permission'):
        state['permission']['recheckRequired'] = True
    elif node == 'profile' and state.get('profile'):
        profile = state['profile']
        state.setdefault('historyHints', {})['profile'] = profile
        state['profile'] = dict(profile, syncType=None, ready=False, profileVersion=hs.version_stamp())
    elif node == 'draft':
        state.pop('draft', None)
    elif node == 'mapping' and state.get('mapping'):
        # Explicitly going back to mapping revokes its confirmation; saved columns/adjustments stay editable.
        state['mapping'] = dict(state['mapping'], mappingConfirmed=False, mappingVersion=None)
    hs.reconcile_stage(state)

    entry = next_command(state)
    if node == 'filter' and mode_ready(state) and hs.permission_ready(state):
        entry = PLAN + 'filter-entry'
    elif node == 'mapping' and filter_ready(state) and hs.permission_ready(state):
        entry = PLAN + 'mapping-show'
    elif node == 'target' and mapping_ready(state) and hs.permission_ready(state):
        entry = PLAN + 'target-name'
    return dict(invalidated=[n for n in hs.NODES if n in before and not state.get(n)],
                nextCommand=entry, historyCount=len(state.get('createdHistory', [])))


def confirm_filter(state, revision):
    require(state, 'preview')
    require_new_or_open(state)
    draft = data(state, 'filterDraft')
    estimate = draft.get('estimate') or {}
    profile_version = state['profile']['profileVersion']
    if (not revision or revision != draft.get('revision') or not estimate.get('countedAt')
            or draft.get('profileVersion') != profile_version):
        hs.harness_block('预估方案已失效，请重新计数。', PLAN + 'filter-entry')
    stamp = hs.version_stamp()
    conditions = None if estimate['noFilter'] else draft['conditions']
    change(state, 'filter', dict(estimate, conditions=conditions, profileVersion=profile_version,
                                 confirmedAt=stamp, filterVersion=stamp))


def confirm_mapping(state):
    require(state, 'filter')
    mapping = data(state, 'mapping')
    if not mapping.get('valid') or mapping.get('filterVersion') != state['filter']['filterVersion']:
        hs.harness_block('没有可确认的合法映射，请先查看并修正映射。', PLAN + 'mapping-show')
    if mapping.get('mappingConfirmed') is not True:
        change(state, 'mapping', dict(mapping, mappingConfirmed=True, mappingVersion=hs.version_stamp()))
    state.pop('mappingWait', None)
    state.pop('interaction', None)


def confirmation_identity(state, scope, revision):
    draft = data(state, 'draft')
    return {**{k: draft.get(k) for k in ('kind', 'token', 'digest')},
            'scope': scope, 'revision': revision, 'versions': state_versions(state)}


def require_app(state):
    require(state, 'scene')


def require_new_or_open(state):
    draft, latest = data(state, 'draft'), data(state, 'latestCreated')
    if draft.get('digest') and draft['digest'] == latest.get('digest'):
        hs.harness_block('已建任务不能在对话内修改；只有明确要新建任务时才开启新一轮。',
                         PLAN + 'reset --to target --new-task')
